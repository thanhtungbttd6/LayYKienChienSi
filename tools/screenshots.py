"""Chụp các màn hình với dữ liệu giả để xem lại giao diện.

Chạy: python tools/screenshots.py THƯ_MỤC [rộng cao tỷ_lệ]
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
out = Path(sys.argv[1])
width, height, scale = (sys.argv[2:5] + ["1366", "728", "1"][len(sys.argv[2:5]) :])[:3]
os.environ["QT_SCALE_FACTOR"] = scale

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.data.database import Database  # noqa: E402
from app.demo import FILES, create_demo  # noqa: E402
from app.ui import dialogs, sound, theme  # noqa: E402
from app.ui.activation import ActivationWindow  # noqa: E402
from app.ui.pages.scan_dialogs import ReviewDialog  # noqa: E402
from app.ui.pages.soldier_dialogs import SoldierDialog, SubUnitsDialog  # noqa: E402
from app.ui.pages.survey_dialogs import AddPeopleDialog, PrintDialog  # noqa: E402
from app.ui.pages.template_dialogs import BankDialog, QuestionDialog  # noqa: E402
from app.ui.window import MainWindow  # noqa: E402

app = QApplication([])
theme.apply(app)
out.mkdir(parents=True, exist_ok=True)


def shot(name: str, overlay=None) -> None:
    QTest.qWait(450)
    image = window.grab()
    if overlay:
        painter = QPainter(image)
        overlay.render(painter, QPoint(0, 0), renderFlags=overlay.RenderFlag.DrawChildren)
        painter.end()
    image.save(str(out / f"{name}.png"))


def dialog_shot(name: str, dialog) -> None:
    dialog.show()
    shot(name, dialog)
    dialog.close()


def open_window(path: Path, demo: bool) -> tuple[Database, MainWindow]:
    database = Database(path)
    main = MainWindow(database, demo)
    sound.set_enabled(False)
    main.resize(int(width), int(height))
    main.show()
    return database, main


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    database, window = open_window(Path(folder) / "data.db", False)
    for number, key in enumerate(window.pages):
        window.open(key)
        shot(f"0{number}-trong-{key}")
    window.force_close()
    database.close()

    demo = Path(folder) / "mau"
    create_demo(demo)
    database, window = open_window(demo / "data.db", True)
    shot("10-tong-quan")
    page = window.soldiers
    window.open("soldiers")
    page.table.selectRow(2)
    shot("11-chien-si")
    dialog_shot("12-sua", SoldierDialog(page, page.repo, page._all, page.model.rows[0], None))
    dialog_shot("13-don-vi", SubUnitsDialog(page, page.repo))

    page = window.templates
    window.open("templates")
    shot("20-bieu-mau")
    template = page.repo.templates()[0]
    page.open_editor(template.id)
    shot("21-sua-bieu-mau")
    questions = template.questions
    dialog_shot("22-sua-cau", QuestionDialog(page, questions[1]))
    dialog_shot("23-cau-moi", QuestionDialog(page))
    dialog_shot("24-chon-cau", BankDialog(page, page.repo, set()))

    page = window.surveys
    window.open("surveys")
    shot("30-cac-dot")
    survey = page.repo.surveys()[0]
    dialog_shot("31-them-nguoi", AddPeopleDialog(page, survey, window.roster.soldiers()[:9]))
    dialog_shot("32-in-phieu", PrintDialog(page, survey, page.repo.papers(survey.id), True))
    page.create(template.id)
    shot("33-tao-dot")
    page._close_editor()

    page = window.scan
    window.open("scan", survey_id=survey.id)
    shot("40-nhap-phieu-trong")
    page._open = lambda papers: None  # không tự mở cửa sổ duyệt
    page.start(sorted((demo / FILES).rglob("*.jpg")))
    shot("41-dang-doc")
    while page.busy:
        QTest.qWait(50)
    shot("42-cho-duyet")
    papers = page.repo.papers(survey.id)
    for number in (0, 2, 4, 6):
        dialog = ReviewDialog(page, page.repo, page.repo.survey(survey.id), papers, number)
        dialog_shot(f"43-duyet-{number}", dialog)

    window.open("stats")
    for number in range(3):
        window.stats._show_view(number)
        shot(f"50-thong-ke-{number}")
    window.stats._show_view(0)
    window.stats.area.verticalScrollBar().setValue(10_000)
    shot("51-thong-ke-cuoi")
    window.open("reports")
    shot("60-bao-cao")
    window.open("settings")
    shot("70-cai-dat")
    dialog_shot(
        "80-hoi",
        dialogs.MessageDialog(window, "delete", "Xóa?", "Không khôi phục được.", "Xóa", "Hủy"),
    )
    dialogs.toast(window, "Đã lưu cài đặt")
    shot("81-thong-bao")
    window.force_close()
    database.close()

window = ActivationWindow("4C4C4544-0051-3510-8052-B4C04F4A3732", lambda key: False, print)
window.resize(int(width), int(height))
window.show()
shot("90-kich-hoat")
window.key.setPlainText("YK-ABCDE-FGHIJ")
window.activate()
shot("91-key-sai")
window.close()
