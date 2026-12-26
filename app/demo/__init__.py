"""Dữ liệu mẫu để xem thử phần mềm: nằm trong thư mục riêng, không lẫn vào dữ liệu thật.

Tên người, câu trả lời và ý kiến đều là dữ liệu giả, sinh ngẫu nhiên.
"""

import random
import shutil
from collections.abc import Callable
from datetime import date, timedelta
from itertools import count
from pathlib import Path

import numpy as np

from app.core.marks import Answer
from app.core.questions import GRID, MULTI, RATING, TEXT, Question
from app.core.roster import SoldierInput
from app.core.surveys import Participant
from app.data.database import Database
from app.data.roster_repository import RosterRepository
from app.data.survey_repository import SurveyRepository
from app.data.template_repository import builtin_templates
from app.demo import photos
from app.paths import ROOT
from app.sheet import compose as sc
from app.sheet.reader import read_page

FOLDER, FILES = "du-lieu-mau", "tep-mau"
PHOTOS = "Ảnh phiếu chờ nhập"  # thư mục con của FILES
VERSION = "2"  # đổi khi nội dung dữ liệu mẫu đổi, để bản cũ trên máy được tạo lại
_VERSION_FILE = "phien-ban.txt"
UNIT_SIZES = (15, 15, 15)
FAMILY = "Nguyễn Trần Lê Phạm Hoàng Vũ Đặng Bùi Đỗ Hồ Ngô Dương".split()
MIDDLE = "Văn Đức Minh Quang Hữu Thanh Xuân Công".split()
GIVEN = (
    "An Bình Cường Dũng Đạt Giang Hải Hùng Khánh Long Nam Phong Quân Sơn Thắng Tuấn Vinh".split()
)
PLACES = ["Hà Nội", "Nghệ An", "Thanh Hóa", "Đà Nẵng", "Huế", "Đồng Nai", "Tây Ninh", "Cần Thơ"]
GUIDE = (
    "Đồng chí trả lời đúng suy nghĩ của mình. Ý kiến được dùng để cải thiện chế độ, "
    "đời sống của đơn vị."
)
# Các đợt: (tên, số ngày trước, thứ tự biểu mẫu có sẵn, mức hài lòng chung từ 0 đến 1)
_SURVEYS = (
    ("Lấy ý kiến quý I", 270, 0, 0.42),
    ("Lấy ý kiến quý II", 180, 0, 0.55),
    ("Lấy ý kiến quý III", 90, 0, 0.7),
)
_WAITING = ("Khảo sát nhanh cuối năm", 0, 1)
_WAITING_COUNT = 8  # số ảnh phiếu có sẵn để thử
_TOPIC_SHIFT = {"Ăn uống, nuôi dưỡng": -0.12, "Chỗ ở, điện nước": -0.16, "Quân y, sức khỏe": 0.1}
_UNIT_SHIFT = (0.06, 0.0, -0.08)
_TEXTS = {
    "Ăn uống, nuôi dưỡng": (
        "Mong bữa sáng có thêm món nước",
        "Thức ăn nên nóng hơn khi trời lạnh",
        "Thêm rau xanh",
    ),
    "Quân trang, vật dụng": ("Đề nghị đổi giày sớm hơn khi hỏng", "Tất nhanh rách"),
    "Chỗ ở, điện nước": ("Quạt trong phòng hay hỏng", "Nước tắm buổi chiều hơi yếu"),
}
_OTHER_TEXTS = (
    "Mong đơn vị tổ chức thêm giải bóng chuyền",
    "Đề nghị sửa quạt phòng ở",
    "Mong được gọi điện về nhà thường xuyên hơn",
    "Muốn được tư vấn học nghề trước khi xuất ngũ",
    "Đề nghị thay đổi thực đơn hằng tuần",
    "Cán bộ quan tâm, chúng tôi yên tâm công tác",
    "Mong có thêm sách báo ở phòng Hồ Chí Minh",
)

Progress = Callable[[int, int], None]


