"""Quy tắc hiểu dấu trong ô và thống kê."""

import pytest

from app.core.marks import Answer, read_answer, read_row, toggle
from app.core.questions import GRID, MULTI, RATING, SINGLE, TEXT, Question
from app.core.statistics import summarize
from app.core.surveys import Paper

TOPIC = "Ăn uống, nuôi dưỡng"
ONE = Question(SINGLE, "Chọn một", ("A", "B", "C"), TOPIC)
MANY = Question(MULTI, "Chọn nhiều", ("A", "B", "C"), TOPIC)


@pytest.mark.parametrize(
    ("fills", "multiple", "marks", "doubt"),
    [
        ((0, 0.3, 0), False, (1,), False),
        ((0, 0, 0), False, (), True),  # bỏ trống
        ((0, 0.04, 0), False, (), True),  # quá mờ
        ((0.3, 0.04, 0), False, (0,), True),  # vết bẩn ở ô khác
        ((0.3, 0.3, 0), False, (0, 1), True),  # hai dấu
        ((0.95, 0.3, 0), False, (1,), True),  # tô kín để đổi
        ((0.95, 0, 0), False, (0,), True),
        ((0.3, 0.3, 0), True, (0, 1), False),
        ((0.95, 0.3, 0.3), True, (1, 2), True),
    ],
)
def test_read_row(fills, multiple, marks, doubt):
    chosen, reason = read_row(fills, multiple)
    assert chosen == marks and bool(reason) == doubt


def test_grid_reports_the_doubtful_row():
    grid = Question(GRID, "Đánh giá", ("Cơm", "Rau"), TOPIC)
    answer, reason = read_answer(grid, [(0, 0, 0, 0.3, 0), (0,) * 5], False)
    assert answer.marks == ((3,), ()) and reason == "dòng 2: bỏ trống"


def test_handwriting_is_never_dropped():
    _, reason = read_answer(Question(TEXT, "Ý kiến khác", (), TOPIC), [], True)
    assert "chữ viết tay" in reason


def test_toggle():
    blank = Answer.blank(ONE)
    first = toggle(ONE, blank, 0, 0)
    assert toggle(ONE, first, 0, 2).marks == ((2,),)
    assert toggle(ONE, first, 0, 0).marks == ((),)
    both = toggle(MANY, toggle(MANY, blank, 0, 2), 0, 0)
    assert both.marks == ((0, 2),)


def paper(number, unit, answers, confirmed=True):
    return Paper(
        number,
        1,
        number,
        None,
        f"Người {number}",
        "",
        unit,
        "",
        answers=tuple(answers),
        confirmed=confirmed,
        pages=(0,),
        page_count=1,
    )


def test_statistics():
    rating = Question(RATING, "Bữa ăn", (), TOPIC)
    note = Question(TEXT, "Ý kiến", (), TOPIC)
    papers = [
        paper(1, "Trung đội 1", [Answer(((4,),)), Answer((), "Thêm rau")]),
        paper(2, "Trung đội 1", [Answer(((3,),)), Answer()]),
        paper(3, "Trung đội 2", [Answer(((0,),)), Answer()]),
        paper(4, "Trung đội 2", [Answer(((),)), Answer()]),  # bỏ trống, không vào mẫu số
        paper(5, "Trung đội 2", [Answer(((4,),)), Answer()], confirmed=False),  # chưa duyệt
    ]
    s = summarize([rating, note], papers)
    assert (s.total, s.done, s.opinions) == (5, 4, 1)
    assert s.scale.counts == (1, 0, 0, 1, 1)
    assert s.scale.rate == pytest.approx(2 / 3) and s.scale.average == pytest.approx(10 / 3)
    assert [(name, total, done) for name, total, done, _ in s.units] == [
        ("Trung đội 1", 2, 2),
        ("Trung đội 2", 3, 2),
    ]
    assert summarize([rating, note], papers, "Trung đội 1").scale.rate == 1
    assert summarize([rating], []).scale.rate is None
