"""Nội dung báo cáo đợt lấy ý kiến, dùng chung cho bản in, PDF, Word và Excel."""

from dataclasses import dataclass, field
from datetime import date

from app.core.questions import GRID, KINDS, RATING, SCALE, TEXT
from app.core.statistics import QuestionStats, Summary, decimal, percent, short_name
from app.core.surveys import Survey


@dataclass(frozen=True)
class Heading:
    text: str


@dataclass(frozen=True)
class Paragraph:
    text: str
    italic: bool = False
    bullet: bool = False


@dataclass(frozen=True)
class Table:
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    widths: tuple[float, ...]
    total: tuple[str, ...] = ()
    left: tuple[int, ...] = (1,)  # các cột chữ căn trái, còn lại căn giữa


@dataclass(frozen=True)
class Bars:
    """Biểu đồ thanh ngang, giá trị từ 0 đến 1."""

    title: str
    rows: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class Options:
    superior: str = ""  # cơ quan cấp trên
    unit: str = ""
    place: str = ""
    signer_title: str = "ĐẠI ĐỘI TRƯỞNG"
    signer: str = ""
    report_date: date = field(default_factory=date.today)
    only_unit: str = ""  # báo cáo riêng một trung đội
    opinions: bool = True
    names: bool = False  # ghi tên người nêu ý kiến
    details: bool = True  # kết quả từng câu


@dataclass(frozen=True)
class Report:
    title: str
    subtitle: str
    options: Options
    blocks: tuple = ()

    @property
    def date_line(self) -> str:
        d = self.options.report_date
        place = self.options.place or "……………"
        return f"{place}, ngày {d.day:02d} tháng {d.month:02d} năm {d.year}"

    @property
    def receivers(self) -> tuple[str, ...]:
        first = self.options.superior or "Cấp trên"
        return f"- {first};", "- Lưu: VT, đơn vị."


def build(survey: Survey, summary: Summary, options: Options) -> Report:
    blocks: list = [Heading("I. TÌNH HÌNH CHUNG")]
    where = f" của {options.only_unit}" if options.only_unit else ""
    blocks.append(
        Paragraph(
            f"Ngày {survey.survey_date:%d/%m/%Y}, đơn vị tổ chức lấy ý kiến chiến sĩ{where} về chế "
            f"độ, quyền lợi và đời sống. Phiếu gồm {len(survey.questions)} câu hỏi. "
            f"Số người được lấy ý kiến: {summary.total}; số phiếu thu về hợp lệ: {summary.done}, "
            f"đạt {percent(summary.rate, 1)}."
        )
    )
    if summary.scale.total:
        blocks.append(
            Paragraph(
                f"Tỷ lệ hài lòng chung: {percent(summary.scale.rate, 1)}; điểm trung bình "
                f"{decimal(summary.scale.average)} trên thang 5."
            )
        )
    if len(summary.units) > 1:
        blocks.append(
            Table(
                ("TT", "Đơn vị", "Số người", "Phiếu thu", "Tỷ lệ thu", "Hài lòng"),
                tuple(
                    (
                        str(n),
                        name,
                        str(total),
                        str(done),
                        percent(done / total if total else None),
                        percent(scale.rate, 1),
                    )
                    for n, (name, total, done, scale) in enumerate(summary.units, start=1)
                ),
                (1, 4, 2, 2, 2, 2),
                (
                    "",
                    "Cộng",
                    str(summary.total),
                    str(summary.done),
                    percent(summary.rate),
                    percent(summary.scale.rate, 1),
                ),
            )
        )
    number = 2
    if summary.topics:
        blocks.append(Heading("II. MỨC ĐỘ HÀI LÒNG THEO NHÓM CHẾ ĐỘ"))
        blocks.append(
            Bars("Tỷ lệ hài lòng", tuple((n, s.rate or 0) for n, s in summary.topics if s.total))
        )
        weak = [(n, s) for n, s in summary.weakest if s.rate is not None and s.rate < 0.8][:3]
        if weak:
            blocks.append(Paragraph("Các nội dung có tỷ lệ hài lòng thấp nhất:"))
            blocks += [
                Paragraph(f"{short_name(n)}: {percent(s.rate, 1)}", bullet=True) for n, s in weak
            ]
        number = 3
    roman = ("", "I", "II", "III", "IV", "V")
    if options.details:
        blocks.append(Heading(f"{roman[number]}. KẾT QUẢ TỪNG CÂU HỎI"))
        ratings = [s for s in summary.questions if s.question.kind == RATING]
        if ratings:
            blocks += _ratings(ratings)
        for item in summary.questions:
            if item.question.kind not in (TEXT, RATING):
                blocks += _question(item)
        number += 1
    if options.opinions:
        written = [s for s in summary.questions if s.opinions]
        blocks.append(Heading(f"{roman[number]}. Ý KIẾN, ĐỀ XUẤT CỦA CHIẾN SĨ"))
        if not written:
            blocks.append(Paragraph("Không có ý kiến ghi trên phiếu."))
        for item in written:
            blocks.append(Paragraph(f"Câu {item.index + 1}. {item.question.content}", italic=True))
            for opinion in item.opinions:
                owner = f" ({opinion.full_name}, {opinion.unit})" if options.names else ""
                blocks.append(Paragraph(f"{opinion.text}{owner}", bullet=True))
    subtitle = "Kết quả lấy ý kiến chiến sĩ về chế độ, quyền lợi"
    return Report("BÁO CÁO", f"{subtitle}\n({survey.name})", options, tuple(blocks))


def _ratings(items: list[QuestionStats]) -> list:
    """Gom các câu về mức hài lòng vào một bảng cho gọn."""
    return [
        Paragraph("Mức độ hài lòng từng nội dung (số người chọn)", italic=True),
        Table(
            ("Câu", "Nội dung", *SCALE, "Tỷ lệ hài lòng"),
            tuple(
                (
                    str(item.index + 1),
                    short_name(item.question.content),
                    *map(str, item.scale.counts),
                    percent(item.scale.rate),
                )
                for item in items
            ),
            (1.1, 4.0, 1.5, 1.5, 1.8, 1.4, 1.4, 1.5),
        ),
    ]


def _question(item: QuestionStats) -> list:
    question = item.question
    title = Paragraph(
        f"Câu {item.index + 1}. {question.content} "
        f"({KINDS[question.kind][0].lower()}, {item.answered} người trả lời)",
        italic=True,
    )
    if question.kind == GRID:
        return [
            title,
            Table(
                ("Nội dung", *SCALE, "Tỷ lệ hài lòng"),
                tuple(
                    (name, *map(str, scale.counts), percent(scale.rate))
                    for name, scale in item.scales
                ),
                (4.6, 1.7, 1.6, 1.6, 1.6, 1.6, 1.6),
                left=(0,),
            ),
        ]
    counts = item.rows[0]
    return [
        title,
        Table(
            ("Phương án", "Số người", "Tỷ lệ"),
            tuple(
                (name, str(n), percent(n / item.answered if item.answered else None, 1))
                for name, n in zip(question.choices, counts, strict=True)
            ),
            (6, 2, 2),
            left=(0,),
        ),
    ]
