"""Properties inspector (right): edits the selected device or shows the selected link.

The panel only *requests* changes by emitting ``command_requested``; the window executes them
through the ProjectService so undo, validation and error messages work the same everywhere.
"""

from __future__ import annotations

import uuid

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.app.commands import (
    AddSubinterface,
    AddSvi,
    AssignAccessVlan,
    Command,
    MarkReviewed,
    RemoveInterface,
    RenameDevice,
    SetDefaultGateway,
    SetHostDhcp,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
    SetIpRouting,
    SetSwitchport,
)
from netrix.core.analysis.addressing import (
    AddressInputError,
    parse_address,
    parse_interface_address,
)
from netrix.core.analysis.dhcp import simulate
from netrix.core.analysis.vlans import VlanListError, parse_vlan_list
from netrix.core.config import vlan_ranges
from netrix.core.config.generator import natural_key
from netrix.core.library import DeviceRegistry
from netrix.core.library.schema import Feature
from netrix.core.model import Device, HostConfig, Link, Project, Switchport
from netrix.core.model.interface import Interface, InterfaceKind, Medium
from netrix.core.model.text import suggest_hostname
from netrix.gui.canvas.items import short_name
from netrix.gui.messages import cable_name

TABLE_MIN_HEIGHT = 180
_SWITCHPORT_MODES = ["dynamic_auto", "dynamic_desirable", "access", "trunk"]


