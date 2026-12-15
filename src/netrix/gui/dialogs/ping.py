"""Choose a source device and a destination for a simulated ping."""

from __future__ import annotations

import uuid
from ipaddress import IPv4Address

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QWidget

from netrix.core.analysis.addressing import AddressInputError, parse_address
from netrix.core.config.generator import natural_key
from netrix.core.model import Project


class PingDialog(QDialog):
    def __init__(self, project: Project, source: uuid.UUID | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Ping"))
        self.source_combo = QComboBox(self)
        self.target_combo = QComboBox(self)
        self.target_combo.setEditable(True)
        devices = sorted(project.devices.values(), key=lambda d: natural_key(d.hostname))
        for device in devices:
            addresses = [i.ipv4.ip for i in device.interfaces.values() if i.ipv4 is not None]
            if not addresses:
                continue
            self.source_combo.addItem(device.hostname, device.id)
            for address in addresses:
                self.target_combo.addItem(f"{device.hostname} — {address}", str(address))
        if source is not None:
            self.source_combo.setCurrentIndex(max(self.source_combo.findData(source), 0))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow(self.tr("From"), self.source_combo)
        form.addRow(self.tr("To (device or IP address)"), self.target_combo)
        form.addRow(buttons)

    def choice(self) -> tuple[uuid.UUID, IPv4Address] | None:
        source = self.source_combo.currentData()
        text = self.target_combo.currentText()
        index = self.target_combo.findText(text)
        raw = self.target_combo.itemData(index) if index >= 0 else text
        try:
            address = parse_address(str(raw))
        except AddressInputError:
            return None
        if source is None or address is None:
            return None
        return source, address
