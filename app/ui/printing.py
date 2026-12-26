"""In ra máy in hoặc lưu PDF, dùng chung cho phiếu và báo cáo."""

import logging
from collections.abc import Callable, Iterable
from pathlib import Path

from PySide6.QtCore import QMarginsF, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

from app.sheet.canvas import Draw, paint_pages, write_pdf
from app.ui import dialogs


def safe_name(text: str) -> str:
    """Bỏ ký tự Windows không cho dùng trong tên tệp."""
    return " ".join("".join(" " if c in '\\/:*?"<>|' else c for c in text).split())[:100]


def ask_path(parent: QWidget, title: str, name: str, kind: str) -> Path | None:
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    path, _ = QFileDialog.getSaveFileName(parent, title, str(Path(folder) / safe_name(name)), kind)
    return Path(path) if path else None


def save_file(parent: QWidget, path: Path, write: Callable[[Path], None]) -> bool:
    """Ghi tệp, báo lỗi dễ hiểu nếu không ghi được, xong thì hỏi mở tệp."""
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        write(path)
        failed = False
    except OSError:
        logging.exception("Không ghi được tệp")
        failed = True
    finally:
        QApplication.restoreOverrideCursor()
    if failed:
        text = "Tệp có thể đang mở ở phần mềm khác. Hãy đóng tệp hoặc chọn tên khác."
        dialogs.inform(parent, "error", "Chưa lưu được tệp", text)
        return False
    if dialogs.confirm(parent, "success", "Đã lưu tệp", str(path), "Mở tệp", "Đóng"):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
    return True


def save_pdf(parent: QWidget, name: str, pages: Callable[[], Iterable[Draw]]) -> bool:
    path = ask_path(parent, "Lưu PDF", f"{name}.pdf", "Tệp PDF (*.pdf)")
    return bool(path) and save_file(parent, path, lambda p: write_pdf(p, name, pages()))


def print_pages(parent: QWidget, name: str, pages: Callable[[], Iterable[Draw]]) -> bool:
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setDocName(safe_name(name))
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    printer.setFullPage(True)
    printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
    dialog = QPrintDialog(printer, parent)
    if not dialog.exec():
        return False
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    painter = QPainter()
    try:
        done = painter.begin(printer)
        if done:
            paint_pages(painter, printer, printer.resolution(), pages())
            done = painter.end()
    except OSError:
        logging.exception("Không in được")
        done = False
    finally:
        if painter.isActive():
            painter.end()
        QApplication.restoreOverrideCursor()
    if done:
        dialogs.toast(parent, "Đã gửi tới máy in")
    else:
        text = "Kiểm tra máy in đã bật và còn giấy, hoặc lưu PDF rồi in từ tệp."
        dialogs.inform(parent, "error", "Chưa in được", text)
    return done
