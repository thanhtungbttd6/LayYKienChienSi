"""Duyệt phiếu: xem ảnh, sửa ô đọc sai ngay trên ảnh, gõ lại chữ viết tay."""

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.marks import HANDWRITING, Answer, toggle
from app.core.questions import MULTI
from app.core.surveys import ABSENT, DONE, Paper, Survey
from app.sheet import canvas as cv
from app.sheet import compose as sc
from app.sheet.reader import ORIGIN_X, ORIGIN_Y, PX, VIEW_HEIGHT, VIEW_WIDTH
from app.ui import dialogs, theme
from app.ui.dialogs import OverlayDialog
from app.ui.forms import dialog_title
from app.ui.widgets import button, clear_layout, label, scroll, set_role


def blank_page(survey: Survey, paper: Paper, page: int) -> QPixmap:
    """Trang phiếu trống đúng bố cục, dùng khi nhập tay hoặc thiếu ảnh."""
    image = cv.page_image(lambda c: sc.draw_page(c, survey, paper, page), PX * 25.4)
    area = (ORIGIN_X, ORIGIN_Y, VIEW_WIDTH, VIEW_HEIGHT)
    return QPixmap.fromImage(image.copy(*(round(v * PX) for v in area)))


def pixmap_from(image: np.ndarray) -> QPixmap:
    height, width = image.shape[:2]
    return QPixmap.fromImage(
        QImage(image.tobytes(), width, height, 3 * width, QImage.Format.Format_BGR888)
    )


