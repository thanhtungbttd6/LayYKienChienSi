"""Đọc trang phiếu từ ảnh chụp: tìm mã góc, nắn phẳng, đọc QR, đo độ đen từng ô."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pypdfium2

from app.core.marks import Answer, read_answer
from app.core.questions import Question
from app.core.surveys import parse_code
from app.sheet import compose as sc

PX = 8  # số điểm ảnh trên 1 mm sau khi nắn phẳng
PAD = 4.0  # mm giữ lại quanh khung mã góc
ORIGIN_X, ORIGIN_Y = sc.LEFT - PAD, sc.TOP - PAD  # góc trên trái của ảnh đã nắn, tính trên trang
VIEW_WIDTH, VIEW_HEIGHT = sc.RIGHT - sc.LEFT + 2 * PAD, sc.BOTTOM - sc.TOP + 2 * PAD
MAX_SIDE = 3400
DARK = 150  # sau khi khử bóng, nhỏ hơn mức này là có mực
SEARCH = 14  # điểm ảnh, dò lại vị trí ô khi giấy cong
INSET = 0.75  # mm, bỏ viền in sẵn khi đo trong ô
WRITTEN = 0.004  # tỷ lệ mực trong vùng ghi chép để coi là có viết


@dataclass(frozen=True)
class PageScan:
    page: int
    code: tuple[str, int, int] | None  # (mã đợt, số phiếu, trang), None nếu không đọc được QR
    image: np.ndarray = field(repr=False)  # ảnh màu đã nắn phẳng, PX điểm ảnh trên 1 mm
    ink: np.ndarray = field(repr=False)  # ảnh xám đã khử bóng, giữ cả mực xanh

    def jpeg(self) -> bytes:
        return cv2.imencode(".jpg", self.image, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def load_pages(path: Path) -> Iterator[np.ndarray]:
    """Các trang ảnh màu (BGR): ảnh có một trang, PDF từ máy quét có thể nhiều trang."""
    suffix = path.suffix.lower()
    if suffix in (".heic", ".heif"):
        raise ValueError(
            "Ảnh HEIC của iPhone chưa đọc được. Hãy chuyển sang JPG, hoặc đặt máy ảnh iPhone "
            "ở định dạng Tương thích nhất."
        )
    if suffix != ".pdf":
        yield load_image(path)
        return
    try:
        pdf = pypdfium2.PdfDocument(path.read_bytes())
    except pypdfium2.PdfiumError as error:
        raise ValueError("Tệp PDF bị hỏng hoặc có mật khẩu.") from error
    with pdf:
        for page in pdf:
            scale = min(220 / 72, MAX_SIDE / max(page.get_size()))
            yield page.render(scale=scale, rev_byteorder=False).to_numpy()[..., :3].copy()


def load_image(path: Path) -> np.ndarray:
    """Đọc ảnh màu. Dùng imdecode vì imread có thể lỗi với đường dẫn tiếng Việt."""
    data = np.fromfile(path, np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise ValueError("Tệp không phải ảnh hoặc bị hỏng.")
    return image


def read_page(image: np.ndarray) -> PageScan:
    """Nắn phẳng một ảnh và đọc mã. Báo ValueError nếu không thấy đủ 4 mã góc."""
    scale = MAX_SIDE / max(image.shape)
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    page, corners = _find_corners(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    source, target = [], []
    m = sc.MARKER
    for marker, (x, y) in sc.markers(page).items():
        source.extend(corners[marker])
        target.extend((x + dx, y + dy) for dx, dy in ((0, 0), (m, 0), (m, m), (0, m)))
    target = (np.float32(target) - (ORIGIN_X, ORIGIN_Y)) * PX
    matrix, _ = cv2.findHomography(np.float32(source), np.float32(target))
    size = (round(VIEW_WIDTH * PX), round(VIEW_HEIGHT * PX))
    flat = cv2.warpPerspective(
        image, matrix, size, flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255)
    )
    gray = cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY)
    clean = _remove_shadow(gray)
    # Mực xanh sẫm nhất ở kênh đỏ, nên bút bi xanh nhạt vẫn thấy rõ như bút đen.
    ink = np.minimum(clean, _remove_shadow(flat[..., 2]))
    code = _read_code(gray, clean)
    return PageScan(page, code, flat, ink)


def _remove_shadow(channel: np.ndarray) -> np.ndarray:
    """Chia cho độ sáng của nền giấy để chỗ tối và chỗ sáng như nhau.

    Nền thay đổi chậm nên tính trên ảnh thu nhỏ 4 lần cho nhanh.
    """
    small = cv2.resize(channel, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    small = cv2.medianBlur(cv2.dilate(small, np.ones((11, 11), np.uint8)), 21)
    height, width = channel.shape
    background = cv2.resize(small, (width, height), interpolation=cv2.INTER_LINEAR)
    return cv2.divide(channel, background, scale=255)


def _find_corners(image: np.ndarray) -> tuple[int, dict[int, np.ndarray]]:
    parameters = cv2.aruco.DetectorParameters()
    parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    found, ids, _ = cv2.aruco.ArucoDetector(dictionary, parameters).detectMarkers(image)
    corners = (
        {} if ids is None else dict(zip(ids.flatten().tolist(), (c[0] for c in found), strict=True))
    )
    for page in range(sc.MAX_PAGES):
        if all(marker in corners for marker in sc.markers(page)):
            return page, corners
    raise ValueError("Không thấy đủ 4 ô vuông đen ở góc phiếu. Hãy chụp lại, lấy đủ cả trang.")


def _read_code(*images: np.ndarray) -> tuple[str, int, int] | None:
    """Đọc QR, thử lần lượt từng ảnh ở vài cỡ vì ảnh mờ có khi chỉ đọc được ở một cỡ."""
    left, top = round((sc.QR_X - ORIGIN_X - 2) * PX), round((sc.QR_Y - ORIGIN_Y - 2) * PX)
    side = round((sc.QR_SIZE + 4) * PX)
    for scale in (1, 2, 1.5):
        for image in images:
            crop = image[top : top + side, left : left + side]
            crop = cv2.copyMakeBorder(crop, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255)
            crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            text, *_ = cv2.QRCodeDetector().detectAndDecode(crop)
            code = parse_code(text)
            if code:
                return code
    return None


# --- Đo ô đánh dấu ---


def _outline() -> np.ndarray:
    """Khuôn viền ô, dùng để dò đúng vị trí ô trên ảnh."""
    side = round((sc.BOX + 0.35) * PX)
    mask = np.zeros((side, side), np.float32)
    cv2.rectangle(mask, (1, 1), (side - 2, side - 2), 1.0, 3)
    return mask / mask.sum()


_TEMPLATE = _outline()


def _offsets(ink: np.ndarray, places: np.ndarray) -> np.ndarray:
    """Độ lệch (điểm ảnh) của từng ô so với bố cục, do giấy cong hoặc ảnh méo."""
    dark = (ink < 190).astype(np.float32)
    side = _TEMPLATE.shape[0]
    found, sure = np.zeros_like(places), np.zeros(len(places), bool)
    for index, (x, y) in enumerate(places):
        left, top = round(x - 0.175 * PX) - SEARCH, round(y - 0.175 * PX) - SEARCH
        crop = dark[top : top + side + 2 * SEARCH, left : left + side + 2 * SEARCH]
        if crop.shape != (side + 2 * SEARCH,) * 2:
            continue
        score = cv2.matchTemplate(crop, _TEMPLATE, cv2.TM_CCORR)
        _, best, _, (dx, dy) = cv2.minMaxLoc(score)
        found[index] = dx - SEARCH, dy - SEARCH
        sure[index] = best > 0.6
    if sure.sum() < 4:
        return np.where(sure[:, None], found, 0)
    # Độ lệch thay đổi đều trên trang: khớp một mặt cong trơn rồi bỏ những ô dò nhầm.
    u, v = (places / (VIEW_WIDTH * PX)).T
    terms = np.stack([np.ones_like(u), u, v, u * v, u * u, v * v], axis=1)
    if sure.sum() < 12:
        terms = terms[:, :1]
    good = sure.copy()
    fit = np.zeros_like(found)
    for _ in range(3):
        solution, *_ = np.linalg.lstsq(terms[good], found[good], rcond=None)
        fit = terms @ solution
        close = sure & (np.abs(found - fit).max(axis=1) < 5)
        if close.sum() < max(4, terms.shape[1]):
            break
        good = close
    near = sure & (np.abs(found - fit).max(axis=1) < 6)
    return np.where(near[:, None], found, fit)


def measure(scan: PageScan, layout_page: dict) -> dict[tuple[int, int, int], float]:
    """Tỷ lệ mực trong từng ô: {(câu, dòng, cột): 0 đến 1}."""
    items = sc.boxes(layout_page)
    if not items:
        return {}
    places = np.array([((x - ORIGIN_X) * PX, (y - ORIGIN_Y) * PX) for x, y, *_ in items], float)
    corners = places + _offsets(scan.ink, places)
    inset, inner = INSET * PX, round((sc.BOX - 2 * INSET) * PX)
    result = {}
    for (left, top), (_, _, *key) in zip(corners, items, strict=True):
        x, y = round(left + inset), round(top + inset)
        result[tuple(key)] = float(np.mean(scan.ink[y : y + inner, x : x + inner] < DARK))
    return result


def written(scan: PageScan, area: tuple) -> bool:
    x, y, width, height, _ = area
    top, left = round((y - ORIGIN_Y) * PX), round((x - ORIGIN_X + 1) * PX)
    crop = scan.ink[top : top + round(height * PX), left : left + round((width - 2) * PX)]
    return float(np.mean(crop < DARK)) > WRITTEN


def read_answers(
    scan: PageScan, layout_page: dict, questions: tuple[Question, ...]
) -> dict[int, tuple[Answer, str]]:
    """Câu trả lời của các câu nằm trên trang này, kèm lý do cần xem lại."""
    fills = measure(scan, layout_page)
    writing = {area[4]: written(scan, area) for area in sc.areas(layout_page)}
    indexes = sorted({key[0] for key in fills} | set(writing))
    result = {}
    for index in indexes:
        question = questions[index]
        rows = [
            [fills[index, row, column] for column in range(len(question.choices))]
            for row in range(question.row_count)
        ]
        result[index] = read_answer(question, rows, writing.get(index, False))
    return result


def crop_area(image: np.ndarray, area: tuple) -> np.ndarray:
    """Phần ảnh chỗ viết tay, để cán bộ nhìn và gõ lại."""
    x, y, width, height, _ = area
    left, top = max(0, round((x - ORIGIN_X - 1) * PX)), max(0, round((y - ORIGIN_Y - 1) * PX))
    return image[top : top + round((height + 3) * PX), left : left + round((width + 2) * PX)]
