"""VLAN list of the project: add, rename and delete VLANs (all through commands)."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.app.commands import AssignAccessVlan, AutoTrunks, RemoveVlan, SetVlan, trunk_candidates
from netrix.core.model import Project
from netrix.gui.dialogs.vlan_ports import VlanPortsDialog


class VlanPanel(QWidget):
    command_requested = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project: Project | None = None
        self.table = QTableWidget(0, 3, self)
        self.table.setObjectName("vlanTable")
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._load_selected)
        self.id_spin = QSpinBox(self)
        self.id_spin.setRange(2, 4094)
        self.id_spin.setValue(10)
        self.name_edit = QLineEdit(self)
        self.name_edit.setObjectName("vlanName")
        self.name_edit.returnPressed.connect(self.save_vlan)
        self.save_button = QPushButton(self)
        self.save_button.setObjectName("saveVlan")
        self.save_button.clicked.connect(self.save_vlan)
        self.delete_button = QPushButton(self)
        self.delete_button.setObjectName("deleteVlan")
        self.delete_button.clicked.connect(self.delete_vlan)
        self.ports_button = QPushButton(self)
        self.ports_button.setObjectName("assignPorts")
        self.ports_button.clicked.connect(self.assign_ports)
        self.trunk_button = QPushButton(self)
        self.trunk_button.setObjectName("autoTrunks")
        self.trunk_button.clicked.connect(self.auto_trunks)
        self.hint = QLabel(self)
        self.hint.setWordWrap(True)
        form = QHBoxLayout()
        form.addWidget(self.id_spin)
        form.addWidget(self.name_edit, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.delete_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.table, 1)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addWidget(self.ports_button)
        layout.addWidget(self.trunk_button)
        layout.addWidget(self.hint)
        self.retranslate()

    def show_project(self, project: Project) -> None:
        self.project = project
        selected = self._selected_vlan()
        self.table.blockSignals(True)
        rows = sorted(project.vlans.values(), key=lambda v: v.id)
        self.table.setRowCount(len(rows))
        usage = self._usage(project)
        for row, vlan in enumerate(rows):
            for col, text in enumerate((str(vlan.id), vlan.name, str(usage.get(vlan.id, 0)))):
                cell = QTableWidgetItem(text)
                cell.setData(Qt.ItemDataRole.UserRole, vlan.id)
                self.table.setItem(row, col, cell)
            if vlan.id == selected:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        self._update_buttons()

    def _update_buttons(self) -> None:
        vlan = self._selected_vlan()
        self.delete_button.setEnabled(vlan is not None)
        self.ports_button.setEnabled(vlan is not None)
        self.trunk_button.setEnabled(bool(self.project and trunk_candidates(self.project)))

    @staticmethod
    def _usage(project: Project) -> dict[int, int]:
        """How many access ports, sub-interfaces and SVIs use each VLAN."""
        counts: dict[int, int] = {}
        for device in project.devices.values():
            for iface in device.interfaces.values():
                vlan = None
                if iface.switchport is not None and iface.switchport.mode == "access":
                    vlan = iface.switchport.access_vlan
                elif iface.dot1q_vlan is not None:
                    vlan = iface.dot1q_vlan
                elif iface.name.startswith("Vlan") and iface.name[4:].isdigit():
                    vlan = int(iface.name[4:])
                if vlan is not None:
                    counts[vlan] = counts.get(vlan, 0) + 1
        return counts

    def _selected_vlan(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _load_selected(self) -> None:
        vlan = self._selected_vlan()
        self._update_buttons()
        if vlan is not None and self.project is not None and vlan in self.project.vlans:
            self.id_spin.setValue(vlan)
            self.name_edit.setText(self.project.vlans[vlan].name)

    def save_vlan(self) -> None:
        name = self.name_edit.text().strip() or f"VLAN{self.id_spin.value():04d}"
        self.command_requested.emit(SetVlan(self.id_spin.value(), name))

    def delete_vlan(self) -> None:
        vlan = self._selected_vlan()
        if vlan is not None:
            self.command_requested.emit(RemoveVlan(vlan))

    def ports_dialog(self, vlan: int) -> VlanPortsDialog | None:
        """Run the port dialog; returns it when accepted (tests replace this)."""
        assert self.project is not None
        dialog = VlanPortsDialog(self.project, vlan, self)
        return dialog if dialog.exec() == VlanPortsDialog.DialogCode.Accepted else None

    def assign_ports(self) -> None:
        vlan = self._selected_vlan()
        if vlan is None or self.project is None:
            return
        dialog = self.ports_dialog(vlan)
        if dialog is not None and dialog.chosen_ports():
            self.command_requested.emit(AssignAccessVlan(dialog.chosen_ports(), vlan))

    def auto_trunks(self) -> None:
        self.command_requested.emit(AutoTrunks())

    def retranslate(self) -> None:
        self.table.setHorizontalHeaderLabels(["ID", self.tr("Name"), self.tr("In use")])
        self.name_edit.setPlaceholderText(self.tr("VLAN name, e.g. Students"))
        self.save_button.setText(self.tr("Add / Rename"))
        self.delete_button.setText(self.tr("Delete"))
        self.ports_button.setText(self.tr("Assign Switch Ports…"))
        self.trunk_button.setText(self.tr("Set Trunks Automatically"))
        self.trunk_button.setToolTip(self.tr("Links between switches, and towards a router with sub-interfaces, become trunks."))  # noqa: E501
        self.hint.setText(self.tr("1) Add a VLAN. 2) Select a PC and choose its VLAN in Properties, or assign switch ports here. 3) Set the trunks automatically."))  # noqa: E501

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
