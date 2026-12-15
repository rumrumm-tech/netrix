"""Tick switch ports to put them into one VLAN (access mode)."""

from __future__ import annotations

import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.core.config.generator import natural_key
from netrix.core.model import Project


class VlanPortsDialog(QDialog):
    def __init__(self, project: Project, vlan: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self.vlan = vlan
        name = project.vlans[vlan].name if vlan in project.vlans else "default"
        self.setWindowTitle(self.tr("Assign Ports to VLAN %1 (%2)").replace("%1", str(vlan))
                            .replace("%2", name))
        self.resize(520, 560)
        self.switch_combo = QComboBox(self)
        switches = sorted((d for d in project.devices.values()
                           if any(i.switchport is not None for i in d.interfaces.values())),
                          key=lambda d: natural_key(d.hostname))
        for device in switches:
            self.switch_combo.addItem(device.hostname, device.id)
        self.switch_combo.currentIndexChanged.connect(self._fill)
        self.table = QTableWidget(0, 3, self)
        self.table.setObjectName("vlanPortTable")
        self.table.setHorizontalHeaderLabels([self.tr("Port"), self.tr("Current"),
                                              self.tr("Connected to")])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(self.tr("Switch"), self.switch_combo)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.table, 1)
        layout.addWidget(buttons)
        self._fill()

    def _fill(self) -> None:
        device = self.project.devices.get(self.switch_combo.currentData())
        self.table.setRowCount(0)
        if device is None:
            return
        ports = sorted((i for i in device.interfaces.values() if i.switchport is not None),
                       key=lambda i: natural_key(i.name))
        self.table.setRowCount(len(ports))
        for row, iface in enumerate(ports):
            assert iface.switchport is not None
            check = QTableWidgetItem(iface.name)
            check.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            in_vlan = iface.switchport.mode == "access" \
                and iface.switchport.access_vlan == self.vlan
            check.setCheckState(Qt.CheckState.Checked if in_vlan else Qt.CheckState.Unchecked)
            check.setData(Qt.ItemDataRole.UserRole, iface.name)
            current = f"VLAN {iface.switchport.access_vlan}" \
                if iface.switchport.mode == "access" else iface.switchport.mode.replace("_", " ")
            link = self.project.link_at(device.id, iface.name)
            peer = ""
            if link is not None:
                end = link.b if link.a.device_id == device.id else link.a
                other = self.project.devices.get(end.device_id)
                peer = f"{other.hostname} {end.interface}" if other else ""
            self.table.setItem(row, 0, check)
            self.table.setItem(row, 1, QTableWidgetItem(current))
            self.table.setItem(row, 2, QTableWidgetItem(peer))
        self.table.resizeColumnsToContents()

    def set_checked(self, names: set[str]) -> None:
        """Tick exactly ``names`` (used by tests)."""
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None:
                item.setCheckState(Qt.CheckState.Checked if item.text() in names
                                   else Qt.CheckState.Unchecked)

    def chosen_ports(self) -> tuple[tuple[uuid.UUID, str], ...]:
        """Ticked ports that are not yet access ports of this VLAN."""
        device = self.project.devices.get(self.switch_combo.currentData())
        if device is None:
            return ()
        chosen = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None or item.checkState() != Qt.CheckState.Checked:
                continue
            switchport = device.interfaces[item.text()].switchport
            if switchport is not None and (switchport.mode != "access"
                                           or switchport.access_vlan != self.vlan):
                chosen.append((device.id, item.text()))
        return tuple(chosen)