class PageView(QWidget):
    """Ảnh trang phiếu. Bấm vào ô để chọn, bấm lại để bỏ."""

    toggled = Signal(int, int, int)  # câu, dòng, cột

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._pixmap = QPixmap()
        self._scaled = QPixmap()
        self._boxes: list = []
        self._hover = None
        self.answers: list[Answer] = []
        self.doubts: dict[int, str] = {}
        self.focus_question: int | None = None

    def set_page(self, pixmap: QPixmap, layout_page: dict) -> None:
        self._pixmap = pixmap
        self._boxes = sc.boxes(layout_page)
        self._rows = {}
        for item in layout_page["items"]:
            question = item[3] if item[0] == "box" else item[5] if item[0] == "area" else None
            if question is not None:
                bottom = item[2] + (sc.BOX if item[0] == "box" else item[4])
                top, low = self._rows.get(question, (item[2], bottom))
                self._rows[question] = min(top, item[2]), max(low, bottom)
        self._hover = None
        self._fit()

    @property
    def _scale(self) -> float:
        return self.width() / VIEW_WIDTH

    def _fit(self) -> None:
        self.setFixedHeight(max(10, round(VIEW_HEIGHT * self._scale)))
        if self._pixmap.isNull():
            return
        ratio = self.devicePixelRatioF()
        self._scaled = self._pixmap.scaled(
            self.size() * ratio,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._scaled.setDevicePixelRatio(ratio)
        self.update()

    def resizeEvent(self, event) -> None:
        if event.size().width() != event.oldSize().width():
            self._fit()
        super().resizeEvent(event)

    def _rect(self, x: float, y: float, width: float, height: float) -> QRectF:
        s = self._scale
        return QRectF((x - ORIGIN_X) * s, (y - ORIGIN_Y) * s, width * s, height * s)

    def question_top(self, question: int) -> int | None:
        if question not in self._rows:
            return None
        return round((self._rows[question][0] - ORIGIN_Y) * self._scale)

    def _hit(self, position: QPointF):
        for x, y, *key in self._boxes:
            if self._rect(x - 1.5, y - 1.5, sc.BOX + 3, sc.BOX + 3).contains(position):
                return tuple(key)
        return None

    def mouseMoveEvent(self, event) -> None:
        hover = self._hit(event.position())
        if hover != self._hover:
            self._hover = hover
            shape = Qt.CursorShape.PointingHandCursor if hover else Qt.CursorShape.ArrowCursor
            self.setCursor(shape)
            self.update()

    def leaveEvent(self, event) -> None:
        self._hover = None
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        hit = self._hit(event.position())
        if hit and event.button() == Qt.MouseButton.LeftButton:
            self.toggled.emit(*hit)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(0, 0, self._scaled)
        for question, (top, bottom) in self._rows.items():
            strong = question == self.focus_question
            if question in self.doubts or strong:
                color = QColor(theme.ACCENT_PRESSED)
                painter.setPen(QPen(color, 2.5 if strong else 1.2))
                color.setAlpha(60 if strong else 34)
                painter.setBrush(color)
                area = self._rect(
                    sc.CONTENT_X - 2, top - 1.5, sc.CONTENT_WIDTH + 4, bottom - top + 3
                )
                painter.drawRoundedRect(area, 7, 7)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, question, row, column in self._boxes:
            area = self._rect(x - 0.6, y - 0.6, sc.BOX + 1.2, sc.BOX + 1.2)
            marks = self.answers[question].marks
            if row < len(marks) and column in marks[row]:
                painter.setPen(QPen(QColor(theme.CHART_SCALE[4]), 3))
                tint = QColor(theme.CHART_SCALE[4])
                tint.setAlpha(50)
                painter.setBrush(tint)
                painter.drawRoundedRect(area, 4, 4)
            elif self._hover == (question, row, column):
                painter.setPen(QPen(QColor(theme.ACCENT_PRESSED), 2.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(area, 4, 4)


class _Note(QFrame):
    """Một câu cần nhìn lại, hoặc chỗ gõ lại chữ viết tay."""

    picked = Signal(int)
    typed = Signal(int, str)

    def __init__(self, index: int, title: str, reason: str, crop: QPixmap | None, text: str | None):
        super().__init__()
        self.index = index
        self.setProperty("role", "doubt" if reason else "row")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 10)
        layout.setSpacing(4)
        heading = label(title, "label", wrap=True)
        layout.addWidget(heading)
        self.reason = label(reason[:1].upper() + reason[1:], "muted", wrap=True)
        self.reason.setVisible(bool(reason))
        layout.addWidget(self.reason)
        if crop is not None:
            picture = QLabel()
            picture.setProperty("role", "crop")
            picture.setPixmap(crop)
            layout.addWidget(picture)
        self.edit = None
        if text is not None:
            self.edit = QPlainTextEdit(text)
            self.edit.setPlaceholderText("Gõ lại ý kiến chiến sĩ đã viết…")
            self.edit.setFixedHeight(64)
            self.edit.setTabChangesFocus(True)
            self.edit.setAccessibleName(f"Chữ viết tay câu {index + 1}")
            self.edit.textChanged.connect(lambda: self.typed.emit(index, self.edit.toPlainText()))
            self.edit.focusInEvent = self._focused(self.edit.focusInEvent)
            layout.addWidget(self.edit)

    def _focused(self, original):
        def handler(event):
            original(event)
            self.picked.emit(self.index)

        return handler

    def mousePressEvent(self, event) -> None:
        self.picked.emit(self.index)

    def settle(self) -> None:
        """Câu đã được xem lại: bỏ màu cảnh báo."""
        set_role(self, "row")
        self.reason.setText("Đã sửa")


class ReviewDialog(OverlayDialog):
    """Duyệt lần lượt các phiếu; cũng dùng để nhập tay khi không có ảnh."""

    SIDE = 372

    def __init__(self, parent, repository, survey: Survey, papers: list[Paper], index: int = 0):
        super().__init__(parent, 1240, padding=18)
        self.repo, self.survey = repository, survey
        self.papers, self.index = list(papers), index
        self.page = 0
        self.approved = 0
        self.changed = False
        self._dirty = False
        self.setWindowTitle("Duyệt phiếu")
        height = parent.window().height() - 108
        columns = QHBoxLayout()
        columns.setSpacing(16)
        self.view = PageView()
        self.view.toggled.connect(self._toggle)
        holder = QWidget()
        inner = QVBoxLayout(holder)
        inner.setContentsMargins(0, 0, 6, 0)
        inner.addWidget(self.view)
        inner.addStretch()
        self.area = scroll(holder)
        self.area.setFixedHeight(height)
        columns.addWidget(self.area, 1)
        side = QWidget()
        side.setFixedSize(self.SIDE, height)
        right = QVBoxLayout(side)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)
        top = QHBoxLayout()
        self.position = label("", "muted")
        top.addWidget(self.position, 1)
        self.previous = button("", "arrow-left", "icon", lambda: self._go(-1), "Phiếu trước")
        self.next = button("", "arrow-right", "icon", lambda: self._go(1), "Phiếu sau")
        top.addWidget(self.previous)
        top.addWidget(self.next)
        right.addLayout(top)
        self.name = label("", "title", wrap=True)
        right.addWidget(self.name)
        info = QHBoxLayout()
        self.place = label("", "muted")
        self.place.setMinimumWidth(1)
        info.addWidget(self.place, 1)
        self.state = label("", "chip-muted")
        info.addWidget(self.state)
        right.addLayout(info)
        self.tabs = QHBoxLayout()
        self.tabs.setSpacing(6)
        right.addLayout(self.tabs)
        self.notes_title = label("", "label")
        right.addWidget(self.notes_title)
        notes = QWidget()
        self.notes = QVBoxLayout(notes)
        self.notes.setContentsMargins(0, 0, 6, 0)
        self.notes.setSpacing(8)
        self.notes_area = scroll(notes)
        right.addWidget(self.notes_area, 1)
        self.guide = label(
            "Khung xanh là ô máy đọc được. Bấm vào ô trên ảnh để sửa.", "muted", wrap=True
        )
        right.addWidget(self.guide)
        self.confirm_button = button("Duyệt", "check", "primary", self.confirm, "Ctrl+Enter")
        right.addWidget(self.confirm_button)
        right.addWidget(button("Đóng", on_click=self.reject))
        columns.addWidget(side)
        self.body.addLayout(columns)
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(key), self, self.confirm)
        self._load()

    @property
    def paper(self) -> Paper:
        return self.papers[self.index]

    # --- Nạp phiếu ---

    def _load(self) -> None:
        paper = self.paper
        self._dirty = False
        blank = [Answer.blank(q) for q in self.survey.questions]
        self.view.answers = list(paper.answers) or blank
        self.view.doubts = dict(paper.doubts)
        self.view.focus_question = None
        self._images: dict[int, QPixmap] = {}
        self.position.setText(f"Phiếu {self.index + 1} / {len(self.papers)}")
        self.previous.setEnabled(self.index > 0)
        self.next.setEnabled(self.index < len(self.papers) - 1)
        self.name.setText(paper.full_name)
        self.place.setText(paper.place)
        missing = [p + 1 for p in range(self.survey.page_count) if p not in paper.pages]
        if paper.status == DONE:
            state = ("Đã duyệt", "chip")
        elif paper.status == ABSENT:
            state = ("Nhập tay", "chip-muted")
        elif missing:
            state = (f"Thiếu trang {', '.join(map(str, missing))}", "chip-error")
        else:
            state = ("Chờ duyệt", "chip-warning")
        self.state.setText(state[0])
        set_role(self.state, state[1])
        self._show_tabs()
        self._show_page(0)
        self._show_notes()
        last = self._following() is None
        self.confirm_button.setText("Duyệt" if last else "Duyệt, sang phiếu sau")

    def _pixmap(self, page: int) -> QPixmap:
        if page not in self._images:
            path = self.repo.image_path(self.paper.id, page)
            pixmap = QPixmap(str(path)) if path.exists() else QPixmap()
            if pixmap.isNull():
                pixmap = blank_page(self.survey, self.paper, page)
            self._images[page] = pixmap
        return self._images[page]

    def _show_tabs(self) -> None:
        clear_layout(self.tabs)
        self._tabs = []
        if self.survey.page_count < 2:
            return
        for page in range(self.survey.page_count):
            tab = button(f"Trang {page + 1}", "", "chip", lambda n=page: self._show_page(n))
            tab.setCheckable(True)
            tab.setAutoDefault(False)
            self._tabs.append(tab)
            self.tabs.addWidget(tab)
        self.tabs.addStretch()

    def _show_page(self, page: int) -> None:
        self.page = page
        for number, tab in enumerate(self._tabs):
            tab.setChecked(number == page)
        self.view.set_page(self._pixmap(page), self.survey.layout[page])
        self.area.verticalScrollBar().setValue(0)

    def _area_of(self, question: int) -> tuple[int, tuple] | None:
        for page, content in enumerate(self.survey.layout):
            for area in sc.areas(content):
                if area[4] == question:
                    return page, area
        return None

    def _crop(self, question: int) -> QPixmap | None:
        """Ảnh chỗ viết tay, thu vừa cột bên phải."""
        found = self._area_of(question)
        if not found or found[0] not in self.paper.pages:
            return None
        page, (x, y, width, height, _) = found
        box = (x - ORIGIN_X - 1, y - ORIGIN_Y - 1, width + 2, height + 2.5)
        part = self._pixmap(page).copy(*(round(v * PX) for v in box))
        ratio = self.devicePixelRatioF()
        part = part.scaledToWidth(
            round((self.SIDE - 34) * ratio), Qt.TransformationMode.SmoothTransformation
        )
        part.setDevicePixelRatio(ratio)
        return part

    def _show_notes(self) -> None:
        clear_layout(self.notes)
        self._cards: dict[int, _Note] = {}
        manual = self.paper.status == ABSENT
        for index, question in enumerate(self.survey.questions):
            answer, reason = self.view.answers[index], self.view.doubts.get(index, "")
            inked = "chữ viết tay" in reason or bool(answer.text)
            write = question.writable and (inked or manual or bool(reason))
            if not reason and not write:
                continue
            card = _Note(
                index,
                f"Câu {index + 1}. {question.content}",
                reason,
                self._crop(index) if write else None,
                answer.text if write else None,
            )
            card.picked.connect(self._focus)
            card.typed.connect(self._typed)
            self._cards[index] = card
            self.notes.addWidget(card)
        self.notes.addStretch()
        count = len(self.view.doubts)
        if manual:
            self.notes_title.setText("Bấm vào ô trên phiếu để nhập")
        else:
            self.notes_title.setText(f"Cần xem lại {count} câu" if count else "Máy đọc rõ hết")
        self.notes_area.verticalScrollBar().setValue(0)

    # --- Sửa ---

    def _focus(self, question: int) -> None:
        """Đưa câu đang xem vào giữa vùng ảnh."""
        self.view.focus_question = question
        for page, content in enumerate(self.survey.layout):
            inside = any(b[2] == question for b in sc.boxes(content))
            if inside or any(a[4] == question for a in sc.areas(content)):
                if page != self.page:
                    self._show_page(page)
                break
        top = self.view.question_top(question)
        if top is not None:
            QTimer.singleShot(0, self, lambda: self.area.verticalScrollBar().setValue(top - 120))
        self.view.update()

    def _toggle(self, question: int, row: int, column: int) -> None:
        item = self.survey.questions[question]
        self.view.answers[question] = toggle(item, self.view.answers[question], row, column)
        self._settle(question)
        self._dirty = True
        self.view.update()

    def _typed(self, question: int, text: str) -> None:
        answer = self.view.answers[question]
        self.view.answers[question] = Answer(answer.marks, text)
        if text.strip():
            self._settle(question)
        self._dirty = True

    def _settle(self, question: int) -> None:
        if self.view.doubts.pop(question, None) and question in self._cards:
            self._cards[question].settle()
            self.view.update()

    # --- Lưu và chuyển phiếu ---

    def _answers(self) -> list[Answer]:
        return [Answer(a.marks, " ".join(a.text.split())) for a in self.view.answers]

    def confirm(self) -> None:
        paper = self.paper
        if paper.answers and len(paper.pages) < self.survey.page_count and not self._dirty:
            text = "Phiếu này còn thiếu ảnh trang khác. Các câu ở trang thiếu sẽ để trống."
            if not dialogs.confirm(
                self, "warning", "Duyệt phiếu thiếu trang?", text, "Vẫn duyệt", "Để sau"
            ):
                return
        if not any(a.marks and any(a.marks) or a.text for a in self.view.answers):
            text = "Phiếu chưa có câu trả lời nào. Vẫn lưu là phiếu trống?"
            if not dialogs.confirm(self, "warning", "Phiếu trống", text, "Lưu phiếu trống"):
                return
        if not self._settled():
            return
        self.repo.save(paper.id, self._answers(), {}, paper.pages, True)
        self.papers[self.index] = self.repo.paper(paper.id)
        self.approved += 1
        self.changed = True
        dialogs.sound.play("success")
        following = self._following()
        if following is None:
            self.accept()
            return
        self.index = following
        self._load()

    def _settled(self) -> bool:
        """Câu chọn một không được còn hai dấu; chữ viết tay chưa gõ thì hỏi."""
        for index, answer in enumerate(self.view.answers):
            if self.survey.questions[index].kind != MULTI and any(len(m) > 1 for m in answer.marks):
                self._focus(index)
                text = "Câu này chỉ chọn một nhưng đang có nhiều ô được đánh dấu. Hãy bỏ ô sai."
                dialogs.inform(self, "warning", f"Xem lại câu {index + 1}", text)
                return False
        untyped = [
            index
            for index, reason in sorted(self.paper.doubts.items())
            if HANDWRITING in reason and not self.view.answers[index].text.strip()
        ]
        if not untyped:
            return True
        names = ", ".join(str(i + 1) for i in untyped)
        text = f"Câu {names} có chữ viết tay. Duyệt bây giờ thì ý kiến này không vào báo cáo."
        if dialogs.confirm(
            self, "warning", "Chưa gõ lại chữ viết tay", text, "Vẫn duyệt", "Gõ lại"
        ):
            return True
        self._focus(untyped[0])
        return False

    def _following(self) -> int | None:
        """Phiếu chưa duyệt tiếp theo, tìm từ phiếu đang xem rồi quay vòng."""
        order = [*range(self.index + 1, len(self.papers)), *range(self.index)]
        return next((i for i in order if self.papers[i].status != DONE), None)

    def _keep_changes(self) -> bool:
        """Đang sửa dở thì hỏi trước khi sang phiếu khác hoặc đóng."""
        if not self._dirty:
            return True
        text = "Phần vừa sửa ở phiếu này sẽ mất nếu chưa bấm Duyệt."
        return dialogs.confirm(self, "leave", "Bỏ phần vừa sửa?", text, "Bỏ", "Ở lại")

    def _go(self, step: int) -> None:
        if self._keep_changes():
            self.index += step
            self._load()

    def reject(self) -> None:
        if self._keep_changes():
            super().reject()


