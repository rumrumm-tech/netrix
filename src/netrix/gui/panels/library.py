"""Device library panel (left). Device entries are filled from the device registry in M1/M3."""

from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget


class DeviceLibraryPanel(QWidget):
    """Tree of device categories."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tree = QTreeWidget(self)
        self.tree.setHeaderHidden(True)
        self.tree.setObjectName("deviceLibraryTree")
        self._categories = [QTreeWidgetItem(self.tree) for _ in range(5)]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tree)
        self.retranslate()

    def retranslate(self) -> None:
        names = [self.tr("Routers"), self.tr("Switches"), self.tr("End Devices"),
                 self.tr("Servers"), self.tr("Wireless Devices")]
        for item, name in zip(self._categories, names, strict=True):
            item.setText(0, name)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
