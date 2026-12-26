"""Hộp thoại soạn câu hỏi và chọn câu từ ngân hàng."""

from PySide6.QtCore import QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from app.core.questions import (
    GRID,
    KINDS,
    MAX_CONTENT,
    MAX_LINES,
    MAX_OPTION,
    MAX_OPTIONS,
    MULTI,
    OTHER_TOPIC,
    SINGLE,
    TEXT,
    TOPICS,
    YESNO,
    Question,
)
from app.core.vietnamese import contains_words
from app.data.template_repository import TemplateRepository, builtin_questions
from app.ui import dialogs, icons, theme
from app.ui.dialogs import OverlayDialog
from app.ui.forms import dialog_title
from app.ui.preview import question_image, shown
from app.ui.table import paint_check, paint_two_lines
from app.ui.widgets import Stepper, Tile, button, clear_layout, label, scroll


class KindTile(Tile):
    def __init__(self, kind: str):
        self.title, self.note, self.icon_name = KINDS[kind]
        super().__init__(self.title)
        self.setToolTip(self.note)
        self.setAutoExclusive(True)
        self.setFixedHeight(66)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = self.paint_frame(painter)
        box = QRectF(rect.center().x() - 11, rect.top() + 9, 22, 22)
        icons.paint_icon(painter, self.icon_name, box, theme.TEXT)
        painter.setFont(self.bold_font(13))
        painter.setPen(QColor(theme.TEXT))
        area = QRect(int(rect.left()), int(rect.top()) + 34, int(rect.width()), 24)
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self.title)


class OptionsEditor(QWidget):
    """Danh sách phương án: mỗi dòng một ô nhập, Enter để thêm dòng."""

    def __init__(self, changed):
        super().__init__()
        self._changed = changed
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self.edits: list[QLineEdit] = []
        self._noun = "Phương án"

    def set_values(self, values, noun: str) -> None:
        self._noun = noun
        clear_layout(self._layout)
        self.edits = []
        for value in values:
            self._add(value)

    def values(self) -> list[str]:
        return [edit.text() for edit in self.edits]

    def _add(self, value: str = "", focus: bool = False) -> None:
        if len(self.edits) >= MAX_OPTIONS:
            return
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        edit = QLineEdit(value)
        edit.setMaxLength(MAX_OPTION)
        edit.setPlaceholderText(f"{self._noun} {len(self.edits) + 1}")
        edit.textChanged.connect(self._changed)
        edit.returnPressed.connect(lambda: self._next(edit))
        layout.addWidget(edit, 1)
        remove = button("", "x", "tiny", lambda: self._remove(edit, row), "Bỏ dòng này")
        remove.setAutoDefault(False)
        layout.addWidget(remove)
        self.edits.append(edit)
        self._layout.addWidget(row)
        if focus:
            edit.setFocus()
            self._changed()

    def add(self) -> None:
        self._add(focus=True)

    def _next(self, edit: QLineEdit) -> None:
        index = self.edits.index(edit)
        if index + 1 < len(self.edits):
            self.edits[index + 1].setFocus()
        elif edit.text().strip():
            self._add(focus=True)

    def _remove(self, edit: QLineEdit, row: QWidget) -> None:
        self.edits.remove(edit)
        row.hide()
        row.deleteLater()
        self._changed()


