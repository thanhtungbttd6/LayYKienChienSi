"""Dàn trang báo cáo A4 theo thể thức văn bản hành chính, dùng cho xem trước, in và PDF."""

from html import escape

from PySide6.QtCore import QRectF, QSizeF
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QColor,
    QFont,
    QPalette,
    QTextCursor,
    QTextDocument,
    QTextFormat,
)

from app.reports.model import Bars, Heading, Paragraph, Report, Table
from app.sheet.canvas import CENTER, GRAY, Canvas

FONT = "Tinos"
LEFT, TOP, RIGHT, BOTTOM = 30.0, 20.0, 15.0, 20.0  # lề, mm
POINT = 25.4 / 72  # mm


def _table(table: Table) -> str:
    total = sum(table.widths)
    head = "".join(
        f'<th width="{100 * w / total:.1f}%" bgcolor="#EDEFF2" style="padding:3px;">'
        f"{escape(name)}</th>"
        for name, w in zip(table.columns, table.widths, strict=True)
    )
    parts = [
        '<table width="100%" border="1" cellspacing="0" cellpadding="3" '
        'style="border-collapse:collapse; border-color:#333; font-size:12pt; margin-top:4px; '
        f'margin-bottom:8px;"><thead><tr>{head}</tr></thead>'
    ]
    rows = [(row, False) for row in table.rows]
    if table.total:
        rows.append((table.total, True))
    for row, bold in rows:
        cells = []
        for index, value in enumerate(row):
            side = "left" if index in table.left else "center"
            text = f"<b>{escape(value)}</b>" if bold else escape(value)
            cells.append(f'<td align="{side}" valign="middle">{text}</td>')
        parts.append(f"<tr>{''.join(cells)}</tr>")
    return "".join(parts) + "</table>"


def _bars(bars: Bars) -> str:
    rows = []
    for name, value in bars.rows:
        share = max(1, min(100, round(value * 100)))
        rest = f'<td width="{100 - share}%" bgcolor="#EEF0F3"></td>' if share < 100 else ""
        bar = (
            '<table width="100%" cellspacing="0" cellpadding="0"><tr>'
            f'<td width="{share}%" bgcolor="#E9B93A" style="font-size:9pt;">&nbsp;</td>{rest}'
            "</tr></table>"
        )
        text = f"{100 * value:.1f}%".replace(".", ",")
        rows.append(
            f'<tr><td width="36%" valign="middle">{escape(name)}</td>'
            f'<td width="50%" valign="middle">{bar}</td>'
            f'<td width="14%" align="right" valign="middle"><b>{text}</b></td></tr>'
        )
    return (
        '<table width="100%" cellspacing="0" cellpadding="3" style="font-size:12pt; '
        f'margin-top:4px; margin-bottom:6px;">{"".join(rows)}</table>'
    )


def to_html(report: Report) -> str:
    o = report.options
    subtitle = "<br>".join(map(escape, report.subtitle.split("\n")))
    parts = [
        f"<html><body style=\"font-family:'{FONT}'; font-size:14pt; color:#000;\">",
        '<table width="100%" cellspacing="0" cellpadding="0"><tr>'
        f'<td width="40%" align="center" style="font-size:12pt;">{escape(o.superior.upper())}<br>'
        f"<b><u>{escape(o.unit.upper())}</u></b><br><br>Số:&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/BC</td>"
        '<td width="60%" align="center" style="font-size:12pt;">'
        "<b>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</b><br>"
        '<b style="font-size:13pt;"><u>Độc lập - Tự do - Hạnh phúc</u></b><br><br>'
        f'<i style="font-size:13pt;">{escape(report.date_line)}</i></td></tr></table>',
        f'<p align="center" style="margin-top:16px; margin-bottom:8px;"><b>{report.title}<br>'
        f"{subtitle}</b></p>",
    ]
    for block in report.blocks:
        if isinstance(block, Heading):
            parts.append(
                f'<p style="margin-top:10px; margin-bottom:3px;"><b>{escape(block.text)}</b></p>'
            )
        elif isinstance(block, Paragraph):
            text = escape(block.text)
            if block.italic:
                text = f"<b><i>{text}</i></b>"
            if block.bullet:
                parts.append(f'<p style="margin:2px 0 2px 28px;">- {text}</p>')
            else:
                indent = "" if block.italic else " text-indent:36px;"
                parts.append(f'<p align="justify" style="margin:4px 0;{indent}">{text}</p>')
        elif isinstance(block, Table):
            parts.append(_table(block))
        elif isinstance(block, Bars):
            parts.append(_bars(block))
    receivers = "<br>".join(map(escape, report.receivers))
    parts.append(
        '<p style="font-size:4pt;">&nbsp;</p>'
        '<table width="100%" cellspacing="0" cellpadding="0" style="margin-top:14px;"><tr>'
        '<td width="45%" valign="top" style="font-size:11pt;">'
        f"<b><i>Nơi nhận:</i></b><br>{receivers}</td>"
        f'<td width="55%" align="center" valign="top"><b>{escape(o.signer_title.upper())}</b>'
        f"<br><br><br><br><b>{escape(o.signer)}</b></td></tr></table></body></html>"
    )
    return "".join(parts)


