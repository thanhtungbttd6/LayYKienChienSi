"""Biểu mẫu: thư viện biểu mẫu và trình soạn có xem trước tờ phiếu."""

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.questions import KINDS, MAX_QUESTIONS, TOPICS, Question, Template
from app.sheet import compose as sc
from app.ui import dialogs, icons
from app.ui.pages.template_dialogs import BankDialog, QuestionDialog, SaveTemplateDialog
from app.ui.preview import SheetPreview, sample_survey
from app.ui.widgets import (
    HoverCard,
    IconBadge,
    PageHeader,
    Panel,
    button,
    clear_layout,
    label,
    scroll,
)

GUIDE = (
    "Đồng chí trả lời đúng suy nghĩ của mình. Ý kiến được dùng để cải thiện chế độ, "
    "đời sống của đơn vị."
)


class TemplateCard(HoverCard):
    """Thẻ biểu mẫu ở thư viện."""

    edit = Signal(int)
    use = Signal(int)
    remove = Signal(int)

    def __init__(self, template: Template):
        super().__init__(template.name, padding=16)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(218)
        top = QHBoxLayout()
        top.addWidget(IconBadge(template.icon, 46))
        top.addStretch()
        role = "chip-muted" if template.builtin else "chip-accent"
        top.addWidget(
            label("Có sẵn" if template.builtin else "Của tôi", role),
            alignment=Qt.AlignmentFlag.AlignTop,
        )
        self.body.addLayout(top)
        name = label(template.name, "heading")
        name.setMinimumWidth(1)
        self.body.addWidget(name)
        text = label(template.description or "Biểu mẫu tự tạo", "muted", wrap=True)
        text.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.body.addWidget(text, 1)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(label(f"{len(template.questions)} câu", "label"), 1)
        if not template.builtin:
            row.addWidget(
                button("", "trash-2", "tiny", lambda: self.remove.emit(template.id), "Xóa")
            )
        row.addWidget(button("Dùng", "", "soft", lambda: self.use.emit(template.id)))
        self.body.addLayout(row)
        self.clicked.connect(lambda: self.edit.emit(template.id))
        self.setToolTip("Bấm để xem và sửa biểu mẫu")
        self.seal()


class QuestionRow(QFrame):
    """Một câu trong trình soạn, kèm nút đổi chỗ, sửa, nhân đôi, xóa."""

    act = Signal(str, int)

    def __init__(self, index: int, question: Question, last: bool):
        super().__init__()
        self._index = index
        self.setProperty("role", "row")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(10)
        layout.addWidget(IconBadge(TOPICS[question.topic], 36))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        title = label(f"{index + 1}. {question.content}", "label", wrap=True)
        texts.addWidget(title)
        note = KINDS[question.kind][0]
        if question.options:
            note += f", {len(question.choices if not question.scaled else question.options)} "
            note += "nội dung" if question.scaled else "ô"
        about = label(f"{question.topic}  ·  {note}", "muted")
        about.setMinimumWidth(1)
        texts.addWidget(about)
        layout.addLayout(texts, 1)
        tools = QHBoxLayout()
        tools.setSpacing(0)
        layout.addLayout(tools)
        for name, icon, tip, enabled in (
            ("up", "arrow-up", "Đưa lên", index > 0),
            ("down", "arrow-down", "Đưa xuống", not last),
            ("edit", "pencil", "Sửa", True),
            ("copy", "copy", "Nhân đôi", True),
            ("delete", "trash-2", "Bỏ câu này", True),
        ):
            item = button("", icon, "tiny", lambda n=name: self.act.emit(n, index), tip)
            item.setEnabled(enabled)
            tools.addWidget(item)

    def mouseDoubleClickEvent(self, event) -> None:
        self.act.emit("edit", self._index)


