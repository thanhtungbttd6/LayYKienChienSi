"""Thành phần dùng chung: nút, mặt thẻ đổ bóng, thẻ chức năng, nhãn."""

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.ui import icons, shadow, sound, theme

SHADOW_MARGIN = 12


def label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        result.setProperty("role", role)
    result.setWordWrap(wrap)
    return result


def button(
    text: str = "", icon: str = "", kind: str = "", on_click=None, tooltip: str = ""
) -> QPushButton:
    result = QPushButton(text)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    result.setProperty("kind", kind)
    if icon:
        color = theme.SURFACE if kind == "danger" else theme.TEXT
        size = 22 if kind == "hero" else 18
        gap = 0 if kind == "icon" else 6
        result.setIcon(icons.spaced_icon(icon, color, size, gap, before=kind == "hero"))
        result.setIconSize(QSize(size + gap, size))
    if tooltip:
        result.setToolTip(tooltip)
        result.setAccessibleName(tooltip)
    # Tiếng bấm phát trước để tiếng của hộp thoại (nếu mở) thay thế nó.
    result.clicked.connect(lambda: sound.play("click"))
    if on_click:
        result.clicked.connect(lambda: on_click())
    return result


def paint_card(
    painter: QPainter, rect: QRectF, radius: int, lift: float = 0.0, border: str = theme.BORDER
) -> None:
    """Vẽ mặt thẻ bo tròn có bóng mềm. `lift` từ 0 đến 1 làm bóng sâu hơn."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    shadow.paint(painter, rect, radius, lift)
    painter.setBrush(QColor(theme.SURFACE))
    painter.setPen(QPen(QColor(border), 1))
    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class Panel(QWidget):
    """Khung nội dung nền trắng, bo góc, đổ bóng nhẹ."""

    def __init__(self, padding: int = 20, radius: int = 18, parent: QWidget | None = None):
        super().__init__(parent)
        self._radius = radius
        self.body = QVBoxLayout(self)
        margin = SHADOW_MARGIN + padding
        self.body.setContentsMargins(margin, margin, margin, margin)
        self.body.setSpacing(12)

    def paintEvent(self, event) -> None:
        m = SHADOW_MARGIN
        rect = QRectF(self.rect()).adjusted(m, m, -m, -m)
        paint_card(QPainter(self), rect, self._radius)


class Tile(QAbstractButton):
    """Ô bấm để lọc. Ô đang chọn có viền cam đậm và nền cam nhạt."""

    def __init__(self, name: str):
        super().__init__()
        self.setCheckable(True)
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.clicked.connect(lambda: sound.play("click"))

    def paint_frame(self, painter: QPainter) -> QRectF:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        active = self.isChecked()
        painter.setBrush(QColor(theme.ACCENT_SOFT if active else theme.SURFACE))
        edge = theme.ACCENT if active or self.underMouse() else theme.BORDER
        if self.hasFocus():
            edge = theme.SLATE
        painter.setPen(QPen(QColor(edge), 2 if active or self.hasFocus() else 1))
        painter.drawRoundedRect(rect, 14, 14)
        return rect

    def enterEvent(self, event) -> None:
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.update()
        super().leaveEvent(event)

    @staticmethod
    def bold_font(size: int = 14) -> QFont:
        font = QFont(theme.FONT_FAMILY)
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold)
        return font


class Stepper(QWidget):
    """Ô nhập số có nút trừ và cộng hai bên."""

    changed = Signal(int)

    def __init__(self, name: str, low: int, high: int, value: int, step: int = 1, suffix=""):
        super().__init__()
        self.box = QSpinBox()
        self.box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.box.setAccessibleName(name)
        self.box.setRange(low, high)
        self.box.setSingleStep(step)
        self.box.setSuffix(suffix)
        self.box.setValue(value)
        self.box.setFixedWidth(84)
        self.box.valueChanged.connect(self.changed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(button("", "minus", "icon", self.box.stepDown, f"Giảm {name.lower()}"))
        layout.addWidget(self.box)
        layout.addWidget(button("", "plus", "icon", self.box.stepUp, f"Tăng {name.lower()}"))
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def value(self) -> int:
        return self.box.value()

    def set_value(self, value: int) -> None:
        self.box.setValue(value)


class PageHeader(QWidget):
    """Đầu trang: tên trang, một dòng giải thích và các thao tác chính."""

    def __init__(self, title: str, subtitle: str, *actions: QWidget):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 18, 12, 0)
        layout.setSpacing(10)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.title = label(title, "title")
        self.subtitle = label(subtitle, "muted")
        self.subtitle.setMinimumWidth(1)
        texts.addWidget(self.title)
        texts.addWidget(self.subtitle)
        layout.addLayout(texts, 1)
        for action in actions:
            layout.addWidget(action)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)


class HoverCard(QAbstractButton):
    """Thẻ bấm được, nổi lên khi rê chuột. Nội dung đặt trong `body`."""

    def __init__(self, name: str, padding: int = 18):
        super().__init__()
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._lift = 0.0
        self._animation = QPropertyAnimation(self, b"lift", self)
        self._animation.setDuration(160)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.clicked.connect(lambda: sound.play("click"))
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(*[12 + padding] * 4)
        self.body.setSpacing(6)

    def seal(self) -> None:
        """Gọi sau khi thêm xong nội dung: chữ, hình không chặn chuột, nút thì vẫn bấm được."""
        for child in self.findChildren(QWidget):
            if not isinstance(child, QPushButton):
                child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self) -> QSize:
        return self.body.sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.body.minimumSize()

    def _get_lift(self) -> float:
        return self._lift

    def _set_lift(self, value: float) -> None:
        self._lift = value
        self.update()

    lift = Property(float, _get_lift, _set_lift)

    def _animate(self, target: float) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._lift)
        self._animation.setEndValue(target)
        self._animation.start()

    def enterEvent(self, event) -> None:
        self._animate(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._animate(0.0)
        super().leaveEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = QRectF(self.rect()).adjusted(12, 12, -12, -12).translated(0, -2 * self._lift)
        active = self._lift > 0.5
        paint_card(painter, rect, 18, self._lift, theme.ACCENT if active else theme.BORDER)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.SLATE), 2))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 17, 17)


class IconBadge(QWidget):
    """Icon trong ô vuông bo góc nền màu."""

    def __init__(self, icon: str, size: int = 42, color=theme.ACCENT_DARK, back=theme.ACCENT_SOFT):
        super().__init__()
        self.setFixedSize(size, size)
        self._look = icon, color, back

    def set_look(self, icon: str, color=theme.ACCENT_DARK, back=theme.ACCENT_SOFT) -> None:
        self._look = icon, color, back
        self.update()

    def paintEvent(self, event) -> None:
        icon, color, back = self._look
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(back))
        size = self.width()
        painter.drawRoundedRect(QRectF(self.rect()), size * 0.3, size * 0.3)
        gap = size * 0.26
        icons.paint_icon(painter, icon, QRectF(self.rect()).adjusted(gap, gap, -gap, -gap), color)


def scroll(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(content)
    return area


def set_role(widget: QWidget, role: str) -> None:
    if widget.property("role") != role:
        widget.setProperty("role", role)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())