class QuestionDialog(OverlayDialog):
    """Đặt câu hỏi mới hoặc sửa câu, có hình xem trước đúng như trên phiếu."""

    def __init__(self, parent, question: Question | None = None):
        super().__init__(parent, 980, padding=22)
        self.result_question: Question | None = None
        self.keep = False
        self.setWindowTitle("Câu hỏi")
        dialog_title(
            self.body,
            "Sửa câu hỏi" if question else "Đặt câu hỏi mới",
            "Chọn cách trả lời, viết câu hỏi rồi xem trước ở bên phải.",
        )
        kinds = QHBoxLayout()
        kinds.setSpacing(8)
        self.tiles: dict[str, KindTile] = {}
        for kind in KINDS:
            tile = KindTile(kind)
            tile.clicked.connect(lambda _=False, k=kind: self._set_kind(k))
            self.tiles[kind] = tile
            kinds.addWidget(tile)
        self.body.addLayout(kinds)

        columns = QHBoxLayout()
        columns.setSpacing(20)
        form = QWidget()
        left = QVBoxLayout(form)
        left.setContentsMargins(0, 0, 8, 0)
        left.setSpacing(6)
        left.addWidget(label("Nội dung câu hỏi", "label"))
        self.content = QPlainTextEdit()
        self.content.setFixedHeight(74)
        self.content.setTabChangesFocus(True)
        self.content.setPlaceholderText("Ví dụ: Đồng chí có hài lòng về…?")
        self.content.setAccessibleName("Nội dung câu hỏi")
        left.addWidget(self.content)
        left.addWidget(label("Nhóm chế độ, quyền lợi", "label"))
        self.topic = QComboBox()
        self.topic.setAccessibleName("Nhóm chế độ, quyền lợi")
        self.topic.setMaxVisibleItems(12)
        for name, icon in TOPICS.items():
            self.topic.addItem(icons.icon(icon, theme.ACCENT_DARK), name, name)
        left.addWidget(self.topic)
        self.options_title = label("Các phương án", "label")
        left.addWidget(self.options_title)
        self.options = OptionsEditor(self._changed)
        left.addWidget(self.options)
        self.add_option = button("Thêm dòng", "plus", "soft", self.options.add)
        self.add_option.setAutoDefault(False)
        left.addWidget(self.add_option, alignment=Qt.AlignmentFlag.AlignLeft)
        self.other = QCheckBox("Thêm ô “Ý kiến khác” kèm chỗ viết")
        self.other.toggled.connect(self._changed)
        left.addWidget(self.other)
        self.lines_row = QWidget()
        lines = QHBoxLayout(self.lines_row)
        lines.setContentsMargins(0, 0, 0, 0)
        lines.addWidget(label("Số dòng kẻ để viết", "label"))
        lines.addStretch()
        self.lines = Stepper("Số dòng kẻ", 1, MAX_LINES, 4)
        self.lines.changed.connect(self._changed)
        lines.addWidget(self.lines)
        left.addWidget(self.lines_row)
        left.addStretch()
        area = scroll(form)
        area.setFixedHeight(min(380, max(230, parent.window().height() - 390)))
        columns.addWidget(area, 5)
        side = QVBoxLayout()
        side.setSpacing(6)
        side.addWidget(label("Trên phiếu sẽ in như sau", "label"))
        self.preview = QLabel()
        self.preview.setProperty("role", "page")
        self.preview.setMinimumWidth(420)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        side.addWidget(self.preview)
        side.addStretch()
        columns.addLayout(side, 6)
        self.body.addLayout(columns)

        foot = QHBoxLayout()
        self.keep_box = QCheckBox("Lưu vào Câu của tôi để dùng lại")
        foot.addWidget(self.keep_box)
        foot.addSpacing(10)
        self.error = label("", "error", wrap=True)
        foot.addWidget(self.error, 1)
        foot.addWidget(button("Hủy", on_click=self.reject))
        self.save_button = button(
            "Lưu câu hỏi" if question else "Thêm câu hỏi", "check", "primary", self.save
        )
        foot.addWidget(self.save_button)
        self.body.addLayout(foot)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self._show_preview)
        self.kind = question.kind if question else SINGLE
        self.tiles[self.kind].setChecked(True)
        if question:
            self.content.setPlainText(question.content)
            self.other.setChecked(question.other)
            self.lines.set_value(question.lines)
        topic = question.topic if question else OTHER_TOPIC
        self.topic.setCurrentIndex(self.topic.findData(topic))
        self._set_kind(self.kind, question.options if question else None)
        self.content.textChanged.connect(self._changed)
        self._show_preview()
        self.content.setFocus()

    def _set_kind(self, kind: str, options=None) -> None:
        if options is None:
            typed = [v for v in self.options.values() if v.strip()]
            if kind == YESNO:
                options = ["Có", "Không"]
            elif typed == ["Có", "Không"] or not typed:
                options = ["", "", ""]
            else:
                options = typed
        self.kind = kind
        noun = "Nội dung" if kind == GRID else "Phương án"
        self.options.set_values(options, noun)
        listed = kind in (SINGLE, MULTI, YESNO, GRID)
        title = "Các nội dung cần đánh giá" if kind == GRID else "Các phương án"
        self.options_title.setText(title)
        for item in (self.options_title, self.options, self.add_option):
            item.setVisible(listed)
        self.other.setVisible(kind in (SINGLE, MULTI))
        self.lines_row.setVisible(kind == TEXT)
        self._changed()

    def question(self) -> Question:
        return Question.clean(
            self.kind,
            self.content.toPlainText(),
            self.options.values(),
            self.topic.currentData(),
            self.other.isChecked(),
            self.lines.value(),
        )

    def _changed(self, *_) -> None:
        self.error.clear()
        self.add_option.setEnabled(len(self.options.edits) < MAX_OPTIONS)
        self._timer.start()

    def _show_preview(self) -> None:
        question = self.question()
        if not question.content or len(question.content) > MAX_CONTENT:
            question = Question(
                question.kind,
                question.content[:MAX_CONTENT] or "Nội dung câu hỏi…",
                question.options,
                question.topic,
                question.other,
                question.lines,
            )
        if question.row_count and not question.options and not question.scaled:
            question = Question(question.kind, question.content, ("…", "…"), other=question.other)
        self.preview.setPixmap(shown(question_image(question), 440, self.devicePixelRatioF()))

    def save(self) -> None:
        question = self.question()
        problems = question.errors()
        if problems:
            self.error.setText(problems[0])
            dialogs.sound.play("error")
            return
        self.result_question = question
        self.keep = self.keep_box.isChecked()
        self.accept()