class Pages:
    """Báo cáo đã chia trang. `draw(n)` vẽ trang n lên `Canvas`."""

    def __init__(self, report: Report):
        # Dàn trang theo point (72 trên inch) rồi phóng khi vẽ, để mọi thiết bị ngắt trang như nhau.
        self.document = QTextDocument()
        self.document.setDocumentMargin(0)
        self.document.setDefaultFont(QFont(FONT, 14))
        self.document.setUseDesignMetrics(True)
        self._dpi = 96.0  # QTextDocument đổi pt sang điểm ảnh theo tỷ lệ này
        width, height = (
            (side - a - b) / 25.4 * self._dpi
            for side, a, b in ((210.0, LEFT, RIGHT), (297.0, TOP, BOTTOM))
        )
        self.width, self.height = width, height
        self.document.setHtml(to_html(report))
        self.document.setPageSize(QSizeF(width, height))
        self._headings = {b.text for b in report.blocks if isinstance(b, Heading)}
        self._keep_tables_whole()
        self.count = self.document.pageCount()

    def _keep_tables_whole(self) -> None:
        """Bảng bị cắt giữa hai trang thì đẩy cả tên và bảng sang trang sau."""
        layout = self.document.documentLayout()
        block = self.document.begin()
        while block.isValid():
            following = block.next()
            inside = QTextCursor(block).currentTable()
            table = QTextCursor(following).currentTable() if following.isValid() else None
            if table and not inside:
                top = layout.blockBoundingRect(block).top()
                bottom = layout.frameBoundingRect(table).bottom() - 1
                fits = bottom - top < 0.6 * self.height
                if fits and int(top // self.height) != int(bottom // self.height):
                    before = block.previous()  # tên mục đứng ngay trên thì đi cùng
                    heading = before.isValid() and before.text() in self._headings
                    cursor = QTextCursor(before if heading else block)
                    form = cursor.blockFormat()
                    form.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
                    cursor.setBlockFormat(form)
            block = following

    def draw(self, canvas: Canvas, page: int) -> None:
        painter = canvas.painter
        painter.save()
        scale = canvas.dpi / self._dpi
        painter.translate(LEFT * canvas.scale, TOP * canvas.scale)
        painter.scale(scale, scale)
        painter.translate(0, -page * self.height)
        area = QRectF(0, page * self.height, self.width, self.height)
        painter.setClipRect(area)
        context = QAbstractTextDocumentLayout.PaintContext()
        context.clip = area
        context.palette.setColor(QPalette.ColorRole.Text, QColor("#000000"))
        self.document.documentLayout().draw(painter, context)
        painter.restore()
        if page:
            canvas.text(LEFT, 9, 210 - LEFT - RIGHT, 6, str(page + 1), 11, align=CENTER, color=GRAY)

    def drawers(self):
        for page in range(self.count):
            yield lambda c, n=page: self.draw(c, n)
