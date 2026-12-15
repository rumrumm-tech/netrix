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
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.app.commands import (
    Command,
    RenameDevice,
    SetDefaultGateway,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
    SetSwitchport,
)
from netrix.core.analysis.addressing import (
    AddressInputError,
    parse_address,
    parse_interface_address,
)
from netrix.core.library import DeviceRegistry
from netrix.core.model import Device, Link, Project, Switchport
from netrix.core.model.text import suggest_hostname
from netrix.gui.canvas.items import short_name
from netrix.gui.messages import cable_name

_SWITCHPORT_MODES = ["dynamic_auto", "dynamic_desirable", "access", "trunk"]


class PropertiesPanel(QWidget):
    command_requested = Signal(object)  # Command
    input_error = Signal(str)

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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.stack)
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
        self.form.addRow(self.model_label)
        self.hostname_row_label = QLabel()
        self.form.addRow(self.hostname_row_label, self.hostname_edit)
        self.gateway_row_label = QLabel()
        self.form.addRow(self.gateway_row_label, self.gateway_edit)

        self.table = QTableWidget(0, 3)
        self.table.setObjectName("interfaceTable")
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._load_interface_editor)

        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.form)
        layout.addWidget(self.table, 1)
        layout.addWidget(self._build_interface_box())
        return page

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
        self.apply_button = QPushButton()
        self.apply_button.setObjectName("applyInterface")
        self.apply_button.clicked.connect(self._apply_interface)
        self.ip_label, self.desc_label = QLabel(), QLabel()
        self.mode_label, self.vlan_label = QLabel(), QLabel()
        box.addRow(self.up_check)
        box.addRow(self.ip_label, self.ip_edit)
        box.addRow(self.desc_label, self.desc_edit)
        box.addRow(self.mode_label, self.mode_combo)
        box.addRow(self.vlan_label, self.vlan_spin)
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
        self.model_label.setText(details)
        if not self.hostname_edit.hasFocus():
            self.hostname_edit.setText(device.hostname)
        has_gateway = device.config.kind in {"host", "switch"}
        self.gateway_edit.setVisible(has_gateway)
        self.gateway_row_label.setVisible(has_gateway)
        if has_gateway and not self.gateway_edit.hasFocus():
            gateway = getattr(device.config, "default_gateway", None)
            self.gateway_edit.setText(str(gateway) if gateway else "")
        selected = self._selected_interface()
        self.table.blockSignals(True)
        rows = list(device.interfaces.values())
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
        if iface is None:
            self.iface_box.setTitle(self.tr("Select an interface"))
            return
        self.iface_box.setTitle(iface.name)
        self.up_check.setChecked(iface.admin_up)
        self.desc_edit.setText(iface.description or "")
        is_switchport = iface.switchport is not None
        routed: list[QWidget] = [self.ip_edit, self.ip_label]
        switched: list[QWidget] = [self.mode_combo, self.mode_label, self.vlan_spin,
                                   self.vlan_label]
        for widget in routed:
            widget.setVisible(not is_switchport)
        for widget in switched:
            widget.setVisible(is_switchport)
        if iface.switchport is not None:
            self.mode_combo.setCurrentIndex(_SWITCHPORT_MODES.index(iface.switchport.mode))
            self.vlan_spin.setValue(iface.switchport.access_vlan)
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
        if device is None or device.config.kind not in {"host", "switch"}:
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
            new = iface.switchport.model_copy(update={"mode": mode,
                                                      "access_vlan": self.vlan_spin.value()})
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

    # --- language ------------------------------------------------------------------------

    def retranslate(self) -> None:
        self.empty_label.setText(self.tr("Select a device or connection to see its properties."))
        self.hostname_row_label.setText(self.tr("Hostname"))
        self.gateway_row_label.setText(self.tr("Default gateway"))
        self.table.setHorizontalHeaderLabels([self.tr("Interface"), self.tr("Address / VLAN"),
                                              self.tr("Connected to")])
        self.up_check.setText(self.tr("Enabled (no shutdown)"))
        self.ip_label.setText(self.tr("IPv4 address"))
        self.desc_label.setText(self.tr("Description"))
        self.mode_label.setText(self.tr("Switchport mode"))
        self.vlan_label.setText(self.tr("Access VLAN"))
        self.apply_button.setText(self.tr("Apply"))
        for index, text in enumerate([self.tr("Dynamic auto"), self.tr("Dynamic desirable"),
                                      self.tr("Access"), self.tr("Trunk")]):
            self.mode_combo.setItemText(index, text)
        self.refresh()

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
