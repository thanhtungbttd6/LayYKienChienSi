"""Biểu đồ tự vẽ bằng QPainter. Rê chuột vào từng phần để xem số liệu đầy đủ."""

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from app.core.questions import SCALE
from app.core.statistics import Scale, decimal, percent
from app.ui import theme
from app.ui.table import paint_text

GAP = 2  # khoảng trống giữa hai phần liền nhau
RIGHT = Qt.AlignmentFlag.AlignRight
CENTER = Qt.AlignmentFlag.AlignHCenter


class Chart(QWidget):
    """Khung chung: lớn dần khi hiện ra, rê chuột để xem số, vùng bấm được."""

    clicked = Signal(int)

    def __init__(self, name: str):
        super().__init__()
        self.setAccessibleName(name)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hits: list[tuple[QRectF, str, int | None]] = []
        self._shown = ""
        self._grow = 1.0
        self._animation = QPropertyAnimation(self, b"grow", self)
        self._animation.setDuration(520)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_grow(self) -> float:
        return self._grow

    def _set_grow(self, value: float) -> None:
        self._grow = value
        self.update()

    grow = Property(float, _get_grow, _set_grow)

    def animate(self) -> None:
        self._animation.stop()
        self._animation.start()

    def showEvent(self, event) -> None:
        self.animate()
        super().showEvent(event)

    def bold(self, size: int = 14) -> QFont:
        font = QFont(theme.FONT_FAMILY)
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    def draw(self, painter: QPainter) -> None:
        raise NotImplementedError

    def paintEvent(self, event) -> None:
        self._hits.clear()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self.font())
        self.draw(painter)

    def _hit(self, position) -> tuple[str, int | None]:
        return next((hit[1:] for hit in self._hits if hit[0].contains(position)), ("", None))

    def mouseMoveEvent(self, event) -> None:
        text, key = self._hit(event.position())
        shape = Qt.CursorShape.ArrowCursor if key is None else Qt.CursorShape.PointingHandCursor
        self.setCursor(shape)
        if text != self._shown:
            self._shown = text
            QToolTip.showText(event.globalPosition().toPoint(), text, self)

    def leaveEvent(self, event) -> None:
        self._shown = ""
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        key = self._hit(event.position())[1]
        if key is not None and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(key)

    @staticmethod
    def fill(painter: QPainter, rect: QRectF, color: str, radius: float = 4) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(rect, radius, radius)


class Ring(QWidget):
    """Vòng tròn tỷ lệ, số ghi ở giữa."""

    def __init__(self, size: int = 64, width: int = 8):
        super().__init__()
        self.setFixedSize(size, size)
        self._width = width
        self._value: float | None = 0.0
        self._color = theme.ACCENT
        self._shown = 0.0
        self._animation = QPropertyAnimation(self, b"shown", self)
        self._animation.setDuration(600)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get(self) -> float:
        return self._shown

    def _set(self, value: float) -> None:
        self._shown = value
        self.update()

    shown = Property(float, _get, _set)

    def set_value(self, value: float | None, color: str = theme.ACCENT) -> None:
        self._value, self._color = value, color
        self._animation.stop()
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(value or 0.0)
        self._animation.start()
        self.setAccessibleName(percent(value))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        half = self._width / 2 + 1
        rect = QRectF(self.rect()).adjusted(half, half, -half, -half)
        pen = QPen(QColor(theme.CHART_TRACK), self._width)
        painter.setPen(pen)
        painter.drawEllipse(rect)
        if self._shown > 0:
            pen.setColor(QColor(self._color))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, 90 * 16, round(-360 * 16 * min(1.0, self._shown)))
        font = QFont(theme.FONT_FAMILY)
        font.setPixelSize(max(12, round(self.width() * 0.22)))
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(theme.TEXT))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, percent(self._value))


class ScaleLegend(Chart):
    """Chú thích màu của năm bậc hài lòng."""

    def __init__(self):
        super().__init__("Chú thích thang hài lòng")
        self.setFixedHeight(24)

    def draw(self, painter: QPainter) -> None:
        left = 0
        for color, name in zip(theme.CHART_SCALE, SCALE, strict=True):
            self.fill(painter, QRectF(left, 7, 11, 11), color, 3)
            painter.setPen(QColor(theme.TEXT_MUTED))
            width = painter.fontMetrics().horizontalAdvance(name) + 2
            paint_text(painter, QRect(left + 17, 0, width, 24), name)
            left += width + 34


