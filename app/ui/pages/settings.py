"""Cài đặt: đơn vị, lời dặn trên phiếu, âm thanh, sao lưu, dữ liệu mẫu."""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.data.backup import restore_backup, save_backup
from app.data.database import Database
from app.demo import FILES
from app.ui import dialogs, sound
from app.ui.forms import documents
from app.ui.pages.reports import FIELDS
from app.ui.pages.templates import GUIDE
from app.ui.widgets import IconBadge, PageHeader, Panel, button, label, scroll

BACKUP_FILTER = "Bản sao lưu (*.zip *.db)"
MAX_GUIDE = 260


class SettingsPage(QWidget):
    restored = Signal()
    open_demo = Signal(bool)  # True là tạo lại từ đầu

    def __init__(self, database: Database, busy: Callable[[], bool], demo: bool = False):
        super().__init__()
        self.db = database
        self._busy = busy
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 0, 12, 4)
        outer.setSpacing(0)
        self.save_button = button("Lưu thay đổi", "save", "primary", self.save)
        outer.addWidget(
            PageHeader("Cài đặt", "Đơn vị, phiếu in, âm thanh và dữ liệu", self.save_button)
        )
        content = QWidget()
        columns = QHBoxLayout(content)
        columns.setContentsMargins(0, 0, 0, 8)
        columns.setSpacing(0)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(0)
        right.setSpacing(0)
        left.addWidget(self._unit_panel())
        left.addWidget(self._guide_panel())
        left.addStretch()
        # Khi xem dữ liệu mẫu thì ẩn phần sao lưu, tránh phục hồi dữ liệu thật vào nhầm chỗ.
        backup = self._backup_panel()
        backup.setHidden(demo)
        right.addWidget(backup)
        right.addWidget(self._demo_panel(demo))
        right.addWidget(self._sound_panel())
        right.addStretch()
        columns.addLayout(left, 1)
        columns.addLayout(right, 1)
        self.area = scroll(content)
        outer.addWidget(self.area, 1)

    @staticmethod
    def _panel(icon: str, title: str, text: str) -> Panel:
        panel = Panel(padding=18)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(IconBadge(icon, 40), alignment=Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(label(title, "heading"))
        texts.addWidget(label(text, "muted", wrap=True))
        row.addLayout(texts, 1)
        panel.body.addLayout(row)
        return panel

    def _unit_panel(self) -> Panel:
        panel = self._panel("building-2", "Đơn vị và người ký", "In ở đầu phiếu và trong báo cáo.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        self.fields: dict[str, QLineEdit] = {}
        order = ("unit", "superior", "signer_title", "signer", "place")
        for index, key in enumerate(order):
            text, hint = FIELDS[key]
            edit = QLineEdit()
            edit.setMaxLength(100)
            edit.setPlaceholderText(hint)
            edit.setAccessibleName(text)
            edit.textChanged.connect(self._changed)
            self.fields[key] = edit
            row, column = divmod(index, 2)
            grid.addWidget(label(text, "label"), row * 2, column)
            grid.addWidget(edit, row * 2 + 1, column)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        panel.body.addLayout(grid)
        return panel

    def _guide_panel(self) -> Panel:
        panel = self._panel(
            "message-square-text",
            "Lời dặn trên phiếu",
            "In dưới phần họ tên. Vẫn sửa được khi tạo từng đợt.",
        )
        self.guide = QPlainTextEdit()
        self.guide.setFixedHeight(84)
        self.guide.setTabChangesFocus(True)
        self.guide.setAccessibleName("Lời dặn trên phiếu")
        self.guide.textChanged.connect(self._changed)
        panel.body.addWidget(self.guide)
        panel.body.addWidget(
            button("Về lời dặn mặc định", "rotate-ccw", "flat", self._default_guide),
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        return panel

    def _sound_panel(self) -> Panel:
        panel = self._panel(
            "volume-2", "Âm thanh", "Tiếng khi bấm nút, mở hộp thoại và báo kết quả."
        )
        self.sound_box = QCheckBox("Bật âm thanh")
        self.sound_box.clicked.connect(self._set_sound)
        panel.body.addWidget(self.sound_box)
        return panel

    def _demo_panel(self, demo: bool) -> Panel:
        panel = self._panel(
            "database",
            "Dữ liệu mẫu",
            "45 chiến sĩ giả, các đợt đã có kết quả và một đợt chờ nhập kèm sẵn ảnh phiếu. "
            "Nằm riêng, không đụng đến dữ liệu của bạn.",
        )
        row = QHBoxLayout()
        text, icon = ("Tạo lại dữ liệu mẫu", "rotate-ccw") if demo else ("Xem dữ liệu mẫu", "eye")
        row.addWidget(button(text, icon, on_click=lambda: self.open_demo.emit(demo)))
        if demo:
            row.addWidget(button("Mở ảnh phiếu mẫu", "folder-open", on_click=self._open_samples))
        row.addStretch()
        panel.body.addLayout(row)
        return panel

    def _backup_panel(self) -> Panel:
        panel = self._panel(
            "archive-restore",
            "Sao lưu và phục hồi",
            "Gồm danh sách, biểu mẫu, các đợt, kết quả và ảnh phiếu trong một tệp. "
            "Nên chép tệp này sang USB hoặc máy khác.",
        )
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(button("Sao lưu ngay", "save", "soft", self.backup))
        row.addWidget(button("Phục hồi", "archive-restore", on_click=self.restore))
        row.addWidget(button("", "folder-open", "icon", self._open_folder, "Mở thư mục dữ liệu"))
        row.addStretch()
        panel.body.addLayout(row)
        self.backup_note = label("", "muted", wrap=True)
        panel.body.addWidget(self.backup_note)
        return panel

    # --- Nạp và lưu ---

    def reset(self, **_) -> None:
        self.area.verticalScrollBar().setValue(0)

    def on_show(self) -> None:
        for key, edit in self.fields.items():
            edit.setText(self.db.get_setting(key))
        self.guide.setPlainText(self.db.get_setting("guide") or GUIDE)
        self.sound_box.setChecked(sound.is_enabled())
        self._show_backups()
        self._changed()

    def _values(self) -> dict[str, str]:
        values = {key: " ".join(edit.text().split()) for key, edit in self.fields.items()}
        guide = " ".join(self.guide.toPlainText().split())[:MAX_GUIDE]
        values["guide"] = "" if guide == GUIDE else guide
        return values

    @property
    def dirty(self) -> bool:
        return any(self.db.get_setting(key) != value for key, value in self._values().items())

    def _changed(self) -> None:
        self.save_button.setEnabled(self.dirty)

    def _default_guide(self) -> None:
        self.guide.setPlainText(GUIDE)

    def save(self) -> None:
        for key, value in self._values().items():
            self.db.set_setting(key, value)
        self._changed()
        dialogs.toast(self, "Đã lưu cài đặt")

    def may_leave(self) -> bool:
        if not self.dirty:
            return True
        text = "Bạn đã sửa cài đặt nhưng chưa bấm Lưu thay đổi."
        if dialogs.confirm(self, "leave", "Bỏ thay đổi chưa lưu?", text, "Bỏ thay đổi", "Ở lại"):
            self.on_show()
            return True
        return False

    def _set_sound(self, on: bool) -> None:
        sound.set_enabled(on)
        self.db.set_setting("sound", "1" if on else "0")
        sound.play("info")

    # --- Sao lưu ---

    def _show_backups(self) -> None:
        text = "Mỗi ngày dùng, phần mềm tự lưu một bản không kèm ảnh, giữ 10 bản gần nhất."
        last = self.db.get_setting("last_backup")
        if last:
            text = (
                f"Lần sao lưu gần nhất: {datetime.fromisoformat(last):%H:%M ngày %d/%m/%Y}. {text}"
            )
        else:
            text = f"Chưa sao lưu ra tệp lần nào. {text}"
        self.backup_note.setText(text)

    def _open_samples(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.db.path.parent / FILES)))

    def _open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.db.path.parent)))

    def backup(self) -> None:
        name = f"Sao luu lay y kien {datetime.now():%Y-%m-%d}.zip"
        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu bản sao lưu", str(Path(documents()) / name), "Bản sao lưu (*.zip)"
        )
        if path:
            self.save_to(Path(path))

    def save_to(self, path: Path) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            images = save_backup(self.db, path)
        except OSError:
            logging.exception("Không sao lưu được")
            images = None
        finally:
            QApplication.restoreOverrideCursor()
        if images is None:
            text = "Kiểm tra ổ đĩa còn chỗ trống và có quyền ghi, rồi thử lại."
            dialogs.inform(self, "error", "Chưa sao lưu được", text)
            return
        self.db.set_setting("last_backup", datetime.now().isoformat(timespec="seconds"))
        self._show_backups()
        dialogs.inform(
            self, "success", "Đã sao lưu", f"Dữ liệu và {images} ảnh phiếu nằm ở:\n{path}"
        )

    def restore(self) -> None:
        if self._busy():
            text = "Phần mềm đang đọc ảnh phiếu. Hãy đợi đọc xong rồi phục hồi."
            dialogs.inform(self, "warning", "Chưa phục hồi được", text)
            return
        path, _ = QFileDialog.getOpenFileName(self, "Chọn bản sao lưu", documents(), BACKUP_FILTER)
        if path:
            self.restore_from(Path(path))

    def _confirm_restore(self, soldiers: int, surveys: int) -> bool:
        text = (
            f"Bản sao lưu có {soldiers} chiến sĩ và {surveys} đợt lấy ý kiến. "
            "Toàn bộ dữ liệu hiện tại sẽ được thay thế. Bản hiện tại được tự lưu lại trước."
        )
        return dialogs.confirm(self, "warning", "Phục hồi dữ liệu?", text, "Phục hồi")

    def restore_from(self, path: Path) -> None:
        try:
            done = restore_backup(self.db, path, self._confirm_restore)
        except ValueError as error:
            dialogs.inform(self, "error", "Không phục hồi được", str(error))
            return
        except OSError:
            logging.exception("Không phục hồi được")
            text = (
                "Kiểm tra ổ đĩa còn chỗ trống và không mở ảnh phiếu ở phần mềm khác, rồi thử lại."
            )
            dialogs.inform(self, "error", "Không phục hồi được", text)
            return
        if not done:
            return
        sound.set_enabled(self.db.get_setting("sound", "1") == "1")
        self.restored.emit()
        self.on_show()
        text = "Dữ liệu trước khi phục hồi nằm trong thư mục backups, dùng lại được khi cần."
        dialogs.inform(self, "success", "Đã phục hồi dữ liệu", text)
