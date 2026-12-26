"""Thống kê kết quả một đợt: tổng hợp, từng câu hỏi, ý kiến viết tay."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.questions import GRID, KINDS, TEXT, TOPICS
from app.core.statistics import QuestionStats, Summary, decimal, percent, short_name, summarize
from app.core.vietnamese import contains_words
from app.ui import icons, theme
from app.ui.charts import BarChart, Ring, ScaleChart, ScaleLegend
from app.ui.widgets import (
    IconBadge,
    PageHeader,
    Panel,
    button,
    clear_layout,
    label,
    scroll,
)

SUMMARY, QUESTIONS, OPINIONS = range(3)


def _panel(title: str, note: str = "") -> Panel:
    panel = Panel(padding=18)
    panel.body.setSpacing(8)
    panel.body.addWidget(label(title, "heading"))
    if note:
        panel.body.addWidget(label(note, "muted", wrap=True))
    return panel


class Figure(QWidget):
    """Một con số lớn kèm lời giải thích."""

    def __init__(self, icon: str, note: str, color=theme.ACCENT_DARK, back=theme.ACCENT_SOFT):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(IconBadge(icon, 44, color, back))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.value = label("", "number")
        self.note = label(note, "muted")
        texts.addWidget(self.value)
        texts.addWidget(self.note)
        layout.addLayout(texts, 1)


class QuestionPanel(Panel):
    """Kết quả một câu hỏi."""

    def __init__(self, item: QuestionStats):
        super().__init__(padding=18)
        self.body.setSpacing(10)
        question = item.question
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(IconBadge(TOPICS[question.topic], 40), alignment=Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(label(f"Câu {item.index + 1}. {question.content}", "label", wrap=True))
        note = f"{KINDS[question.kind][0]}  ·  {item.answered}/{item.respondents} người trả lời"
        texts.addWidget(label(note, "muted"))
        top.addLayout(texts, 1)
        if question.scaled and item.scale.total:
            top.addWidget(
                label(f"Trung bình {decimal(item.scale.average)}/5", "chip-accent"),
                alignment=Qt.AlignmentFlag.AlignTop,
            )
        self.body.addLayout(top)
        if question.scaled:
            chart = ScaleChart(question.content)
            rows = item.scales if question.kind == GRID else [("", item.scale)]
            chart.set_rows(rows)
            self.body.addWidget(chart)
        elif question.kind != TEXT:
            chart = BarChart(question.content)
            chart.set_rows(list(zip(question.choices, item.rows[0], strict=True)), item.answered)
            self.body.addWidget(chart)
        for opinion in item.opinions[:3]:
            text = label(f"“{opinion.text}”  {opinion.full_name}", "passage", wrap=True)
            self.body.addWidget(text)
        if len(item.opinions) > 3:
            more = f"và {len(item.opinions) - 3} ý kiến khác, xem ở mục Ý kiến viết tay"
            self.body.addWidget(label(more, "muted"))
        elif question.kind == TEXT and not item.opinions:
            self.body.addWidget(label("Chưa có ý kiến nào", "muted"))


class StatsPage(QWidget):
    open_page = Signal(str, int)

    def __init__(self, repository):
        super().__init__()
        self.repo = repository
        self.survey_id: int | None = None
        self.view = SUMMARY
        self._updating = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.report_button = button(
            "Xem báo cáo",
            "printer",
            "primary",
            lambda: self.open_page.emit("reports", self.survey_id),
        )
        outer.addWidget(
            PageHeader("Thống kê kết quả", "Chỉ tính các phiếu đã được duyệt", self.report_button)
        )
        self.tools = QWidget()
        tools = QHBoxLayout(self.tools)
        tools.setContentsMargins(12, 14, 12, 0)
        tools.setSpacing(8)
        self.tabs = []
        for index, text in enumerate(("Tổng hợp", "Từng câu hỏi", "Ý kiến viết tay")):
            tab = button(text, "", "chip", lambda i=index: self._show_view(i))
            tab.setCheckable(True)
            self.tabs.append(tab)
            tools.addWidget(tab)
        tools.addStretch()
        self.survey_box = QComboBox()
        self.survey_box.setAccessibleName("Đợt lấy ý kiến")
        self.survey_box.setMinimumWidth(210)
        self.survey_box.currentIndexChanged.connect(self._survey_changed)
        tools.addWidget(self.survey_box)
        self.unit_box = QComboBox()
        self.unit_box.setAccessibleName("Đơn vị")
        self.unit_box.setMinimumWidth(150)
        self.unit_box.currentIndexChanged.connect(self._unit_changed)
        tools.addWidget(self.unit_box)
        outer.addWidget(self.tools)
        self.content = QStackedWidget()
        outer.addWidget(self.content, 1)
        holder = QWidget()
        self.body = QVBoxLayout(holder)
        self.body.setContentsMargins(0, 0, 0, 8)
        self.body.setSpacing(0)
        self.area = scroll(holder)
        self.content.addWidget(self.area)
        empty = QWidget()
        none = QVBoxLayout(empty)
        none.addStretch()
        center = Qt.AlignmentFlag.AlignHCenter
        none.addWidget(icons.Illustration("stats", QSize(225, 180)), alignment=center)
        self.empty_title = label("", "heading")
        self.empty_text = label("", "muted")
        none.addWidget(self.empty_title, alignment=center)
        none.addWidget(self.empty_text, alignment=center)
        self.scan_button = button(
            "Nhập phiếu",
            "scan-line",
            "primary",
            lambda: self.open_page.emit("scan", self.survey_id),
        )
        none.addSpacing(8)
        none.addWidget(self.scan_button, alignment=center)
        none.addStretch()
        self.content.addWidget(empty)

    def reset(self, survey_id: int | None = None) -> None:
        self.survey_id = survey_id
        self.view = SUMMARY
        self._updating = True
        self.unit_box.clear()
        self._updating = False

    def on_show(self) -> None:
        surveys = self.repo.surveys()
        if self.survey_id not in {s.id for s in surveys}:
            chosen = next((s for s in surveys if s.done), None) or next(iter(surveys), None)
            self.survey_id = chosen.id if chosen else None
        self._updating = True
        self.survey_box.clear()
        for survey in surveys:
            self.survey_box.addItem(f"{survey.name} ({survey.done} phiếu)", survey.id)
        self.survey_box.setCurrentIndex(self.survey_box.findData(self.survey_id))
        self._updating = False
        self._load()

    def _survey_changed(self) -> None:
        if not self._updating:
            self.survey_id = self.survey_box.currentData()
            self._updating = True
            self.unit_box.clear()
            self._updating = False
            self._load()

    def _unit_changed(self) -> None:
        if not self._updating:
            self._load()

    def _load(self) -> None:
        self.survey = self.repo.survey(self.survey_id)
        self.tools.setVisible(self.survey is not None)
        self.report_button.setEnabled(bool(self.survey and self.survey.done))
        self.scan_button.setVisible(self.survey is not None)
        if not self.survey or not self.survey.done:
            self.empty_title.setText(
                "Chưa có phiếu nào được duyệt" if self.survey else "Chưa có đợt lấy ý kiến"
            )
            self.empty_text.setText(
                "Nhập ảnh phiếu và duyệt, kết quả sẽ hiện ở đây."
                if self.survey
                else "Tạo đợt ở trang Đợt lấy ý kiến trước."
            )
            self.content.setCurrentIndex(1)
            return
        papers = self.repo.papers(self.survey_id)
        unit = self.unit_box.currentData() or ""
        full = summarize(self.survey.questions, papers)
        if not self.unit_box.count():
            self._updating = True
            self.unit_box.addItem("Cả đại đội", "")
            for name, *_ in full.units:
                self.unit_box.addItem(name, name)
            self._updating = False
        self.summary = summarize(self.survey.questions, papers, unit) if unit else full
        self.content.setCurrentIndex(0)
        self._show_view(self.view)

    def _show_view(self, index: int) -> None:
        self.view = index
        for number, tab in enumerate(self.tabs):
            tab.setChecked(number == index)
        clear_layout(self.body)
        self.area.verticalScrollBar().setValue(0)
        if index == SUMMARY:
            self._fill_summary(self.summary)
        elif index == QUESTIONS:
            if any(i.question.scaled for i in self.summary.questions):
                box = QWidget()
                row = QHBoxLayout(box)
                row.setContentsMargins(12, 12, 12, 0)
                row.addWidget(ScaleLegend())
                self.body.addWidget(box)
            for item in self.summary.questions:
                self.body.addWidget(QuestionPanel(item))
        else:
            self._fill_opinions()
        self.body.addStretch()

    # --- Tổng hợp ---

    def _fill_summary(self, s: Summary) -> None:
        columns = QHBoxLayout()
        columns.setSpacing(0)
        main = _panel("Mức hài lòng chung")
        row = QHBoxLayout()
        row.setSpacing(26)
        ring = Ring(148, 16)
        ring.set_value(s.scale.rate)
        row.addWidget(ring)
        figures = QVBoxLayout()
        figures.setSpacing(12)
        for icon, value, note, color, back in (
            (
                "users",
                f"{s.done}/{s.total}",
                f"phiếu đã duyệt, đạt {percent(s.rate)}",
                theme.INFO,
                theme.INFO_SOFT,
            ),
            (
                "star",
                f"{decimal(s.scale.average)}/5",
                "điểm trung bình",
                theme.ACCENT_DARK,
                theme.ACCENT_SOFT,
            ),
            (
                "message-square-text",
                str(s.opinions),
                "ý kiến viết tay",
                theme.MOSS,
                theme.MOSS_SOFT,
            ),
        ):
            figure = Figure(icon, note, color, back)
            figure.value.setText(value)
            figures.addWidget(figure)
        row.addLayout(figures, 1)
        main.body.addLayout(row)
        main.body.addStretch()
        columns.addWidget(main, 5)
        weak = _panel("Cần quan tâm trước", "Các nội dung có tỷ lệ hài lòng thấp nhất")
        for name, scale in s.weakest[:4]:
            weak.body.addWidget(self._weak_row(name, scale))
        if not s.weakest:
            weak.body.addWidget(label("Đợt này không có câu hỏi về mức hài lòng.", "muted"))
        weak.body.addStretch()
        columns.addWidget(weak, 6)
        self.body.addLayout(columns)
        if not s.scale.total:
            return
        topics = _panel("Theo nhóm chế độ, quyền lợi", "Số ở cuối dòng là tỷ lệ hài lòng")
        topics.body.addWidget(ScaleLegend())
        chart = ScaleChart("Theo nhóm chế độ")
        chart.set_rows(s.topics)
        topics.body.addWidget(chart)
        self.body.addWidget(topics)
        if len(s.units) > 1:
            units = _panel("So sánh các đơn vị", "Số trong ngoặc là phiếu đã duyệt trên tổng số")
            chart = ScaleChart("So sánh các đơn vị")
            chart.set_rows([(f"{n} ({done}/{total})", scale) for n, total, done, scale in s.units])
            units.body.addWidget(chart)
            self.body.addWidget(units)

    @staticmethod
    def _weak_row(name: str, scale) -> QWidget:
        row = QFrame()
        row.setProperty("role", "row")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)
        text = label(short_name(name), "", wrap=True)
        layout.addWidget(text, 1)
        role = "chip-error" if scale.rate < 0.5 else "chip-warning" if scale.rate < 0.8 else "chip"
        layout.addWidget(label(percent(scale.rate), role))
        return row

    # --- Ý kiến ---

    def _fill_opinions(self) -> None:
        panel = _panel(
            f"{self.summary.opinions} ý kiến viết tay", "Cán bộ gõ lại từ ảnh phiếu khi duyệt"
        )
        search = QLineEdit()
        search.setPlaceholderText("Tìm trong các ý kiến, ví dụ: nước, rau, phép…")
        search.setClearButtonEnabled(True)
        search.addAction(
            icons.icon("search", theme.TEXT_MUTED), QLineEdit.ActionPosition.LeadingPosition
        )
        panel.body.addWidget(search)
        cards: list[tuple[str, QWidget]] = []
        groups: list[tuple[QWidget, list[int]]] = []
        for item in self.summary.questions:
            if not item.opinions:
                continue
            title = label(f"Câu {item.index + 1}. {item.question.content}", "group", wrap=True)
            panel.body.addSpacing(4)
            panel.body.addWidget(title)
            indexes = []
            for opinion in item.opinions:
                card = QFrame()
                card.setProperty("role", "row")
                layout = QVBoxLayout(card)
                layout.setContentsMargins(14, 9, 14, 9)
                layout.setSpacing(1)
                layout.addWidget(label(opinion.text, "", wrap=True))
                layout.addWidget(label(f"{opinion.full_name}, {opinion.unit}", "muted"))
                indexes.append(len(cards))
                cards.append((f"{opinion.text} {opinion.full_name} {opinion.unit}", card))
                panel.body.addWidget(card)
            groups.append((title, indexes))
        if not cards:
            search.hide()
            panel.body.addWidget(label("Chưa có ý kiến nào được gõ lại.", "muted"))

        def find(keyword: str) -> None:
            shown = [contains_words(text, keyword) for text, _ in cards]
            for (_, card), on in zip(cards, shown, strict=True):
                card.setVisible(on)
            for title, indexes in groups:
                title.setVisible(any(shown[i] for i in indexes))

        search.textChanged.connect(find)
        self.body.addWidget(panel)