class Editor(QWidget):
    """Soạn danh sách câu, xem trước tờ phiếu ở bên phải."""

    back = Signal()
    saved = Signal(int)
    use = Signal(int)

    def __init__(self, repository):
        super().__init__()
        self.repo = repository
        self.template: Template | None = None
        self.questions: list[Question] = []
        self._saved: list[Question] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.save_button = button("Lưu biểu mẫu", "save", "primary", self.save)
        self.use_button = button("Dùng cho đợt mới", "clipboard-list", on_click=self._use)
        self.header = PageHeader(
            "Biểu mẫu mới",
            "",
            button("Thư viện", "arrow-left", on_click=self.back.emit),
            self.use_button,
            self.save_button,
        )
        outer.addWidget(self.header)
        columns = QHBoxLayout()
        columns.setSpacing(0)
        left = Panel(padding=14)
        tools = QHBoxLayout()
        tools.setSpacing(8)
        tools.addWidget(button("Đặt câu mới", "plus", "primary", self.add))
        tools.addWidget(button("Chọn câu mẫu", "layers", on_click=self.pick))
        tools.addStretch()
        self.count = label("", "muted")
        tools.addWidget(self.count)
        left.body.addLayout(tools)
        holder = QWidget()
        self.rows = QVBoxLayout(holder)
        self.rows.setContentsMargins(0, 0, 6, 0)
        self.rows.setSpacing(8)
        self.area = scroll(holder)
        left.body.addWidget(self.area, 1)
        columns.addWidget(left, 6)
        right = Panel(padding=14)
        self.pages = label("Xem trước", "heading")
        right.body.addWidget(self.pages)
        self.preview = SheetPreview()
        right.body.addWidget(self.preview, 1)
        columns.addWidget(right, 5)
        outer.addLayout(columns, 1)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._render)

    @property
    def dirty(self) -> bool:
        return self.questions != self._saved

    def load(self, template: Template | None) -> None:
        self.template = template
        self.questions = list(template.questions) if template else []
        self._saved = list(self.questions)
        self.header.title.setText(template.name if template else "Biểu mẫu mới")
        note = "Thêm câu mẫu hoặc tự đặt câu, tờ phiếu bên phải thay đổi theo"
        if template and template.builtin:
            note = "Biểu mẫu có sẵn. Sửa rồi lưu sẽ thành một biểu mẫu mới của bạn"
        self.header.subtitle.setText(note)
        self.area.verticalScrollBar().setValue(0)
        self.refresh()

    def refresh(self) -> None:
        clear_layout(self.rows)
        for index, question in enumerate(self.questions):
            row = QuestionRow(index, question, index == len(self.questions) - 1)
            row.act.connect(self._act)
            self.rows.addWidget(row)
        if not self.questions:
            self.rows.addSpacing(30)
            center = Qt.AlignmentFlag.AlignHCenter
            self.rows.addWidget(icons.Illustration("templates", QSize(180, 144)), alignment=center)
            self.rows.addWidget(label("Chưa có câu hỏi nào", "heading"), alignment=center)
            text = "Bấm Chọn câu mẫu để lấy nhanh, hoặc Đặt câu mới."
            self.rows.addWidget(label(text, "muted"), alignment=center)
        self.rows.addStretch()
        self.count.setText(f"{len(self.questions)} câu")
        self.save_button.setEnabled(bool(self.questions) and (self.dirty or self._is_new()))
        self.use_button.setEnabled(bool(self.questions))
        self._timer.start()

    def _is_new(self) -> bool:
        return self.template is None

    def _render(self) -> None:
        if not self.questions:
            self.pages.setText("Xem trước")
            self.preview.set_message("Tờ phiếu sẽ hiện ở đây khi có câu hỏi.")
            return
        try:
            layout = sc.compose(self.questions)
        except sc.SheetTooLong as error:
            self.preview.set_message(str(error))
            return
        self.pages.setText(f"Xem trước, {len(layout)} trang")
        name = self.template.name if self.template else "Tên đợt lấy ý kiến"
        self.preview.set_survey(sample_survey(name, "Đơn vị", GUIDE, self.questions, layout))

    def _act(self, name: str, index: int) -> None:
        items = self.questions
        if name == "edit":
            self._edit(index)
            return
        if name == "up":
            items[index - 1], items[index] = items[index], items[index - 1]
        elif name == "down":
            items[index + 1], items[index] = items[index], items[index + 1]
        elif name == "copy":
            if not self._room(1):
                return
            items.insert(index + 1, items[index])
        else:
            del items[index]
        self.refresh()

    def _room(self, extra: int) -> bool:
        if len(self.questions) + extra <= MAX_QUESTIONS:
            return True
        text = f"Mỗi biểu mẫu có nhiều nhất {MAX_QUESTIONS} câu."
        dialogs.inform(self, "warning", "Quá nhiều câu hỏi", text)
        return False

    def _open(self, question: Question | None) -> Question | None:
        dialog = QuestionDialog(self, question)
        if not dialog.exec():
            return None
        if dialog.keep:
            self.repo.save_question(dialog.result_question)
        return dialog.result_question

    def _edit(self, index: int) -> None:
        question = self._open(self.questions[index])
        if question:
            self.questions[index] = question
            self.refresh()

    def add(self) -> None:
        if self._room(1) and (question := self._open(None)):
            self.questions.append(question)
            self.refresh()
            self._scroll_down()

    def pick(self) -> None:
        dialog = BankDialog(self, self.repo, {q.content for q in self.questions})
        if dialog.exec() and self._room(len(dialog.chosen)):
            self.questions += dialog.chosen
            self.refresh()
            self._scroll_down()
            dialogs.toast(self, f"Đã thêm {len(dialog.chosen)} câu")

    def _scroll_down(self) -> None:
        bar = self.area.verticalScrollBar()
        QTimer.singleShot(80, self, lambda: bar.setValue(bar.maximum()))

    def _too_long(self) -> bool:
        try:
            sc.compose(self.questions)
        except sc.SheetTooLong as error:
            dialogs.inform(self, "warning", "Phiếu quá dài", str(error))
            return True
        return False

    def save(self) -> bool:
        if self._too_long():
            return False
        own = self.template is not None and not self.template.builtin
        name = self.template.name if self.template else ""
        if self.template and self.template.builtin:
            name = f"{name} (bản của tôi)"
        dialog = SaveTemplateDialog(
            self,
            name,
            self.template.description if self.template else "",
            self.template.icon if self.template else "clipboard-list",
            "Biểu mẫu đã lưu nằm trong thư viện, dùng lại cho nhiều đợt.",
        )
        if not dialog.exec():
            return False
        template_id = self.repo.save(
            " ".join(dialog.name.text().split()),
            " ".join(dialog.description.text().split()),
            dialog.icon,
            self.questions,
            self.template.id if own else None,
        )
        self.load(self.repo.template(template_id))
        self.saved.emit(template_id)
        dialogs.toast(self, "Đã lưu biểu mẫu")
        return True

    def _use(self) -> None:
        if (self.dirty or self._is_new()) and not self.save():
            return
        self.use.emit(self.template.id)

    def may_leave(self) -> bool:
        if not self.dirty:
            return True
        text = "Các câu vừa thêm hoặc sửa sẽ mất nếu chưa lưu biểu mẫu."
        if dialogs.confirm(self, "leave", "Bỏ thay đổi chưa lưu?", text, "Bỏ thay đổi", "Ở lại"):
            self._saved = list(self.questions)
            return True
        return False


