"""Hộp thoại của đợt lấy ý kiến: in phiếu, thêm người, đổi tên."""

from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLineEdit, QVBoxLayout

from app.core.surveys import ABSENT, Paper, Survey
from app.core.vietnamese import text_key
from app.sheet.compose import sheet_pages
from app.ui import printing
from app.ui.dialogs import OverlayDialog
from app.ui.forms import dialog_title
from app.ui.people import PeoplePicker
from app.ui.preview import SheetPreview
from app.ui.widgets import button, label

ALL, MISSING = "*", "?"


class PrintDialog(OverlayDialog):
    """Chọn in cho ai, xem trước phiếu của người đầu tiên, rồi in hoặc lưu PDF."""

    def __init__(self, parent, survey: Survey, papers: list[Paper], fresh: bool = False):
        super().__init__(parent, 900, padding=22)
        self.survey, self.papers = survey, papers
        self.setWindowTitle("In phiếu")
        columns = QHBoxLayout()
        columns.setSpacing(22)
        left = QVBoxLayout()
        left.setSpacing(8)
        dialog_title(
            left,
            "Đã tạo đợt, in phiếu nhé?" if fresh else "In phiếu",
            f"{survey.name}. Mỗi người một phiếu có sẵn tên, {survey.page_count} trang.",
        )
        left.addWidget(label("In cho", "label"))
        self.who = QComboBox()
        self.who.setAccessibleName("In cho")
        self.who.setMaxVisibleItems(14)
        self.who.addItem(f"Cả đợt ({len(papers)} người)", ALL)
        missing = sum(p.status == ABSENT for p in papers)
        if 0 < missing < len(papers):
            self.who.addItem(f"Người chưa thu phiếu ({missing} người)", MISSING)
        for unit in sorted({p.unit for p in papers}, key=text_key):
            count = sum(p.unit == unit for p in papers)
            self.who.addItem(f"{unit} ({count} người)", ("unit", unit))
        self.who.insertSeparator(self.who.count())
        for paper in papers:
            self.who.addItem(f"{paper.full_name}, {paper.place}", ("paper", paper.id))
        left.addWidget(self.who)
        self.duplex = QCheckBox("In hai mặt")
        self.duplex.setChecked(survey.page_count > 1)
        self.duplex.setToolTip("Chèn trang trắng khi cần, để phiếu mỗi người nằm riêng tờ")
        self.duplex.toggled.connect(self._refresh)
        left.addWidget(self.duplex)
        self.total = label("", "muted", wrap=True)
        left.addWidget(self.total)
        note = "Khi in, chọn khổ A4 và tỷ lệ 100% (Actual size), không chọn Fit to page."
        left.addWidget(label(note, "muted", wrap=True))
        left.addStretch()
        left.addWidget(button("In ngay", "printer", "primary", self.print_now))
        left.addWidget(button("Lưu thành PDF", "file-down", on_click=self.save_pdf))
        left.addWidget(button("Đóng", on_click=self.reject))
        columns.addLayout(left, 4)
        self.preview = SheetPreview()
        self.preview.setFixedHeight(min(600, parent.window().height() - 130))
        columns.addWidget(self.preview, 5)
        self.body.addLayout(columns)
        self.who.currentIndexChanged.connect(self._refresh)
        self._refresh()

    def chosen(self) -> list[Paper]:
        who = self.who.currentData()
        if who == ALL:
            return self.papers
        if who == MISSING:
            return [p for p in self.papers if p.status == ABSENT]
        kind, value = who
        return [p for p in self.papers if (p.unit if kind == "unit" else p.id) == value]

    def _refresh(self) -> None:
        papers = self.chosen()
        pages = self.survey.page_count
        sheets = -(-pages // 2) if self.duplex.isChecked() else pages
        self.total.setText(f"{len(papers)} phiếu, cần {len(papers) * sheets} tờ giấy A4.")
        self.preview.set_survey(self.survey, papers[0])

    def _pages(self):
        return sheet_pages(self.survey, self.chosen(), self.duplex.isChecked())

    def _name(self) -> str:
        who = self.who.currentData()
        one = self.chosen()[0].full_name if who[0] == "paper" else ""
        unit = who[1] if who[0] == "unit" else ""
        return " - ".join(v for v in ("Phiếu", self.survey.name, unit, one) if v)

    def print_now(self) -> None:
        if printing.print_pages(self, self._name(), self._pages):
            self.accept()

    def save_pdf(self) -> None:
        if printing.save_pdf(self, self._name(), self._pages):
            self.accept()


class AddPeopleDialog(OverlayDialog):
    """Thêm người vào đợt đã tạo."""

    def __init__(self, parent, survey: Survey, soldiers):
        super().__init__(parent, 620)
        self.setWindowTitle("Thêm người")
        dialog_title(
            self.body, "Thêm người vào đợt", f"{survey.name}. Phiếu đã in vẫn dùng bình thường."
        )
        self.picker = PeoplePicker()
        self.picker.setFixedHeight(min(380, parent.window().height() - 280))
        self.body.addWidget(self.picker)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Hủy", on_click=self.reject))
        self.add_button = button("Thêm", "user-plus", "primary", self.accept)
        row.addWidget(self.add_button)
        self.body.addLayout(row)
        self.picker.changed.connect(self._changed)
        self.picker.set_people(soldiers, checked=False)

    def _changed(self, count: int) -> None:
        self.add_button.setEnabled(count > 0)
        self.add_button.setText(f"Thêm {count} người" if count else "Thêm")


class RenameDialog(OverlayDialog):
    def __init__(self, parent, name: str):
        super().__init__(parent, 460)
        self.setWindowTitle("Đổi tên đợt")
        dialog_title(self.body, "Đổi tên đợt", "Phiếu đã in vẫn đọc được bình thường.")
        self.name = QLineEdit(name)
        self.name.setMaxLength(120)
        self.name.selectAll()
        self.body.addWidget(self.name)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("Hủy", on_click=self.reject))
        save = button("Lưu", "check", "primary", self.accept)
        save.setDefault(True)
        row.addWidget(save)
        self.body.addLayout(row)
        self.name.textChanged.connect(lambda t: save.setEnabled(bool(t.strip())))
        self.name.setFocus()