class AssignDialog(OverlayDialog):
    """Ảnh không đọc được mã QR: cán bộ nhìn tên trên ảnh rồi chọn người."""

    def __init__(self, parent, name: str, image: np.ndarray, page: int, repository, survey_id):
        super().__init__(parent, 940, padding=20)
        self.repo, self.page = repository, page
        self.chosen: tuple[Survey, Paper] | None = None
        self.setWindowTitle("Chọn người của phiếu")
        dialog_title(
            self.body,
            "Phiếu này của ai?",
            f"{name}: không đọc được mã QR. Nhìn tên ở đầu phiếu rồi chọn.",
        )
        columns = QHBoxLayout()
        columns.setSpacing(16)
        height = min(460, parent.window().height() - 280)
        picture = QLabel()
        picture.setPixmap(
            pixmap_from(image).scaledToWidth(540, Qt.TransformationMode.SmoothTransformation)
        )
        picture.setAlignment(Qt.AlignmentFlag.AlignTop)
        area = scroll(picture)
        area.setFixedHeight(height)
        columns.addWidget(area, 1)
        right = QVBoxLayout()
        self.survey_box = QComboBox()
        self.survey_box.setAccessibleName("Đợt lấy ý kiến")
        for survey in repository.surveys():
            if survey.page_count > page:
                self.survey_box.addItem(survey.name, survey.id)
        self.survey_box.setCurrentIndex(max(0, self.survey_box.findData(survey_id)))
        self.survey_box.currentIndexChanged.connect(self._fill)
        right.addWidget(self.survey_box)
        self.people = QListWidget()
        self.people.setFixedWidth(300)
        self.people.itemDoubleClicked.connect(lambda _: self._choose())
        right.addWidget(self.people, 1)
        columns.addLayout(right)
        self.body.addLayout(columns)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Bỏ qua ảnh này", on_click=self.reject))
        self.ok = button("Chọn người này", "check", "primary", self._choose)
        row.addWidget(self.ok)
        self.body.addLayout(row)
        self.people.currentItemChanged.connect(lambda i, _: self.ok.setEnabled(i is not None))
        self._fill()

    def _fill(self) -> None:
        self.people.clear()
        for paper in self.repo.papers(self.survey_box.currentData() or -1):
            if self.page not in paper.pages:
                item = QListWidgetItem(f"{paper.full_name}\n{paper.place}")
                item.setData(Qt.ItemDataRole.UserRole, paper)
                self.people.addItem(item)
        self.ok.setEnabled(False)

    def _choose(self) -> None:
        item = self.people.currentItem()
        if item:
            survey = self.repo.survey(self.survey_box.currentData())
            self.chosen = survey, item.data(Qt.ItemDataRole.UserRole)
            self.accept()
