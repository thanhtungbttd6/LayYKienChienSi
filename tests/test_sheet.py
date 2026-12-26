"""In phiếu, chụp giả rồi đọc lại phải ra đúng câu trả lời."""

import numpy as np
import pytest

from app.core.marks import Answer
from app.core.questions import GRID, KINDS, TOPICS, Question
from app.core.surveys import parse_code
from app.data.template_repository import builtin_questions, builtin_templates
from app.demo import answer, photos
from app.sheet import compose as sc
from app.sheet.canvas import write_pdf
from app.sheet.reader import load_pages, read_answers, read_page


def shoot(survey, paper, page, answers, rng, angle, bend=1.5):
    sheet = photos.printed(survey, paper, page)
    photos.fill(sheet, survey.layout[page], answers, rng, photos.BLUE_PEN)
    return photos.photograph(sheet, rng, angle, bend)


@pytest.mark.parametrize("angle", [0, -6, 90, 180, 270])
def test_print_photograph_read(surveys, angle):
    survey = surveys.surveys()[0]
    paper = surveys.papers(survey.id)[3]
    rng = np.random.default_rng(int(angle) % 97)
    answers = [answer(q, rng, 0.6) for q in survey.questions]
    found = {}
    for page in range(survey.page_count):
        scan = read_page(shoot(survey, paper, page, answers, rng, angle))
        assert scan.code == (survey.uid, paper.number, page) and scan.page == page
        found |= read_answers(scan, survey.layout[page], survey.questions)
    assert sorted(found) == list(range(len(survey.questions)))
    assert [found[i][0].marks for i in sorted(found)] == [a.marks for a in answers]


def test_blank_sheet_asks_for_review(surveys):
    survey = surveys.surveys()[0]
    paper = surveys.papers(survey.id)[0]
    blank = [Answer.blank(q) for q in survey.questions]
    scan = read_page(shoot(survey, paper, 0, blank, np.random.default_rng(1), 3))
    for index, (found, reason) in read_answers(scan, survey.layout[0], survey.questions).items():
        assert found.empty
        assert reason == "" if survey.questions[index].kind == "text" else reason


def test_every_builtin_question_fits_a_page():
    for question in builtin_questions():
        (page,) = sc.compose([question])
        cells = [box[2:5] for box in sc.boxes(page)]
        expected = question.row_count * len(question.choices)
        assert len(cells) == len(set(cells)) == expected
    for template in builtin_templates():
        assert len(sc.compose(template.questions)) <= 2, template.name


def test_long_question_keeps_boxes_inside_the_page():
    question = Question(
        GRID,
        "Câu hỏi rất dài " * 20,
        tuple(f"Nội dung dài {i} " * 8 for i in range(6)),
        next(iter(TOPICS)),
    )
    for page in sc.compose([question] * 3):
        for x, y, *_ in sc.boxes(page):
            assert 10 < x < 200 and 10 < y < 280


def test_code_has_no_name(surveys):
    survey = surveys.surveys()[0]
    assert parse_code("https://example.com") is None
    assert len(KINDS) == 6 and survey.uid


def test_pdf_can_be_read_back(surveys, tmp_path):
    survey = surveys.surveys()[0]
    paper = surveys.papers(survey.id)[1]
    path = tmp_path / "phiếu.pdf"
    write_pdf(path, "Phiếu", [lambda c, n=n: sc.draw_page(c, survey, paper, n) for n in range(2)])
    codes = [read_page(image).code for image in load_pages(path)]
    assert codes == [(survey.uid, 2, 0), (survey.uid, 2, 1)]