class TemplatesPage(QWidget):
    use = Signal(int)

    def __init__(self, repository):
        super().__init__()
        self.repo = repository
        self._cards: list[TemplateCard] = []
        self._columns = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        library = QWidget()
        outer = QVBoxLayout(library)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        outer.addWidget(
            PageHeader(
                "Biểu mẫu",
                "Bộ câu hỏi về chế độ, quyền lợi. Bấm vào thẻ để xem, sửa",
                button("Tạo biểu mẫu", "plus", "primary", lambda: self.open_editor(None)),
            )
        )
        holder = QWidget()
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 4, 0, 8)
        self.grid.setSpacing(0)
        self.area = scroll(holder)
        outer.addWidget(self.area, 1)
        self.stack.addWidget(library)
        self.editor = Editor(repository)
        self.editor.back.connect(self._close_editor)
        self.editor.use.connect(self.use)
        self.stack.addWidget(self.editor)

    def reset(self, **_) -> None:
        self.stack.setCurrentIndex(0)
        self.area.verticalScrollBar().setValue(0)

    def on_show(self) -> None:
        self.reload()

    def may_leave(self) -> bool:
        return self.stack.currentWidget() is not self.editor or self.editor.may_leave()

    def reload(self) -> None:
        clear_layout(self.grid)
        self._cards = []
        for template in self.repo.templates():
            card = TemplateCard(template)
            card.edit.connect(self.open_editor)
            card.use.connect(self.use)
            card.remove.connect(self.delete)
            self._cards.append(card)
        self._columns = 0
        self._arrange()

    def _arrange(self) -> None:
        columns = max(2, (self.area.viewport().width() - 16) // 285)
        if columns == self._columns:
            return
        for column in range(self._columns, columns):
            self.grid.setColumnStretch(column, 1)
        for column in range(columns, self._columns):
            self.grid.setColumnStretch(column, 0)
        self._columns = columns
        for index, card in enumerate(self._cards):
            self.grid.addWidget(card, index // columns, index % columns)
        self.grid.setRowStretch(len(self._cards) // columns + 1, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange()

    def open_editor(self, template_id: int | None) -> None:
        self.editor.load(self.repo.template(template_id) if template_id is not None else None)
        self.stack.setCurrentWidget(self.editor)

    def _close_editor(self) -> None:
        if self.editor.may_leave():
            self.reload()
            self.stack.setCurrentIndex(0)

    def delete(self, template_id: int) -> None:
        template = self.repo.template(template_id)
        text = f"{template.name}. Các đợt đã tạo từ biểu mẫu này không bị ảnh hưởng."
        if dialogs.confirm(self, "delete", "Xóa biểu mẫu này?", text, "Xóa"):
            self.repo.delete(template_id)
            self.reload()
            dialogs.toast(self, "Đã xóa biểu mẫu", "delete")
