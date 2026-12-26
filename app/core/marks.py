"""Hiểu các ô đánh dấu đọc từ ảnh và lưu câu trả lời.

Chiến sĩ đánh dấu X hoặc ✓. Muốn đổi thì tô kín ô cũ rồi đánh dấu ô khác.
Trường hợp không chắc luôn kèm lý do để cán bộ xem lại.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.questions import MULTI, Question

# Tỷ lệ diện tích trong ô có mực.
MARKED = 0.07  # từ mức này là có đánh dấu
FAINT = 0.025  # từ mức này đến MARKED là lưng chừng, có thể chỉ là vết bẩn
SOLID = 0.72  # từ mức này là tô kín
HANDWRITING = "chữ viết tay"


@dataclass(frozen=True)
class Answer:
    """`marks`: mỗi dòng ô là bộ chỉ số các ô đã chọn. `text`: chữ cán bộ gõ lại."""

    marks: tuple[tuple[int, ...], ...] = ()
    text: str = ""

    @classmethod
    def blank(cls, question: Question) -> "Answer":
        return cls(((),) * question.row_count)

    @classmethod
    def from_data(cls, data: list) -> "Answer":
        return cls(tuple(tuple(row) for row in data[0]), data[1])

    def to_data(self) -> list:
        return [[list(row) for row in self.marks], self.text]

    @property
    def empty(self) -> bool:
        return not any(self.marks) and not self.text


def toggle(question: Question, answer: Answer, row: int, column: int) -> Answer:
    """Bấm vào một ô: câu chọn nhiều thì thêm bớt, câu khác thì thay hoặc bỏ."""
    marks = list(answer.marks)
    old = marks[row]
    if question.kind == MULTI:
        marks[row] = tuple(sorted(set(old) ^ {column}))
    else:
        marks[row] = () if old == (column,) else (column,)
    return Answer(tuple(marks), answer.text)


def read_row(fills: Sequence[float], multiple: bool) -> tuple[tuple[int, ...], str]:
    """Đổi độ đen của các ô trên một dòng thành lựa chọn, kèm lý do cần xem lại nếu có."""
    marked = [i for i, value in enumerate(fills) if value >= MARKED]
    solid = [i for i in marked if fills[i] >= SOLID]
    crossed = [i for i in marked if fills[i] < SOLID]
    faint = any(FAINT <= value < MARKED for value in fills)
    if not marked:
        return (), "dấu quá mờ" if faint else "bỏ trống"
    reason = "còn vết mờ ở ô khác" if faint else ""
    if solid and crossed:
        marked, reason = crossed, "có ô tô kín, hiểu là đã đổi lựa chọn"
    elif solid and (len(fills) > 1 or multiple):
        reason = "ô bị tô kín, hãy kiểm tra có phải ô đã hủy"
    if not multiple and len(marked) > 1:
        return tuple(marked), "đánh dấu nhiều ô"
    return tuple(marked), reason


def read_answer(
    question: Question, fills: Sequence[Sequence[float]], written: bool
) -> tuple[Answer, str]:
    """Câu trả lời đọc từ ảnh và lý do cần xem lại, rỗng nếu rõ ràng."""
    marks, reasons = [], []
    for number, row in enumerate(fills, start=1):
        chosen, reason = read_row(row, question.kind == MULTI)
        marks.append(chosen)
        if reason:
            reasons.append(f"dòng {number}: {reason}" if len(fills) > 1 else reason)
    if question.writable and written:
        reasons.append(f"có {HANDWRITING}, cần gõ lại")
    if question.other and marks and len(question.choices) - 1 in marks[0] and not written:
        reasons.append("chọn ý kiến khác nhưng không thấy chữ viết")
    return Answer(tuple(marks)), "; ".join(reasons)
