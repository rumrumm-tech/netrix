"""Device library panel (left): device models grouped by category, from the registry."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from netrix.core.library import Category, DeviceRegistry

DEVICE_ID_ROLE = Qt.ItemDataRole.UserRole


class DeviceLibraryPanel(QWidget):
    """Tree of device categories and models. Dragging onto the canvas arrives in M3."""

    def __init__(self, registry: DeviceRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tree = QTreeWidget(self)
        self.tree.setHeaderHidden(True)
        self.tree.setObjectName("deviceLibraryTree")
        self._categories: dict[Category, QTreeWidgetItem] = {}
        for category in Category:
            item = QTreeWidgetItem(self.tree)
            for definition in registry.by_category(category):
                child = QTreeWidgetItem(item, [definition.display_name])
                child.setData(0, DEVICE_ID_ROLE, definition.id)
            self._categories[category] = item
        self.tree.expandAll()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tree)
        self.retranslate()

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
