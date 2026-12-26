"""Cây chọn người theo đơn vị, tiểu đội."""

from collections.abc import Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.roster import Soldier
from app.core.surveys import Participant
from app.core.vietnamese import contains_words, name_key, text_key
from app.ui import icons, theme
from app.ui.widgets import button, label

_ITEM = Qt.ItemDataRole.UserRole
_ON, _OFF = Qt.CheckState.Checked, Qt.CheckState.Unchecked


def participant(soldier: Soldier) -> Participant:
    return Participant(
        soldier.id, soldier.full_name, soldier.rank, soldier.sub_unit_name, soldier.squad
    )


class PeoplePicker(QWidget):
    """Đánh dấu cả đơn vị hoặc từng người."""

    changed = Signal(int)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm tên, tiểu đội…")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(
            icons.icon("search", theme.TEXT_MUTED), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.textChanged.connect(self._filter)
        row.addWidget(self.search, 1)
        row.addWidget(button("Chọn hết", on_click=lambda: self.set_all(True)))
        row.addWidget(button("Bỏ hết", on_click=lambda: self.set_all(False)))
        layout.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(2)
        self.tree.setIndentation(24)
        self.tree.setAccessibleName("Người tham gia")
        self.tree.itemChanged.connect(self._item_changed)
        layout.addWidget(self.tree, 1)
        self.status = label("", "muted")
        layout.addWidget(self.status)
        self._busy = False

    def set_people(self, soldiers: Iterable[Soldier], checked: bool = True) -> None:
        self._busy = True
        self.tree.clear()
        units: dict[str, list[Soldier]] = {}
        for soldier in soldiers:
            units.setdefault(soldier.sub_unit_name, []).append(soldier)
        state = _ON if checked else _OFF
        for name in sorted(units, key=text_key):
            top = QTreeWidgetItem([name, f"{len(units[name])} người"])
            top.setFlags(top.flags() | Qt.ItemFlag.ItemIsAutoTristate)
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            self.tree.addTopLevelItem(top)
            people = sorted(
                units[name], key=lambda s: (not s.squad, text_key(s.squad), name_key(s.full_name))
            )
            for soldier in people:
                child = QTreeWidgetItem([soldier.full_name, soldier.squad])
                child.setData(0, _ITEM, soldier)
                child.setCheckState(0, state)
                top.addChild(child)
        self.tree.expandAll() if len(units) < 2 else self.tree.collapseAll()
        self.tree.setColumnWidth(0, 270)
        self._busy = False
        self._report()

    def _children(self) -> Iterable[QTreeWidgetItem]:
        for index in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(index)
            for number in range(top.childCount()):
                yield top.child(number)

    def chosen(self) -> list[Participant]:
        return [
            participant(item.data(0, _ITEM))
            for item in self._children()
            if item.checkState(0) == _ON
        ]

    def set_all(self, on: bool) -> None:
        self._busy = True
        for item in self._children():
            if not item.isHidden():
                item.setCheckState(0, _ON if on else _OFF)
        self._busy = False
        self._report()

    def _item_changed(self) -> None:
        if not self._busy:
            self._report()

    def _report(self) -> None:
        total = sum(1 for _ in self._children())
        count = len(self.chosen())
        self.status.setText(f"Đã chọn {count} trên {total} người")
        self.changed.emit(count)

    def _filter(self, keyword: str) -> None:
        for index in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(index)
            shown = 0
            for number in range(top.childCount()):
                child = top.child(number)
                soldier: Soldier = child.data(0, _ITEM)
                text = f"{soldier.full_name} {soldier.squad} {soldier.sub_unit_name}"
                hidden = not contains_words(text, keyword)
                child.setHidden(hidden)
                shown += not hidden
            top.setHidden(not shown)
            if keyword.strip():
                top.setExpanded(True)
