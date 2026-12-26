"""Báo cáo đợt lấy ý kiến: chọn nội dung, xem trước trang giấy, in và xuất tệp."""

from datetime import date

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.statistics import summarize
from app.reports.excel import write_excel
from app.reports.model import Options, Report, build
from app.reports.page import Pages
from app.reports.word import write_word
from app.sheet import canvas as cv
from app.ui import printing
from app.ui.preview import SheetPreview
from app.ui.widgets import PageHeader, Panel, button, label, scroll

# khóa cài đặt: (nhãn, gợi ý)
FIELDS = {
    "superior": ("Cơ quan cấp trên", "Ví dụ: Tiểu đoàn …"),
    "unit": ("Đơn vị", "Ví dụ: Đại đội …"),
    "place": ("Địa danh", "Ghi trước ngày tháng"),
    "signer_title": ("Chức vụ người ký", "Đại đội trưởng"),
    "signer": ("Người ký", "Cấp bậc, họ và tên"),
}


class ReportsPage(QWidget):
    def __init__(self, database, repository):
        super().__init__()
        self.db, self.repo = database, repository
        self.survey_id: int | None = None
        self.pages: Pages | None = None
        self.report: Report | None = None
        self._loading = True
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.excel_button = button("Excel", "file-spreadsheet", on_click=self.save_excel)
        self.word_button = button("Word", "file-text", on_click=self.save_word)
        self.pdf_button = button("PDF", "file-down", on_click=self.save_pdf)
        self.print_button = button("In báo cáo", "printer", "primary", self.print_now)
        self._buttons = (self.excel_button, self.word_button, self.pdf_button, self.print_button)
        outer.addWidget(
            PageHeader("Báo cáo", "Theo thể thức văn bản hành chính, khổ A4", *self._buttons)
        )
        columns = QHBoxLayout()
        columns.setSpacing(0)
        side = Panel(padding=16)
        side.setFixedWidth(340)
        form = QWidget()
        body = QVBoxLayout(form)
        body.setContentsMargins(0, 0, 8, 0)
        body.setSpacing(5)
        body.addWidget(label("Đợt lấy ý kiến", "label"))
        self.survey_box = QComboBox()
        self.survey_box.setAccessibleName("Đợt lấy ý kiến")
        self.survey_box.currentIndexChanged.connect(self._survey_changed)
        body.addWidget(self.survey_box)
        body.addWidget(label("Phạm vi", "label"))
        self.unit_box = QComboBox()
        self.unit_box.setAccessibleName("Phạm vi")
        self.unit_box.currentIndexChanged.connect(self._later)
        body.addWidget(self.unit_box)
        body.addSpacing(6)
        self.details = QCheckBox("Kết quả từng câu hỏi")
        self.details.setChecked(True)
        self.opinions = QCheckBox("Ý kiến viết tay")
        self.opinions.setChecked(True)
        self.names = QCheckBox("Ghi tên người nêu ý kiến")
        for box in (self.details, self.opinions, self.names):
            box.toggled.connect(self._later)
            body.addWidget(box)
        body.addSpacing(6)
        self.fields: dict[str, QLineEdit] = {}
        for key, (text, hint) in FIELDS.items():
            edit = QLineEdit()
            edit.setMaxLength(100)
            edit.setPlaceholderText(hint)
            edit.setAccessibleName(text)
            edit.textEdited.connect(self._later)
            edit.editingFinished.connect(self._remember)
            body.addWidget(label(text, "label"))
            body.addWidget(edit)
            self.fields[key] = edit
        body.addStretch()
        side.body.addWidget(scroll(form))
        columns.addWidget(side)
        paper = Panel(padding=12)
        self.title = label("Xem trước", "heading")
        paper.body.addWidget(self.title)
        self.preview = SheetPreview()
        paper.body.addWidget(self.preview, 1)
        columns.addWidget(paper, 1)
        outer.addLayout(columns, 1)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self._render)

    def reset(self, survey_id: int | None = None) -> None:
        self.survey_id = survey_id
        self._loading = True
        self.unit_box.clear()

    def on_show(self) -> None:
        surveys = self.repo.surveys()
        if self.survey_id not in {s.id for s in surveys}:
            chosen = next((s for s in surveys if s.done), None) or next(iter(surveys), None)
            self.survey_id = chosen.id if chosen else None
        self._loading = True
        self.survey_box.clear()
        for survey in surveys:
            self.survey_box.addItem(f"{survey.name} ({survey.done} phiếu)", survey.id)
        self.survey_box.setCurrentIndex(self.survey_box.findData(self.survey_id))
        for key, edit in self.fields.items():
            edit.setText(self.db.get_setting(key))
        self._fill_units()
        self._loading = False
        self._render()

    def _fill_units(self) -> None:
        self.unit_box.clear()
        self.unit_box.addItem("Cả đại đội", "")
        if self.survey_id is not None:
            papers = self.repo.papers(self.survey_id)
            for name, *_ in summarize((), papers).units:
                self.unit_box.addItem(name, name)

    def _survey_changed(self) -> None:
        if self._loading:
            return
        self.survey_id = self.survey_box.currentData()
        self._loading = True
        self._fill_units()
        self._loading = False
        self._render()

    def _later(self, *_) -> None:
        self.names.setEnabled(self.opinions.isChecked())
        if not self._loading:
            self._timer.start()

    def _remember(self) -> None:
        """Giữ phần đầu, phần ký cho lần sau."""
        for key, edit in self.fields.items():
            text = " ".join(edit.text().split())
            if text != self.db.get_setting(key):
                self.db.set_setting(key, text)

    def _options(self, survey) -> Options:
        value = {key: " ".join(edit.text().split()) for key, edit in self.fields.items()}
        return Options(
            value["superior"],
            value["unit"] or survey.unit or "Đơn vị",
            value["place"],
            value["signer_title"] or "Đại đội trưởng",
            value["signer"],
            date.today(),
            self.unit_box.currentData() or "",
            self.opinions.isChecked(),
            self.names.isChecked(),
            self.details.isChecked(),
        )

    def _render(self) -> None:
        self._timer.stop()
        survey = self.repo.survey(self.survey_id)
        ready = bool(survey and survey.done)
        for item in self._buttons:
            item.setEnabled(ready)
        if not ready:
            self.report = self.pages = None
            self.title.setText("Xem trước")
            text = "Đợt này chưa có phiếu nào được duyệt." if survey else "Chưa có đợt lấy ý kiến."
            self.preview.set_message(text)
            return
        options = self._options(survey)
        self.papers = [p for p in self.repo.papers(survey.id) if options.only_unit in ("", p.unit)]
        self.survey, self.summary = survey, summarize(survey.questions, self.papers)
        self.report = build(survey, self.summary, options)
        self.pages = Pages(self.report)
        self.title.setText(f"Xem trước, {self.pages.count} trang")
        self.preview.set_images([cv.page_image(draw, 120) for draw in self.pages.drawers()])

    def _name(self) -> str:
        unit = self.unit_box.currentData()
        return " - ".join(v for v in ("Báo cáo", self.survey.name, unit) if v)

    def _ready(self) -> bool:
        """Cập nhật nốt thay đổi vừa gõ trước khi in hoặc xuất."""
        self._remember()
        if self._timer.isActive():
            self._render()
        return self.report is not None

    def print_now(self) -> None:
        if self._ready():
            printing.print_pages(self, self._name(), self.pages.drawers)

    def save_pdf(self) -> None:
        if self._ready():
            printing.save_pdf(self, self._name(), self.pages.drawers)

    def save_word(self) -> None:
        if self._ready():
            path = printing.ask_path(self, "Lưu Word", f"{self._name()}.docx", "Tệp Word (*.docx)")
            if path:
                printing.save_file(self, path, lambda p: write_word(self.report, p))

    def save_excel(self) -> None:
        if self._ready():
            path = printing.ask_path(
                self, "Lưu Excel", f"{self._name()}.xlsx", "Tệp Excel (*.xlsx)"
            )
            if path:
                printing.save_file(
                    self, path, lambda p: write_excel(self.survey, self.summary, self.papers, p)
                )
