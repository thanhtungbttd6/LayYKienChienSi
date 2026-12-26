"""Nhập phiếu: đọc ảnh, tự nhận người qua mã QR, theo dõi phiếu của từng đợt."""

import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QEventLoop, QRect, QRectF, QStandardPaths, Qt, QThread, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.marks import Answer
from app.core.surveys import ABSENT, DONE, PARTIAL, REVIEW, STATUSES, Paper, Survey
from app.core.vietnamese import contains_words, name_key, text_key
from app.demo import PHOTOS
from app.sheet.reader import PageScan, load_pages, read_answers, read_page
from app.ui import dialogs, icons, theme
from app.ui.forms import open_folder
from app.ui.pages.scan_dialogs import AssignDialog, ReviewDialog
from app.ui.table import EmptyState, RowDelegate, RowModel, RowTable, paint_pill, paint_text
from app.ui.widgets import SHADOW_MARGIN, PageHeader, Panel, Tile, button, label

SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".pdf", ".heic", ".heif")

COLUMNS = (
    ("STT", None, 56),
    ("Họ và tên", "name", 220),
    ("Đơn vị", "unit", 230),
    ("Số trang", "pages", 100),
    ("Trạng thái", "status", 170),
    ("Cần xem lại", "doubts", 130),
    ("Thao tác", None, 110),
)
NAME, STATUS = 1, 4
STYLES = {
    ABSENT: (theme.TEXT_MUTED, theme.BACKGROUND),
    PARTIAL: (theme.DANGER, theme.DANGER_SOFT),
    REVIEW: (theme.WARNING, theme.WARNING_SOFT),
    DONE: (theme.MOSS, theme.MOSS_SOFT),
}
SORT_KEYS = {
    "number": lambda p: p.number,
    "name": lambda p: name_key(p.full_name),
    "unit": lambda p: (text_key(p.unit), text_key(p.squad), p.number),
    "pages": lambda p: (len(p.pages), p.number),
    "status": lambda p: (list(STATUSES).index(p.status), p.number),
    "doubts": lambda p: (len(p.doubts), p.number),
}


@dataclass(frozen=True)
class Photo:
    """Kết quả đọc một ảnh ở luồng nền. Có `error` thì ảnh không dùng được."""

    name: str
    scan: PageScan | None = None
    jpeg: bytes = field(default=b"", repr=False)
    error: str = ""


class ScanJob(QThread):
    """Đọc từng ảnh một ở luồng nền để tiết kiệm bộ nhớ."""

    photo = Signal(object)
    file_done = Signal(int)

    def __init__(self, parent, paths: list[Path]):
        super().__init__(parent)
        self._paths = paths

    def run(self) -> None:
        for done, path in enumerate(self._paths, start=1):
            for photo in self._read(path):
                self.photo.emit(photo)
                if self.isInterruptionRequested():
                    return
            self.file_done.emit(done)

    @staticmethod
    def _read(path: Path):
        try:
            for page, image in enumerate(load_pages(path), start=1):
                name = f"{path.name}, trang {page}" if path.suffix.lower() == ".pdf" else path.name
                try:
                    scan = read_page(image)
                    yield Photo(name, scan, scan.jpeg())
                except ValueError as error:
                    yield Photo(name, error=str(error))
        except ValueError as error:
            yield Photo(path.name, error=str(error))
        except OSError:
            yield Photo(path.name, error="Không mở được tệp.")
        except Exception:
            logging.exception("Lỗi khi đọc ảnh %s", path.name)
            yield Photo(path.name, error="Không đọc được ảnh này.")


class StatusTile(Tile):
    """Số phiếu ở một trạng thái, bấm để lọc."""

    def __init__(self, status: str):
        self.name, self._icon = STATUSES[status]
        super().__init__(self.name)
        self.value = 0
        self._style = STYLES[status]
        self.setFixedHeight(62)

    def set_value(self, value: int) -> None:
        self.value = value
        self.setAccessibleDescription(f"{value} phiếu")
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = self.paint_frame(painter)
        color, back = self._style
        box = QRectF(rect.left() + 12, rect.center().y() - 18, 36, 36)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(back))
        painter.drawRoundedRect(box, 11, 11)
        icons.paint_icon(painter, self._icon, box.adjusted(9, 9, -9, -9), color)
        left = int(box.right()) + 11
        area = QRect(left, 8, int(rect.right()) - left - 4, 24)
        painter.setFont(self.bold_font(19))
        painter.setPen(QColor(theme.TEXT))
        paint_text(painter, area, str(self.value))
        painter.setFont(self.font())
        painter.setPen(QColor(theme.TEXT_MUTED))
        paint_text(painter, area.translated(0, 23), self.name)


