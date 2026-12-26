"""Màu sắc, phông chữ và kiểu dáng chung của giao diện."""

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from app.paths import ASSETS

BACKGROUND = "#F3F4F6"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F9FAFB"
BORDER = "#E6E8EC"
BORDER_STRONG = "#CDD2D9"
TEXT = "#23272F"
TEXT_MUTED = "#626B79"
TEXT_DISABLED = "#A3AAB5"
ACCENT = "#F7CE5B"
ACCENT_HOVER = "#FAD97C"
ACCENT_PRESSED = "#EBBD40"
ACCENT_LIGHT = "#FBE39A"
ACCENT_SOFT = "#FFF6D9"
ACCENT_DARK = "#7F5A00"  # chữ và icon vàng trên nền sáng
SLATE = "#39414E"  # nét đậm: viền khi chọn bằng bàn phím, ô đã đánh dấu
MOSS = "#2C7A58"  # trạng thái xong
MOSS_SOFT = "#E4F4EB"
DANGER = "#B93C36"
DANGER_SOFT = "#FDEBEA"
WARNING = "#935600"
WARNING_SOFT = "#FFEFD2"
INFO = "#1F6F80"
INFO_SOFT = "#E3F1F4"
# Thang hài lòng 5 bậc: đỏ gạch, xám ở giữa, xanh lam. Luôn kèm chữ và số.
CHART_SCALE = ("#C4523C", "#E9A592", "#D6D9DE", "#6FB2C1", "#1F7A8C")
CHART_BAR = "#E9B93A"
CHART_TRACK = "#EEF0F3"
SHADOW = "#1F2937"

FONT_FAMILY = "Be Vietnam Pro"

