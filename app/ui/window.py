"""Cửa sổ chính: thanh trang bên trái và vùng nội dung."""

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, __version__
from app.data.database import Database
from app.data.roster_repository import RosterRepository
from app.data.survey_repository import SurveyRepository
from app.data.template_repository import TemplateRepository
from app.paths import ASSETS
from app.ui import dialogs, icons, sound, theme
from app.ui.pages.home import HomePage
from app.ui.pages.reports import ReportsPage
from app.ui.pages.scan import ScanPage
from app.ui.pages.settings import SettingsPage
from app.ui.pages.soldiers import SoldiersPage
from app.ui.pages.stats import StatsPage
from app.ui.pages.surveys import SurveysPage
from app.ui.pages.templates import TemplatesPage
from app.ui.widgets import label

# khóa: (tên, icon)
PAGES = {
    "home": ("Tổng quan", "layout-dashboard"),
    "soldiers": ("Chiến sĩ", "users"),
    "templates": ("Biểu mẫu", "file-pen-line"),
    "surveys": ("Đợt lấy ý kiến", "clipboard-list"),
    "scan": ("Nhập phiếu", "scan-line"),
    "stats": ("Thống kê", "chart-pie"),
    "reports": ("Báo cáo", "printer"),
    "settings": ("Cài đặt", "settings"),
}


class NavButton(QAbstractButton):
    HEIGHT = 46

    def __init__(self, text: str, icon: str):
        super().__init__()
        self.setText(text)
        self.setAccessibleName(text)
        self._icon = icon
        self._ring = False  # chỉ hiện viền khi chuyển bằng bàn phím
        self.badge = 0
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(self.HEIGHT)
        self.clicked.connect(lambda: sound.play("click"))

    def set_badge(self, value: int) -> None:
        self.badge = value
        self.update()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        keys = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        self._ring = event.reason() in keys

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._ring = False

    def enterEvent(self, event) -> None:
        self.update()

    def leaveEvent(self, event) -> None:
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        on = self.isChecked()
        painter.setPen(Qt.PenStyle.NoPen)
        if self.underMouse() and not on:
            painter.setBrush(QColor(theme.BACKGROUND))
            painter.drawRoundedRect(rect, 14, 14)
        if self._ring:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor(theme.SLATE))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 13, 13)
        color = theme.TEXT if on else theme.TEXT_MUTED
        icons.paint_icon(painter, self._icon, QRectF(16, rect.center().y() - 10, 20, 20), color)
        font = QFont(theme.FONT_FAMILY)
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold if on else QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(QColor(color))
        area = rect.adjusted(48, 0, -10, 0)
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter, self.text())
        if self.badge:
            text = str(self.badge)
            width = max(22, painter.fontMetrics().horizontalAdvance(text) + 12)
            pill = QRectF(rect.right() - width - 12, rect.center().y() - 11, width, 22)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.SLATE))
            painter.drawRoundedRect(pill, 11, 11)
            painter.setPen(QColor(theme.SURFACE))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)


class Sidebar(QFrame):
    """Mục đang mở có nền vàng, trượt từ mục cũ sang mục mới."""

    chosen = Signal(str)

    def __init__(self, demo: bool):
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(232)
        self._mark = -100.0
        self._slide = QPropertyAnimation(self, b"mark", self)
        self._slide.setDuration(260)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(11)
        top.addWidget(icons.Illustration("logo", QSize(46, 46)))
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("Lấy ý kiến", "heading"))
        names.addWidget(label("chiến sĩ đại đội", "muted"))
        top.addLayout(names, 1)
        layout.addLayout(top)
        layout.addSpacing(18)
        self.buttons: dict[str, NavButton] = {}
        for key, (text, icon) in PAGES.items():
            item = NavButton(text, icon)
            item.clicked.connect(lambda _=False, k=key: self.chosen.emit(k))
            self.buttons[key] = item
            layout.addWidget(item)
        layout.addStretch()
        self.art = icons.Illustration("badge", QSize(150, 96))
        layout.addWidget(self.art, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.demo_button = NavButton("Về dữ liệu của tôi" if demo else "Dữ liệu mẫu", "database")
        self.demo_button.setCheckable(False)
        self.demo_button.setToolTip("Ctrl+D")
        layout.addWidget(self.demo_button)
        note = label("Đang xem dữ liệu mẫu" if demo else f"Phiên bản {__version__}", "muted")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(note)

    def _get(self) -> float:
        return self._mark

    def _set(self, value: float) -> None:
        self._mark = value
        self.update()

    mark = Property(float, _get, _set)

    def select(self, key: str) -> None:
        for name, item in self.buttons.items():
            item.setChecked(name == key)
        target = float(self.buttons[key].y())
        self._slide.stop()
        if self._mark < 0 or not self.isVisible():
            self.mark = target
            return
        self._slide.setStartValue(self._mark)
        self._slide.setEndValue(target)
        self._slide.start()

    def _current(self) -> NavButton | None:
        return next((b for b in self.buttons.values() if b.isChecked()), None)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.art.setVisible(self.height() > 640)
        self.layout().activate()
        if current := self._current():
            self._slide.stop()
            self.mark = float(current.y())

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.ACCENT))
        rect = QRectF(14, self._mark + 1, self.width() - 28, NavButton.HEIGHT - 2)
        painter.drawRoundedRect(rect, 14, 14)