def people(size: int, seed: int, squad_size: int = 5) -> list[SoldierInput]:
    """Chiến sĩ giả, tên ghép ngẫu nhiên."""
    rng = random.Random(seed)
    names: set[str] = set()
    while len(names) < size:
        names.add(" ".join(map(rng.choice, (FAMILY, MIDDLE, GIVEN))))
    rows = []
    for index, name in enumerate(rng.sample(sorted(names), size)):
        leader = index % squad_size == 0
        rows.append(
            SoldierInput(
                name,
                rng.choice(["Hạ sĩ", "Trung sĩ"] if leader else ["Binh nhì", "Binh nhất"]),
                "Tiểu đội trưởng" if leader else "Chiến sĩ",
                rng.choice(PLACES),
                f"Tiểu đội {index // squad_size + 1}",
            )
        )
    return rows


def _level(rng, mood: float) -> int:
    return int(np.clip(round(rng.normal(0.9 + 3 * mood, 0.95)), 0, 4))


def answer(question: Question, rng, mood: float) -> Answer:
    """Một câu trả lời giả. `mood` cao thì hài lòng hơn."""
    mood += _TOPIC_SHIFT.get(question.topic, 0)
    if question.kind == TEXT:
        if rng.random() > 0.35:
            return Answer.blank(question)
        texts = _TEXTS.get(question.topic, _OTHER_TEXTS)
        return Answer((), texts[int(rng.integers(len(texts)))])
    if question.kind in (RATING, GRID):
        return Answer(tuple((_level(rng, mood),) for _ in range(question.row_count)))
    total = len(question.options)
    if question.kind == MULTI:
        size = int(rng.integers(1, min(3, total) + 1))
        chosen = rng.choice(total, size=size, replace=False)
        return Answer((tuple(sorted(int(i) for i in chosen)),))
    # Phương án đầu là tích cực nhất; câu hỏi về điều xấu thì ngược lại.
    bad = any(word in question.content for word in ("xúc phạm", "ngoài quy định", "khó khăn"))
    index = min(total - 1, int(rng.exponential(1.25 - mood)))
    return Answer(((total - 1 - index if bad else index,),))


def create_demo(folder: Path, progress: Progress = lambda *_: None) -> None:
    """Tạo mới toàn bộ dữ liệu mẫu trong `folder`. Chỉ thay thư mục cũ khi đã tạo xong."""
    folder = Path(folder)
    ready = ROOT / FOLDER  # bản cài đặt mang sẵn dữ liệu mẫu đã dựng
    building = folder.with_name(folder.name + ".tam")
    shutil.rmtree(building, ignore_errors=True)
    try:
        if ready != folder and is_current(ready):
            shutil.copytree(ready, building)
        else:
            _build(building, progress)
        old = folder.with_name(folder.name + ".cu")
        shutil.rmtree(old, ignore_errors=True)
        if folder.exists():
            folder.rename(old)
        building.rename(folder)
        shutil.rmtree(old, ignore_errors=True)
    finally:
        shutil.rmtree(building, ignore_errors=True)


def is_current(folder: Path) -> bool:
    mark = Path(folder) / _VERSION_FILE
    return mark.exists() and mark.read_text(encoding="utf-8") == VERSION


def _build(folder: Path, progress: Progress) -> None:
    pictures = folder / FILES / PHOTOS
    pictures.mkdir(parents=True)
    database = Database(folder / "data.db")
    try:
        _fill(database, pictures, progress)
    finally:
        database.close()
    (folder / _VERSION_FILE).write_text(VERSION, encoding="utf-8")


