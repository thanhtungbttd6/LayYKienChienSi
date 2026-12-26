"""Xuất báo cáo ra Word, Times New Roman, khổ A4 theo thể thức văn bản hành chính."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.reports.model import Bars, Heading, Paragraph, Report, Table

FONT = "Times New Roman"
SIZE = 14
CENTER, LEFT = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT
JUSTIFY = WD_ALIGN_PARAGRAPH.JUSTIFY
WIDTH = 16.5  # cm, bề rộng phần chữ


def _write(paragraph, text: str, size=SIZE, bold=False, italic=False, underline=False) -> None:
    run = paragraph.add_run(text)
    run.font.name, run.font.size = FONT, Pt(size)
    run.bold, run.italic, run.underline = bold, italic, underline
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)


def _paragraph(holder, text="", align=CENTER, before=0, after=0, indent=0.0, first=False, **style):
    """`first`: dùng đoạn trống có sẵn của ô bảng."""
    paragraph = holder.paragraphs[0] if first else holder.add_paragraph()
    paragraph.alignment = align
    form = paragraph.paragraph_format
    form.space_before, form.space_after, form.line_spacing = Pt(before), Pt(after), 1.08
    if indent:
        form.first_line_indent = Cm(indent)
    _write(paragraph, text, **style)
    return paragraph


def _shade(cell, color: str) -> None:
    shade = OxmlElement("w:shd")
    for name, value in (("val", "clear"), ("color", "auto"), ("fill", color)):
        shade.set(qn(f"w:{name}"), value)
    cell._tc.get_or_add_tcPr().append(shade)


def _gap(cell) -> None:
    """Viền trắng dày trên dưới, để các thanh biểu đồ tách nhau."""
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "bottom"):
        line = OxmlElement(f"w:{side}")
        for name, value in (("val", "single"), ("sz", "36"), ("space", "0"), ("color", "FFFFFF")):
            line.set(qn(f"w:{name}"), value)
        borders.append(line)
    cell._tc.get_or_add_tcPr().insert_element_before(borders, "w:shd", "w:vAlign")


def _set_widths(table, widths) -> None:
    table.autofit = False
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Cm(width)  # LibreOffice và WPS chỉ đọc bề rộng này
    for row in table.rows:
        for cell, width in zip(row.cells, widths, strict=True):
            cell.width = Cm(width)


def _mark_row(row, name: str) -> None:
    mark = OxmlElement(f"w:{name}")
    mark.set(qn("w:val"), "true")
    row._tr.get_or_add_trPr().append(mark)


def _table(doc, block: Table) -> None:
    rows = [*block.rows, *([block.total] if block.total else [])]
    table = doc.add_table(rows=1 + len(rows), cols=len(block.columns))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    total = sum(block.widths)
    _set_widths(table, [WIDTH * w / total for w in block.widths])
    _mark_row(table.rows[0], "tblHeader")
    for number, values in enumerate((block.columns, *rows)):
        bold = number == 0 or (bool(block.total) and number == len(rows))
        _mark_row(table.rows[number], "cantSplit")
        for index, value in enumerate(values):
            cell = table.cell(number, index)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            side = LEFT if index in block.left and number else CENTER
            text = _paragraph(cell, value, side, 1, 1, first=True, size=12, bold=bold)
            # Bảng ngắn thì giữ trọn trên một trang.
            text.paragraph_format.keep_with_next = number < len(rows) <= 14
            if number == 0:
                _shade(cell, "EDEFF2")
    _paragraph(doc, "", after=0, size=6)


def _bars(doc, block: Bars) -> None:
    """Thanh ngang ghép từ các ô bảng tô màu, sửa được ngay trong Word."""
    steps = 25
    table = doc.add_table(rows=len(block.rows), cols=steps + 2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_widths(table, [5.5, *[9.0 / steps] * steps, 2.0])
    for row, (name, value) in zip(table.rows, block.rows, strict=True):
        cells = row.cells
        filled = max(1, min(steps, round(value * steps)))
        _paragraph(cells[0], name, LEFT, 2, 2, first=True, size=12)
        bar = cells[1].merge(cells[filled]) if filled > 1 else cells[1]
        _shade(bar, "E9B93A")
        _gap(bar)
        if filled < steps:
            rest = cells[filled + 1].merge(cells[steps]) if filled + 1 < steps else cells[steps]
            _shade(rest, "EEF0F3")
            _gap(rest)
        text = f"{100 * value:.1f}%".replace(".", ",")
        _paragraph(cells[-1], text, LEFT, 2, 2, first=True, size=12, bold=True)
        cells[-1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    _paragraph(doc, "", size=6)


def _head(doc, report: Report) -> None:
    o = report.options
    table = doc.add_table(rows=1, cols=2)
    _set_widths(table, [6.0, 10.5])
    left, right = table.rows[0].cells
    _paragraph(left, o.superior.upper(), first=True, size=12)
    _paragraph(left, o.unit.upper(), size=12, bold=True, underline=True)
    _paragraph(left, "Số:        /BC", before=4, size=12)
    _paragraph(right, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", first=True, size=12, bold=True)
    _paragraph(right, "Độc lập - Tự do - Hạnh phúc", size=13, bold=True, underline=True)
    _paragraph(right, report.date_line, before=4, size=13, italic=True)
    _paragraph(doc, report.title, before=16, bold=True)
    for line in report.subtitle.split("\n"):
        _paragraph(doc, line, bold=True)
    _paragraph(doc, "", size=6)


def write_word(report: Report, path: Path) -> None:
    doc = Document()
    doc.styles["Normal"].font.name = FONT
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    section.top_margin = section.bottom_margin = Cm(2)
    _head(doc, report)
    for block in report.blocks:
        if isinstance(block, Heading):
            title = _paragraph(doc, block.text, LEFT, 8, 2, bold=True)
            title.paragraph_format.keep_with_next = True
        elif isinstance(block, Paragraph):
            if block.italic:
                line = _paragraph(doc, block.text, JUSTIFY, 4, 3, bold=True, italic=True)
                line.paragraph_format.keep_with_next = True
            else:
                text = f"- {block.text}" if block.bullet else block.text
                _paragraph(doc, text, JUSTIFY, 2, 2, indent=1)
        elif isinstance(block, Table):
            _table(doc, block)
        elif isinstance(block, Bars):
            _bars(doc, block)
    o = report.options
    sign = doc.add_table(rows=1, cols=2)
    _set_widths(sign, [7.5, 9.0])
    _mark_row(sign.rows[0], "cantSplit")
    left, right = sign.rows[0].cells
    _paragraph(left, "Nơi nhận:", LEFT, first=True, size=12, bold=True, italic=True)
    for line in report.receivers:
        _paragraph(left, line, LEFT, size=11)
    _paragraph(right, o.signer_title.upper(), first=True, bold=True)
    for _ in range(4):
        _paragraph(right)
    _paragraph(right, o.signer, bold=True)
    doc.save(path)
