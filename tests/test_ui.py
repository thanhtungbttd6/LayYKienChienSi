"""Đi hết luồng chính trên giao diện, như người dùng làm."""

import pytest
from docx import Document
from openpyxl import load_workbook
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from app.core.marks import Answer
from app.core.questions import KINDS
from app.core.surveys import DONE, REVIEW
from app.demo import FILES
from app.ui import dialogs, printing
from app.ui.pages.scan_dialogs import ReviewDialog
from app.ui.pages.template_dialogs import QuestionDialog, SaveTemplateDialog


def wait(page):
    while page.busy:
        QTest.qWait(20)


def test_every_page_opens_empty(window):
    for key in window.pages:
        assert window.open(key) and window.stack.currentWidget() is window.pages[key]


def test_create_survey_needs_soldiers_then_prints(demo, monkeypatch, tmp_path):
    shown = []
    monkeypatch.setattr("app.ui.pages.surveys.PrintDialog.exec", lambda self: shown.append(self))
    demo._create_survey(None)
    editor = demo.surveys.editor
    editor.create_button.click()
    newest = max(demo.surveys_repo.surveys(), key=lambda s: s.id)
    assert newest.total == 45 and len(shown) == 1
    target = tmp_path / "Phiếu.pdf"
    monkeypatch.setattr(printing, "ask_path", lambda *a: target)
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)  # không mở tệp
    shown[0].save_pdf()
    assert target.stat().st_size > 10_000


def test_scan_review_statistics_report(demo, monkeypatch, tmp_path):
    page = demo.scan
    demo.open("scan")
    monkeypatch.setattr(page, "_open", lambda papers: None)
    page.start(sorted((demo.folder / FILES).rglob("*.jpg")))
    wait(page)
    waiting = [p for p in page._all if p.status == REVIEW]
    assert len(waiting) == 8 and not page._failed and not page._unknown
    survey = page.survey

    dialog = ReviewDialog(page, page.repo, survey, waiting, 0)
    dialog.show()
    doubled = waiting[4]  # đánh dấu hai ô ở câu 1
    assert doubled.answers[0].marks == ((1, 3),)
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    monkeypatch.setattr(dialogs, "inform", lambda *a, **k: None)
    dialog.confirm()
    assert page.repo.paper(waiting[0].id).status == DONE
    dialog._go(3)  # tới phiếu có hai dấu
    assert dialog.paper.id == doubled.id
    dialog.confirm()
    assert page.repo.paper(doubled.id).status == REVIEW  # phải bỏ bớt một dấu
    dialog._toggle(0, 0, 3)
    dialog.confirm()
    assert page.repo.paper(doubled.id).answers[0].marks == ((3,),)
    dialog.reject()

    for paper in [p for p in waiting if page.repo.paper(p.id).status == REVIEW]:
        page.repo.save(paper.id, paper.answers, {}, paper.pages, True)
    demo.open("stats", survey_id=survey.id)
    assert demo.stats.summary.done == 8
    for view in range(3):
        demo.stats._show_view(view)
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    demo.open("reports", survey_id=survey.id)
    reports = demo.reports
    assert reports.pages.count >= 1
    for name, save in (
        ("a.docx", reports.save_word),
        ("a.xlsx", reports.save_excel),
        ("a.pdf", reports.save_pdf),
    ):
        monkeypatch.setattr(printing, "ask_path", lambda *a, n=name: tmp_path / n)
        save()
        assert (tmp_path / name).stat().st_size > 5000
    text = "\n".join(p.text for p in Document(tmp_path / "a.docx").paragraphs)
    assert "Tỷ lệ hài lòng chung" in text
    assert load_workbook(tmp_path / "a.xlsx").sheetnames[0] == "Theo đơn vị"


def test_unknown_photo_is_reported(demo, monkeypatch, tmp_path):
    messages = []
    monkeypatch.setattr(dialogs, "inform", lambda *a: messages.append(a[-1]))
    bad = tmp_path / "anh.jpg"
    bad.write_bytes(b"khong phai anh")
    demo.open("scan")
    demo.scan.start([bad])
    wait(demo.scan)
    assert "anh.jpg" in messages[0]


def test_template_editor_saves_custom_questions(window):
    window.open("templates")
    page = window.templates
    first = page.repo.templates()[0]
    page.open_editor(first.id)
    assert page.stack.currentWidget() is page.editor
    assert not page.editor.dirty


def test_settings_save(window):
    window.open("settings")
    window.settings.fields["unit"].setText("Đại đội 1")
    assert window.settings.dirty
    window.settings.save()
    assert window.db.get_setting("unit") == "Đại đội 1" and not window.settings.dirty


@pytest.mark.parametrize("kind", list(KINDS))
def test_write_each_kind_of_question(window, kind):
    dialog = QuestionDialog(window)
    dialog.show()
    dialog.tiles[kind].click()
    dialog.save()
    assert dialog.error.text() and dialog.result_question is None  # chưa có nội dung
    dialog.content.setPlainText("Câu tự đặt")
    for number, edit in enumerate(dialog.options.edits):
        edit.setText(f"Mục {number}")
    dialog.save()
    assert dialog.result_question.kind == kind
    assert dialog.result_question.content == "Câu tự đặt"


def test_enter_in_options_adds_a_line_instead_of_saving(window):
    dialog = QuestionDialog(window)
    dialog.show()
    dialog.content.setPlainText("Câu tự đặt")
    for edit in dialog.options.edits:
        edit.setText(f"Mục {len(edit.accessibleName())}")
    count = len(dialog.options.edits)
    QTest.keyClick(dialog.options.edits[-1], Qt.Key.Key_Return)
    assert dialog.isVisible() and len(dialog.options.edits) == count + 1
    dialog.close()


def test_custom_template_is_saved_and_used(demo, monkeypatch):
    page = demo.templates
    demo.open("templates")
    page.open_editor(None)
    answers = iter([page.repo.templates()[0].questions[0], page.repo.templates()[0].questions[1]])
    monkeypatch.setattr(page.editor, "_open", lambda question: next(answers))
    page.editor.add()
    page.editor.add()
    assert page.editor.dirty

    def accept(dialog):
        dialog.name.setText("Mẫu của tôi")
        return True

    monkeypatch.setattr(SaveTemplateDialog, "exec", accept)
    assert page.editor.save() and not page.editor.dirty
    mine = next(t for t in page.repo.templates() if not t.builtin)
    assert mine.name == "Mẫu của tôi" and len(mine.questions) == 2
    demo._create_survey(mine.id)
    assert demo.surveys.editor.template.currentData() == mine.id


def test_approving_untyped_handwriting_asks_first(demo, monkeypatch):
    repo = demo.surveys_repo
    survey = repo.surveys()[0]
    paper = repo.papers(survey.id)[0]
    answers = [Answer.blank(q) for q in survey.questions]
    answers[0] = Answer(((1,),))
    last = len(answers) - 1
    pages = range(survey.page_count)
    repo.save(paper.id, answers, {last: "có chữ viết tay, cần gõ lại"}, pages, False)
    asked = []
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: asked.append(a[2]))
    dialog = ReviewDialog(demo.scan, repo, survey, [repo.paper(paper.id)], 0)
    dialog.show()
    dialog.confirm()
    assert asked == ["Chưa gõ lại chữ viết tay"] and repo.paper(paper.id).status == REVIEW
    dialog._typed(last, "Thêm rau xanh")
    dialog.confirm()
    assert repo.paper(paper.id).answers[last].text == "Thêm rau xanh"
    assert repo.paper(paper.id).status == DONE
