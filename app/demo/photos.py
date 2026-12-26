"""Ảnh phiếu giả: đánh dấu bằng bút, nghiêng, cong, bóng đổ, mờ và nhiễu như ảnh điện thoại."""

from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from app.core.marks import Answer
from app.core.surveys import Paper, Survey
from app.sheet import canvas as cv
from app.sheet import compose as sc

DPI = 220
SCALE = DPI / 25.4
BLACK_PEN = (45, 45, 45)
BLUE_PEN = (172, 78, 40)  # lam, lục, đỏ


def printed(survey: Survey, paper: Paper, page: int, text: dict[int, str] | None = None):
    """Ảnh màu của trang phiếu như vừa in ra, có thể kèm chữ "viết tay" ở vùng ghi chép."""

    def draw(canvas) -> None:
        sc.draw_page(canvas, survey, paper, page)
        for x, y, width, height, index in sc.areas(survey.layout[page]):
            if text and text.get(index):
                _write(canvas, x, y, width, height, text[index])

    image = cv.page_image(draw, DPI).convertToFormat(QImage.Format.Format_BGR888)
    data = np.frombuffer(image.constBits(), np.uint8)
    rows = data.reshape(image.height(), image.bytesPerLine())[:, : 3 * image.width()]
    return rows.reshape(image.height(), image.width(), 3).copy()


def _write(canvas, x, y, width, height, text) -> None:
    painter: QPainter = canvas.painter
    font = QFont(cv.FONT)
    font.setItalic(True)
    font.setPixelSize(round(4.2 * canvas.scale))
    painter.setFont(font)
    painter.setPen(QColor(40, 78, 172))
    line, lines = "", []
    for word in text.split():
        if painter.fontMetrics().horizontalAdvance(f"{line} {word}") > (width - 4) * canvas.scale:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
    for number, row in enumerate([*lines, line]):
        top = y + number * sc.LINE_STEP
        if top + sc.LINE_STEP <= y + height + 0.1:
            painter.drawText(canvas.rect(x + 2, top, width, sc.LINE_STEP), int(cv.LEFT), row)


def mark(page: np.ndarray, x: float, y: float, rng, style: str, ink=BLUE_PEN) -> None:
    """Đánh dấu ô có góc trên trái (x, y) mm. `style`: "x", "v" (dấu tích) hoặc "full"."""
    size, jitter = sc.BOX, lambda: rng.uniform(-0.45, 0.45)
    pen = max(1, round(rng.uniform(0.38, 0.6) * SCALE))

    def stroke(points) -> None:
        moved = [((x + px + jitter()) * SCALE, (y + py + jitter()) * SCALE) for px, py in points]
        cv2.polylines(page, [np.int32(np.round(moved))], False, ink, pen, cv2.LINE_AA)

    if style == "x":
        stroke([(0.7, 0.7), (size - 0.7, size - 0.7)])
        stroke([(size - 0.7, 0.7), (0.7, size - 0.7)])
    elif style == "v":
        stroke([(0.9, 2.4), (2.1, 4.1), (4.9, 0.3)])
    else:
        for row in np.arange(0.4, size - 0.2, 0.38):
            stroke([(0.2, row), (size - 0.2, row + 0.15)])


def fill(page: np.ndarray, layout_page: dict, answers: Sequence[Answer], rng, ink=BLUE_PEN) -> None:
    style = "x" if rng.random() < 0.6 else "v"
    for x, y, question, row, column in sc.boxes(layout_page):
        if column in answers[question].marks[row]:
            mark(page, x, y, rng, style, ink)


def photograph(page: np.ndarray, rng, angle: float = 0.0, bend: float = 0.0) -> np.ndarray:
    """Cong giấy (`bend` mm), phối cảnh, xoay, bóng đổ, mờ, nhiễu và nén JPEG."""
    height, width = page.shape[:2]
    if bend:
        xs, ys = np.meshgrid(
            np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32)
        )
        wave = np.sin(np.pi * xs / width) * bend * SCALE
        page = cv2.remap(page, xs, ys + wave, cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    source = np.float32([(0, 0), (width, 0), (width, height), (0, height)])
    target = source + rng.uniform(-0.05, 0.05, (4, 2)).astype(np.float32) * width
    size = (round(width * 1.3), round(height * 1.3))
    matrix = cv2.getPerspectiveTransform(source, target + width * 0.15)
    turn = np.vstack([cv2.getRotationMatrix2D((size[0] / 2, size[1] / 2), angle, 0.85), (0, 0, 1)])
    if angle % 180 == 90:  # xoay ngang thì khung ảnh cũng nằm ngang
        shift = np.float64(
            [[1, 0, (size[1] - size[0]) / 2], [0, 1, (size[0] - size[1]) / 2], [0, 0, 1]]
        )
        turn, size = shift @ turn, size[::-1]
    photo = cv2.warpPerspective(page, turn @ matrix, size, borderValue=(90, 100, 110))
    light = np.linspace(0.6, 1.0, size[0])[None, :] * np.linspace(1.0, 0.85, size[1])[:, None]
    light = light.astype(np.float32)
    photo = cv2.GaussianBlur(photo.astype(np.float32) * light[..., None], (0, 0), 1.0)
    photo += rng.standard_normal(photo.shape, dtype=np.float32) * 4
    _, data = cv2.imencode(".jpg", np.clip(photo, 0, 255).astype(np.uint8), [1, 80])
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def save(path: Path, image: np.ndarray) -> None:
    """Ghi JPG hoặc PNG theo đuôi tệp."""
    path.write_bytes(cv2.imencode(path.suffix, image)[1].tobytes())