class ScaleChart(Chart):
    """Mỗi dòng một nội dung: thanh chia theo 5 bậc hài lòng, cuối dòng là tỷ lệ hài lòng."""

    def __init__(self, name: str, row: int = 42):
        super().__init__(name)
        self.row = row
        self.rows: list[tuple[str, Scale]] = []

    def set_rows(self, rows: Sequence[tuple[str, Scale]]) -> None:
        self.rows = list(rows)
        self.setFixedHeight(max(1, len(self.rows)) * self.row)
        self.setAccessibleDescription(
            ", ".join(f"{name}: hài lòng {percent(scale.rate)}" for name, scale in self.rows)
        )
        self.animate()

    def draw(self, painter: QPainter) -> None:
        metrics = painter.fontMetrics()
        widest = max((metrics.horizontalAdvance(name) for name, _ in self.rows), default=0)
        name_width = min(widest + 18, self.width() * 4 // 10)
        value_width = 64
        for index, (name, scale) in enumerate(self.rows):
            top = index * self.row
            painter.setFont(self.font())
            painter.setPen(QColor(theme.TEXT))
            if name:
                area = QRect(0, top, name_width - 14, self.row)
                paint_text(painter, area, name)
                self._hits.append((QRectF(area), name, None))
            bar = QRectF(name_width, top + self.row / 2 - 9, 0, 18)
            bar.setRight(self.width() - value_width)
            self._bar(painter, bar, name, scale)
            painter.setPen(QColor(theme.TEXT))
            painter.setFont(self.bold())
            area = QRect(self.width() - value_width, top, value_width, self.row)
            paint_text(painter, area, percent(scale.rate), RIGHT)
            text = f"Hài lòng {percent(scale.rate, 1)}\nTrung bình {decimal(scale.average)} trên 5"
            self._hits.append((QRectF(area), text, None))

    def _bar(self, painter: QPainter, bar: QRectF, name: str, scale: Scale) -> None:
        self.fill(painter, bar, theme.CHART_TRACK)
        if not scale.total:
            painter.setPen(QColor(theme.TEXT_MUTED))
            paint_text(painter, bar.toRect().adjusted(10, 0, 0, 0), "Chưa có kết quả")
            return
        parts = [(i, n) for i, n in enumerate(scale.counts) if n]
        room = bar.width() * self._grow - GAP * (len(parts) - 1)
        left = bar.left()
        for level, count in parts:
            share = count / scale.total
            block = QRectF(left, bar.top(), max(1.0, room * share), bar.height())
            left = block.right() + GAP
            self.fill(painter, block, theme.CHART_SCALE[level], min(4, block.width() / 2))
            text = percent(share)
            title = f"{name}\n" if name else ""
            self._hits.append(
                (
                    block.adjusted(0, -7, 0, 7),
                    f"{title}{SCALE[level]}: {count} lượt, {percent(share, 1)}",
                    None,
                )
            )
            font = self.bold(12)
            painter.setFont(font)
            if painter.fontMetrics().horizontalAdvance(text) + 12 <= block.width():
                light = level in (0, 4)
                painter.setPen(QColor(theme.SURFACE if light else theme.TEXT))
                paint_text(painter, block.toRect(), text, CENTER)


class BarChart(Chart):
    """Thanh ngang số người chọn từng phương án."""

    ROW = 36

    def __init__(self, name: str):
        super().__init__(name)
        self.rows: list[tuple[str, int]] = []
        self.total = 0

    def set_rows(self, rows: Sequence[tuple[str, int]], total: int) -> None:
        self.rows, self.total = list(rows), total
        self.setFixedHeight(max(1, len(self.rows)) * self.ROW)
        self.setAccessibleDescription(", ".join(f"{name}: {count}" for name, count in rows))
        self.animate()

    def draw(self, painter: QPainter) -> None:
        metrics = painter.fontMetrics()
        widest = max((metrics.horizontalAdvance(name) for name, _ in self.rows), default=0)
        name_width = min(widest + 18, self.width() * 9 // 20)
        value_width = 128
        room = self.width() - name_width - value_width
        for index, (name, count) in enumerate(self.rows):
            top = index * self.ROW
            painter.setFont(self.font())
            painter.setPen(QColor(theme.TEXT))
            paint_text(painter, QRect(0, top, name_width - 14, self.ROW), name)
            track = QRectF(name_width, top + self.ROW / 2 - 8, room, 16)
            self.fill(painter, track, theme.CHART_TRACK)
            share = count / self.total if self.total else 0
            if count:
                bar = QRectF(track)
                bar.setWidth(max(6.0, room * share * self._grow))
                self.fill(painter, bar, theme.CHART_BAR)
            right = QRect(self.width() - value_width + 12, top, value_width - 12, self.ROW)
            painter.setFont(self.bold())
            painter.setPen(QColor(theme.TEXT))
            paint_text(painter, right.adjusted(0, 0, -64, 0), percent(share))
            painter.setFont(self.font())
            painter.setPen(QColor(theme.TEXT_MUTED))
            paint_text(painter, right, f"{count} người", RIGHT)
            text = f"{name}\n{count} trên {self.total} người trả lời, {percent(share, 1)}"
            self._hits.append((QRectF(0, top, self.width(), self.ROW), text, None))


@dataclass(frozen=True)
class TrendPoint:
    key: int
    label: str
    title: str
    value: float | None


class TrendChart(Chart):
    """Tỷ lệ hài lòng qua các đợt. Bấm vào một điểm để mở kết quả đợt đó."""

    def __init__(self):
        super().__init__("Mức hài lòng qua các đợt")
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.points: list[TrendPoint] = []

    def set_points(self, points: Sequence[TrendPoint]) -> None:
        self.points = [p for p in points if p.value is not None][-8:]
        self.setAccessibleDescription(
            ", ".join(f"{p.title}: {percent(p.value)}" for p in self.points)
        )
        self.animate()

    def draw(self, painter: QPainter) -> None:
        area = QRectF(44, 22, self.width() - 62, self.height() - 54)
        for step in (0, 0.5, 1):
            y = area.bottom() - step * area.height()
            painter.setPen(QPen(QColor(theme.BORDER), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor(theme.TEXT_MUTED))
            paint_text(painter, QRect(0, round(y) - 11, 38, 22), percent(step), RIGHT)
        if not self.points:
            paint_text(painter, area.toRect(), "Chưa có đợt nào có kết quả", CENTER)
            return
        count = len(self.points)
        slot = area.width() / count
        spots = [
            QPointF(
                area.left() + slot * (i + 0.5),
                area.bottom() - p.value * area.height() * self._grow,
            )
            for i, p in enumerate(self.points)
        ]
        if count > 1:
            path = QPainterPath(spots[0])
            for spot in spots[1:]:
                path.lineTo(spot)
            shape = QPainterPath(path)
            shape.lineTo(spots[-1].x(), area.bottom())
            shape.lineTo(spots[0].x(), area.bottom())
            tint = QColor(theme.ACCENT)
            tint.setAlpha(60)
            painter.fillPath(shape, tint)
            painter.setPen(QPen(QColor(theme.CHART_BAR), 2.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
        for point, spot in zip(self.points, spots, strict=True):
            painter.setPen(QPen(QColor(theme.SURFACE), 2))
            painter.setBrush(QColor(theme.CHART_BAR))
            painter.drawEllipse(spot, 6.5, 6.5)
            painter.setPen(QColor(theme.TEXT))
            painter.setFont(self.bold(13))
            left = round(spot.x() - slot / 2)
            paint_text(
                painter,
                QRect(left, round(spot.y()) - 30, round(slot), 20),
                percent(point.value),
                CENTER,
            )
            painter.setFont(self.font())
            painter.setPen(QColor(theme.TEXT_MUTED))
            bottom = QRect(left + 3, round(area.bottom()) + 6, round(slot) - 6, 22)
            paint_text(painter, bottom, point.label, CENTER)
            text = f"{point.title}\nHài lòng {percent(point.value, 1)}"
            zone = QRectF(left, 0, slot, self.height())
            self._hits.append((zone, text, point.key))
