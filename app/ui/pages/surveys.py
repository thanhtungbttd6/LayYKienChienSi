"""Đợt lấy ý kiến: danh sách các đợt và trang tạo đợt mới."""

from datetime import date

from PySide6.QtCore import QDate, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.surveys import Survey
from app.sheet import compose as sc
from app.ui import dialogs, icons, theme
from app.ui.charts import Ring
from app.ui.forms import set_invalid
from app.ui.pages.survey_dialogs import AddPeopleDialog, PrintDialog, RenameDialog
from app.ui.pages.templates import GUIDE
from app.ui.people import PeoplePicker
from app.ui.preview import SheetPreview, sample_survey
from app.ui.widgets import (
    HoverCard,
    PageHeader,
    Panel,
    button,
    clear_layout,
    label,
    scroll,
)


class SurveyCard(HoverCard):
    act = Signal(str, int)

    def __init__(self, survey: Survey):
        super().__init__(survey.name, padding=16)
        self.survey = survey
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout()
        row.setSpacing(12)
        ring = Ring(72, 8)
        ring.set_value(survey.rate, theme.MOSS if survey.finished else theme.ACCENT)
        row.addWidget(ring)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        name = label(survey.name, "heading")
        name.setMinimumWidth(1)
        name.setToolTip(survey.name)
        texts.addWidget(name)
        texts.addWidget(
            label(
                f"{survey.survey_date:%d/%m/%Y}  ·  {len(survey.questions)} câu  ·  "
                f"{survey.page_count} trang",
                "muted",
            )
        )
        chips = QHBoxLayout()
        chips.setSpacing(6)
        done = "chip" if survey.finished else "chip-accent"
        chips.addWidget(label(f"Đã thu {survey.done}/{survey.total}", done))
        if survey.waiting:
            chips.addWidget(label(f"Chờ duyệt {survey.waiting}", "chip-warning"))
        if survey.closed:
            chips.addWidget(label("Đã kết thúc", "chip-muted"))
        chips.addStretch()
        texts.addLayout(chips)
        row.addLayout(texts, 1)
        for text, icon, key, kind in (
            ("In phiếu", "printer", "print", ""),
            ("Nhập phiếu", "scan-line", "scan", "" if survey.finished else "primary"),
            ("Kết quả", "chart-pie", "stats", "primary" if survey.finished else ""),
        ):
            row.addWidget(button(text, icon, kind, lambda k=key: self.act.emit(k, survey.id)))
        self.more = button("", "chevron-down", "icon", self._menu, "Thao tác khác")
        row.addWidget(self.more)
        self.body.addLayout(row)
        self.clicked.connect(
            lambda: self.act.emit("stats" if survey.finished else "scan", survey.id)
        )
        self.seal()

    def _menu(self) -> None:
        menu = QMenu(self)
        entries = [
            ("Đổi tên", "pencil", "rename"),
            ("Thêm người", "user-plus", "people"),
            ("Báo cáo", "file-text", "reports"),
            ("Mở lại đợt", "rotate-ccw", "reopen")
            if self.survey.closed
            else ("Kết thúc thu phiếu", "check", "close"),
            ("Xóa đợt", "trash-2", "delete"),
        ]
        for text, icon, key in entries:
            color = theme.DANGER if key == "delete" else theme.TEXT_MUTED
            action = menu.addAction(icons.icon(icon, color), text)
            action.triggered.connect(lambda _=False, k=key: self.act.emit(k, self.survey.id))
        corner = self.more.mapToGlobal(self.more.rect().bottomRight())
        corner.setX(corner.x() - menu.sizeHint().width())
        menu.popup(corner)