class MainWindow(QWidget):
    """`demo` là đang xem dữ liệu mẫu."""

    switch_data = Signal(bool, bool)  # (mở dữ liệu mẫu, tạo lại từ đầu)

    def __init__(self, database: Database, demo: bool = False):
        super().__init__()
        self.db = database
        self.demo = demo
        self.setObjectName("window")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ASSETS / "app.ico")))
        self.setMinimumSize(1040, 560)
        self.resize(1320, 780)
        sound.set_enabled(database.get_setting("sound", "1") == "1")

        self.roster = RosterRepository(database)
        self.templates_repo = TemplateRepository(database)
        self.surveys_repo = SurveyRepository(database)
        self.home = HomePage(database, self.roster, self.surveys_repo)
        self.soldiers = SoldiersPage(self.roster, self.surveys_repo)
        self.templates = TemplatesPage(self.templates_repo)
        self.surveys = SurveysPage(database, self.surveys_repo, self.templates_repo, self.roster)
        self.scan = ScanPage(self.surveys_repo)
        self.stats = StatsPage(self.surveys_repo)
        self.reports = ReportsPage(database, self.surveys_repo)
        self.settings = SettingsPage(database, lambda: self.scan.busy, demo)
        self.pages = {key: getattr(self, key) for key in PAGES}
        self.current = ""

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.sidebar = Sidebar(demo)
        self.sidebar.chosen.connect(self.open)
        self.sidebar.demo_button.clicked.connect(lambda: self._switch(not demo))
        layout.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        for page in self.pages.values():
            self.stack.addWidget(page)

        self.home.open_page.connect(self.open)
        self.home.open_survey.connect(lambda key, i: self.open(key, survey_id=i))
        self.home.create_survey.connect(self._create_survey)
        self.templates.use.connect(self._create_survey)
        self.surveys.open_page.connect(lambda key, i: self.open(key, survey_id=i))
        self.surveys.go.connect(self.open)
        self.scan.go.connect(self.open)
        self.scan.open_page.connect(lambda key, i: self.open(key, survey_id=i))
        self.scan.changed.connect(self.refresh_badge)
        self.stats.open_page.connect(lambda key, i: self.open(key, survey_id=i))
        self.settings.open_demo.connect(lambda fresh: self._switch(True, fresh))
        self.settings.restored.connect(self.refresh_badge)
        QShortcut(QKeySequence("Ctrl+D"), self, lambda: self._switch(not demo))
        for number, key in enumerate(PAGES, start=1):
            QShortcut(QKeySequence(f"Ctrl+{number}"), self, lambda k=key: self.open(k))
        self._closing = False
        self.open("home")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.sidebar.setFixedWidth(232 if self.width() >= 1280 else 204)

    def refresh_badge(self) -> None:
        """Số phiếu đang chờ duyệt, ghi cạnh mục Nhập phiếu."""
        waiting = sum(s.waiting for s in self.surveys_repo.surveys() if not s.closed)
        self.sidebar.buttons["scan"].set_badge(waiting)

    def open(self, key: str, **state) -> bool:
        """Mở trang. `state` là điều cần chọn sẵn, ví dụ đợt đang xem."""
        if not self._may_leave():
            self.sidebar.select(self.current)
            return False
        cover = None
        if self.isVisible() and key != self.current:
            cover = QLabel(self)
            cover.setPixmap(self.stack.grab())
            cover.setGeometry(self.stack.geometry())
            cover.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        page = self.pages[key]
        self.current = key
        page.reset(**state)
        self.stack.setCurrentWidget(page)
        page.on_show()
        self.sidebar.select(key)
        self.refresh_badge()
        if cover:
            self._fade(cover)
        return True

    @staticmethod
    def _fade(cover: QLabel) -> None:
        cover.show()
        effect = QGraphicsOpacityEffect(cover)
        cover.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", cover)
        fade.setDuration(180)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        fade.finished.connect(cover.deleteLater)
        fade.start()

    def _create_survey(self, template_id: int | None = None) -> None:
        if self.open("surveys"):
            self.surveys.create(template_id)

    def _switch(self, demo: bool, fresh: bool = False) -> None:
        if self.scan.busy:
            text = "Phần mềm đang đọc ảnh phiếu. Hãy đợi đọc xong rồi chuyển."
            dialogs.inform(self, "warning", "Chưa chuyển được", text)
        elif self._may_leave() and (not fresh or self._confirm_fresh()):
            self.switch_data.emit(demo, fresh)

    def _confirm_fresh(self) -> bool:
        text = "Mọi thay đổi bạn làm trên dữ liệu mẫu sẽ mất. Dữ liệu của bạn không bị ảnh hưởng."
        return dialogs.confirm(self, "warning", "Tạo lại dữ liệu mẫu?", text, "Tạo lại")

    def _may_leave(self) -> bool:
        """Trang đang mở có việc dở thì hỏi. Từ chối thì ở lại."""
        page = self.pages.get(self.current)
        return page.may_leave() if hasattr(page, "may_leave") else True

    def force_close(self) -> None:
        """Đóng mà không hỏi, dùng khi đã hỏi rồi."""
        self._closing = True
        self.close()

    def closeEvent(self, event) -> None:
        if not self._closing and not self._may_leave():
            event.ignore()
            return
        self.scan.wait_for_job()
        super().closeEvent(event)
