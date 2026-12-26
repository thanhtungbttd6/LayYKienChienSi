"""Bút vẽ theo mm dùng chung cho PDF, máy in và ảnh xem trước."""

from collections.abc import Callable, Iterable
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import segno
from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from app import APP_NAME

PAGE_WIDTH, PAGE_HEIGHT = 210.0, 297.0
FONT = "Be Vietnam Pro"
DPI = 300
INK, GRAY, LINE = "#000000", "#555555", "#9A9A9A"

LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
CENTER = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
WRAP = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
WRAP_CENTER = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
WRAP_MIDDLE = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap


class Canvas:
    """Nhận tọa độ mm và cỡ chữ point, không phụ thuộc thiết bị."""

    def __init__(self, painter: QPainter, dpi: float):
        self.painter = painter
        self.dpi = dpi
        self.scale = dpi / 25.4
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )

    def rect(self, x: float, y: float, width: float, height: float) -> QRectF:
        s = self.scale
        return QRectF(x * s, y * s, width * s, height * s)

    def font(self, size: float, bold: bool = False) -> QFont:
        font = QFont(FONT)
        font.setPixelSize(max(1, round(size / 72 * self.dpi)))
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        return font

    def text(self, x, y, width, height, text, size=10.5, bold=False, align=LEFT, color=INK):
        self.painter.setFont(self.font(size, bold))
        self.painter.setPen(QColor(color))
        self.painter.drawText(self.rect(x, y, width, height), int(align), text)

    def fitted(self, x, y, width, height, text, size, bold=False, align=LEFT, color=INK) -> None:
        """Thu nhỏ chữ cho vừa một dòng, để tên dài không bị cắt."""
        while size > 6 and self.text_width(text, size, bold) > width:
            size -= 0.5
        self.text(x, y, width, height, text, size, bold, align, color)

    def text_width(self, text: str, size: float, bold: bool = False) -> float:
        return QFontMetricsF(self.font(size, bold)).horizontalAdvance(text) / self.scale

    def text_height(self, text: str, width: float, size: float, bold: bool = False) -> float:
        area = QRectF(0, 0, width * self.scale, 1e6)
        metrics = QFontMetricsF(self.font(size, bold))
        return metrics.boundingRect(area, int(WRAP), text).height() / self.scale

    def line(self, x1, y1, x2, y2, width=0.25, color=INK, dotted=False) -> None:
        s = self.scale
        pen = QPen(QColor(color), width * s)
        if dotted:
            pen.setDashPattern([1.5, 4])
        self.painter.setPen(pen)
        self.painter.drawLine(QPointF(x1 * s, y1 * s), QPointF(x2 * s, y2 * s))

    def box(self, x, y, width, height, radius=0.0, line=0.35, color=INK, fill="") -> None:
        no_line = Qt.PenStyle.NoPen
        self.painter.setPen(QPen(QColor(color), line * self.scale) if line else no_line)
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        r = radius * self.scale
        self.painter.drawRoundedRect(self.rect(x, y, width, height), r, r)

    def face(self, x: float, y: float, radius: float, mood: int) -> None:
        """Khuôn mặt từ rất buồn (0) đến rất vui (4), tâm tại (x, y)."""
        self.painter.setPen(QPen(QColor(INK), 0.3 * self.scale))
        self.painter.setBrush(Qt.BrushStyle.NoBrush)
        self.painter.drawEllipse(self.rect(x - radius, y - radius, 2 * radius, 2 * radius))
        self.painter.setBrush(QColor(INK))
        for side in (-1, 1):
            eye = QPointF((x + side * radius * 0.36) * self.scale, (y - radius * 0.25) * self.scale)
            self.painter.drawEllipse(eye, radius * 0.07 * self.scale, radius * 0.11 * self.scale)
        self.painter.setBrush(Qt.BrushStyle.NoBrush)
        for side in (-1, 1) if mood == 0 else ():  # cau mày
            self.line(
                x + side * radius * 0.62,
                y - radius * 0.62,
                x + side * radius * 0.2,
                y - radius * 0.44,
                0.35,
            )
        width, middle = radius, y + radius * 0.42
        if mood == 2:
            self.line(x - width / 2, middle, x + width / 2, middle, 0.35)
            return
        self.painter.setPen(QPen(QColor(INK), 0.35 * self.scale))
        height = radius * (0.9 if mood in (0, 4) else 0.5)  # chiều cao cả hình elip chứa miệng
        if mood > 2:
            area = self.rect(x - width / 2, middle - height * 0.6, width, height)
            if mood == 4:  # cười mở miệng
                self.painter.setBrush(QColor(INK))
                self.painter.drawChord(area, 180 * 16, 180 * 16)
            else:
                self.painter.drawArc(area, 180 * 16, 180 * 16)
        else:
            area = self.rect(x - width / 2, middle - height * 0.1, width, height)
            self.painter.drawArc(area, 0, 180 * 16)

    def bitmap(self, x, y, size, cells: np.ndarray) -> None:
        """Vẽ ma trận đen trắng (mã góc, QR). Phóng sẵn từng ô để in ra cạnh sắc nét."""
        pixels = np.repeat(np.repeat(cells, 16, axis=0), 16, axis=1)
        side = pixels.shape[0]
        image = QImage(pixels.tobytes(), side, side, side, QImage.Format.Format_Grayscale8)
        self.painter.drawImage(self.rect(x, y, size, size), image)


@lru_cache(maxsize=64)
def marker_cells(marker_id: int) -> np.ndarray:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.generateImageMarker(dictionary, marker_id, 6)


@lru_cache(maxsize=64)
def qr_cells(text: str) -> np.ndarray:
    matrix = segno.make(text, error="q", micro=False, boost_error=False).matrix
    return np.where(np.array(matrix, dtype=np.uint8) > 0, 0, 255).astype(np.uint8)


Draw = Callable[[Canvas], None]


def write_pdf(path: Path, title: str, pages: Iterable[Draw]) -> None:
    """Ghi tệp tạm rồi mới thay tệp cũ, để lỗi giữa chừng không để lại tệp hỏng."""
    temporary = path.with_name(path.name + ".tmp")
    writer = QPdfWriter(str(temporary))
    writer.setResolution(DPI)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setTitle(title)
    writer.setCreator(APP_NAME)
    painter = QPainter()
    if not painter.begin(writer):
        raise OSError(f"Không ghi được tệp {path.name}")
    try:
        paint_pages(painter, writer, DPI, pages)
        if not painter.end():
            raise OSError(f"Không ghi được tệp {path.name}")
        del writer
        temporary.replace(path)
    finally:
        if painter.isActive():
            painter.end()
        temporary.unlink(missing_ok=True)


def paint_pages(painter: QPainter, device, dpi: float, pages: Iterable[Draw]) -> None:
    """Vẽ lần lượt các trang lên máy in hoặc tệp PDF."""
    canvas = Canvas(painter, dpi)
    for index, draw in enumerate(pages):
        if index and not device.newPage():
            raise OSError("Máy in hoặc tệp không nhận thêm trang")
        draw(canvas)


def page_image(draw: Draw, dpi: float = 96.0) -> QImage:
    """Ảnh một trang A4 để xem trước."""
    size = [round(side / 25.4 * dpi) for side in (PAGE_WIDTH, PAGE_HEIGHT)]
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    draw(Canvas(painter, dpi))
    painter.end()
    return image