class PropertiesPanel(QWidget):
    command_requested = Signal(object)  # Command
    input_error = Signal(str)
    routing_requested = Signal(object)  # device id
    services_requested = Signal(object)  # device id

    def __init__(self, registry: DeviceRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self.project: Project | None = None
        self.device_id: uuid.UUID | None = None
        self.link_id: uuid.UUID | None = None

        self.stack = QStackedWidget(self)
        self.empty_label = QLabel()
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.stack.addWidget(self.empty_label)
        self.stack.addWidget(self._build_device_page())
        self.link_label = QLabel()
        self.link_label.setWordWrap(True)
        self.link_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.link_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.stack.addWidget(self.link_label)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.stack)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(scroll)
        self.retranslate()

    # --- construction ------------------------------------------------------------------

    def _build_device_page(self) -> QWidget:
        page = QWidget()
        self.model_label = QLabel()
        self.model_label.setWordWrap(True)
        self.hostname_edit = QLineEdit()
        self.hostname_edit.setObjectName("hostnameEdit")
        self.hostname_edit.editingFinished.connect(self._apply_hostname)
        self.gateway_edit = QLineEdit()
        self.gateway_edit.setObjectName("gatewayEdit")
        self.gateway_edit.setPlaceholderText("192.168.1.1")
        self.gateway_edit.editingFinished.connect(self._apply_gateway)
        self.form = QFormLayout()
        self.hostname_row_label = QLabel()
        self.gateway_row_label = QLabel()
        for row in ((self.model_label,), (self.hostname_row_label, self.hostname_edit),
                    (self.gateway_row_label, self.gateway_edit)):
            self.form.addRow(*row)
        self._build_dhcp_row()
        self._build_review_row()
        self._build_host_vlan_row()

        self.table = QTableWidget(0, 3)
        self.table.setObjectName("interfaceTable")
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._load_interface_editor)
        self.table.setMinimumHeight(TABLE_MIN_HEIGHT)

        self._build_routing_rows()
        self.add_sub_button = QPushButton()
        self.add_sub_button.setObjectName("addSubinterface")
        self.add_sub_button.clicked.connect(self._add_subinterface)
        self.add_svi_button = QPushButton()
        self.add_svi_button.setObjectName("addSvi")
        self.add_svi_button.clicked.connect(self._add_svi)
        self.remove_iface_button = QPushButton()
        self.remove_iface_button.setObjectName("removeInterface")
        self.remove_iface_button.clicked.connect(self._remove_interface)
        actions = QHBoxLayout()
        for button in (self.add_sub_button, self.add_svi_button, self.remove_iface_button):
            actions.addWidget(button)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.form)
        layout.addWidget(self.table, 1)
        layout.addLayout(actions)
        layout.addWidget(self._build_interface_box())
        return page

    def _build_routing_rows(self) -> None:
        self.routing_check = QCheckBox()
        self.routing_check.setObjectName("ipRouting")
        self.routing_check.clicked.connect(self._apply_routing)
        self.form.addRow(self.routing_check)
        self.routing_button = QPushButton()
        self.routing_button.setObjectName("routingButton")
        self.routing_button.clicked.connect(
            lambda: self.routing_requested.emit(self.device_id))
        self.form.addRow(self.routing_button)
        self.services_button = QPushButton()
        self.services_button.setObjectName("servicesButton")
        self.services_button.clicked.connect(
            lambda: self.services_requested.emit(self.device_id))
        self.form.addRow(self.services_button)

    def _build_dhcp_row(self) -> None:
        self.dhcp_check = QCheckBox()
        self.dhcp_check.setObjectName("hostDhcp")
        self.dhcp_check.clicked.connect(self._apply_dhcp)
        self.dhcp_label = QLabel()
        self.dhcp_label.setWordWrap(True)
        self.form.addRow(self.dhcp_check)
        self.form.addRow(self.dhcp_label)

    def _build_review_row(self) -> None:
        self.reviewed_button = QPushButton()
        self.reviewed_button.setObjectName("markReviewed")
        self.reviewed_button.clicked.connect(
            lambda: self.command_requested.emit(MarkReviewed(self.device_id))
            if self.device_id else None)
        self.form.addRow(self.reviewed_button)

    def _build_host_vlan_row(self) -> None:
        """End devices choose their VLAN directly; it sets the switch port they plug into."""
        self.host_vlan_combo = QComboBox()
        self.host_vlan_combo.setObjectName("hostVlan")
        self.host_vlan_combo.activated.connect(self._apply_host_vlan)
        self.host_vlan_label = QLabel()
        self.form.addRow(self.host_vlan_label, self.host_vlan_combo)
        self.host_vlan_hint = QLabel()
        self.host_vlan_hint.setWordWrap(True)
        self.form.addRow(self.host_vlan_hint)

    def _build_interface_box(self) -> QGroupBox:
        self.iface_box = QGroupBox()
        box = QFormLayout(self.iface_box)
        self.up_check = QCheckBox()
        self.ip_edit = QLineEdit()
        self.ip_edit.setObjectName("ipEdit")
        self.ip_edit.setPlaceholderText("192.168.1.1/24")
        self.desc_edit = QLineEdit()
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["", "", "", ""])
        self.vlan_spin = QSpinBox()
        self.vlan_spin.setRange(1, 4094)
        self.native_spin = QSpinBox()
        self.native_spin.setRange(1, 4094)
        self.allowed_edit = QLineEdit()
        self.allowed_edit.setObjectName("allowedVlans")
        self.allowed_edit.setPlaceholderText("10,20-30")
        self.apply_button = QPushButton()
        self.apply_button.setObjectName("applyInterface")
        self.apply_button.clicked.connect(self._apply_interface)
        self.ip_label, self.desc_label = QLabel(), QLabel()
        self.mode_label, self.vlan_label = QLabel(), QLabel()
        self.native_label, self.allowed_label = QLabel(), QLabel()
        box.addRow(self.up_check)
        box.addRow(self.ip_label, self.ip_edit)
        box.addRow(self.desc_label, self.desc_edit)
        box.addRow(self.mode_label, self.mode_combo)
        box.addRow(self.vlan_label, self.vlan_spin)
        box.addRow(self.native_label, self.native_spin)
        box.addRow(self.allowed_label, self.allowed_edit)
        box.addRow(self.apply_button)
        return self.iface_box

    # --- showing -------------------------------------------------------------------------

    def show_selection(self, project: Project, devices: set[uuid.UUID],
                       links: set[uuid.UUID]) -> None:
        self.project = project
        self.device_id = next(iter(devices)) if len(devices) == 1 and not links else None
        self.link_id = next(iter(links)) if len(links) == 1 and not devices else None
        self.refresh()

    def refresh(self) -> None:
        project = self.project
        if project is None:
            self.stack.setCurrentIndex(0)
            return
        if self.device_id is not None and self.device_id in project.devices:
            self._show_device(project.devices[self.device_id])
            self.stack.setCurrentIndex(1)
        elif self.link_id is not None and self.link_id in project.links:
            self._show_link(project.links[self.link_id])
            self.stack.setCurrentIndex(2)
        else:
            self.device_id = self.link_id = None
            self.stack.setCurrentIndex(0)

    def _show_device(self, device: Device) -> None:
        definition = self.registry.get(device.model_ref)
        ios = definition.ios
        details = definition.display_name
        if ios is not None:
            details += f"\nIOS {ios.version}"
        if device.origin.needs_review:
            details += "\n⚠ " + self.tr("Recognised from an image: check the name, model and cables.")  # noqa: E501
        self.reviewed_button.setVisible(device.origin.needs_review)
        self.model_label.setText(details)
        if not self.hostname_edit.hasFocus():
            self.hostname_edit.setText(device.hostname)
        routing = definition.has(Feature.IP_ROUTING) and device.config.kind == "switch"
        self.routing_check.setVisible(routing)
        self.routing_check.setChecked(bool(getattr(device.config, "ip_routing", False)))
        self.routing_button.setVisible(device.config.kind == "router" or routing)
        self.services_button.setVisible(any(definition.has(f) for f in (
            Feature.DHCP_SERVER, Feature.ACL, Feature.NAT, Feature.HSRP)))
        self.add_sub_button.setVisible(definition.has(Feature.SUBINTERFACE_DOT1Q))
        self.add_svi_button.setVisible(definition.has(Feature.SVI_MANAGEMENT))
        has_gateway = device.config.kind in {"host", "switch"}
        self.gateway_edit.setVisible(has_gateway)
        self.gateway_row_label.setVisible(has_gateway)
        if has_gateway and not self.gateway_edit.hasFocus():
            gateway = getattr(device.config, "default_gateway", None)
            self.gateway_edit.setText(str(gateway) if gateway else "")
        device = self._show_dhcp(device)
        self._show_host_vlan(device)
        selected = self._selected_interface()
        self.table.blockSignals(True)
        rows = sorted(device.interfaces.values(), key=lambda i: natural_key(i.name))
        self.table.setRowCount(len(rows))
        assert self.project is not None
        for row, iface in enumerate(rows):
            link = self.project.link_at(device.id, iface.name)
            peer = ""
            if link is not None:
                end = link.b if link.a.device_id == device.id else link.a
                other = self.project.devices.get(end.device_id)
                peer = f"{other.hostname} {short_name(end.interface)}" if other else ""
            values = [short_name(iface.name), str(iface.ipv4) if iface.ipv4 else
                      (self.tr("VLAN %1").replace("%1", str(iface.switchport.access_vlan))
                       if iface.switchport and iface.switchport.mode == "access" else
                       ("trunk" if iface.switchport and iface.switchport.mode == "trunk" else "")),
                      peer]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if col == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, iface.name)
                    cell.setToolTip(iface.name)
                    cell.setForeground(self.palette().text() if iface.admin_up
                                       else self.palette().placeholderText())
                self.table.setItem(row, col, cell)
            if iface.name == selected:
                self.table.selectRow(row)
        self.table.blockSignals(False)
        self._load_interface_editor()

    def _show_dhcp(self, device: Device) -> Device:
        """DHCP row of an end device. Returns the device with its simulated lease filled in."""
        dhcp = isinstance(device.config, HostConfig) and device.config.dhcp
        self.dhcp_check.setVisible(device.config.kind == "host")
        self.dhcp_check.setChecked(dhcp)
        self.dhcp_label.setVisible(dhcp)
        self.gateway_edit.setReadOnly(dhcp)
        if not dhcp or self.project is None:
            return device
        network = simulate(self.project)
        lease = network.leases[device.id]
        leased = network.project.devices[device.id]
        assert isinstance(leased.config, HostConfig)
        self.gateway_edit.setText(str(leased.config.default_gateway or ""))
        if lease.ok and lease.server is not None:
            self.dhcp_label.setText(self.tr("%1 would get %2 from %3.")
                                    .replace("%1", device.hostname)
                                    .replace("%2", str(lease.address))
                                    .replace("%3", self.project.devices[lease.server].hostname))
        else:
            self.dhcp_label.setText("⚠ " + self.tr(
                "No DHCP server gives it an address; see Findings for the reason."))
        return leased

    def _apply_dhcp(self) -> None:
        if self.device_id is not None:
            self.command_requested.emit(SetHostDhcp(self.device_id, self.dhcp_check.isChecked()))

    def access_port_of(self, device: Device) -> tuple[Device, str] | None:
        """The switch port an end device is plugged into, if any."""
        project = self.project
        if project is None:
            return None
        for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
            link = project.link_at(device.id, iface.name)
            if link is None:
                continue
            end = link.b if link.a.device_id == device.id else link.a
            peer = project.devices.get(end.device_id)
            if peer is not None and peer.interfaces[end.interface].switchport is not None:
                return peer, end.interface
        return None

    def _show_host_vlan(self, device: Device) -> None:
        is_end = device.config.kind in {"host", "access_point"}
        port = self.access_port_of(device) if is_end else None
        for widget in (self.host_vlan_label, self.host_vlan_combo, self.host_vlan_hint):
            widget.setVisible(is_end)
        if not is_end:
            return
        assert self.project is not None
        combo = self.host_vlan_combo
        combo.blockSignals(True)
        combo.clear()
        if port is None:
            combo.setEnabled(False)
            self.host_vlan_hint.setText(self.tr("Plug it into a switch port to choose its VLAN."))
            combo.blockSignals(False)
            return
        peer, name = port
        switchport = peer.interfaces[name].switchport
        assert switchport is not None
        combo.addItem(self.tr("VLAN 1 (default)"), 1)
        for vlan in sorted(self.project.vlans.values(), key=lambda v: v.id):
            if vlan.id != 1:
                combo.addItem(f"VLAN {vlan.id} — {vlan.name}", vlan.id)
        if switchport.mode != "trunk":  # a dynamic port towards a PC works as access VLAN 1
            current = switchport.access_vlan if switchport.mode == "access" else 1
            combo.setCurrentIndex(max(combo.findData(current), 0))
        else:
            combo.insertItem(0, self.tr("(the port is a trunk)"), None)
            combo.setCurrentIndex(0)
        combo.setEnabled(True)
        self.host_vlan_hint.setText(self.tr("Sets %1 %2 to access mode on this VLAN.")
                                    .replace("%1", peer.hostname).replace("%2", name))
        combo.blockSignals(False)

    def _apply_host_vlan(self) -> None:
        device = self._current_device()
        vlan = self.host_vlan_combo.currentData()
        port = self.access_port_of(device) if device is not None else None
        if port is None or vlan is None:
            return
        peer, name = port
        self.command_requested.emit(AssignAccessVlan(((peer.id, name),), int(vlan)))

    def _show_link(self, link: Link) -> None:
        assert self.project is not None
        a = self.project.devices[link.a.device_id]
        b = self.project.devices[link.b.device_id]
        text = (f"<b>{a.hostname}</b> {link.a.interface}<br>↕<br>"
                f"<b>{b.hostname}</b> {link.b.interface}<br><br>"
                + self.tr("Cable: %1").replace("%1", cable_name(link.cable)))
        if link.dce_end is not None:
            dce = a if link.dce_end == "a" else b
            text += "<br>" + self.tr("DCE end: %1").replace("%1", dce.hostname)
        self.link_label.setText(text)

    def _selected_interface(self) -> str | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _current_device(self) -> Device | None:
        if self.project is None or self.device_id is None:
            return None
        return self.project.devices.get(self.device_id)

    def _load_interface_editor(self) -> None:
        device = self._current_device()
        name = self._selected_interface()
        iface = device.interfaces.get(name) if device and name else None
        self.iface_box.setEnabled(iface is not None)
        self._update_interface_buttons(device, iface)
        if iface is None:
            self.iface_box.setTitle(self.tr("Select an interface"))
            return
        self.iface_box.setTitle(iface.name)
        self.up_check.setChecked(iface.admin_up)
        self.desc_edit.setText(iface.description or "")
        is_switchport = iface.switchport is not None
        routed: list[QWidget] = [self.ip_edit, self.ip_label]
        switched: list[QWidget] = [self.mode_combo, self.mode_label, self.vlan_spin,
                                   self.vlan_label, self.native_spin, self.native_label,
                                   self.allowed_edit, self.allowed_label]
        for widget in routed:
            widget.setVisible(not is_switchport)
        for widget in switched:
            widget.setVisible(is_switchport)
        if iface.switchport is not None:
            self.mode_combo.setCurrentIndex(_SWITCHPORT_MODES.index(iface.switchport.mode))
            self.vlan_spin.setValue(iface.switchport.access_vlan)
            self.native_spin.setValue(iface.switchport.native_vlan)
            allowed = iface.switchport.allowed_vlans
            self.allowed_edit.setText("" if allowed is None else (vlan_ranges(allowed) or "none"))
        else:
            self.ip_edit.setText(str(iface.ipv4) if iface.ipv4 else "")

    # --- applying ------------------------------------------------------------------------

    def _apply_hostname(self) -> None:
        device = self._current_device()
        text = self.hostname_edit.text().strip()
        if device is None or text == device.hostname:
            return
        suggestion = suggest_hostname(text)
        if suggestion != text:
            self.input_error.emit(
                self.tr("A hostname may only contain ASCII letters, digits and '-'. "
                        "Suggestion: %1").replace("%1", suggestion))
            self.hostname_edit.setText(suggestion)
            return
        self.command_requested.emit(RenameDevice(device.id, text))

    def _apply_gateway(self) -> None:
        device = self._current_device()
        if device is None or device.config.kind not in {"host", "switch"} or \
                self.gateway_edit.isReadOnly():
            return
        try:
            gateway = parse_address(self.gateway_edit.text())
        except AddressInputError:
            self.input_error.emit(self.tr("“%1” is not a valid IPv4 address.")
                                  .replace("%1", self.gateway_edit.text()))
            return
        if gateway != getattr(device.config, "default_gateway", None):
            self.command_requested.emit(SetDefaultGateway(device.id, gateway))

    def _apply_interface(self) -> None:
        device = self._current_device()
        name = self._selected_interface()
        if device is None or name is None:
            return
        iface = device.interfaces[name]
        commands: list[Command] = []
        if self.up_check.isChecked() != iface.admin_up:
            commands.append(SetInterfaceState(device.id, name, self.up_check.isChecked()))
        description = self.desc_edit.text().strip() or None
        if description != iface.description:
            commands.append(SetInterfaceDescription(device.id, name, description))
        if iface.switchport is not None:
            mode = _SWITCHPORT_MODES[self.mode_combo.currentIndex()]
            try:
                allowed = parse_vlan_list(self.allowed_edit.text())
            except VlanListError as exc:
                self.input_error.emit(self.tr("Invalid VLAN list: %1").replace("%1", exc.text))
                return
            new = iface.switchport.model_copy(update={
                "mode": mode, "access_vlan": self.vlan_spin.value(),
                "native_vlan": self.native_spin.value(), "allowed_vlans": allowed})
            if new != iface.switchport:
                commands.append(SetSwitchport(device.id, name, Switchport.model_validate(
                    new.model_dump())))
        else:
            try:
                address = parse_interface_address(self.ip_edit.text())
            except AddressInputError as exc:
                self.input_error.emit(self.tr("Invalid IP address: %1").replace("%1", str(exc)))
                return
            if address != iface.ipv4:
                commands.append(SetInterfaceIPv4(device.id, name, address))
        for command in commands:
            self.command_requested.emit(command)

    def _update_interface_buttons(self, device: Device | None, iface: Interface | None) -> None:
        if device is None or iface is None:
            self.add_sub_button.setEnabled(False)
            self.remove_iface_button.setEnabled(False)
            return
        self.add_sub_button.setEnabled(
            iface.kind is InterfaceKind.PHYSICAL and iface.switchport is None
            and iface.medium not in {Medium.SERIAL, Medium.VIRTUAL})
        self.remove_iface_button.setEnabled(
            iface.kind in {InterfaceKind.SUBINTERFACE, InterfaceKind.SVI}
            and iface.name not in self._builtin_virtual(device))

    def _builtin_virtual(self, device: Device) -> set[str]:
        if device.model_ref not in self.registry:
            return set()
        return {v.name for v in self.registry.get(device.model_ref).virtual_interfaces}

    def ask_vlan(self, title: str, label: str) -> int | None:
        """Ask for a VLAN number (tests replace this)."""
        value, ok = QInputDialog.getInt(self, title, label, 10, 1, 4094)
        return value if ok else None

    def _add_subinterface(self) -> None:
        device, name = self._current_device(), self._selected_interface()
        if device is None or name is None:
            return
        vlan = self.ask_vlan(self.tr("Add Sub-interface"),
                             self.tr("VLAN for the new sub-interface of %1:").replace("%1", name))
        if vlan is not None:
            self.command_requested.emit(AddSubinterface(device.id, name, vlan))
            self._select_interface(f"{name}.{vlan}")

    def _add_svi(self) -> None:
        device = self._current_device()
        if device is None:
            return
        vlan = self.ask_vlan(self.tr("Add VLAN Interface"),
                             self.tr("VLAN number of the new interface:"))
        if vlan is not None:
            self.command_requested.emit(AddSvi(device.id, vlan))
            self._select_interface(f"Vlan{vlan}")

    def _remove_interface(self) -> None:
        device, name = self._current_device(), self._selected_interface()
        if device is not None and name is not None:
            self.command_requested.emit(RemoveInterface(device.id, name))

    def _apply_routing(self) -> None:
        device = self._current_device()
        if device is not None:
            self.command_requested.emit(SetIpRouting(device.id, self.routing_check.isChecked()))

    def _select_interface(self, name: str) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == name:
                self.table.selectRow(row)
                return

    # --- language ------------------------------------------------------------------------

    def retranslate(self) -> None:
        self.empty_label.setText(self.tr("Select a device or connection to see its properties."))
        self.hostname_row_label.setText(self.tr("Hostname"))
        self.gateway_row_label.setText(self.tr("Default gateway"))
        self.dhcp_check.setText(self.tr("Get the address automatically (DHCP)"))
        self.services_button.setText("DHCP, ACL, NAT, HSRP…")
        self.host_vlan_label.setText(self.tr("VLAN"))
        self.reviewed_button.setText(self.tr("I Checked It"))
        self.table.setHorizontalHeaderLabels([self.tr("Interface"), self.tr("Address / VLAN"),
                                              self.tr("Connected to")])
        self.up_check.setText(self.tr("Enabled (no shutdown)"))
        self.ip_label.setText(self.tr("IPv4 address"))
        self.desc_label.setText(self.tr("Description"))
        self.mode_label.setText(self.tr("Switchport mode"))
        self.vlan_label.setText(self.tr("Access VLAN"))
        self.native_label.setText(self.tr("Native VLAN"))
        self.allowed_label.setText(self.tr("Allowed VLANs"))
        self.allowed_edit.setToolTip(self.tr("Empty: all VLANs. Example: 10,20-30. "
                                             "“none”: no VLAN."))
        self.routing_check.setText(self.tr("IP routing (ip routing)"))
        self.routing_button.setText(self.tr("Static Routes and OSPF…"))
        self.add_sub_button.setText(self.tr("Add Sub-interface…"))
        self.add_svi_button.setText(self.tr("Add VLAN Interface…"))
        self.remove_iface_button.setText(self.tr("Delete Interface"))
        self.apply_button.setText(self.tr("Apply"))
        for index, text in enumerate([self.tr("Dynamic auto"), self.tr("Dynamic desirable"),
                                      self.tr("Access"), self.tr("Trunk")]):
            self.mode_combo.setItemText(index, text)
        self.refresh()

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