class PaperDelegate(RowDelegate):
    actions = (("view", "eye", "Xem, sửa hoặc nhập tay"), ("delete", "trash-2", "Xóa nội dung"))
    row_height = 50

    def paint_cell(self, painter: QPainter, option, index, paper: Paper) -> None:
        if index.column() == STATUS:
            color, back = STYLES[paper.status]
            icon = STATUSES[paper.status][1]
            area = option.rect.adjusted(12, 0, -8, 0)
            paint_pill(painter, area, index.data(), color, back, icon)
            return
        if index.column() == NAME:
            font = option.font
            font.setWeight(font.Weight.DemiBold)
            painter.setFont(font)
        super().paint_cell(painter, option, index, paper)


class DropHint(QWidget):
    """Lớp phủ hiện khi đang kéo ảnh vào trang."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cover = QColor(theme.ACCENT_SOFT)
        cover.setAlpha(235)
        painter.setBrush(cover)
        painter.setPen(QPen(QColor(theme.ACCENT_PRESSED), 3, Qt.PenStyle.DashLine))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(20, 20, -20, -20), 24, 24)
        middle = self.rect().center()
        box = QRectF(middle.x() - 32, middle.y() - 70, 64, 64)
        icons.paint_icon(painter, "images", box, theme.ACCENT_DARK)
        painter.setFont(Tile.bold_font(20))
        painter.setPen(QColor(theme.TEXT))
        area = QRect(0, middle.y() + 4, self.width(), 40)
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Thả ảnh phiếu vào đây")


class ScanPage(QWidget):
    go = Signal(str)
    open_page = Signal(str, int)
    changed = Signal()

    def __init__(self, repository):
        super().__init__()
        self.repo = repository
        self.survey_id: int | None = None
        self._surveys: list[Survey] = []
        self._all: list[Paper] = []
        self._filter: str | None = None
        self._sort = ("number", False)
        self._job: ScanJob | None = None
        self._updating = False
        self._leaving = False
        self.setAcceptDrops(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.folder_button = button("Cả thư mục", "folder-open", on_click=self.pick_folder)
        self.import_button = button("Chọn ảnh phiếu", "images", "primary", self.pick)
        outer.addWidget(
            PageHeader(
                "Nhập phiếu",
                "Chọn hoặc kéo thả ảnh chụp phiếu vào đây, máy tự nhận đợt và người",
                self.folder_button,
                self.import_button,
            )
        )
        tiles = QHBoxLayout()
        tiles.setContentsMargins(12, 14, 12, 0)
        tiles.setSpacing(12)
        self.tiles: dict[str, StatusTile] = {}
        for status in (ABSENT, PARTIAL, REVIEW, DONE):
            tile = StatusTile(status)
            tile.clicked.connect(lambda _=False, k=status: self._toggle_filter(k))
            self.tiles[status] = tile
            tiles.addWidget(tile)
        self.tile_box = QWidget()
        self.tile_box.setLayout(tiles)
        outer.addWidget(self.tile_box)

        panel = Panel(padding=0)
        panel.body.setSpacing(0)
        panel.body.setContentsMargins(*[SHADOW_MARGIN + 1] * 4)
        outer.addWidget(panel, 1)
        self.filters = QWidget()
        filters = QHBoxLayout(self.filters)
        filters.setContentsMargins(16, 14, 16, 10)
        filters.setSpacing(10)
        self.survey_box = QComboBox()
        self.survey_box.setAccessibleName("Đợt lấy ý kiến")
        self.survey_box.setMaxVisibleItems(12)
        self.survey_box.currentIndexChanged.connect(self._survey_changed)
        filters.addWidget(self.survey_box, 3)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm họ tên, đơn vị…")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(
            icons.icon("search", theme.TEXT_MUTED), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.textChanged.connect(self._apply)
        filters.addWidget(self.search, 2)
        panel.body.addWidget(self.filters)

        self.model = RowModel(COLUMNS, self._cells)
        self.table = RowTable(self.model, PaperDelegate(), NAME)
        self.table.delegate.triggered.connect(self._act)
        self.table.opened.connect(self.view)
        self.table.sorted.connect(self._sort_by)
        self.table.show_sort(-1, False)
        self.create_button = button(
            "Mở trang Đợt lấy ý kiến", "clipboard-list", "primary", lambda: self.go.emit("surveys")
        )
        self.empty = EmptyState("scan", self.create_button)
        self.content = QStackedWidget()
        self.content.addWidget(self.table)
        self.content.addWidget(self.empty)
        panel.body.addWidget(self.content, 1)

        foot_widget = QWidget()
        foot_widget.setFixedHeight(62)
        foot = QHBoxLayout(foot_widget)
        foot.setContentsMargins(20, 8, 16, 10)
        foot.setSpacing(10)
        self.status = label("", "muted")
        foot.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        foot.addWidget(self.progress, 1)
        foot.addStretch()
        self.stop_button = button("Dừng", "x", on_click=self._stop)
        self.stop_button.hide()
        foot.addWidget(self.stop_button)
        self.quick_button = button("", "check", on_click=self.approve_clear)
        self.quick_button.setToolTip("Duyệt luôn các phiếu máy đọc rõ, không có chữ viết tay")
        foot.addWidget(self.quick_button)
        self.review_button = button("", "user-check", "primary", self.review)
        foot.addWidget(self.review_button)
        self.stats_button = button(
            "Xem kết quả",
            "chart-pie",
            "primary",
            lambda: self.open_page.emit("stats", self.survey_id),
        )
        foot.addWidget(self.stats_button)
        panel.body.addWidget(foot_widget)
        self.hint = DropHint(self)
        QShortcut(QKeySequence.StandardKey.Find, self, self.search.setFocus)
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            QShortcut(
                QKeySequence(key),
                self.table,
                self._view_current,
                context=Qt.ShortcutContext.WidgetShortcut,
            )

    # --- Dữ liệu ---

    @property
    def survey(self) -> Survey | None:
        return next((s for s in self._surveys if s.id == self.survey_id), None)

    def reset(self, survey_id: int | None = None) -> None:
        """Về mặc định: đợt chưa xong mới nhất hoặc đợt được chỉ định, không lọc."""
        self.survey_id = survey_id
        self._filter = None
        self._sort = ("number", False)
        self.table.show_sort(-1, False)
        self.search.clear()
        self.table.restore()

    def on_show(self) -> None:
        self.reload()
        self.table.setFocus()

    def may_leave(self) -> bool:
        """Đang đọc ảnh thì hỏi. Chọn dừng thì vẫn ghi xong các phiếu đã đọc rồi mới rời trang."""
        if not self._job:
            return True
        text = "Còn ảnh chưa đọc. Các phiếu đã đọc vẫn được giữ lại."
        if not dialogs.confirm(
            self, "leave", "Dừng đọc ảnh phiếu?", text, "Dừng và rời trang", "Đọc tiếp"
        ):
            return False
        if self._job:  # có thể đã đọc xong trong lúc hỏi
            self._stop()
        self._leaving = True
        while self._job:
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.WaitForMoreEvents)
        self._leaving = False
        return True

    def reload(self, focus_id: int | None = None) -> None:
        self._surveys = self.repo.surveys()
        if self.survey is None:
            chosen = next((s for s in self._surveys if not s.finished), None)
            chosen = chosen or next(iter(self._surveys), None)
            self.survey_id = chosen.id if chosen else None
        self._updating = True
        self.survey_box.clear()
        for survey in self._surveys:
            self.survey_box.addItem(f"{survey.name}, {survey.survey_date:%d/%m/%Y}", survey.id)
        self.survey_box.setCurrentIndex(self.survey_box.findData(self.survey_id))
        self._updating = False
        self._all = self.repo.papers(self.survey_id) if self.survey else []
        self._apply()
        self.changed.emit()
        if focus_id is not None:
            self.table.reveal(focus_id)

    def _survey_changed(self) -> None:
        if not self._updating:
            self.survey_id = self.survey_box.currentData()
            self._filter = None
            self.reload()

    @staticmethod
    def _cells(row: int, p: Paper) -> tuple[str, ...]:
        doubts = f"{len(p.doubts)} câu" if p.doubts else ""
        pages = f"{len(p.pages)}/{p.page_count}" if p.pages else "–"
        if p.status == DONE and not p.pages:
            pages = "Nhập tay"
        return (
            str(row + 1),
            p.full_name,
            p.place,
            pages,
            STATUSES[p.status][0],
            doubts,
            "",
        )

    def _apply(self) -> None:
        keyword = self.search.text()
        rows = [
            p
            for p in self._all
            if self._filter in (None, p.status)
            and contains_words(f"{p.full_name} {p.unit} {p.squad}", keyword)
        ]
        field_name, descending = self._sort
        self.model.set_rows(sorted(rows, key=SORT_KEYS[field_name], reverse=descending))
        counts = Counter(p.status for p in self._all)
        for key, tile in self.tiles.items():
            tile.set_value(counts[key])
            tile.setChecked(key == self._filter)
        has_survey = self.survey is not None
        idle = has_survey and not self._job
        self.tile_box.setVisible(has_survey)
        self.filters.setVisible(has_survey)
        self.import_button.setEnabled(idle)
        self.folder_button.setEnabled(idle)
        self.create_button.setVisible(not has_survey)
        if has_survey:
            self.empty.set_text("Không có phiếu phù hợp", "Thử từ khóa khác hoặc bỏ bộ lọc.")
        else:
            self.empty.set_text("Chưa có đợt lấy ý kiến", "Tạo đợt và in phiếu trước khi nhập.")
        self.content.setCurrentWidget(self.table if rows else self.empty)
        waiting = counts[REVIEW] + counts[PARTIAL]
        clear = len(self._clear())
        self.review_button.setVisible(idle and waiting > 0)
        self.review_button.setText(f"Duyệt {waiting} phiếu")
        self.quick_button.setVisible(idle and clear > 0)
        self.quick_button.setText(f"Duyệt nhanh {clear} phiếu rõ")
        self.stats_button.setVisible(idle and not waiting and counts[DONE] > 0)
        if not self._job:
            text = f"Đã duyệt {counts[DONE]} trên {len(self._all)} phiếu"
            self.status.setText(text if has_survey else "")

    def _toggle_filter(self, key: str) -> None:
        self._filter = None if key == self._filter else key
        self._apply()

    def _sort_by(self, column: int) -> None:
        name = COLUMNS[column][1]
        if name:
            current, descending = self._sort
            if name != current:
                self._sort = (name, False)
            else:
                self._sort = ("number", False) if descending else (name, True)
            self._apply()
        name, descending = self._sort
        index = next((i for i, c in enumerate(COLUMNS) if c[1] == name), -1)
        self.table.show_sort(index, descending)

    # --- Xem, duyệt, xóa ---

    def _act(self, name: str, row: int) -> None:
        {"view": self.view, "delete": self.delete}[name](row)

    def _view_current(self) -> None:
        index = self.table.currentIndex()
        if index.isValid():
            self.view(index.row())

    def view(self, row: int) -> None:
        self._open([self.model.rows[row]])

    def review(self) -> None:
        self._open([p for p in self._all if p.status in (REVIEW, PARTIAL)])

    def _clear(self) -> list[Paper]:
        """Phiếu đủ trang, không có chỗ nào cần xem lại."""
        return [p for p in self._all if p.status == REVIEW and not p.doubts]

    def approve_clear(self) -> None:
        papers = self._clear()
        text = f"{len(papers)} phiếu đủ trang, máy đọc rõ mọi ô và không có chữ viết tay."
        if dialogs.confirm(self, "question", "Duyệt nhanh?", text, "Duyệt"):
            for paper in papers:
                self.repo.save(paper.id, paper.answers, {}, paper.pages, True)
            self.reload()
            dialogs.toast(self, f"Đã duyệt {len(papers)} phiếu")
            self._announce()

    def _open(self, papers: list[Paper]) -> None:
        if not papers:
            return
        dialog = ReviewDialog(self, self.repo, self.survey, papers)
        dialog.exec()
        if dialog.changed:
            self.reload(dialog.paper.id)
            if len(papers) > 1:
                dialogs.toast(self, f"Đã duyệt {dialog.approved} phiếu")
            self._announce()

    def _announce(self) -> None:
        survey = self.survey
        if survey.total and survey.done == survey.total:
            text = f"{survey.name}: đã duyệt đủ {survey.total} phiếu."
            if dialogs.confirm(
                self, "success", "Đã thu đủ phiếu", text, "Xem kết quả", "Ở lại trang này"
            ):
                self.open_page.emit("stats", survey.id)

    def delete(self, row: int) -> None:
        paper = self.model.rows[row]
        if paper.status == ABSENT:
            dialogs.toast(self, "Phiếu này chưa có nội dung", "info")
            return
        text = f"{paper.full_name}. Ảnh và câu trả lời bị xóa, có thể nhập lại từ ảnh phiếu."
        if dialogs.confirm(self, "delete", "Xóa nội dung phiếu này?", text, "Xóa"):
            self.repo.clear([paper.id])
            self.reload()
            dialogs.toast(self, "Đã xóa nội dung phiếu", "delete")

    # --- Nhập ảnh ---

    def resizeEvent(self, event) -> None:
        self.hint.setGeometry(self.rect())
        super().resizeEvent(event)

    def dragEnterEvent(self, event) -> None:
        if self.survey and not self._job and event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.hint.show()
            self.hint.raise_()

    def dragLeaveEvent(self, event) -> None:
        self.hint.hide()

    def dropEvent(self, event) -> None:
        self.hint.hide()
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls()]
        event.acceptProposedAction()
        self.start(self._images(paths))

    @staticmethod
    def _images(paths: list[Path]) -> list[Path]:
        result = []
        for path in paths:
            found = sorted(path.iterdir()) if path.is_dir() else [path]
            result += [p for p in found if p.suffix.lower() in SUFFIXES]
        return result

    def _place(self) -> str:
        return open_folder(QStandardPaths.StandardLocation.PicturesLocation, PHOTOS)

    def pick(self) -> None:
        pattern = " ".join(f"*{suffix}" for suffix in SUFFIXES)
        names, _ = QFileDialog.getOpenFileNames(
            self, "Chọn ảnh phiếu", self._place(), f"Ảnh hoặc PDF ({pattern})"
        )
        self.start([Path(name) for name in names])

    def pick_folder(self) -> None:
        name = QFileDialog.getExistingDirectory(self, "Chọn thư mục ảnh", self._place())
        if name:
            paths = self._images([Path(name)])
            if not paths:
                dialogs.toast(self, "Thư mục này không có ảnh", "warning")
            self.start(paths)

    def start(self, paths: list[Path]) -> None:
        if not paths or self._job:
            return
        self._saved: dict[int, set[int]] = {}  # đợt: các phiếu ghi được
        self._failed: list[str] = []
        self._unknown: list[Photo] = []  # không đọc được QR
        self._repeated: list[tuple[Photo, int, int]] = []  # thuộc phiếu đã duyệt
        self._job = ScanJob(self, paths)
        self._job.photo.connect(self._take)
        self._job.file_done.connect(self._advance)
        self._job.finished.connect(self._finish)
        self.progress.setRange(0, len(paths))
        self._advance(0)
        self._set_busy(True)
        self._job.start()

    def _advance(self, done: int) -> None:
        self.progress.setValue(done)
        self.status.setText(f"Đã đọc {done}/{self.progress.maximum()} ảnh")

    def _set_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.stop_button.setVisible(busy)
        self.stop_button.setEnabled(True)
        self.survey_box.setEnabled(not busy)
        self._apply()

    def _stop(self) -> None:
        self._job.requestInterruption()
        self.stop_button.setEnabled(False)

    @property
    def busy(self) -> bool:
        """Đang đọc ảnh ở luồng nền."""
        return self._job is not None

    def wait_for_job(self) -> None:
        """Dừng luồng đọc ảnh trước khi đóng phần mềm."""
        if self._job:
            self._job.requestInterruption()
            self._job.wait()

    def _take(self, photo: Photo) -> None:
        """Ghi ngay để không mất phiếu, chờ cán bộ duyệt. Chỗ cần hỏi thì để đến cuối."""
        if photo.error:
            self._failed.append(f"{photo.name}: {photo.error}")
            return
        if photo.scan.code is None:
            self._unknown.append(photo)
            return
        uid, number, page = photo.scan.code
        survey = self.repo.survey_by_uid(uid)
        paper = self.repo.paper_by_number(survey.id, number) if survey else None
        if paper is None:
            self._failed.append(f"{photo.name}: Phiếu không thuộc đợt nào trong phần mềm.")
        elif page != photo.scan.page or page >= survey.page_count:
            self._failed.append(f"{photo.name}: Số trang trên phiếu không khớp.")
        elif paper.confirmed:
            self._repeated.append((photo, survey.id, paper.id))
        else:
            self._save(photo, survey, paper)

    def _save(self, photo: Photo, survey: Survey, paper: Paper) -> None:
        """Ghép trang vừa đọc vào phiếu, giữ câu trả lời của các trang khác và chữ đã gõ."""
        page = photo.scan.page
        answers = list(paper.answers) or [Answer.blank(q) for q in survey.questions]
        doubts = dict(paper.doubts)
        for index, (answer, reason) in read_answers(
            photo.scan, survey.layout[page], survey.questions
        ).items():
            answers[index] = Answer(answer.marks, answers[index].text)
            doubts.pop(index, None)
            if reason:
                doubts[index] = reason
        pages = {*paper.pages, page}
        self.repo.save(paper.id, answers, doubts, pages, False, {page: photo.jpeg})
        self._saved.setdefault(survey.id, set()).add(paper.id)

    def _finish(self) -> None:
        self._job = None
        self._set_busy(False)
        if not self._leaving and self.isVisible():
            for photo in self._unknown:
                self._ask_owner(photo)
            self._ask_repeated()
        elif self._unknown:
            self._failed += [f"{p.name}: Không đọc được mã QR." for p in self._unknown]
        if self._saved and self.survey_id not in self._saved:
            self.survey_id = max(self._saved, key=lambda i: len(self._saved[i]))
            self._filter = None
        self.reload()
        if self._leaving or not self.isVisible():
            return
        self._summary()
        ids = self._saved.get(self.survey_id, set())
        papers = [p for p in self._all if p.id in ids]
        if papers and all(p.status == REVIEW for p in papers) and not self._failed:
            self._open(papers)

    def _ask_owner(self, photo: Photo) -> None:
        dialog = AssignDialog(
            self, photo.name, photo.scan.image, photo.scan.page, self.repo, self.survey_id
        )
        if not dialog.exec():
            self._failed.append(f"{photo.name}: Đã bỏ qua vì không đọc được mã QR.")
            return
        survey, paper = dialog.chosen
        self._save(photo, survey, self.repo.paper(paper.id))

    def _ask_repeated(self) -> None:
        if not self._repeated:
            return
        names = list(dict.fromkeys(self.repo.paper(p).full_name for _, _, p in self._repeated))
        shown = ", ".join(names[:3]) + (f" và {len(names) - 3} người khác" if names[3:] else "")
        text = f"{shown} đã có phiếu được duyệt. Đọc lại từ ảnh mới sẽ phải duyệt lại."
        if dialogs.confirm(
            self, "warning", "Phiếu đã duyệt rồi", text, "Thay bằng ảnh mới", "Giữ phiếu cũ"
        ):
            for photo, survey_id, paper_id in self._repeated:
                self._save(photo, self.repo.survey(survey_id), self.repo.paper(paper_id))

    def _summary(self) -> None:
        """Báo những ảnh không dùng được. Ảnh đọc tốt thì vào thẳng cửa sổ duyệt."""
        count = sum(map(len, self._saved.values()))
        if not self._failed:
            if count:
                dialogs.toast(self, f"Đã đọc {count} phiếu")
            return
        parts = [f"Đã đọc {count} phiếu."] if count else []
        parts.append(f"{len(self._failed)} ảnh chưa dùng được:")
        parts += self._failed[:5]
        if len(self._failed) > 5:
            parts.append(f"và {len(self._failed) - 5} ảnh khác.")
        dialogs.inform(self, "warning", "Đã đọc xong ảnh", "\n".join(parts))
