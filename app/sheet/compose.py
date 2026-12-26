"""Xếp câu hỏi thành các trang phiếu A4 và vẽ phiếu.

Kết quả của `compose` là dữ liệu thuần (list, dict, số mm) để lưu cùng đợt lấy ý kiến:
phần in và phần đọc ảnh cùng dùng bố cục đã lưu, không tính lại.

Mỗi trang là {"items": [...]}, mỗi phần tử là một trong:
  ["text", x, y, rộng, cao, cỡ, đậm, căn, chữ]     căn: "l" trái, "c" giữa, "m" trái giữa dòng
  ["box", x, y, câu, dòng, cột]                    ô đánh dấu, góc trên trái
  ["face", x, y, bán kính, bậc]
  ["area", x, y, rộng, cao, câu, số dòng kẻ]       chỗ viết tay
  ["line", x1, y1, x2, y2]
  ["fill", x, y, rộng, cao]                        nền xám nhạt
"""

from collections.abc import Sequence

from PySide6.QtGui import QImage, QPainter

from app.core.questions import GRID, RATING, SCALE, TEXT, Question
from app.core.surveys import Paper, Survey, page_code
from app.sheet import canvas as cv
from app.sheet.canvas import Canvas

MARKER = 10.0
LEFT, TOP = 12.0, 12.0  # góc trên trái của mã góc số 1
RIGHT, BOTTOM = cv.PAGE_WIDTH - 12.0, cv.PAGE_HEIGHT - 12.0
MAX_PAGES = 12
QR_SIZE = 20.0
QR_X, QR_Y = RIGHT - MARKER - 4 - QR_SIZE, TOP

BOX = 5.0
CONTENT_X = 14.0
CONTENT_WIDTH = cv.PAGE_WIDTH - 2 * CONTENT_X
FIRST_TOP, NEXT_TOP = 59.0, 36.0  # nơi bắt đầu câu hỏi ở trang đầu và các trang sau
CONTENT_BOTTOM = BOTTOM - MARKER - 3
LINE_STEP = 8.5
SIZE, SMALL = 10.5, 8.0
INDENT = 7.0
GAPS = (5.5, 4.5, 3.5)  # giữa hai câu; thu hẹp nếu nhờ vậy bớt được một trang


class SheetTooLong(ValueError):
    pass


def markers(page: int) -> dict[int, tuple[float, float]]:
    """Id và góc trên trái của 4 mã góc: trên trái, trên phải, dưới phải, dưới trái."""
    right, bottom = RIGHT - MARKER, BOTTOM - MARKER
    corners = ((LEFT, TOP), (right, TOP), (right, bottom), (LEFT, bottom))
    return {4 * page + i: corner for i, corner in enumerate(corners)}


# --- Xếp câu hỏi ---