class SurveyEditor(QWidget):
    """Tạo đợt: đặt tên, chọn biểu mẫu, chọn người, xem trước tờ phiếu."""

    back = Signal()
    created = Signal(int)
    go = Signal(str)

    def __init__(self, database, surveys, templates, roster):
        super().__init__()
        self.db, self.repo, self.templates, self.roster = database, surveys, templates, roster
        self._touched = False
        self._layout: list = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.create_button = button("Tạo đợt", "check", "primary", self.create)
        outer.addWidget(
            PageHeader(
                "Tạo đợt lấy ý kiến",
                "Chọn biểu mẫu và người tham gia, phần mềm tạo phiếu có tên cho từng người",
                button("Danh sách đợt", "arrow-left", on_click=self.back.emit),
                self.create_button,
            )
        )
        columns = QHBoxLayout()
        columns.setSpacing(0)
        form = Panel(padding=16)
        form.body.setSpacing(6)
        form.body.addWidget(label("Tên đợt", "label"))
        self.name = QLineEdit()
        self.name.setMaxLength(120)
        self.name.setAccessibleName("Tên đợt")
        self.name.textEdited.connect(self._edited)
        self.name.editingFinished.connect(self._show)
        form.body.addWidget(self.name)
        pair = QHBoxLayout()
        pair.setSpacing(10)
        first, second = QVBoxLayout(), QVBoxLayout()
        self.day = QDateEdit()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setAccessibleName("Ngày lấy ý kiến")
        self.day.dateChanged.connect(self._show)
        self.unit = QLineEdit()
        self.unit.setMaxLength(100)
        self.unit.setPlaceholderText("Ví dụ: Đại đội …")
        self.unit.setAccessibleName("Đơn vị")
        self.unit.editingFinished.connect(self._show)
        for box, text, field in ((first, "Ngày", self.day), (second, "Đơn vị", self.unit)):
            box.setSpacing(6)
            box.addWidget(label(text, "label"))
            box.addWidget(field)
        pair.addLayout(first, 2)
        pair.addLayout(second, 3)
        form.body.addLayout(pair)
        form.body.addWidget(label("Biểu mẫu", "label"))
        self.template = QComboBox()
        self.template.setMaxVisibleItems(14)
        self.template.setAccessibleName("Biểu mẫu")
        self.template.currentIndexChanged.connect(self._show)
        form.body.addWidget(self.template)
        form.body.addWidget(label("Lời dặn trên phiếu", "label"))
        self.guide = QPlainTextEdit()
        self.guide.setFixedHeight(58)
        self.guide.setTabChangesFocus(True)
        self.guide.setAccessibleName("Lời dặn trên phiếu")
        self.guide.textChanged.connect(self._show)
        form.body.addWidget(self.guide)
        form.body.addSpacing(4)
        form.body.addWidget(label("Người tham gia", "label"))
        self.people = PeoplePicker()
        self.people.changed.connect(self._refresh)
        form.body.addWidget(self.people, 1)
        self.nobody = QWidget()
        none = QVBoxLayout(self.nobody)
        none.addWidget(label("Chưa có chiến sĩ trong danh sách.", "muted"))
        none.addWidget(
            button("Nhập danh sách chiến sĩ", "users", "soft", lambda: self.go.emit("soldiers")),
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        none.addStretch()
        form.body.addWidget(self.nobody, 1)
        columns.addWidget(form, 6)
        side = Panel(padding=14)
        self.pages = label("Xem trước", "heading")
        side.body.addWidget(self.pages)
        self.preview = SheetPreview()
        side.body.addWidget(self.preview, 1)
        columns.addWidget(side, 5)
        outer.addLayout(columns, 1)

    def load(self, template_id: int | None) -> None:
        today = date.today()
        self._loading = True
        self.name.setText(f"Lấy ý kiến tháng {today.month}/{today.year}")
        self.day.setDate(QDate(today.year, today.month, today.day))
        self.unit.setText(self.db.get_setting("unit"))
        self.guide.setPlainText(self.db.get_setting("guide") or GUIDE)
        self.template.clear()
        for item in self.templates.templates():
            self.template.addItem(
                icons.icon(item.icon, theme.ACCENT_DARK),
                f"{item.name} ({len(item.questions)} câu)",
                item.id,
            )
        self.template.setCurrentIndex(max(0, self.template.findData(template_id)))
        soldiers = self.roster.soldiers()
        self.people.set_people(soldiers)
        self.people.setVisible(bool(soldiers))
        self.nobody.setVisible(not soldiers)
        self._loading = False
        self._touched = False
        set_invalid(self.name, False)
        self._show()

    def _edited(self) -> None:
        self._touched = True
        set_invalid(self.name, False)

    def _guide(self) -> str:
        return " ".join(self.guide.toPlainText().split())[:260]

    def _show(self, *_) -> None:
        if self._loading:
            return
        template = self.templates.template(self.template.currentData())
        try:
            self._layout = sc.compose(template.questions)
        except sc.SheetTooLong as error:
            self._layout = []
            self.preview.set_message(str(error))
            self._refresh()
            return
        self.pages.setText(f"Xem trước, {len(self._layout)} trang")
        survey = sample_survey(
            " ".join(self.name.text().split()) or "Tên đợt",
            self.unit.text(),
            self._guide(),
            template.questions,
            self._layout,
        )
        self.preview.set_survey(survey)
        self._refresh()

    def _refresh(self, *_) -> None:
        count = len(self.people.chosen())
        self.create_button.setEnabled(count > 0 and bool(self._layout))
        self.create_button.setText(f"Tạo đợt, {count} phiếu" if count else "Tạo đợt")

    def create(self) -> None:
        name = " ".join(self.name.text().split())
        if not name:
            set_invalid(self.name, True)
            self.name.setFocus()
            dialogs.toast(self, "Chưa đặt tên đợt", "warning")
            return
        template = self.templates.template(self.template.currentData())
        unit = " ".join(self.unit.text().split())
        if unit and not self.db.get_setting("unit"):
            self.db.set_setting("unit", unit)
        survey_id = self.repo.create(
            name,
            unit,
            self.day.date().toPython(),
            self._guide(),
            template.questions,
            self._layout,
            self.people.chosen(),
        )
        self._touched = False
        self.created.emit(survey_id)

    def may_leave(self) -> bool:
        if not self._touched:
            return True
        text = "Đợt đang tạo chưa được lưu."
        return dialogs.confirm(self, "leave", "Bỏ đợt đang tạo?", text, "Bỏ", "Ở lại")


class SurveysPage(QWidget):
    open_page = Signal(str, int)
    go = Signal(str)

    def __init__(self, database, surveys, templates, roster):
        super().__init__()
        self.repo, self.roster = surveys, roster
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        listing = QWidget()
        outer = QVBoxLayout(listing)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        outer.addWidget(
            PageHeader(
                "Đợt lấy ý kiến",
                "In phiếu, nhập ảnh phiếu và xem kết quả từng đợt",
                button("Tạo đợt mới", "plus", "primary", lambda: self.create(None)),
            )
        )
        holder = QWidget()
        self.list = QVBoxLayout(holder)
        self.list.setContentsMargins(0, 4, 0, 8)
        self.list.setSpacing(0)
        self.area = scroll(holder)
        outer.addWidget(self.area, 1)
        self.stack.addWidget(listing)
        self.editor = SurveyEditor(database, surveys, templates, roster)
        self.editor.back.connect(self._close_editor)
        self.editor.created.connect(self._created)
        self.editor.go.connect(self.go)
        self.stack.addWidget(self.editor)

    def reset(self, **_) -> None:
        self.stack.setCurrentIndex(0)
        self.area.verticalScrollBar().setValue(0)

    def on_show(self) -> None:
        self.reload()

    def may_leave(self) -> bool:
        return self.stack.currentWidget() is not self.editor or self.editor.may_leave()

    def reload(self) -> None:
        clear_layout(self.list)
        surveys = self.repo.surveys()
        for survey in surveys:
            card = SurveyCard(survey)
            card.act.connect(self._act, Qt.ConnectionType.QueuedConnection)
            self.list.addWidget(card)
        if not surveys:
            center = Qt.AlignmentFlag.AlignHCenter
            self.list.addSpacing(70)
            self.list.addWidget(icons.Illustration("surveys", QSize(225, 180)), alignment=center)
            self.list.addWidget(label("Chưa có đợt lấy ý kiến", "heading"), alignment=center)
            text = "Tạo đợt đầu tiên từ biểu mẫu có sẵn, chỉ mất khoảng một phút."
            self.list.addWidget(label(text, "muted"), alignment=center)
        self.list.addStretch()

    def create(self, template_id: int | None) -> None:
        self.editor.load(template_id)
        self.stack.setCurrentWidget(self.editor)

    def _close_editor(self) -> None:
        if self.editor.may_leave():
            self.stack.setCurrentIndex(0)

    def _created(self, survey_id: int) -> None:
        self.stack.setCurrentIndex(0)
        self.reload()
        self._print(survey_id, fresh=True)

    def _print(self, survey_id: int, fresh: bool = False) -> None:
        PrintDialog(self, self.repo.survey(survey_id), self.repo.papers(survey_id), fresh).exec()

    def _act(self, name: str, survey_id: int) -> None:
        if name in ("scan", "stats", "reports"):
            self.open_page.emit(name, survey_id)
            return
        survey = self.repo.survey(survey_id)
        if name == "print":
            self._print(survey_id)
            return
        if name == "rename":
            dialog = RenameDialog(self, survey.name)
            if not dialog.exec():
                return
            self.repo.rename(survey_id, " ".join(dialog.name.text().split()))
        elif name == "people":
            self._add_people(survey)
        elif name in ("close", "reopen"):
            if name == "close" and not self._confirm_close(survey):
                return
            self.repo.set_closed(survey_id, name == "close")
        elif name == "delete":
            text = (
                f"{survey.name}: {survey.total} phiếu và ảnh đã nhập sẽ bị xóa, "
                "không khôi phục được."
            )
            if not dialogs.confirm(self, "delete", "Xóa đợt này?", text, "Xóa"):
                return
            self.repo.delete_survey(survey_id)
            dialogs.toast(self, "Đã xóa đợt", "delete")
        self.reload()

    def _confirm_close(self, survey: Survey) -> bool:
        missing = survey.total - survey.done
        text = f"Còn {missing} phiếu chưa thu hoặc chưa duyệt. Có thể mở lại đợt khi cần."
        return dialogs.confirm(self, "question", "Kết thúc thu phiếu?", text, "Kết thúc")

    def _add_people(self, survey: Survey) -> None:
        joined = {p.soldier_id for p in self.repo.papers(survey.id)}
        others = [s for s in self.roster.soldiers() if s.id not in joined]
        if not others:
            text = "Mọi chiến sĩ trong danh sách đã có phiếu ở đợt này."
            dialogs.inform(self, "info", "Không còn ai để thêm", text)
            return
        dialog = AddPeopleDialog(self, survey, others)
        if dialog.exec():
            people = dialog.picker.chosen()
            self.repo.add_people(survey.id, people)
            dialogs.toast(self, f"Đã thêm {len(people)} người, hãy in phiếu cho họ")
