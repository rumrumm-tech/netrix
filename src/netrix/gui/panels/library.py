"""Device library panel (left): device models grouped by category, from the registry."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEvent, QMimeData, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from netrix.core.library import Category, DeviceRegistry

DEVICE_ID_ROLE = Qt.ItemDataRole.UserRole
DEVICE_MIME = "application/x-netrix-device-model"


class _DeviceTree(QTreeWidget):
    """Tree whose device rows can be dragged onto the canvas."""

    def mimeData(self, items: Sequence[QTreeWidgetItem]) -> QMimeData:
        data = QMimeData()
        model_id = items[0].data(0, DEVICE_ID_ROLE) if items else None
        if model_id:
            data.setData(DEVICE_MIME, str(model_id).encode("utf-8"))
        return data


class DeviceLibraryPanel(QWidget):
    """Tree of device categories and models. Dragging onto the canvas arrives in M3."""

    activated = Signal(str)  # model id (double-click adds the device at the view centre)

    def __init__(self, registry: DeviceRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tree = _DeviceTree(self)
        self.tree.setDragEnabled(True)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.tree.itemDoubleClicked.connect(self._double_clicked)
        self.tree.setHeaderHidden(True)
        self.tree.setObjectName("deviceLibraryTree")
        self._categories: dict[Category, QTreeWidgetItem] = {}
        for category in Category:
            item = QTreeWidgetItem(self.tree)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
            for definition in registry.by_category(category):
                child = QTreeWidgetItem(item, [definition.display_name])
                child.setData(0, DEVICE_ID_ROLE, definition.id)
                child.setToolTip(0, definition.display_name)
            self._categories[category] = item
        self.tree.expandAll()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tree)
        self.retranslate()

    def _double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        model_id = item.data(0, DEVICE_ID_ROLE)
        if model_id:
            self.activated.emit(str(model_id))

    def retranslate(self) -> None:
        names = {
            Category.ROUTER: self.tr("Routers"),
            Category.SWITCH: self.tr("Switches"),
            Category.END_DEVICE: self.tr("End Devices"),
            Category.SERVER: self.tr("Servers"),
            Category.WIRELESS: self.tr("Wireless Devices"),
        }
        for category, item in self._categories.items():
            item.setText(0, names[category])

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
