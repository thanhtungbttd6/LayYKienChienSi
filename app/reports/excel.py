"""Xuất số liệu ra Excel: tổng hợp, từng câu, ý kiến viết tay và bảng trả lời từng người."""

from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.questions import GRID, SCALE
from app.core.statistics import Summary
from app.core.surveys import DONE, STATUSES, Paper, Survey

_FONT = "Times New Roman"
_EDGE = Border(*[Side(style="thin", color="B4BAC4")] * 4)
_HEAD = PatternFill("solid", fgColor="FBE39A")


def _safe(value):
    """Chữ bắt đầu bằng dấu = không được hiểu là công thức."""
    return f"'{value}" if isinstance(value, str) and value[:1] in "=+-@" else value


def _sheet(book: Workbook, name: str, title: str, columns, rows, widths, percents=()) -> None:
    sheet = book.create_sheet(name)
    sheet["A1"] = title
    sheet["A1"].font = Font(name=_FONT, size=14, bold=True)
    for index, (head, width) in enumerate(zip(columns, widths, strict=True), start=1):
        cell = sheet.cell(3, index, head)
        cell.font = Font(name=_FONT, size=12, bold=True)
        cell.fill, cell.border = _HEAD, _EDGE
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.column_dimensions[get_column_letter(index)].width = width
    for number, row in enumerate(rows, start=4):
        for index, value in enumerate(row, start=1):
            cell = sheet.cell(number, index, _safe(value))
            cell.font, cell.border = Font(name=_FONT, size=12), _EDGE
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if index in percents and value is not None:
                cell.number_format = "0.0%"
    sheet.freeze_panes = "A4"


def _answer_text(survey: Survey, paper: Paper, index: int) -> str:
    question, answer = survey.questions[index], paper.answers[index]
    parts = []
    for row, marks in enumerate(answer.marks):
        chosen = ", ".join(question.choices[i] for i in marks if i < len(question.choices))
        if question.kind == GRID:
            parts.append(f"{question.options[row]}: {chosen or 'bỏ trống'}")
        elif chosen:
            parts.append(chosen)
    if answer.text:
        parts.append(answer.text)
    return "\n".join(parts)


def write_excel(survey: Survey, summary: Summary, papers: Sequence[Paper], path: Path) -> None:
    book = Workbook()
    book.remove(book.active)
    title = f"{survey.name}, {survey.survey_date:%d/%m/%Y}"
    units = [
        (name, total, done, done / total if total else None, scale.rate, scale.average)
        for name, total, done, scale in summary.units
    ]
    units.append(
        (
            "Cộng",
            summary.total,
            summary.done,
            summary.rate,
            summary.scale.rate,
            summary.scale.average,
        )
    )
    _sheet(
        book,
        "Theo đơn vị",
        title,
        ("Đơn vị", "Số người", "Phiếu thu", "Tỷ lệ thu", "Tỷ lệ hài lòng", "Điểm TB (1-5)"),
        units,
        (26, 12, 12, 12, 16, 16),
        (4, 5),
    )
    for row in book["Theo đơn vị"].iter_rows(min_row=4, min_col=6, max_col=6):
        row[0].number_format = "0.0"
    _sheet(
        book,
        "Theo nhóm chế độ",
        title,
        ("Nhóm chế độ", *SCALE, "Tỷ lệ hài lòng"),
        [(name, *scale.counts, scale.rate) for name, scale in summary.topics],
        (30, 14, 14, 14, 14, 14, 16),
        (7,),
    )
    details = []
    for item in summary.questions:
        question = item.question
        for row, counts in enumerate(item.rows):
            content = question.content
            if question.kind == GRID:
                content += f"\n{question.options[row]}"
            answered = sum(counts) if question.scaled else item.answered
            for name, count in zip(question.choices, counts, strict=True):
                share = count / answered if answered else None
                details.append((item.index + 1, content, name, count, share))
    _sheet(
        book,
        "Từng câu",
        title,
        ("Câu", "Nội dung", "Phương án", "Số người", "Tỷ lệ"),
        details,
        (7, 60, 40, 11, 11),
        (5,),
    )
    opinions = [
        (item.index + 1, item.question.content, o.text, o.full_name, o.unit)
        for item in summary.questions
        for o in item.opinions
    ]
    _sheet(
        book,
        "Ý kiến",
        title,
        ("Câu", "Câu hỏi", "Ý kiến", "Họ và tên", "Đơn vị"),
        opinions,
        (7, 46, 60, 26, 18),
    )
    people = []
    for paper in papers:
        ready = paper.status == DONE
        answers = [
            _answer_text(survey, paper, i) if ready else "" for i in range(len(survey.questions))
        ]
        people.append(
            (paper.number, paper.full_name, paper.place, STATUSES[paper.status][0], *answers)
        )
    _sheet(
        book,
        "Từng người",
        title,
        (
            "Số phiếu",
            "Họ và tên",
            "Đơn vị",
            "Trạng thái",
            *(f"Câu {i}. {q.content}" for i, q in enumerate(survey.questions, start=1)),
        ),
        people,
        (9, 26, 24, 13, *[28] * len(survey.questions)),
    )
    book.save(path)