def compose(questions: Sequence[Question]) -> list[dict]:
    """Chia trang, không cắt đôi câu hỏi."""
    image = QImage(8, 8, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    canvas = Canvas(painter, cv.DPI)
    try:
        blocks = [_block(canvas, index, question) for index, question in enumerate(questions)]
    finally:
        painter.end()
    pages = min((_paginate(blocks, gap) for gap in GAPS), key=len)
    if len(pages) > MAX_PAGES:
        raise SheetTooLong(f"Phiếu dài quá {MAX_PAGES} trang. Hãy bớt câu hỏi.")
    return pages


def _paginate(blocks: list[tuple[list[list], float]], gap: float) -> list[dict]:
    pages: list[dict] = [{"items": []}]
    y = FIRST_TOP
    for items, height in blocks:
        if y + height > CONTENT_BOTTOM and pages[-1]["items"]:
            pages.append({"items": []})
            y = NEXT_TOP
        pages[-1]["items"] += [_moved(item, y) for item in items]
        y += height + gap
    return pages


def _moved(item: list, dy: float) -> list:
    item = list(item)
    item[2] += dy
    if item[0] == "line":
        item[4] += dy
    return [round(v, 2) if isinstance(v, float) else v for v in item]


def _text(x, y, width, height, text, size=SIZE, bold=False, align="l") -> list:
    return ["text", x, y, width, height, size, bold, align, text]


def _block(canvas: Canvas, index: int, question: Question) -> tuple[list[list], float]:
    """Các phần tử của một câu, tọa độ y tính từ đầu câu, và chiều cao."""
    title = f"{index + 1}. {question.content}"
    height = canvas.text_height(title, CONTENT_WIDTH, SIZE, True) + 0.5
    items = [_text(CONTENT_X, 0.0, CONTENT_WIDTH, height, title, bold=True)]
    y = height + 1.5
    if question.kind == TEXT:
        area = question.lines * LINE_STEP
        x, width = CONTENT_X + INDENT - 3, CONTENT_WIDTH - INDENT + 3
        items.append(["area", x, y, width, area, index, question.lines])
        y += area
    elif question.kind == RATING:
        y = _rating(items, index, y)
    elif question.kind == GRID:
        y = _grid(canvas, items, index, question, y)
    else:
        y = _options(canvas, items, index, question, y)
    return items, y


def _rating(items: list, index: int, y: float) -> float:
    cell = (CONTENT_WIDTH - INDENT) / len(SCALE)
    for column, name in enumerate(SCALE):
        x = CONTENT_X + INDENT + column * cell
        middle = x + cell / 2
        items.append(["face", middle - 5.5, y + 3.6, 3.4, column])
        items.append(["box", middle + 1.5, y + 3.6 - BOX / 2, index, 0, column])
        items.append(_text(x, y + 8.4, cell, 4.5, name, SMALL, align="c"))
    return y + 13


def _options(canvas: Canvas, items: list, index: int, question: Question, y: float) -> float:
    """Phương án ngắn xếp nhiều cột cho đỡ tốn giấy. Ô ý kiến khác nằm riêng dòng cuối."""
    x0, width = CONTENT_X + INDENT, CONTENT_WIDTH - INDENT
    label = BOX + 2.5  # khoảng từ mép ô đến chữ
    longest = max(canvas.text_width(text, SIZE) for text in question.options) + label + 5
    columns = next((n for n in (4, 3, 2) if longest <= width / n), 1)
    columns = min(columns, len(question.options))
    if columns == 3 and len(question.options) == 4:
        columns = 2  # hai hàng đều nhau thay vì ba và một
    cell = width / max(columns, 2) if columns > 1 else width
    for start in range(0, len(question.options), columns):
        row = question.options[start : start + columns]
        tall = max(canvas.text_height(t, cell - label - 2, SIZE) for t in row) + 0.5
        tall = max(tall, BOX)
        for offset, text in enumerate(row):
            x = x0 + offset * cell
            items.append(["box", x, y + (tall - BOX) / 2, index, 0, start + offset])
            items.append(_text(x + label, y, cell - label - 2, tall, text, align="m"))
        y += tall + 2.2
    if question.other:
        items.append(["box", x0, y + 1.5, index, 0, len(question.options)])
        items.append(_text(x0 + label, y + 1.5, 26, BOX, "Ý kiến khác:", align="m"))
        items.append(["area", x0 + label + 26, y - 1, width - label - 26, LINE_STEP, index, 1])
        y += LINE_STEP + 1
    return y - 1


def _grid(canvas: Canvas, items: list, index: int, question: Question, y: float) -> float:
    cell = 19.0
    x0 = CONTENT_X + INDENT - 3
    name_width = CONTENT_X + CONTENT_WIDTH - x0 - cell * len(SCALE)
    right = CONTENT_X + CONTENT_WIDTH
    head = 9.0
    items.append(["fill", x0, y, right - x0, head])
    for column, name in enumerate(SCALE):
        x = x0 + name_width + column * cell
        items.append(_text(x + 0.5, y + 0.8, cell - 1, head - 1, name, 7.5, align="c"))
    y += head
    for row, name in enumerate(question.options):
        tall = max(canvas.text_height(name, name_width - 5, 10) + 2.5, BOX + 3)
        items.append(_text(x0 + 2, y, name_width - 5, tall, name, 10, align="m"))
        for column in range(len(SCALE)):
            x = x0 + name_width + column * cell + (cell - BOX) / 2
            items.append(["box", x, y + (tall - BOX) / 2, index, row, column])
        y += tall
        items.append(["line", x0, y, right, y])
    return y


# --- Vẽ phiếu ---

_ALIGN = {"l": cv.WRAP, "c": cv.WRAP_CENTER, "m": cv.WRAP_MIDDLE}


def draw_page(canvas: Canvas, survey: Survey, paper: Paper, page: int) -> None:
    for marker, (x, y) in markers(page).items():
        canvas.bitmap(x, y, MARKER, cv.marker_cells(marker))
    code = page_code(survey.uid, paper.number, page)
    canvas.bitmap(QR_X, QR_Y, QR_SIZE, cv.qr_cells(code))
    _draw_head(canvas, survey, paper, page)
    for item in survey.layout[page]["items"]:
        draw_item(canvas, item)
    y = BOTTOM - MARKER
    x, width = LEFT + MARKER + 4, RIGHT - LEFT - 2 * MARKER - 8
    guide = (
        "Đánh dấu X hoặc ✓ vào ô. Muốn đổi: tô kín ô cũ, đánh dấu ô khác. Không viết lên mã góc."
    )
    canvas.fitted(x, y, width, 5, guide.replace("✓", "dấu tích"), 8.5, align=cv.CENTER)
    foot = f"Trang {page + 1}/{survey.page_count}, mã phiếu {survey.uid}-{paper.number}"
    canvas.text(x, y + 5, width, 5, foot, 8.5, align=cv.CENTER, color=cv.GRAY)


def _draw_head(canvas: Canvas, survey: Survey, paper: Paper, page: int) -> None:
    x, width = LEFT + MARKER + 4, QR_X - LEFT - MARKER - 7
    if page:
        canvas.fitted(x, 12, width, 6, paper.full_name, 12, True)
        canvas.fitted(x, 18, width, 5, paper.place, 9, color=cv.GRAY)
        canvas.fitted(x, 24, width, 5, survey.name, 9, color=cv.GRAY)
        return
    canvas.fitted(x, 11, width, 5, survey.unit.upper(), 9, color=cv.GRAY)
    canvas.fitted(x, 17, width, 8, "PHIẾU LẤY Ý KIẾN CHIẾN SĨ", 16, True)
    canvas.fitted(x, 25.5, width, 6, f"{survey.name}, {survey.survey_date:%d/%m/%Y}", 10.5)
    top = 35.0
    canvas.box(CONTENT_X, top, CONTENT_WIDTH, 11, 2, 0.35)
    middle = CONTENT_X + 104
    canvas.text(CONTENT_X + 4, top, 20, 11, "Họ và tên", 9.5, color=cv.GRAY)
    name = f"{paper.rank} {paper.full_name}".strip() if len(paper.rank) < 12 else paper.full_name
    canvas.fitted(CONTENT_X + 23, top, 78, 11, name, 13, True)
    canvas.text(middle, top, 14, 11, "Đơn vị", 9.5, color=cv.GRAY)
    canvas.fitted(middle + 14, top, CONTENT_WIDTH - 122, 11, paper.place, 11, True)
    canvas.text(CONTENT_X, top + 13, CONTENT_WIDTH, 11, survey.guide, 9.5, align=cv.WRAP)


def draw_item(canvas: Canvas, item: list) -> None:
    kind, x, y, *rest = item
    if kind == "text":
        width, height, size, bold, align, text = rest
        canvas.text(x, y, width, height + 1, text, size, bold, _ALIGN[align])
    elif kind == "box":
        canvas.box(x, y, BOX, BOX, 0.8, 0.35)
    elif kind == "face":
        canvas.face(x, y, *rest)
    elif kind == "area":
        width, height, _, lines = rest
        for number in range(1, lines + 1):
            row = y + number * height / lines - 1
            canvas.line(x, row, x + width, row, 0.25, "#B9B9B9", dotted=True)
    elif kind == "line":
        canvas.line(x, y, *rest, 0.2, "#C4C4C4")
    elif kind == "fill":
        canvas.box(x, y, *rest, 1.5, 0, fill="#EFEFEF")


def sheet_pages(survey: Survey, papers: Sequence[Paper], duplex: bool = False):
    """Lần lượt từng trang của từng người. In hai mặt thì chèn trang trắng cho đủ tờ."""
    for paper in papers:
        for page in range(survey.page_count):
            yield lambda c, p=paper, n=page: draw_page(c, survey, p, n)
        if duplex and survey.page_count % 2:
            yield lambda c: None


def boxes(page: dict) -> list[tuple[float, float, int, int, int]]:
    return [tuple(item[1:]) for item in page["items"] if item[0] == "box"]


def areas(page: dict) -> list[tuple[float, float, float, float, int]]:
    return [tuple(item[1:6]) for item in page["items"] if item[0] == "area"]
