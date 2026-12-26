"""Câu hỏi lấy ý kiến: các loại câu, kiểm tra và dạng lưu trữ."""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from app.core.vietnamese import normalize_text

SINGLE, MULTI, YESNO, RATING, GRID, TEXT = "single", "multi", "yesno", "rating", "grid", "text"
# loại: (tên, mô tả ngắn, icon)
KINDS = {
    SINGLE: ("Chọn một", "Chỉ đánh dấu một ô", "circle-dot"),
    MULTI: ("Chọn nhiều", "Đánh dấu nhiều ô", "list-checks"),
    YESNO: ("Có / Không", "Trả lời nhanh", "toggle-left"),
    RATING: ("Mức hài lòng", "Thang 5 bậc có khuôn mặt", "smile"),
    GRID: ("Bảng đánh giá", "Nhiều nội dung, cùng thang 5 bậc", "table-2"),
    TEXT: ("Ghi chép", "Viết tay ý kiến vào dòng kẻ", "pen-line"),
}
SCALE = ("Rất không hài lòng", "Không hài lòng", "Bình thường", "Hài lòng", "Rất hài lòng")
SATISFIED = (3, 4)  # chỉ số các bậc tính là hài lòng
OTHER = "Ý kiến khác"
OTHER_TOPIC = "Nội dung khác"

# Nhóm chế độ, quyền lợi: (tên, icon)
TOPICS = {
    "Ăn uống, nuôi dưỡng": "utensils",
    "Quân trang, vật dụng": "shirt",
    "Chỗ ở, điện nước": "house",
    "Quân y, sức khỏe": "heart-pulse",
    "Phụ cấp, tài chính": "wallet",
    "Nghỉ phép, thăm gặp": "calendar-check",
    "Huấn luyện, học tập": "dumbbell",
    "Văn hóa, tinh thần": "music",
    "Dân chủ, đoàn kết": "handshake",
    "Chính sách, việc làm": "briefcase",
    OTHER_TOPIC: "message-square-text",
}

MAX_CONTENT, MAX_OPTION, MAX_OPTIONS, MAX_LINES = 400, 160, 12, 12
MAX_QUESTIONS = 60


@dataclass(frozen=True)
class Question:
    """`options` là phương án, riêng câu `grid` là các nội dung cần đánh giá."""

    kind: str
    content: str
    options: tuple[str, ...] = ()
    topic: str = OTHER_TOPIC
    other: bool = False  # thêm ô "Ý kiến khác" kèm dòng để viết
    lines: int = 4  # số dòng kẻ của câu ghi chép

    @classmethod
    def clean(cls, kind, content, options=(), topic=OTHER_TOPIC, other=False, lines=4):
        options = tuple(t for t in map(normalize_text, options) if t)
        if kind in (RATING, TEXT):
            options = ()
        return cls(
            kind,
            normalize_text(content),
            options,
            topic if topic in TOPICS else OTHER_TOPIC,
            bool(other) and kind in (SINGLE, MULTI),
            max(1, min(MAX_LINES, int(lines))),
        )

    @classmethod
    def from_dict(cls, data: dict) -> "Question":
        return cls.clean(**data)

    def to_dict(self) -> dict:
        data = {"kind": self.kind, "content": self.content, "topic": self.topic}
        if self.options:
            data["options"] = list(self.options)
        if self.other:
            data["other"] = True
        if self.kind == TEXT:
            data["lines"] = self.lines
        return data

    @property
    def choices(self) -> tuple[str, ...]:
        """Nhãn của các ô trong một dòng, kể cả ô ý kiến khác."""
        if self.kind in (RATING, GRID):
            return SCALE
        return (*self.options, OTHER) if self.other else self.options

    @property
    def row_count(self) -> int:
        """Số dòng ô đánh dấu."""
        if self.kind == TEXT:
            return 0
        return len(self.options) if self.kind == GRID else 1

    @property
    def scaled(self) -> bool:
        return self.kind in (RATING, GRID)

    @property
    def writable(self) -> bool:
        """Có chỗ viết tay."""
        return self.kind == TEXT or self.other

    def errors(self) -> list[str]:
        result = []
        if not self.content:
            result.append("Chưa nhập nội dung câu hỏi")
        elif len(self.content) > MAX_CONTENT:
            result.append(f"Câu hỏi dài quá {MAX_CONTENT} ký tự")
        if self.kind in (SINGLE, MULTI, YESNO, GRID):
            least = 1 if self.kind == GRID else 2
            noun = "nội dung đánh giá" if self.kind == GRID else "phương án"
            if len(self.options) < least:
                result.append(f"Cần ít nhất {least} {noun}")
            if len(self.options) > MAX_OPTIONS:
                result.append(f"Nhiều nhất {MAX_OPTIONS} {noun}")
            if len({o.casefold() for o in self.options}) < len(self.options):
                result.append(f"Có {noun} bị trùng")
            if any(len(o) > MAX_OPTION for o in self.options):
                result.append(f"Mỗi {noun} không dài quá {MAX_OPTION} ký tự")
        return result

    def moved(self, topic: str) -> "Question":
        return replace(self, topic=topic)


@dataclass(frozen=True)
class Template:
    """Biểu mẫu. Biểu mẫu có sẵn mang id âm và không sửa trực tiếp được."""

    id: int
    name: str
    description: str
    icon: str
    questions: tuple[Question, ...]

    @property
    def builtin(self) -> bool:
        return self.id < 0


def to_dicts(questions: Iterable[Question]) -> list[dict]:
    return [q.to_dict() for q in questions]


def from_dicts(items: Iterable[dict]) -> tuple[Question, ...]:
    return tuple(Question.from_dict(item) for item in items)
