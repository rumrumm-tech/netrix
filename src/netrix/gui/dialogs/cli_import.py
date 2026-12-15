"""Paste ``show running-config`` output to add or update a device."""

from __future__ import annotations

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from netrix.core.library import Category, DeviceRegistry


class CliImportDialog(QDialog):
    def __init__(self, registry: DeviceRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Import Running Configuration"))
        self.resize(720, 560)
        hint = QLabel(self.tr(
            "Paste “show running-config” output. A device with the same hostname is updated; otherwise a new device is added."),  # noqa: E501
            self)
        hint.setWordWrap(True)
        self.text_edit = QPlainTextEdit(self)
        self.text_edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.text_edit.setPlaceholderText("hostname R1\ninterface GigabitEthernet0/0\n"
                                          " ip address 192.168.1.1 255.255.255.0\n"
                                          " no shutdown")
        self.model_combo = QComboBox(self)
        self.model_combo.addItem(self.tr("Recognize automatically"), None)
        for category in (Category.ROUTER, Category.SWITCH):
            for definition in registry.by_category(category):
                self.model_combo.addItem(definition.display_name, definition.id)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(self.tr("Model of a new device"), self.model_combo)
        layout = QVBoxLayout(self)
        layout.addWidget(hint)
        layout.addWidget(self.text_edit, 1)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def text(self) -> str:
        return self.text_edit.toPlainText()

    def model_ref(self) -> str | None:
        data = self.model_combo.currentData()
        return str(data) if data else None
