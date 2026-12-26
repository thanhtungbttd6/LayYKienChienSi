"""Đợt lấy ý kiến, phiếu của từng người và mã phiếu."""

import re
import secrets
from dataclasses import dataclass, field
from datetime import date

from app.core.marks import Answer
from app.core.questions import Question

ABSENT, PARTIAL, REVIEW, DONE = "absent", "partial", "review", "done"
# trạng thái: (tên, icon)
STATUSES = {
    ABSENT: ("Chưa thu", "clock"),
    PARTIAL: ("Thiếu trang", "copy"),
    REVIEW: ("Chờ duyệt", "triangle-alert"),
    DONE: ("Đã duyệt", "circle-check"),
}

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # bỏ các ký tự dễ nhầm
_CODE = re.compile(r"YK1-([A-Z0-9]{6})-(\d{1,5})-(\d{1,2})")


@dataclass(frozen=True)
class Survey:
    id: int
    uid: str
    name: str
    unit: str
    survey_date: date
    guide: str
    questions: tuple[Question, ...]
    layout: tuple  # bố cục từng trang, xem app/sheet/compose.py
    closed: bool = False
    total: int = 0
    done: int = 0
    waiting: int = 0

    @property
    def page_count(self) -> int:
        return len(self.layout)

    @property
    def finished(self) -> bool:
        return self.closed or (self.total > 0 and self.done == self.total)

    @property
    def rate(self) -> float:
        return self.done / self.total if self.total else 0.0


@dataclass(frozen=True)
class Paper:
    """Phiếu của một người và nội dung đã nhập, nếu có."""

    id: int
    survey_id: int
    number: int
    soldier_id: int | None
    full_name: str
    rank: str
    unit: str
    squad: str = ""
    answers: tuple[Answer, ...] = ()
    doubts: dict[int, str] = field(default_factory=dict)  # số thứ tự câu từ 0: lý do
    pages: tuple[int, ...] = ()  # các trang đã có ảnh
    confirmed: bool = False
    page_count: int = 1

    @property
    def status(self) -> str:
        if self.confirmed:
            return DONE
        if not self.answers:
            return ABSENT
        return REVIEW if len(self.pages) >= self.page_count else PARTIAL

    @property
    def place(self) -> str:
        return ", ".join(v for v in (self.squad, self.unit) if v)


@dataclass(frozen=True)
class Participant:
    soldier_id: int | None
    full_name: str
    rank: str
    unit: str
    squad: str


def new_uid() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(6))


def page_code(uid: str, number: int, page: int) -> str:
    """Nội dung mã QR ở mỗi trang, `page` tính từ 0."""
    return f"YK1-{uid}-{number}-{page + 1}"


def parse_code(text: str) -> tuple[str, int, int] | None:
    found = _CODE.fullmatch(text.strip())
    return (found[1], int(found[2]), int(found[3]) - 1) if found else None