def _fill(database: Database, pictures: Path, progress: Progress) -> None:
    for key, value in (
        ("unit", "Đại đội mẫu"),
        ("superior", "Tiểu đoàn mẫu"),
        ("signer", "Đại úy Nguyễn Văn Mẫu"),
    ):
        database.set_setting(key, value)
    roster, surveys = RosterRepository(database), SurveyRepository(database)
    everyone = people(sum(UNIT_SIZES), 7)
    start = 0
    for unit, size in zip(roster.sub_units(), UNIT_SIZES, strict=True):
        roster.add_many(unit.id, everyone[start : start + size])
        start += size
    members = [
        Participant(s.id, s.full_name, s.rank, s.sub_unit_name, s.squad)
        for s in sorted(roster.soldiers(), key=lambda s: s.id)
    ]
    rng = np.random.default_rng(11)
    total = len(_SURVEYS) + 1 + _WAITING_COUNT
    today = date.today()
    for done, (name, ago, template, mood) in enumerate(_SURVEYS):
        progress(done, total)
        _finished(surveys, name, today - timedelta(days=ago), template, mood, members, rng)
    progress(len(_SURVEYS), total)
    name, ago, template = _WAITING
    questions = builtin_templates()[template].questions
    survey_id = surveys.create(
        name,
        "Đại đội mẫu",
        today - timedelta(days=ago),
        GUIDE,
        questions,
        sc.compose(questions),
        members,
    )
    _photograph(surveys, survey_id, pictures, rng, lambda n: progress(len(_SURVEYS) + 1 + n, total))


def _finished(repo, name, day, template, mood, members, rng) -> None:
    questions = builtin_templates()[template].questions
    layout = sc.compose(questions)
    survey_id = repo.create(name, "Đại đội mẫu", day, GUIDE, questions, layout, members)
    units = {unit: i for i, unit in enumerate(dict.fromkeys(m.unit for m in members))}
    survey = repo.survey(survey_id)
    for paper in repo.papers(survey_id):
        if rng.random() < 0.05:  # vài người vắng
            continue
        feel = mood + _UNIT_SHIFT[units[paper.unit]] + rng.normal(0, 0.1)
        answers = [answer(q, rng, feel) for q in questions]
        pages, images = (), {}
        if paper.number <= 2:  # vài phiếu có ảnh để xem lại
            pages = tuple(range(survey.page_count))
            for page in pages:
                images[page] = read_page(_photo(survey, paper, page, answers, rng)).jpeg()
        repo.save(paper.id, answers, {}, pages, True, images)
    repo.set_closed(survey_id, True)


def _photo(survey, paper, page, answers, rng, angle=None, ink=photos.BLUE_PEN):
    texts = {i: a.text for i, a in enumerate(answers) if a.text}
    sheet = photos.printed(survey, paper, page, texts)
    photos.fill(sheet, survey.layout[page], answers, rng, ink)
    angle = float(rng.uniform(-6, 6)) if angle is None else angle
    return photos.photograph(sheet, rng, angle, bend=float(rng.uniform(0, 2)))


def _photograph(repo, survey_id: int, pictures: Path, rng, progress) -> None:
    """Ảnh phiếu giả để thử đọc: rõ ràng, bỏ trống, đánh dấu hai ô, tô kín để đổi, xoay ngang."""
    survey = repo.survey(survey_id)
    shots = count(1001)
    for number, paper in enumerate(repo.papers(survey_id)[:_WAITING_COUNT]):
        answers = [answer(q, rng, 0.75) for q in survey.questions]
        answers[-1] = Answer((), _OTHER_TEXTS[number % len(_OTHER_TEXTS)] if number % 2 else "")
        if number == 2:
            answers[1] = Answer.blank(survey.questions[1])
        if number == 4:
            answers[0] = Answer(((1, 3),))
        for page in range(survey.page_count):
            texts = {i: a.text for i, a in enumerate(answers) if a.text}
            sheet = photos.printed(survey, paper, page, texts)
            ink = photos.BLACK_PEN if number % 3 == 2 else photos.BLUE_PEN
            photos.fill(sheet, survey.layout[page], answers, rng, ink)
            if number == 6:  # tô kín một ô để đổi lựa chọn
                spare = next(
                    b
                    for b in sc.boxes(survey.layout[page])
                    if b[2] == 0 and b[4] not in answers[0].marks[0]
                )
                photos.mark(sheet, spare[0], spare[1], rng, "full", ink)
            angle = 90.0 if number == 3 else float(rng.uniform(-6, 6))
            image = photos.photograph(sheet, rng, angle, bend=float(rng.uniform(0, 2.5)))
            photos.save(pictures / f"IMG_{next(shots)}.jpg", image)
        progress(number + 1)
