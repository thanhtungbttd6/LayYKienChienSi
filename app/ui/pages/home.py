"""Tổng quan: số liệu chung, đợt đang làm, mức hài lòng qua các đợt, việc cần làm tiếp."""

from datetime import date

from PySide6.QtCore import QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from app.core.statistics import percent, summarize
from app.core.surveys import Survey
from app.ui import icons, shadow, theme
from app.ui.charts import Ring, TrendChart, TrendPoint
from app.ui.widgets import (
    HoverCard,
    IconBadge,
    Panel,
    button,
    clear_layout,
    label,
    scroll,
)

_DAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật")


class Hero(QWidget):
    """Khung chào nền vàng nhạt có hình minh họa đung đưa nhẹ."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(236)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(44, 26, 32, 30)
        texts = QVBoxLayout()
        texts.setSpacing(4)
        texts.addStretch()
        self.day = label("", "group")
        self.hello = label("Lắng nghe từng chiến sĩ", "display")
        self.note = label("", "lead", wrap=True)
        self.note.setMaximumWidth(460)
        texts.addWidget(self.day)
        texts.addWidget(self.hello)
        texts.addWidget(self.note)
        texts.addSpacing(12)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(10)
        texts.addLayout(self.actions)
        texts.addStretch()
        layout.addLayout(texts, 1)
        self.art = icons.Illustration("hero", QSize(322, 184))
        layout.addWidget(self.art, alignment=Qt.AlignmentFlag.AlignVCenter)
        self._bob = QPropertyAnimation(self.art, b"lift", self)
        self._bob.setDuration(3600)
        self._bob.setKeyValueAt(0.0, 0.0)
        self._bob.setKeyValueAt(0.5, 1.0)
        self._bob.setKeyValueAt(1.0, 0.0)
        self._bob.setLoopCount(-1)

    def showEvent(self, event) -> None:
        self._bob.start()

    def hideEvent(self, event) -> None:
        self._bob.stop()

    def resizeEvent(self, event) -> None:
        self.art.setVisible(self.width() > 780)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(12, 12, -12, -16)
        shadow.paint(painter, rect, 22, 0.0)
        tint = QLinearGradient(rect.topLeft(), rect.bottomRight())
        tint.setColorAt(0, QColor(theme.SURFACE))
        tint.setColorAt(1, QColor(theme.ACCENT_SOFT))
        painter.setBrush(tint)
        painter.setPen(QColor(theme.ACCENT_LIGHT))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 22, 22)


class NumberCard(HoverCard):
    def __init__(self, title: str, icon: str, color=theme.ACCENT_DARK, back=theme.ACCENT_SOFT):
        super().__init__(title, padding=14)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(IconBadge(icon, 46, color, back))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.value = label("0", "number")
        self.note = label(title, "muted")
        texts.addWidget(self.value)
        texts.addWidget(self.note)
        row.addLayout(texts, 1)
        self.body.addLayout(row)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.seal()


class HomePage(QWidget):
    open_page = Signal(str)
    open_survey = Signal(str, int)
    create_survey = Signal()

    def __init__(self, database, roster, surveys):
        super().__init__()
        self.db, self.roster, self.repo = database, roster, surveys
        self._current: Survey | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(12, 6, 12, 8)
        body.setSpacing(0)
        self.hero = Hero()
        self.main_button = button("", "plus", "primary", self._main_action)
        self.hero.actions.addWidget(self.main_button)
        self.side_button = button(
            "Tạo đợt mới", "clipboard-list", on_click=lambda: self.create_survey.emit()
        )
        self.hero.actions.addWidget(self.side_button)
        self.hero.actions.addStretch()
        body.addWidget(self.hero)

        tiles = QHBoxLayout()
        tiles.setContentsMargins(0, 0, 0, 0)
        tiles.setSpacing(0)
        self.people = NumberCard("Chiến sĩ", "users")
        self.count = NumberCard("Đợt lấy ý kiến", "clipboard-list", theme.INFO, theme.INFO_SOFT)
        self.waiting = NumberCard(
            "Phiếu chờ duyệt", "triangle-alert", theme.WARNING, theme.WARNING_SOFT
        )
        self.happy = NumberCard("Hài lòng, đợt gần nhất", "smile", theme.MOSS, theme.MOSS_SOFT)
        for card, page in (
            (self.people, "soldiers"),
            (self.count, "surveys"),
            (self.waiting, "scan"),
            (self.happy, "stats"),
        ):
            card.clicked.connect(lambda _=False, p=page: self.open_page.emit(p))
            tiles.addWidget(card, 1)
        body.addLayout(tiles)

        columns = QHBoxLayout()
        columns.setSpacing(0)
        trend = Panel(padding=18)
        trend.body.addWidget(label("Mức hài lòng qua các đợt", "heading"))
        trend.body.addWidget(label("Tỷ lệ chọn Hài lòng và Rất hài lòng", "muted"))
        self.trend = TrendChart()
        self.trend.clicked.connect(lambda i: self.open_survey.emit("stats", i))
        trend.body.addWidget(self.trend, 1)
        columns.addWidget(trend, 5)
        progress = Panel(padding=18)
        progress.body.addWidget(label("Tiến độ thu phiếu", "heading"))
        self.list = QVBoxLayout()
        self.list.setSpacing(8)
        progress.body.addLayout(self.list)
        progress.body.addStretch()
        columns.addWidget(progress, 4)
        body.addLayout(columns, 1)
        self.area = scroll(content)
        outer.addWidget(self.area)

    def reset(self, **_) -> None:
        self.area.verticalScrollBar().setValue(0)

    def on_show(self) -> None:
        today = date.today()
        unit = self.db.get_setting("unit")
        day = f"{_DAYS[today.weekday()]}, {today:%d/%m/%Y}"
        self.hero.day.setText(f"{unit}  ·  {day}" if unit else day)
        surveys = self.repo.surveys()
        people = self.roster.count()
        self.people.value.setText(str(people))
        self.count.value.setText(str(len(surveys)))
        self.waiting.value.setText(str(sum(s.waiting for s in surveys if not s.closed)))
        points = []
        for survey in surveys[:8]:
            if survey.done:
                scale = summarize(survey.questions, self.repo.papers(survey.id)).scale
                points.append(
                    TrendPoint(survey.id, f"{survey.survey_date:%d/%m/%y}", survey.name, scale.rate)
                )
        self.happy.value.setText(percent(points[0].value) if points else "–")
        self.trend.set_points(points[::-1])
        self._show_progress(surveys)
        self._show_next(people, surveys)

    def _show_progress(self, surveys: list[Survey]) -> None:
        clear_layout(self.list)
        chosen = sorted(surveys, key=lambda s: s.finished)[:4]
        for survey in chosen:
            self.list.addWidget(self._progress_row(survey))
        if not chosen:
            self.list.addWidget(
                icons.Illustration("surveys", QSize(150, 120)),
                alignment=Qt.AlignmentFlag.AlignHCenter,
            )
            text = label("Chưa có đợt lấy ý kiến nào", "muted")
            self.list.addWidget(text, alignment=Qt.AlignmentFlag.AlignHCenter)

    def _progress_row(self, survey: Survey) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(12)
        ring = Ring(54, 6)
        ring.set_value(survey.rate, theme.MOSS if survey.finished else theme.ACCENT)
        layout.addWidget(ring)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        name = label(survey.name, "label")
        name.setMinimumWidth(1)
        name.setToolTip(survey.name)
        texts.addWidget(name)
        note = f"{survey.done}/{survey.total} phiếu"
        if survey.waiting:
            note += f", {survey.waiting} chờ duyệt"
        texts.addWidget(label(note, "muted"))
        layout.addLayout(texts, 1)
        page = "stats" if survey.finished else "scan"
        text = "Kết quả" if survey.finished else "Nhập phiếu"
        layout.addWidget(
            button(text, on_click=lambda: self.open_survey.emit(page, survey.id), kind="soft")
        )
        return row

    def _show_next(self, people: int, surveys: list[Survey]) -> None:
        """Nút chính luôn chỉ tới việc nên làm tiếp."""
        self._current = next((s for s in surveys if not s.finished), None)
        self.side_button.setVisible(bool(people) and self._current is not None)
        if not people:
            text = "Bắt đầu bằng việc nhập danh sách chiến sĩ của đại đội từ Excel."
            action = "Nhập danh sách chiến sĩ"
        elif self._current is None:
            text = "Tạo một đợt lấy ý kiến về chế độ, quyền lợi rồi in phiếu cho từng người."
            action = "Tạo đợt lấy ý kiến"
        else:
            survey = self._current
            text = f"{survey.name}: đã thu {survey.done} trên {survey.total} phiếu."
            if survey.waiting:
                text += f" Còn {survey.waiting} phiếu chờ duyệt."
            action = "Nhập phiếu"
        self.hero.note.setText(text)
        self.main_button.setText(action)

    def _main_action(self) -> None:
        if not self.roster.count():
            self.open_page.emit("soldiers")
        elif self._current is None:
            self.create_survey.emit()
        else:
            self.open_survey.emit("scan", self._current.id)