class _BankDelegate(QStyledItemDelegate):
    """Dòng câu hỏi có ô chọn, nội dung hai dòng và loại câu."""

    def sizeHint(self, option, index) -> QSize:
        return QSize(100, 74)

    def paint(self, painter: QPainter, option, index) -> None:
        question: Question = index.data(Qt.ItemDataRole.UserRole)
        on = index.data(Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
        rect = option.rect.adjusted(2, 3, -6, -3)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.setPen(QColor(theme.ACCENT if on or hover else theme.BORDER))
        painter.setBrush(QColor(theme.ACCENT_SOFT if on else theme.SURFACE))
        painter.drawRoundedRect(rect, 14, 14)
        paint_check(painter, rect.adjusted(14, 0, 0, 0), on)
        painter.setPen(QColor(theme.TEXT))
        paint_two_lines(painter, rect.adjusted(48, 0, -150, 0), question.content)
        name, _, icon = KINDS[question.kind]
        box = QRectF(rect.right() - 134, rect.center().y() - 8, 17, 17)
        icons.paint_icon(painter, icon, box, theme.TEXT_MUTED)
        painter.setPen(QColor(theme.TEXT_MUTED))
        painter.drawText(
            QRect(rect.right() - 110, rect.top(), 108, rect.height()),
            Qt.AlignmentFlag.AlignVCenter,
            name,
        )
        painter.restore()


OWN = "Câu của tôi"


class BankDialog(OverlayDialog):
    """Chọn nhiều câu từ ngân hàng câu hỏi mẫu và câu đã lưu."""

    def __init__(self, parent, repository: TemplateRepository, used: set[str]):
        super().__init__(parent, 1000, padding=22)
        self.repo = repository
        self.chosen: list[Question] = []
        self._used = used
        self.setWindowTitle("Ngân hàng câu hỏi")
        dialog_title(
            self.body,
            "Ngân hàng câu hỏi",
            "Bấm vào câu để chọn. Có thể chọn nhiều câu ở nhiều nhóm, thêm vào rồi sửa lại được.",
        )
        columns = QHBoxLayout()
        columns.setSpacing(16)
        height = min(430, max(260, parent.window().height() - 300))
        self.topics = QListWidget()
        self.topics.setFixedSize(248, height)
        self.topics.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.topics.setAccessibleName("Nhóm câu hỏi")
        self._own = self.repo.saved_questions()
        bank = builtin_questions()
        entries = [(OWN, "bookmark-plus", len(self._own))] if self._own else []
        entries += [(t, i, sum(q.topic == t for q in bank)) for t, i in TOPICS.items()]
        for name, icon, count in entries:
            item = QListWidgetItem(icons.icon(icon, theme.ACCENT_DARK), f"{name} ({count})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.topics.addItem(item)
        columns.addWidget(self.topics)
        right = QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm trong tất cả câu hỏi…")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(
            icons.icon("search", theme.TEXT_MUTED), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.textChanged.connect(self._fill)
        right.addWidget(self.search)
        self.list = QListWidget()
        self.list.setItemDelegate(_BankDelegate())
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.itemClicked.connect(self._toggle)
        self.list.itemActivated.connect(self._toggle)
        right.addWidget(self.list, 1)
        columns.addLayout(right, 1)
        self.body.addLayout(columns)
        foot = QHBoxLayout()
        self.status = label("", "muted")
        foot.addWidget(self.status, 1)
        foot.addWidget(button("Hủy", on_click=self.reject))
        self.add_button = button("Thêm", "plus", "primary", self.accept)
        foot.addWidget(self.add_button)
        self.body.addLayout(foot)
        self.topics.currentItemChanged.connect(self._fill)
        self.topics.setCurrentRow(0)
        self._refresh()

    def _questions(self) -> list[Question]:
        keyword = self.search.text().strip()
        everything = [q for _, q in self._own] + list(builtin_questions())
        if keyword:
            return [q for q in everything if contains_words(f"{q.content} {q.topic}", keyword)]
        item = self.topics.currentItem()
        name = item.data(Qt.ItemDataRole.UserRole) if item else OWN
        if name == OWN:
            return [q for _, q in self._own]
        return [q for q in builtin_questions() if q.topic == name]

    def _fill(self, *_) -> None:
        self.list.clear()
        for question in self._questions():
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, question)
            on = question in self.chosen
            item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            note = "Đã có trong biểu mẫu này\n" if question.content in self._used else ""
            item.setToolTip(note + "\n".join([question.content, *question.options]))
            self.list.addItem(item)

    def _toggle(self, item: QListWidgetItem) -> None:
        question = item.data(Qt.ItemDataRole.UserRole)
        if question in self.chosen:
            self.chosen.remove(question)
        else:
            self.chosen.append(question)
        on = question in self.chosen
        item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self._refresh()

    def _refresh(self) -> None:
        count = len(self.chosen)
        self.add_button.setEnabled(count > 0)
        self.add_button.setText(f"Thêm {count} câu" if count else "Thêm")
        self.status.setText(f"Đã chọn {count} câu" if count else "Chưa chọn câu nào")


class SaveTemplateDialog(OverlayDialog):
    """Đặt tên, mô tả và icon cho biểu mẫu."""

    def __init__(self, parent, name: str, description: str, icon: str, guide: str):
        super().__init__(parent, 520)
        self.setWindowTitle("Lưu biểu mẫu")
        dialog_title(self.body, "Lưu biểu mẫu", guide)
        self.name = QLineEdit(name)
        self.name.setMaxLength(80)
        self.name.setPlaceholderText("Ví dụ: Lấy ý kiến quý I")
        self.description = QLineEdit(description)
        self.description.setMaxLength(140)
        self.description.setPlaceholderText("Dùng khi nào, cho ai (không bắt buộc)")
        for text, edit in (("Tên biểu mẫu", self.name), ("Mô tả ngắn", self.description)):
            caption = label(text, "label")
            caption.setBuddy(edit)
            self.body.addWidget(caption)
            self.body.addWidget(edit)
        self.body.addWidget(label("Biểu tượng", "label"))
        grid = QGridLayout()
        grid.setSpacing(6)
        self.icon = icon
        self._icons = {}
        names = ("clipboard-list", "sparkles", *TOPICS.values(), "star", "message-square-text")
        for index, item in enumerate(dict.fromkeys(names)):
            pick = button("", item, "chip", lambda n=item: self._pick(n))
            pick.setAutoDefault(False)
            pick.setCheckable(True)
            pick.setFixedSize(44, 38)
            pick.setAccessibleName(item)
            self._icons[item] = pick
            grid.addWidget(pick, index // 8, index % 8)
        self.body.addLayout(grid)
        self._pick(icon)
        self.error = label("", "error")
        self.body.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Hủy", on_click=self.reject))
        save = button("Lưu", "save", "primary", self.save)
        save.setDefault(True)
        row.addWidget(save)
        self.body.addLayout(row)
        self.name.setFocus()

    def _pick(self, name: str) -> None:
        self.icon = name
        for key, item in self._icons.items():
            item.setChecked(key == name)

    def save(self) -> None:
        if not self.name.text().strip():
            self.error.setText("Chưa đặt tên biểu mẫu")
            self.name.setFocus()
            return
        self.accept()
