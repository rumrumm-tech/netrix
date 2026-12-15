"""Routing settings of one router or layer 3 switch: static routes and OSPF."""

from __future__ import annotations

import uuid
from ipaddress import IPv4Network

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from netrix.app.commands import AddStaticRoute, RemoveStaticRoute, SetOspf
from netrix.core.analysis.addressing import AddressInputError, parse_address
from netrix.core.config.generator import natural_key
from netrix.core.model import Device, Project
from netrix.core.model.device import (
    OspfConfig,
    OspfNetwork,
    RouterConfig,
    StaticRoute,
    SwitchConfig,
)


def parse_network(text: str) -> IPv4Network:
    """``10.0.0.0/24``, ``10.0.0.0 255.255.255.0`` or ``default`` → network (host bits error)."""
    cleaned = " ".join(text.replace("/", " /").split())
    if cleaned.lower() in {"default", "0.0.0.0/0", "0.0.0.0 0.0.0.0"}:
        return IPv4Network("0.0.0.0/0")
    parts = cleaned.split(" ")
    try:
        if len(parts) == 2 and parts[1].startswith("/"):
            return IPv4Network(f"{parts[0]}{parts[1]}")
        if len(parts) == 2:
            return IPv4Network(f"{parts[0]}/{parts[1]}")
    except ValueError as exc:
        raise AddressInputError(text) from exc
    raise AddressInputError(text)


