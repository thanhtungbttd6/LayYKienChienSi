"""Đợt lấy ý kiến, sao lưu và phục hồi."""

import zipfile

import pytest

from app.core.marks import Answer
from app.core.surveys import DONE, REVIEW
from app.data.backup import restore_backup, save_backup
from app.data.database import Database
from app.data.survey_repository import SurveyRepository


def fill(repo, number=0, confirmed=True, text=""):
    survey = repo.surveys()[0]
    paper = repo.papers(survey.id)[number]
    answers = [Answer.blank(q) for q in survey.questions]
    answers[-1] = Answer((), text)
    repo.save(paper.id, answers, {}, (0, 1), confirmed, {0: b"anh-0", 1: b"anh-1"})
    return repo.paper(paper.id)


def test_only_confirmed_papers_are_done(surveys):
    assert fill(surveys, 0, False).status == REVIEW
    assert fill(surveys, 1, True).status == DONE
    survey = surveys.surveys()[0]
    assert (survey.total, survey.done, survey.waiting) == (12, 1, 1)


def test_survey_keeps_names_after_roster_changes(surveys, roster, database):
    before = [p.full_name for p in surveys.papers(1)]
    with database.transaction() as db:
        db.execute("UPDATE soldiers SET full_name = 'Tên khác'")
    assert [p.full_name for p in surveys.papers(1)] == before


@pytest.mark.parametrize("suffix", [".zip", ".db"])
def test_backup_and_restore(surveys, database, tmp_path, suffix):
    paper = fill(surveys, text="Thêm rau xanh")
    target = tmp_path / "sao luu.zip"
    assert save_backup(database, target) == 2
    if suffix == ".db":
        with zipfile.ZipFile(target) as archive:
            archive.extract("data.db", tmp_path / "x")
        target = tmp_path / "x" / "data.db"
    image = surveys.image_path(paper.id, 0)
    surveys.delete_survey(1)
    assert not image.exists() and not surveys.surveys()
    assert restore_backup(database, target)
    assert surveys.paper(paper.id).answers[-1].text == "Thêm rau xanh"
    assert image.exists() == (suffix == ".zip")
    assert list((tmp_path / "backups").glob("data-truoc-phuc-hoi-*.zip"))


def test_restore_refuses_bad_files_and_cancel(surveys, database, tmp_path):
    bad = tmp_path / "hong.zip"
    bad.write_bytes(b"khong phai zip")
    with pytest.raises(ValueError, match="không phải bản sao lưu"):
        restore_backup(database, bad)
    good = tmp_path / "tot.zip"
    save_backup(database, good)
    surveys.rename(1, "Tên mới")
    assert not restore_backup(database, good, lambda *_: False)
    assert surveys.surveys()[0].name == "Tên mới"


def test_reopen_database(surveys, database):
    fill(surveys, text="Còn nguyên")
    again = Database(database.path)
    assert SurveyRepository(again).surveys()[0].done == 1
    again.close()
