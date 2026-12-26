"""Thống kê kết quả lấy ý kiến. Chỉ tính phiếu đã duyệt."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from app.core.questions import GRID, SATISFIED, SCALE, Question
from app.core.surveys import DONE, Paper
from app.core.vietnamese import text_key


@dataclass(frozen=True)
class Scale:
    """Số lượt chọn ở từng bậc hài lòng."""

    counts: tuple[int, ...] = (0,) * len(SCALE)

    @classmethod
    def of(cls, values: Iterable[int]) -> "Scale":
        counts = [0] * len(SCALE)
        for value in values:
            counts[value] += 1
        return cls(tuple(counts))

    def __add__(self, other: "Scale") -> "Scale":
        return Scale(tuple(a + b for a, b in zip(self.counts, other.counts, strict=True)))

    @property
    def total(self) -> int:
        return sum(self.counts)

    @property
    def rate(self) -> float | None:
        """Tỷ lệ hài lòng: bậc 4 và 5 trên tổng số lượt có trả lời."""
        if not self.total:
            return None
        return sum(self.counts[i] for i in SATISFIED) / self.total

    @property
    def average(self) -> float | None:
        if not self.total:
            return None
        return sum((i + 1) * count for i, count in enumerate(self.counts)) / self.total


@dataclass(frozen=True)
class Opinion:
    paper_id: int
    full_name: str
    unit: str
    text: str


@dataclass(frozen=True)
class QuestionStats:
    index: int
    question: Question
    answered: int  # số người có trả lời
    respondents: int
    rows: tuple[tuple[int, ...], ...]  # số lượt chọn từng ô, theo dòng
    opinions: tuple[Opinion, ...] = ()

    @property
    def scales(self) -> list[tuple[str, Scale]]:
        """Kết quả theo thang hài lòng: (nội dung, số lượt)."""
        if not self.question.scaled:
            return []
        names = self.question.options if self.question.kind == GRID else (self.question.content,)
        return [(name, Scale(row)) for name, row in zip(names, self.rows, strict=True)]

    @property
    def scale(self) -> Scale:
        return sum((s for _, s in self.scales), Scale())


@dataclass(frozen=True)
class Summary:
    total: int
    done: int
    questions: tuple[QuestionStats, ...]
    scale: Scale
    topics: tuple[tuple[str, Scale], ...]
    units: tuple[tuple[str, int, int, Scale], ...]  # (đơn vị, tổng số, đã thu, mức hài lòng)
    opinions: int = 0
    weakest: tuple[tuple[str, Scale], ...] = field(default=())  # nội dung ít hài lòng nhất

    @property
    def rate(self) -> float:
        return self.done / self.total if self.total else 0.0


def _choices(paper: Paper, index: int, row: int) -> tuple[int, ...]:
    if index < len(paper.answers) and row < len(paper.answers[index].marks):
        return paper.answers[index].marks[row]
    return ()


def short_name(content: str) -> str:
    """Rút câu hỏi về mức hài lòng thành tên nội dung, để ghi trong bảng và báo cáo."""
    text = content.strip().rstrip("?:. ")
    for start in ("Đồng chí hài lòng ở mức nào về ", "Đồng chí có hài lòng về "):
        text = text.removeprefix(start)
    return text[:1].upper() + text[1:]


def question_stats(index: int, question: Question, papers: Sequence[Paper]) -> QuestionStats:
    rows = [[0] * len(question.choices) for _ in range(question.row_count)]
    answered, opinions = 0, []
    for paper in papers:
        for number, row in enumerate(rows):
            for column in _choices(paper, index, number):
                if column < len(row):
                    row[column] += 1
        answer = paper.answers[index] if index < len(paper.answers) else None
        if answer and not answer.empty:
            answered += 1
            if answer.text:
                opinions.append(Opinion(paper.id, paper.full_name, paper.unit, answer.text))
    return QuestionStats(
        index, question, answered, len(papers), tuple(map(tuple, rows)), tuple(opinions)
    )


def _paper_scale(questions: Sequence[Question], papers: Iterable[Paper]) -> Scale:
    return Scale.of(
        value
        for paper in papers
        for index, question in enumerate(questions)
        if question.scaled
        for row in range(question.row_count)
        for value in _choices(paper, index, row)
    )


def summarize(questions: Sequence[Question], papers: Sequence[Paper], unit: str = "") -> Summary:
    """`unit` khác rỗng thì chỉ tính một đơn vị."""
    chosen = [p for p in papers if not unit or p.unit == unit]
    done = [p for p in chosen if p.status == DONE]
    stats = tuple(question_stats(i, q, done) for i, q in enumerate(questions))
    topics: dict[str, Scale] = {}
    items: list[tuple[str, Scale]] = []
    for item in stats:
        if item.question.scaled:
            topic = item.question.topic
            topics[topic] = topics.get(topic, Scale()) + item.scale
            items += [(name, scale) for name, scale in item.scales if scale.total]
    units = []
    for name in sorted({p.unit for p in chosen}, key=text_key):
        members = [p for p in chosen if p.unit == name]
        ready = [p for p in members if p.status == DONE]
        units.append((name, len(members), len(ready), _paper_scale(questions, ready)))
    return Summary(
        len(chosen),
        len(done),
        stats,
        _paper_scale(questions, done),
        tuple(sorted(topics.items(), key=lambda t: -(t[1].rate or 0))),
        tuple(units),
        sum(len(s.opinions) for s in stats),
        tuple(sorted(items, key=lambda t: (t[1].rate, t[1].average))[:5]),
    )


def percent(value: float | None, digits: int = 0) -> str:
    """Tỷ lệ kiểu Việt Nam: "87%", "87,5%"."""
    if value is None:
        return "–"
    return f"{100 * value:.{digits}f}%".replace(".", ",")


def decimal(value: float | None) -> str:
    return "–" if value is None else f"{value:.1f}".replace(".", ",")