_STYLE = f"""
* {{ font-family: "{FONT_FAMILY}"; font-size: 14px; color: {TEXT}; }}
QWidget#window {{ background: {BACKGROUND}; }}
QLabel {{ background: transparent; }}
QLabel[role="display"] {{ font-size: 32px; font-weight: 700; }}
QLabel[role="figure"] {{ font-size: 48px; font-weight: 700; }}
QLabel[role="number"] {{ font-size: 24px; font-weight: 600; }}
QLabel[role="title"] {{ font-size: 22px; font-weight: 700; }}
QLabel[role="heading"] {{ font-size: 17px; font-weight: 600; }}
QLabel[role="label"] {{ font-weight: 600; }}
QLabel[role="muted"] {{ color: {TEXT_MUTED}; }}
QLabel[role="lead"] {{ font-size: 16px; color: {TEXT_MUTED}; }}
QLabel[role="group"] {{ color: {ACCENT_DARK}; font-weight: 600; }}
QLabel[role="error"] {{ color: {DANGER}; }}
QLabel[role="chip"] {{
    background: {MOSS_SOFT}; color: {MOSS}; font-weight: 600;
    border-radius: 13px; padding: 4px 12px;
}}

QLabel[role="chip-error"] {{
    background: {DANGER_SOFT}; color: {DANGER}; font-weight: 600;
    border-radius: 13px; padding: 4px 12px;
}}
QLabel[role="short"] {{ font-size: 17px; font-weight: 600; color: {DANGER}; }}
QLabel[role="page"] {{ background: {SURFACE}; border: 1px solid {BORDER_STRONG}; }}
QFrame[role="divider"] {{ background: {BORDER}; }}
QLabel[role="passage"] {{
    background: {ACCENT_SOFT}; border-left: 3px solid {ACCENT}; padding: 6px 10px;
}}
QLabel[role="option-text"] {{ padding: 6px 13px; }}
QFrame[role="problem"] {{
    background: {WARNING_SOFT}; border: 1px solid {WARNING}; border-radius: 12px;
}}

QPushButton {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 14px;
    padding: 0 16px; min-height: 40px; font-weight: 600;
}}
QPushButton:hover {{ background: {SURFACE_ALT}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT_SOFT}; }}
QPushButton:focus {{ border: 2px solid {SLATE}; padding: 0 15px; }}
QPushButton:disabled {{ color: {TEXT_DISABLED}; background: {BACKGROUND}; border-color: {BORDER}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; }}
QPushButton[kind="primary"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[kind="primary"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[kind="primary"]:focus {{ border-color: {SLATE}; }}
QPushButton[kind="primary"]:disabled {{
    background: #F7EDCF; border-color: #F7EDCF; color: #A0946F;
}}
QPushButton[kind="danger"] {{ background: {DANGER}; border-color: {DANGER}; color: {SURFACE}; }}
QPushButton[kind="danger"]:hover {{ background: #A2322D; }}
QPushButton[kind="danger"]:focus {{ border-color: {TEXT}; }}
QPushButton[kind="corner"] {{
    background: transparent; border: none; border-radius: 6px; padding: 0; min-height: 0;
}}
QPushButton[kind="corner"]:hover {{ background: {ACCENT_SOFT}; }}
QPushButton[kind="icon"] {{ padding: 0; min-width: 40px; max-width: 40px; }}
QPushButton[kind="hero"] {{
    background: {ACCENT}; border-color: {ACCENT}; border-radius: 16px;
    min-height: 54px; padding: 0 28px; font-size: 17px;
}}
QPushButton[kind="hero"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[kind="hero"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[kind="hero"]:focus {{ border-color: {SLATE}; padding: 0 27px; }}

QPushButton[kind="choice"] {{
    padding: 0; min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px;
    border-radius: 20px; color: {TEXT_MUTED};
}}
QPushButton[kind="choice"]:checked {{
    background: {MOSS}; border-color: {MOSS}; color: {SURFACE};
}}
QPushButton[kind="step"], QPushButton[kind="chip"] {{
    border-radius: 18px; min-height: 34px; padding: 0 14px;
}}
QPushButton[kind="step"]:disabled {{ color: {TEXT_MUTED}; border-color: {BORDER}; }}
QPushButton[kind="step"]:checked, QPushButton[kind="step"]:checked:disabled {{
    background: {ACCENT_SOFT}; border: 2px solid {ACCENT}; color: {TEXT};
}}
QPushButton[kind="chip"]:checked {{
    background: {ACCENT}; border: 1px solid {ACCENT_PRESSED}; color: {TEXT};
}}
QPushButton[kind="soft"] {{ background: {ACCENT_SOFT}; border-color: {ACCENT_LIGHT}; }}
QPushButton[kind="soft"]:hover {{ background: {ACCENT_LIGHT}; }}
QPushButton[kind="flat"] {{ background: transparent; border: none; }}
QPushButton[kind="flat"]:hover {{ background: {BACKGROUND}; }}
QPushButton[kind="tiny"] {{
    background: transparent; border: none; border-radius: 9px; padding: 0;
    min-width: 32px; max-width: 32px; min-height: 32px; max-height: 32px;
}}
QPushButton[kind="tiny"]:hover {{ background: {ACCENT_SOFT}; }}
QPushButton[kind="tiny"]:focus {{ border: 2px solid {SLATE}; }}
QLabel[role="chip-accent"] {{
    background: {ACCENT_SOFT}; color: {ACCENT_DARK}; font-weight: 600;
    border-radius: 13px; padding: 4px 12px;
}}
QLabel[role="chip-warning"] {{
    background: {WARNING_SOFT}; color: {WARNING}; font-weight: 600;
    border-radius: 13px; padding: 4px 12px;
}}
QLabel[role="chip-muted"] {{
    background: {BACKGROUND}; color: {TEXT_MUTED}; font-weight: 600;
    border-radius: 13px; padding: 4px 12px;
}}
QFrame#sidebar {{ background: {SURFACE}; border: none; border-right: 1px solid {BORDER}; }}
QFrame[role="row"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame[role="row"]:hover {{ border-color: {ACCENT}; }}
QFrame[role="row-on"] {{
    background: {ACCENT_SOFT}; border: 2px solid {ACCENT}; border-radius: 14px;
}}
QFrame[role="doubt"] {{
    background: {WARNING_SOFT}; border: 1px solid #EBC57F; border-radius: 14px;
}}
QLabel[role="crop"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; }}
QCheckBox {{ spacing: 10px; font-weight: 600; }}
QCheckBox::indicator {{
    width: 20px; height: 20px; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
    background: {SURFACE};
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:focus {{ border: 2px solid {SLATE}; width: 18px; height: 18px; }}
QCheckBox::indicator:checked {{
    background: {SLATE}; border-color: {SLATE}; image: url("%CHECK%");
}}
QFrame[role="option"] {{
    background: {SURFACE_ALT}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QFrame[role="answer"] {{
    background: {MOSS_SOFT}; border: 2px solid {SLATE}; border-radius: 12px;
}}
QLabel[role="letter"] {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 15px;
    color: {TEXT_MUTED}; font-weight: 600;
}}
QLabel[role="letter-on"] {{
    background: {MOSS}; border-radius: 15px; color: {SURFACE}; font-weight: 600;
}}

QLineEdit, QComboBox, QAbstractSpinBox {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 12px;
    padding: 0 12px; min-height: 38px; selection-background-color: {ACCENT};
    selection-color: {TEXT};
}}
QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover {{ border-color: {ACCENT}; }}
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus {{
    border: 2px solid {ACCENT}; padding: 0 11px;
}}
QAbstractSpinBox QLineEdit, QAbstractSpinBox QLineEdit:focus {{
    border: none; padding: 0; min-height: 30px; background: transparent;
}}
QDateEdit::drop-down {{ border: none; width: 30px; }}
QDateEdit::down-arrow {{ image: url("%CHEVRON%"); width: 16px; height: 16px; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {SURFACE_ALT}; }}
QCalendarWidget QToolButton {{
    border: none; border-radius: 8px; padding: 6px 10px; font-weight: 600;
}}
QCalendarWidget QToolButton:hover {{ background: {ACCENT_SOFT}; }}
QCalendarWidget QAbstractItemView {{
    selection-background-color: {ACCENT}; selection-color: {TEXT};
}}
QLineEdit[invalid="true"], QComboBox[invalid="true"] {{ border: 2px solid {DANGER}; }}
QPlainTextEdit {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 10px;
    padding: 5px 8px; selection-background-color: {ACCENT}; selection-color: {TEXT};
}}
QPlainTextEdit:hover {{ border-color: {ACCENT}; }}
QPlainTextEdit:focus {{ border: 2px solid {ACCENT}; padding: 4px 7px; }}
QPlainTextEdit[invalid="true"] {{ border: 2px solid {DANGER}; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{ image: url("%CHEVRON%"); width: 16px; height: 16px; }}
QComboBox QLineEdit {{ border: none; padding: 0; min-height: 30px; background: transparent; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; padding: 4px; outline: none;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 8px; }}

QTableView, QListWidget, QTreeWidget {{
    background: {SURFACE}; border: none; outline: none;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QListWidget::item {{ min-height: 42px; padding: 0 10px; border-radius: 10px; }}
QListWidget::item:hover {{ background: {SURFACE_ALT}; }}
QListWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QTableView::item {{ padding: 0 9px; }}
QHeaderView {{ background: {SURFACE_ALT}; border: none; }}
QHeaderView::section {{
    background: {SURFACE_ALT}; color: {TEXT_MUTED}; font-weight: 600; border: none;
    border-bottom: 1px solid {BORDER}; padding: 0 12px; min-height: 42px;
}}
QHeaderView::section:hover {{ color: {TEXT}; }}
QHeaderView::up-arrow {{ image: url("%UP%"); width: 14px; height: 14px; }}
QHeaderView::down-arrow {{ image: url("%DOWN%"); width: 14px; height: 14px; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle {{ background: {BORDER_STRONG}; border-radius: 4px; }}
QScrollBar::handle:hover {{ background: #AEB6C1; }}
QScrollBar::handle:vertical {{ min-height: 36px; }}
QScrollBar::handle:horizontal {{ min-width: 36px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QProgressBar {{
    background: {BORDER}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QMenu {{
    background: {SURFACE}; border: 1px solid {BORDER_STRONG}; border-radius: 12px; padding: 6px;
}}
QMenu::item {{ padding: 9px 26px 9px 10px; border-radius: 9px; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; }}
QMenu::icon {{ padding-left: 10px; }}
QTreeWidget {{ border: 1px solid {BORDER}; border-radius: 12px; padding: 4px; }}
QTreeWidget::item {{ min-height: 32px; border-radius: 8px; }}
QTreeWidget::item:hover {{ background: {SURFACE_ALT}; }}
QTreeWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; }}
QTreeView::indicator {{
    width: 18px; height: 18px; border: 1px solid {BORDER_STRONG}; border-radius: 6px;
    background: {SURFACE};
}}
QTreeView::indicator:checked {{
    background: {SLATE}; border-color: {SLATE}; image: url("%CHECK%");
}}
QTreeView::indicator:indeterminate {{ background: {ACCENT}; border-color: {ACCENT_PRESSED}; }}
QToolTip {{
    background: {TEXT}; color: {SURFACE}; border: none; padding: 6px 8px;
}}
"""


def apply(app: QApplication) -> None:
    for path in sorted((ASSETS / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
    font = QFont(FONT_FAMILY)
    font.setPixelSize(14)
    app.setFont(font)
    app.setStyle("Fusion")
    style = _STYLE
    # QSS không đổi được màu SVG, nên các mũi tên dùng tệp riêng đã tô màu.
    for token, name in (
        ("%CHEVRON%", "chevron"),
        ("%UP%", "sort-up"),
        ("%DOWN%", "sort-down"),
        ("%CHECK%", "check"),
    ):
        style = style.replace(token, (ASSETS / "icons" / "qss" / f"{name}.svg").as_posix())
    app.setStyleSheet(style)
