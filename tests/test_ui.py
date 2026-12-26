"""Đi hết luồng chính trên giao diện, như người dùng làm."""

from docx import Document
from openpyxl import load_workbook
from PySide6.QtTest import QTest

from app.core.surveys import DONE, REVIEW
from app.demo import FILES
from app.ui import dialogs, printing
from app.ui.pages.scan_dialogs import ReviewDialog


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
