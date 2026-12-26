"""Xem trước tờ phiếu và một câu hỏi, vẽ đúng như bản in."""

from collections.abc import Sequence
from datetime import date

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.core.questions import Question
from app.core.surveys import Paper, Survey
from app.sheet import canvas as cv
from app.sheet import compose as sc
from app.ui.widgets import clear_layout, label, scroll

SAMPLE = Paper(0, 0, 1, None, "Nguyễn Văn A", "Binh nhất", "Trung đội 1", "Tiểu đội 1")


def sample_survey(name: str, unit: str, guide: str, questions, layout) -> Survey:
    return Survey(0, "XEMTHU", name, unit, date.today(), guide, tuple(questions), tuple(layout))


def shown(image: QImage, width: int, ratio: float) -> QPixmap:
    """Thu ảnh về bề rộng cần hiện, vẫn nét ở màn hình tỷ lệ cao."""
    pixmap = QPixmap.fromImage(
        image.scaledToWidth(round(width * ratio), Qt.TransformationMode.SmoothTransformation)
    )
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def question_image(question: Question, dpi: float = 130) -> QImage:
    """Ảnh một câu hỏi như trên phiếu."""
    pages = sc.compose([question])
    items = pages[0]["items"]

    def draw(canvas) -> None:
        for item in items:
            sc.draw_item(canvas, item)

    page = cv.page_image(draw, dpi)
    bottom = 0.0
    for item in items:
        if item[0] == "box":
            bottom = max(bottom, item[2] + sc.BOX)
        elif item[0] in ("text", "area"):
            bottom = max(bottom, item[2] + item[4])
    scale = dpi / 25.4
    area = (sc.CONTENT_X - 2, sc.FIRST_TOP - 2, sc.CONTENT_WIDTH + 4, bottom - sc.FIRST_TOP + 5)
    return page.copy(QRect(*(round(v * scale) for v in area)))


class SheetPreview(QWidget):
    """Các trang phiếu xếp dọc, tự co theo bề rộng."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        self._pages = QVBoxLayout(holder)
        self._pages.setContentsMargins(6, 4, 10, 8)
        self._pages.setSpacing(12)
        self.area = scroll(holder)
        layout.addWidget(self.area)
        self._images: list[QImage] = []
        self._labels: list[QLabel] = []
        self._message = ""

    def set_message(self, text: str) -> None:
        self._images, self._message = [], text
        self._rebuild()

    def set_survey(self, survey: Survey, paper: Paper = SAMPLE) -> None:
        self.set_images(
            [
                cv.page_image(lambda c, n=page: sc.draw_page(c, survey, paper, n), 130)
                for page in range(survey.page_count)
            ]
        )

    def set_images(self, images: Sequence[QImage]) -> None:
        self._images, self._message = list(images), ""
        if len(self._labels) == len(images) and images:
            self._fit()  # giữ vị trí cuộn khi chỉ đổi nội dung
        else:
            self._rebuild()

    def _rebuild(self) -> None:
        clear_layout(self._pages)
        self._labels = []
        for _ in self._images:
            page = QLabel()
            page.setProperty("role", "page")
            self._labels.append(page)
            self._pages.addWidget(page, alignment=Qt.AlignmentFlag.AlignHCenter)
        if self._message:
            note = label(self._message, "muted", wrap=True)
            note.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._pages.addSpacing(40)
            self._pages.addWidget(note)
        self._pages.addStretch()
        self._fit()

    def _fit(self) -> None:
        width = min(self.width() - 36, 760)
        if width < 60:
            return
        for page, image in zip(self._labels, self._images, strict=False):
            page.setPixmap(shown(image, width, self.devicePixelRatioF()))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()
