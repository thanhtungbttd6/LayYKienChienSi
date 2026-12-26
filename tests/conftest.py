import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from app.core.surveys import Participant
from app.data.database import Database
from app.data.roster_repository import RosterRepository
from app.data.survey_repository import SurveyRepository
from app.data.template_repository import builtin_templates
from app.demo import create_demo, people
from app.sheet import compose as sc
from app.ui import theme
from app.ui.window import MainWindow


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


@pytest.fixture
def database(app, tmp_path):
    database = Database(tmp_path / "data.db")
    yield database
    database.close()


@pytest.fixture
def roster(database):
    roster = RosterRepository(database)
    for number, unit in enumerate(roster.sub_units()):
        roster.add_many(unit.id, people(4, number))
    return roster


@pytest.fixture
def surveys(database, roster):
    """Một đợt dùng biểu mẫu tổng hợp hai trang, 12 người."""
    repo = SurveyRepository(database)
    questions = builtin_templates()[0].questions
    members = [
        Participant(s.id, s.full_name, s.rank, s.sub_unit_name, s.squad) for s in roster.soldiers()
    ]
    from datetime import date

    repo.create(
        "Đợt thử",
        "Đại đội giả",
        date(2026, 1, 2),
        "Lời dặn",
        questions,
        sc.compose(questions),
        members,
    )
    return repo


@pytest.fixture
def window(app, tmp_path):
    database = Database(tmp_path / "ui.db")
    window = MainWindow(database)
    window.resize(1366, 728)
    window.show()
    yield window
    window.force_close()
    database.close()


@pytest.fixture(scope="session")
def demo_folder(app, tmp_path_factory):
    folder = tmp_path_factory.mktemp("mau") / "du-lieu-mau"
    create_demo(folder)
    return folder


@pytest.fixture
def demo(app, demo_folder, tmp_path):
    """Cửa sổ mở trên bản chép của dữ liệu mẫu."""
    import shutil

    folder = tmp_path / "mau"
    shutil.copytree(demo_folder, folder)
    database = Database(folder / "data.db")
    window = MainWindow(database, demo=True)
    window.resize(1366, 728)
    window.show()
    window.folder = folder
    yield window
    window.force_close()
    database.close()