class RoutingDialog(QDialog):
    command_requested = Signal(object)
    input_error = Signal(str)

    def __init__(self, project: Project, device_id: uuid.UUID,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self.device_id = device_id
        self.resize(640, 520)
        self.tabs = QTabWidget(self)
        self.tabs.addTab(self._build_static_tab(), self.tr("Static Routes"))
        self.tabs.addTab(self._build_ospf_tab(), "OSPF")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addWidget(buttons)
        self.refresh(project)

    # --- static routes ---------------------------------------------------------------------

    def _build_static_tab(self) -> QWidget:
        page = QWidget()
        self.route_table = QTableWidget(0, 4)
        self.route_table.setObjectName("routeTable")
        self.route_table.setHorizontalHeaderLabels([
            self.tr("Network"), self.tr("Next hop"), self.tr("Exit interface"),
            self.tr("Distance")])
        self.route_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.route_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.route_table.verticalHeader().hide()
        self.route_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.network_edit = QLineEdit()
        self.network_edit.setObjectName("routeNetwork")
        self.network_edit.setPlaceholderText("192.168.3.0/24  |  default")
        self.next_hop_edit = QLineEdit()
        self.next_hop_edit.setObjectName("routeNextHop")
        self.next_hop_edit.setPlaceholderText("10.0.12.2")
        self.exit_combo = QComboBox()
        self.distance_spin = QSpinBox()
        self.distance_spin.setRange(1, 255)
        self.add_route_button = QPushButton(self.tr("Add Route"))
        self.add_route_button.clicked.connect(self._add_route)
        self.remove_route_button = QPushButton(self.tr("Delete Selected"))
        self.remove_route_button.clicked.connect(self._remove_route)
        form = QFormLayout()
        form.addRow(self.tr("Destination network"), self.network_edit)
        form.addRow(self.tr("Next hop"), self.next_hop_edit)
        form.addRow(self.tr("Exit interface"), self.exit_combo)
        form.addRow(self.tr("Administrative distance"), self.distance_spin)
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_route_button)
        buttons.addWidget(self.remove_route_button)
        hint = QLabel(self.tr("Give a next hop, an exit interface or both. "
                              "A route to “default” (0.0.0.0/0) is the gateway of last resort."))
        hint.setWordWrap(True)
        layout = QVBoxLayout(page)
        layout.addWidget(self.route_table, 1)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addWidget(hint)
        return page

    def _add_route(self) -> None:
        try:
            network = parse_network(self.network_edit.text())
            next_hop = parse_address(self.next_hop_edit.text())
        except AddressInputError as exc:
            self.input_error.emit(self.tr("Invalid address: %1").replace("%1", str(exc)))
            return
        exit_interface = self.exit_combo.currentData()
        if next_hop is None and not exit_interface:
            self.input_error.emit(self.tr("Give a next hop or an exit interface."))
            return
        route = StaticRoute(network=network, next_hop=next_hop,
                            exit_interface=exit_interface or None,
                            distance=self.distance_spin.value())
        self.command_requested.emit(AddStaticRoute(self.device_id, route))

    def _remove_route(self) -> None:
        device = self._device()
        rows = sorted({i.row() for i in self.route_table.selectedIndexes()})
        if device is None or not rows:
            return
        routes = self._config(device).static_routes
        for row in rows:
            if row < len(routes):
                self.command_requested.emit(RemoveStaticRoute(self.device_id, routes[row]))

    # --- OSPF ------------------------------------------------------------------------------

    def _create_ospf_widgets(self) -> None:
        self.ospf_check = QCheckBox(self.tr("Run OSPF on this device"))
        self.ospf_check.setObjectName("ospfEnabled")
        self.ospf_check.clicked.connect(self._toggle_ospf)
        self.process_spin = QSpinBox()
        self.process_spin.setRange(1, 65535)
        self.router_id_edit = QLineEdit()
        self.router_id_edit.setPlaceholderText(self.tr("automatic"))
        self.originate_check = QCheckBox(self.tr("Advertise my default route "
                                                 "(default-information originate)"))
        self.ospf_table = QTableWidget(0, 2)
        self.ospf_table.setObjectName("ospfNetworks")
        self.ospf_table.setHorizontalHeaderLabels([self.tr("Network"), self.tr("Area")])
        self.ospf_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.ospf_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ospf_table.verticalHeader().hide()
        self.ospf_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.ospf_network_edit = QLineEdit()
        self.ospf_network_edit.setPlaceholderText("10.0.12.0/30")
        self.area_spin = QSpinBox()
        self.area_spin.setRange(0, 999999)
        self.add_network_button = QPushButton(self.tr("Add Network"))
        self.add_network_button.clicked.connect(self._add_ospf_network)
        self.add_connected_button = QPushButton(self.tr("Add All My Networks"))
        self.add_connected_button.setObjectName("ospfAddConnected")
        self.add_connected_button.clicked.connect(self._add_connected)
        self.remove_network_button = QPushButton(self.tr("Delete Selected"))
        self.remove_network_button.clicked.connect(self._remove_ospf_network)
        self.passive_list = QListWidget()
        self.passive_list.setObjectName("ospfPassive")
        self.apply_ospf_button = QPushButton(self.tr("Apply"))
        self.apply_ospf_button.setObjectName("ospfApply")
        self.apply_ospf_button.clicked.connect(self._apply_ospf)

    def _build_ospf_tab(self) -> QWidget:
        self._create_ospf_widgets()
        page = QWidget()
        form = QFormLayout()
        form.addRow(self.ospf_check)
        form.addRow(self.tr("Process ID"), self.process_spin)
        form.addRow(self.tr("Router ID"), self.router_id_edit)
        form.addRow(self.originate_check)
        add = QHBoxLayout()
        add.addWidget(self.ospf_network_edit, 1)
        add.addWidget(QLabel(self.tr("Area")))
        add.addWidget(self.area_spin)
        add.addWidget(self.add_network_button)
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_connected_button)
        buttons.addWidget(self.remove_network_button)
        passive_label = QLabel(self.tr("Passive interfaces (no OSPF neighbours, e.g. LAN "
                                       "ports towards PCs):"))
        passive_label.setWordWrap(True)
        self.ospf_box = QWidget()
        box = QVBoxLayout(self.ospf_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.ospf_table, 1)
        box.addLayout(add)
        box.addLayout(buttons)
        box.addWidget(passive_label)
        box.addWidget(self.passive_list, 1)
        box.addWidget(self.apply_ospf_button)
        layout = QVBoxLayout(page)
        layout.addLayout(form)
        layout.addWidget(self.ospf_box, 1)
        return page

    def _toggle_ospf(self, enabled: bool) -> None:
        self.command_requested.emit(SetOspf(self.device_id, OspfConfig() if enabled else None))

    def _current_ospf(self) -> OspfConfig | None:
        device = self._device()
        return self._config(device).ospf if device is not None else None

    def _ospf_from_form(self, networks: list[OspfNetwork]) -> OspfConfig | None:
        try:
            router_id = parse_address(self.router_id_edit.text())
        except AddressInputError as exc:
            self.input_error.emit(self.tr("Invalid address: %1").replace("%1", str(exc)))
            return None
        passive = [self.passive_list.item(i).data(Qt.ItemDataRole.UserRole)
                   for i in range(self.passive_list.count())
                   if self.passive_list.item(i).checkState() == Qt.CheckState.Checked]
        return OspfConfig(process_id=self.process_spin.value(), router_id=router_id,
                          networks=networks, passive_interfaces=passive,
                          default_originate=self.originate_check.isChecked())

    def _apply_ospf(self) -> None:
        current = self._current_ospf()
        if current is not None:
            self._apply_networks(current.networks)

    def _apply_networks(self, networks: list[OspfNetwork]) -> None:
        current = self._current_ospf()
        if current is None:
            return
        ospf = self._ospf_from_form(networks)
        if ospf is not None and ospf != current:
            self.command_requested.emit(SetOspf(self.device_id, ospf))

    def _add_ospf_network(self) -> None:
        current = self._current_ospf()
        if current is None:
            return
        try:
            network = parse_network(self.ospf_network_edit.text())
        except AddressInputError as exc:
            self.input_error.emit(self.tr("Invalid address: %1").replace("%1", str(exc)))
            return
        statement = OspfNetwork(network=network, area=self.area_spin.value())
        if statement not in current.networks:
            self._apply_networks([*current.networks, statement])

    def _add_connected(self) -> None:
        device, current = self._device(), self._current_ospf()
        if device is None or current is None:
            return
        networks = list(current.networks)
        for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
            if iface.ipv4 is None or any(iface.ipv4.ip in n.network for n in networks):
                continue
            networks.append(OspfNetwork(network=iface.ipv4.network, area=self.area_spin.value()))
        self._apply_networks(networks)

    def _remove_ospf_network(self) -> None:
        current = self._current_ospf()
        rows = {i.row() for i in self.ospf_table.selectedIndexes()}
        if current is None or not rows:
            return
        self._apply_networks([n for i, n in enumerate(current.networks) if i not in rows])

    # --- state -----------------------------------------------------------------------------

    def _device(self) -> Device | None:
        return self.project.devices.get(self.device_id)

    @staticmethod
    def _config(device: Device) -> RouterConfig | SwitchConfig:
        assert isinstance(device.config, RouterConfig | SwitchConfig)
        return device.config

    def refresh(self, project: Project) -> None:
        self.project = project
        device = self._device()
        if device is None:
            self.reject()
            return
        config = self._config(device)
        self.setWindowTitle(self.tr("Routing — %1").replace("%1", device.hostname))
        self.route_table.setRowCount(len(config.static_routes))
        for row, route in enumerate(config.static_routes):
            for col, text in enumerate((str(route.network), str(route.next_hop or ""),
                                        route.exit_interface or "", str(route.distance))):
                self.route_table.setItem(row, col, QTableWidgetItem(text))
        current_exit = self.exit_combo.currentData()
        self.exit_combo.clear()
        self.exit_combo.addItem("—", "")
        routed = [i for i in device.interfaces.values() if i.switchport is None]
        for iface in sorted(routed, key=lambda i: natural_key(i.name)):
            self.exit_combo.addItem(iface.name, iface.name)
        index = self.exit_combo.findData(current_exit)
        self.exit_combo.setCurrentIndex(max(index, 0))
        self._refresh_ospf(device, config.ospf)

    def _refresh_ospf(self, device: Device, ospf: OspfConfig | None) -> None:
        self.ospf_check.setChecked(ospf is not None)
        for widget in (self.process_spin, self.router_id_edit, self.originate_check,
                       self.ospf_box):
            widget.setEnabled(ospf is not None)
        if ospf is None:
            self.ospf_table.setRowCount(0)
            self.passive_list.clear()
            return
        self.process_spin.setValue(ospf.process_id)
        if not self.router_id_edit.hasFocus():
            self.router_id_edit.setText(str(ospf.router_id or ""))
        self.originate_check.setChecked(ospf.default_originate)
        self.ospf_table.setRowCount(len(ospf.networks))
        for row, statement in enumerate(ospf.networks):
            self.ospf_table.setItem(row, 0, QTableWidgetItem(str(statement.network)))
            self.ospf_table.setItem(row, 1, QTableWidgetItem(str(statement.area)))
        self.passive_list.clear()
        for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
            if iface.ipv4 is None:
                continue
            item = QListWidgetItem(f"{iface.name}  ({iface.ipv4})")
            item.setData(Qt.ItemDataRole.UserRole, iface.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if iface.name in ospf.passive_interfaces
                               else Qt.CheckState.Unchecked)
            self.passive_list.addItem(item)

