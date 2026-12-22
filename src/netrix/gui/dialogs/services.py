"""IP services of one router or layer 3 switch: DHCP, access lists, NAT and HSRP."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace
from ipaddress import IPv4Address, IPv4Network
from typing import Any

from pydantic import ValidationError
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from netrix.app.commands import (
    InterfaceServices,
    SetAcls,
    SetDhcpServer,
    SetInterfaceServices,
    SetNat,
)
from netrix.core.analysis.acl import address_text, entry_text
from netrix.core.analysis.addressing import AddressInputError, parse_address
from netrix.core.config.generator import natural_key
from netrix.core.library import DeviceRegistry
from netrix.core.library.schema import Feature
from netrix.core.model import Device, Project
from netrix.core.model.device import RouterConfig, SwitchConfig
from netrix.core.model.interface import Interface
from netrix.core.model.services import (
    ANY,
    Acl,
    AclEntry,
    AddressRange,
    DhcpConfig,
    DhcpPool,
    HsrpGroup,
    NatConfig,
    NatPool,
    NatRule,
    Protocol,
    StaticNat,
    acl_kind_of_number,
)
from netrix.gui.dialogs.routing import parse_network

NONE = "—"


def parse_match(text: str) -> IPv4Network:
    """``any`` or empty, one address, or a network, as typed in the ACL form."""
    cleaned = text.strip().lower().removeprefix("host ").strip()
    if cleaned in {"", "any"}:
        return ANY
    if "/" not in cleaned and " " not in cleaned:
        address = parse_address(cleaned)
        return IPv4Network(f"{address}/32")
    return parse_network(cleaned)


def _table(name: str, headers: Sequence[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setObjectName(name)
    table.setHorizontalHeaderLabels(list(headers))
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.verticalHeader().hide()
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


def _fill(table: QTableWidget, rows: Sequence[Sequence[str]]) -> None:
    selected = table.currentRow()
    table.setRowCount(len(rows))
    for row, values in enumerate(rows):
        for column, value in enumerate(values):
            table.setItem(row, column, QTableWidgetItem(value))
    if 0 <= selected < len(rows):
        table.selectRow(selected)


def _row(*widgets: QWidget) -> QHBoxLayout:
    layout = QHBoxLayout()
    for widget in widgets:
        layout.addWidget(widget)
    return layout


def _set_items(combo: QComboBox, items: Sequence[tuple[str, Any]], current: Any = None) -> None:
    """Refill ``combo`` and keep (or set) the current value."""
    wanted = combo.currentData() if current is None else current
    combo.blockSignals(True)
    combo.clear()
    for text, data in items:
        combo.addItem(text, data)
    combo.setCurrentIndex(max(combo.findData(wanted), 0))
    combo.blockSignals(False)


def _edit(name: str, placeholder: str = "") -> QLineEdit:
    edit = QLineEdit()
    edit.setObjectName(name)
    edit.setPlaceholderText(placeholder)
    return edit


class _Tab(QWidget):
    """One service. Tabs read the device from the dialog and send commands through it."""

    def __init__(self, dialog: ServicesDialog) -> None:
        super().__init__()
        self.dialog = dialog

    def _button(self, text: str, action: Callable[[], None], name: str = "") -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(name)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: action())
        return button

    def _hint(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        return label

    def _address(self, edit: QLineEdit) -> IPv4Address:
        address = parse_address(edit.text())
        if address is None:
            raise AddressInputError(self.tr("an address is missing"))
        return address

    def _attempt(self, action: Callable[[], None]) -> Callable[[], None]:
        """Run ``action`` and show bad input as a message instead of an exception."""

        def run() -> None:
            try:
                action()
            except AddressInputError as exc:
                self.dialog.input_error.emit(self.tr("Invalid address: %1")
                                             .replace("%1", str(exc)))
            except ValidationError as exc:
                reason = exc.errors()[0]["msg"].removeprefix("Value error, ")
                self.dialog.input_error.emit(self.tr("Invalid value: %1").replace("%1", reason))

        return run

    def refresh(self, device: Device) -> None:
        raise NotImplementedError


class DhcpTab(_Tab):
    def __init__(self, dialog: ServicesDialog) -> None:
        super().__init__(dialog)
        self.pool_table = _table("dhcpPools", [self.tr("Pool"), self.tr("Network"),
                                               self.tr("Default gateway"), "DNS"])
        self.excluded_table = _table("dhcpExcluded", [self.tr("First address"),
                                                      self.tr("Last address")])
        self.name_edit = _edit("dhcpName", "LAN")
        self.network_edit = _edit("dhcpNetwork", "192.168.1.0/24")
        self.router_edit = _edit("dhcpRouter", "192.168.1.1")
        self.dns_edit = _edit("dhcpDns", "8.8.8.8")
        self.first_edit = _edit("dhcpFirst", "192.168.1.1")
        self.last_edit = _edit("dhcpLast", "192.168.1.10")
        self.helper_combo = QComboBox()
        self.helper_combo.setObjectName("helperInterface")
        self.helper_combo.activated.connect(lambda _index: self._show_helpers())
        self.helper_edit = _edit("helperAddresses", "10.0.0.2")
        add_pool = self._button(self.tr("Add Pool"), self._attempt(self._add_pool), "dhcpAddPool")
        remove_pool = self._button(self.tr("Delete Selected"), self._remove_pools)
        add_range = self._button(self.tr("Exclude"), self._attempt(self._add_range),
                                 "dhcpExclude")
        remove_range = self._button(self.tr("Delete Selected"), self._remove_ranges)
        form = QFormLayout()
        form.addRow(self.tr("Pool name"), self.name_edit)
        form.addRow(self.tr("Network"), self.network_edit)
        form.addRow(self.tr("Default gateway"), self.router_edit)
        form.addRow(self.tr("DNS server"), self.dns_edit)
        relay = QGroupBox(self.tr("DHCP server in another network (ip helper-address)"))
        relay_layout = QVBoxLayout(relay)
        relay_layout.addLayout(_row(self.helper_combo, self.helper_edit, self._button(
            self.tr("Apply"), self._attempt(self._apply_helpers), "helperApply")))
        layout = QVBoxLayout(self)
        layout.addWidget(self.pool_table, 2)
        layout.addLayout(form)
        layout.addLayout(_row(add_pool, remove_pool))
        layout.addWidget(self._hint(self.tr(
            "Excluded addresses are never handed out: gateways, servers and printers.")))
        layout.addWidget(self.excluded_table, 1)
        layout.addLayout(_row(self.first_edit, self.last_edit, add_range, remove_range))
        layout.addWidget(relay)

    def _dhcp(self) -> DhcpConfig:
        return self.dialog.config().dhcp

    def _set(self, **changes: Any) -> None:
        data = {**self._dhcp().model_dump(), **changes}
        self.dialog.send(SetDhcpServer(self.dialog.device_id, DhcpConfig.model_validate(data)))

    def _add_pool(self) -> None:
        network = parse_network(self.network_edit.text())
        pool = DhcpPool(name=self.name_edit.text().strip() or "LAN", network=network,
                        default_router=parse_address(self.router_edit.text()),
                        dns_server=parse_address(self.dns_edit.text()))
        self._set(pools=[*self._dhcp().pools, pool])

    def _remove_pools(self) -> None:
        rows = self.dialog.selected_rows(self.pool_table)
        self._set(pools=[p for i, p in enumerate(self._dhcp().pools) if i not in rows])

    def _add_range(self) -> None:
        first = self._address(self.first_edit)
        last = parse_address(self.last_edit.text()) or first
        self._set(excluded=[*self._dhcp().excluded, AddressRange(first=first, last=last)])

    def _remove_ranges(self) -> None:
        rows = self.dialog.selected_rows(self.excluded_table)
        self._set(excluded=[r for i, r in enumerate(self._dhcp().excluded) if i not in rows])

    def _apply_helpers(self) -> None:
        name = self.helper_combo.currentData()
        addresses = [parse_address(part)
                     for part in self.helper_edit.text().replace(",", " ").split()]
        if name:
            self.dialog.change_interface(
                name, helper_addresses=tuple(a for a in addresses if a is not None))

    def _show_helpers(self) -> None:
        iface = self.dialog.device().interfaces.get(self.helper_combo.currentData() or "")
        self.helper_edit.setText(", ".join(map(str, iface.helper_addresses)) if iface else "")

    def refresh(self, device: Device) -> None:
        dhcp = self._dhcp()
        _fill(self.pool_table, [(p.name, str(p.network), str(p.default_router or ""),
                                 str(p.dns_server or "")) for p in dhcp.pools])
        _fill(self.excluded_table, [(str(r.first), str(r.last)) for r in dhcp.excluded])
        _set_items(self.helper_combo, [(i.name, i.name) for i in self.dialog.routed()])
        self._show_helpers()


class AclTab(_Tab):
    def __init__(self, dialog: ServicesDialog) -> None:
        super().__init__(dialog)
        self.acl_combo = QComboBox()
        self.acl_combo.setObjectName("aclList")
        self.acl_combo.activated.connect(lambda _index: self._show_entries())
        self.name_edit = _edit("aclName", self.tr("10, 100 or a name"))
        self.kind_combo = QComboBox()
        self.kind_combo.setObjectName("aclKind")
        self.kind_combo.addItem(self.tr("Extended (source, destination, port)"), "extended")
        self.kind_combo.addItem(self.tr("Standard (source only)"), "standard")
        self.entry_table = _table("aclEntries", ["#", self.tr("Action"), self.tr("Protocol"),
                                                 self.tr("Source"), self.tr("Destination"),
                                                 self.tr("Option")])
        self.entry_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self._build_entry_form()
        new = QHBoxLayout()
        new.addWidget(self.name_edit)
        new.addWidget(self.kind_combo)
        new.addWidget(self._button(self.tr("New List"), self._attempt(self._add_acl), "aclAdd"))
        self.iface_table = _table("aclInterfaces", [
            self.tr("Interface"), self.tr("Inbound (in)"), self.tr("Outbound (out)")])
        self.iface_combos: dict[tuple[str, str], QComboBox] = {}
        layout = QVBoxLayout(self)
        layout.addLayout(new)
        layout.addLayout(_row(self.acl_combo, self._button(
            self.tr("Delete List"), self._remove_acl, "aclRemove")))
        layout.addWidget(self.entry_table, 2)
        layout.addLayout(self.entry_form)
        layout.addLayout(_row(
            self._button(self.tr("Add Rule"), self._attempt(self._add_entry), "aclAddEntry"),
            self._button(self.tr("Move Up"), lambda: self._move(-1), "aclUp"),
            self._button(self.tr("Move Down"), lambda: self._move(1), "aclDown"),
            self._button(self.tr("Delete Selected"), self._remove_entries, "aclRemoveEntry")))
        layout.addWidget(self._hint(self.tr(
            "Rules are tried from top to bottom and the first match decides. "
            "Whatever matches no rule is denied (implicit deny).")))
        layout.addWidget(self.iface_table, 1)
        self._entry_fields_changed()

    def _build_entry_form(self) -> None:
        self.action_combo = QComboBox()
        self.action_combo.setObjectName("aclAction")
        self.action_combo.addItems(["permit", "deny"])
        self.protocol_combo = QComboBox()
        self.protocol_combo.setObjectName("aclProtocol")
        self.protocol_combo.addItems([p.value for p in Protocol])
        self.protocol_combo.currentIndexChanged.connect(
            lambda _index: self._entry_fields_changed())
        self.source_edit = _edit("aclSource", self.tr("source: any, address or network"))
        self.destination_edit = _edit("aclDestination",
                                      self.tr("destination: any, address or network"))
        self.port_spin = QSpinBox()
        self.port_spin.setObjectName("aclPort")
        self.port_spin.setRange(0, 65535)
        self.port_spin.setSpecialValueText(self.tr("all ports"))
        self.icmp_combo = QComboBox()
        self.icmp_combo.setObjectName("aclIcmp")
        for text, data in ((self.tr("all ICMP"), ""), ("echo", "echo"),
                           ("echo-reply", "echo-reply")):
            self.icmp_combo.addItem(text, data)
        self.established_check = QCheckBox("established")
        self.established_check.setToolTip(self.tr(
            "Only replies of TCP connections that were opened from the other side."))
        self.entry_form = _row(self.action_combo, self.protocol_combo, self.source_edit,
                               self.destination_edit, self.port_spin, self.icmp_combo,
                               self.established_check)

    def _entry_fields_changed(self) -> None:
        acl = self._current()
        extended = acl is None or acl.kind == "extended"
        protocol = Protocol(self.protocol_combo.currentText())
        self.protocol_combo.setVisible(extended)
        self.destination_edit.setVisible(extended)
        self.port_spin.setVisible(extended and protocol in {Protocol.TCP, Protocol.UDP})
        self.icmp_combo.setVisible(extended and protocol is Protocol.ICMP)
        self.established_check.setVisible(extended and protocol is Protocol.TCP)

    def _acls(self) -> list[Acl]:
        return self.dialog.config().acls

    def _current(self) -> Acl | None:
        name = self.acl_combo.currentData()
        return next((a for a in self._acls() if a.name == name), None)

    def _send(self, acls: Sequence[Acl]) -> None:
        self.dialog.send(SetAcls(self.dialog.device_id, tuple(acls)))

    def _add_acl(self) -> None:
        name = self.name_edit.text().strip()
        kind = acl_kind_of_number(int(name)) if name.isdigit() else None
        acl = Acl(name=name, kind=kind or self.kind_combo.currentData())
        self._send([*self._acls(), acl])
        self.acl_combo.setCurrentIndex(max(self.acl_combo.findData(name), 0))
        self._show_entries()

    def _remove_acl(self) -> None:
        name = self.acl_combo.currentData()
        self._send([a for a in self._acls() if a.name != name])

    def _set_entries(self, entries: Sequence[AclEntry]) -> None:
        current = self._current()
        if current is None:
            return
        updated = current.model_copy(update={"entries": list(entries)})
        self._send([updated if a.name == current.name else a for a in self._acls()])

    def _add_entry(self) -> None:
        current = self._current()
        if current is None:
            self.dialog.input_error.emit(self.tr("Create an access list first."))
            return
        data: dict[str, Any] = {"action": self.action_combo.currentText(),
                                "source": parse_match(self.source_edit.text())}
        if current.kind == "extended":
            protocol = Protocol(self.protocol_combo.currentText())
            data |= {"protocol": protocol,
                     "destination": parse_match(self.destination_edit.text())}
            if protocol in {Protocol.TCP, Protocol.UDP}:
                data["port"] = self.port_spin.value() or None
            if protocol is Protocol.TCP:
                data["established"] = self.established_check.isChecked()
            if protocol is Protocol.ICMP:
                data["icmp_type"] = self.icmp_combo.currentData() or None
        self._set_entries([*current.entries, AclEntry(**data)])

    def _remove_entries(self) -> None:
        current = self._current()
        rows = self.dialog.selected_rows(self.entry_table)
        if current is not None and rows:
            self._set_entries([e for i, e in enumerate(current.entries) if i not in rows])

    def _move(self, step: int) -> None:
        current = self._current()
        row = self.entry_table.currentRow()
        if current is None or not (0 <= row < len(current.entries)
                                   and 0 <= row + step < len(current.entries)):
            return
        entries = list(current.entries)
        entries[row], entries[row + step] = entries[row + step], entries[row]
        self.entry_table.selectRow(row + step)
        self._set_entries(entries)

    def _show_entries(self) -> None:
        current = self._current()
        rows = []
        for number, entry in enumerate(current.entries if current else [], start=1):
            option = str(entry.port or entry.icmp_type or "")
            if entry.established:
                option += " established"
            standard = current is not None and current.kind == "standard"
            rows.append((str(number), entry.action, "" if standard else entry.protocol.value,
                         address_text(entry.source),
                         "" if standard else address_text(entry.destination), option.strip()))
        _fill(self.entry_table, rows)
        for row, entry in enumerate(current.entries if current else []):
            item = self.entry_table.item(row, 1)
            assert item is not None
            assert current is not None
            item.setToolTip(entry_text(entry, current.kind))
        self._entry_fields_changed()

    def refresh(self, device: Device) -> None:
        kinds = {"standard": self.tr("standard"), "extended": self.tr("extended")}
        _set_items(self.acl_combo, [(f"{a.name} ({kinds[a.kind]})", a.name)
                                    for a in self._acls()])
        self._show_entries()
        names = [(NONE, ""), *((a.name, a.name) for a in self._acls())]
        self._refresh_interfaces(names)

    def _refresh_interfaces(self, names: list[tuple[str, str]]) -> None:
        ports = self.dialog.routed()
        if {name for name, _way in self.iface_combos} != {p.name for p in ports}:
            self.iface_combos.clear()
            self.iface_table.setRowCount(len(ports))
            for row, port in enumerate(ports):
                self.iface_table.setItem(row, 0, QTableWidgetItem(port.name))
                for column, way in enumerate(("acl_in", "acl_out"), start=1):
                    combo = QComboBox()
                    combo.activated.connect(
                        lambda _index, name=port.name, way=way: self._bind(name, way))
                    self.iface_combos[port.name, way] = combo
                    self.iface_table.setCellWidget(row, column, combo)
        for port in ports:
            for way in ("acl_in", "acl_out"):
                value = getattr(port, way) or ""
                missing = [(value, value)] if value not in {data for _t, data in names} else []
                _set_items(self.iface_combos[port.name, way], [*names, *missing], value)

    def _bind(self, name: str, way: str) -> None:
        self.dialog.change_interface(
            name, **{way: self.iface_combos[name, way].currentData() or None})


class NatTab(_Tab):
    def __init__(self, dialog: ServicesDialog) -> None:
        super().__init__(dialog)
        self.role_table = _table("natRoles", [self.tr("Interface"), self.tr("Address"),
                                              self.tr("NAT role")])
        self.role_combos: dict[str, QComboBox] = {}
        self.table = _table("natRules", [self.tr("Type"), self.tr("Inside"),
                                         self.tr("Outside")])
        self.acl_combo = QComboBox()
        self.acl_combo.setObjectName("natAcl")
        self.target_combo = QComboBox()
        self.target_combo.setObjectName("natTarget")
        self.overload_check = QCheckBox(self.tr("Many devices share it (overload)"))
        self.overload_check.setChecked(True)
        self.local_edit = _edit("natLocal", "192.168.1.10")
        self.global_edit = _edit("natGlobal", "203.0.113.10")
        self.pool_edit = _edit("natPool", self.tr("pool name"))
        self.first_edit = _edit("natFirst", "203.0.113.20")
        self.last_edit = _edit("natLast", "203.0.113.30")
        self.prefix_spin = QSpinBox()
        self.prefix_spin.setRange(8, 30)
        self.prefix_spin.setValue(24)
        self.prefix_spin.setPrefix("/")
        form = QFormLayout()
        form.addRow(self.tr("Internet access (PAT)"), _row(
            self.acl_combo, self.target_combo, self.overload_check,
            self._button(self.tr("Add"), self._attempt(self._add_rule), "natAddRule")))
        form.addRow(self.tr("Publish a device (static)"), _row(
            self.local_edit, self.global_edit,
            self._button(self.tr("Add"), self._attempt(self._add_static), "natAddStatic")))
        form.addRow(self.tr("Address pool"), _row(
            self.pool_edit, self.first_edit, self.last_edit, self.prefix_spin,
            self._button(self.tr("Add"), self._attempt(self._add_pool), "natAddPool")))
        layout = QVBoxLayout(self)
        layout.addWidget(self._hint(self.tr(
            "1. Mark the LAN ports as inside and the Internet port as outside. 2. On the ACL tab, "
            "create a standard list that permits the LAN. 3. Add the PAT rule for that list.")))
        layout.addWidget(self.role_table, 1)
        layout.addLayout(form)
        layout.addWidget(self.table, 1)
        layout.addWidget(self._button(self.tr("Delete Selected"), self._remove, "natRemove"))

    def _nat(self) -> NatConfig:
        config = self.dialog.config()
        return config.nat if isinstance(config, RouterConfig) else NatConfig()

    def _set(self, **changes: Any) -> None:
        data = {**self._nat().model_dump(), **changes}
        self.dialog.send(SetNat(self.dialog.device_id, NatConfig.model_validate(data)))

    def _add_rule(self) -> None:
        acl, target = self.acl_combo.currentData(), self.target_combo.currentData()
        if not acl or not target:
            self.dialog.input_error.emit(self.tr(
                "Create an access list for the inside addresses first."))
            return
        kind, _, name = str(target).partition(":")
        rule = NatRule(acl=acl, interface=name if kind == "interface" else None,
                       pool=name if kind == "pool" else None,
                       overload=kind == "interface" or self.overload_check.isChecked())
        self._set(rules=[*self._nat().rules, rule])

    def _add_static(self) -> None:
        self._set(static=[*self._nat().static, StaticNat(
            inside_local=self._address(self.local_edit),
            inside_global=self._address(self.global_edit))])

    def _add_pool(self) -> None:
        self._set(pools=[*self._nat().pools, NatPool(
            name=self.pool_edit.text().strip(), first=self._address(self.first_edit),
            last=self._address(self.last_edit), prefix_length=self.prefix_spin.value())])

    def _remove(self) -> None:
        rows = self.dialog.selected_rows(self.table)
        nat = self._nat()
        if not rows:
            return
        offset, kept = 0, {}
        for name in ("static", "pools", "rules"):
            items = getattr(nat, name)
            kept[name] = [x for i, x in enumerate(items) if i + offset not in rows]
            offset += len(items)
        self._set(**kept)

    def _set_role(self, name: str) -> None:
        self.dialog.change_interface(name, nat=self.role_combos[name].currentData() or None)

    def refresh(self, device: Device) -> None:
        nat = self._nat()
        ports = self.dialog.routed()
        if set(self.role_combos) != {p.name for p in ports}:
            self.role_combos.clear()
            self.role_table.setRowCount(len(ports))
            for row, port in enumerate(ports):
                combo = QComboBox()
                combo.activated.connect(lambda _index, name=port.name: self._set_role(name))
                self.role_combos[port.name] = combo
                self.role_table.setCellWidget(row, 2, combo)
        roles = [(NONE, ""), (self.tr("inside (LAN)"), "inside"),
                 (self.tr("outside (Internet)"), "outside")]
        for row, port in enumerate(ports):
            self.role_table.setItem(row, 0, QTableWidgetItem(port.name))
            self.role_table.setItem(row, 1, QTableWidgetItem(str(port.ipv4 or "")))
            _set_items(self.role_combos[port.name], roles, port.nat or "")
        rows = [(self.tr("Static"), str(s.inside_local), str(s.inside_global))
                for s in nat.static]
        rows += [(self.tr("Pool"), p.name, f"{p.first} - {p.last} /{p.prefix_length}")
                 for p in nat.pools]
        rows += [("PAT" if r.overload else self.tr("Dynamic"), f"ACL {r.acl}",
                  r.interface or self.tr("pool %1").replace("%1", str(r.pool)))
                 for r in nat.rules]
        _fill(self.table, rows)
        _set_items(self.acl_combo, [(f"ACL {a.name}", a.name)
                                    for a in self.dialog.config().acls])
        targets = [(p.name, f"interface:{p.name}") for p in ports]
        targets += [(self.tr("pool %1").replace("%1", p.name), f"pool:{p.name}")
                    for p in nat.pools]
        chosen = self.target_combo.currentData()
        if self.target_combo.count() == 0 or chosen == targets[0][1]:  # not chosen by the user
            chosen = next((f"interface:{p.name}" for p in ports if p.nat == "outside"), chosen)
        _set_items(self.target_combo, targets, chosen)


class HsrpTab(_Tab):
    def __init__(self, dialog: ServicesDialog) -> None:
        super().__init__(dialog)
        self.table = _table("hsrpGroups", [
            self.tr("Interface"), self.tr("Group"), self.tr("Virtual address"),
            self.tr("Priority"), "Preempt", self.tr("Tracked interface")])
        self.table.cellClicked.connect(lambda row, _column: self._load(row))
        self.iface_combo = QComboBox()
        self.iface_combo.setObjectName("hsrpInterface")
        self.group_spin = QSpinBox()
        self.group_spin.setRange(0, 255)
        self.group_spin.setValue(1)
        self.address_edit = _edit("hsrpAddress", "192.168.1.1")
        self.priority_spin = QSpinBox()
        self.priority_spin.setObjectName("hsrpPriority")
        self.priority_spin.setRange(0, 255)
        self.priority_spin.setValue(100)
        self.preempt_check = QCheckBox(self.tr("Take over when my priority is higher (preempt)"))
        self.preempt_check.setChecked(True)
        self.track_combo = QComboBox()
        self.track_combo.setObjectName("hsrpTrack")
        self.decrement_spin = QSpinBox()
        self.decrement_spin.setRange(1, 255)
        self.decrement_spin.setValue(10)
        form = QFormLayout()
        form.addRow(self.tr("Interface"), self.iface_combo)
        form.addRow(self.tr("Group"), self.group_spin)
        form.addRow(self.tr("Virtual address (gateway of the PCs)"), self.address_edit)
        form.addRow(self.tr("Priority (highest is active)"), self.priority_spin)
        form.addRow(self.preempt_check)
        form.addRow(self.tr("If this interface fails"), self.track_combo)
        form.addRow(self.tr("lower the priority by"), self.decrement_spin)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table, 1)
        layout.addLayout(form)
        layout.addLayout(_row(
            self._button(self.tr("Add or Update"), self._attempt(self._add), "hsrpAdd"),
            self._button(self.tr("Delete Selected"), self._remove, "hsrpRemove")))
        layout.addWidget(self._hint(self.tr(
            "Set the same group and virtual address on both routers. PCs use the virtual address "
            "as their default gateway, so they keep working when one router fails.")))

    def _load(self, row: int) -> None:
        """Show a clicked group in the form, ready to be changed."""
        iface, group = self._rows()[row]
        self.iface_combo.setCurrentIndex(self.iface_combo.findData(iface.name))
        self.group_spin.setValue(group.group)
        self.address_edit.setText(str(group.virtual_ip))
        self.priority_spin.setValue(group.priority)
        self.preempt_check.setChecked(group.preempt)
        self.track_combo.setCurrentIndex(
            max(self.track_combo.findData(group.track_interface or ""), 0))
        self.decrement_spin.setValue(group.track_decrement)

    def _rows(self) -> list[tuple[Interface, HsrpGroup]]:
        return [(i, g) for i in self.dialog.routed() for g in i.hsrp]

    def _add(self) -> None:
        name = self.iface_combo.currentData()
        if not name:
            return
        group = HsrpGroup(group=self.group_spin.value(),
                          virtual_ip=self._address(self.address_edit),
                          priority=self.priority_spin.value(),
                          preempt=self.preempt_check.isChecked(),
                          track_interface=self.track_combo.currentData() or None,
                          track_decrement=self.decrement_spin.value())
        others = [g for g in self.dialog.device().interfaces[name].hsrp
                  if g.group != group.group]
        self.dialog.change_interface(
            name, hsrp=tuple(sorted([*others, group], key=lambda g: g.group)))

    def _remove(self) -> None:
        rows = self.dialog.selected_rows(self.table)
        gone = [pair for i, pair in enumerate(self._rows()) if i in rows]
        for name in dict.fromkeys(iface.name for iface, _group in gone):
            groups = {g.group for iface, g in gone if iface.name == name}
            left = [g for g in self.dialog.device().interfaces[name].hsrp
                    if g.group not in groups]
            self.dialog.change_interface(name, hsrp=tuple(left))

    def refresh(self, device: Device) -> None:
        _fill(self.table, [
            (i.name, str(g.group), str(g.virtual_ip), str(g.priority), "✓" if g.preempt else "",
             f"{g.track_interface} (-{g.track_decrement})" if g.track_interface else "")
            for i, g in self._rows()])
        ports = self.dialog.routed()
        _set_items(self.iface_combo, [(f"{p.name}  {p.ipv4 or ''}".strip(), p.name)
                                      for p in ports])
        _set_items(self.track_combo, [(NONE, ""), *((p.name, p.name) for p in ports)])


class ServicesDialog(QDialog):
    command_requested = Signal(object)
    input_error = Signal(str)

    def __init__(self, project: Project, registry: DeviceRegistry, device_id: uuid.UUID,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = project
        self.device_id = device_id
        self.resize(760, 680)
        definition = registry.get(self.device().model_ref)
        self.tabs = QTabWidget(self)
        self.pages: dict[str, _Tab] = {}
        for title, feature, build in (("DHCP", Feature.DHCP_SERVER, DhcpTab),
                                      ("ACL", Feature.ACL, AclTab), ("NAT", Feature.NAT, NatTab),
                                      ("HSRP", Feature.HSRP, HsrpTab)):
            if definition.has(feature):
                self.pages[title] = build(self)
                self.tabs.addTab(self.pages[title], title)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addWidget(buttons)
        self.refresh(project)

    # --- used by the tabs --------------------------------------------------------------------

    def device(self) -> Device:
        return self.project.devices[self.device_id]

    def config(self) -> RouterConfig | SwitchConfig:
        config = self.device().config
        assert isinstance(config, RouterConfig | SwitchConfig)
        return config

    def routed(self) -> list[Interface]:
        """Interfaces that can have an IP address, in natural order."""
        return sorted((i for i in self.device().interfaces.values() if i.switchport is None),
                      key=lambda i: natural_key(i.name))

    def send(self, command: object) -> None:
        self.command_requested.emit(command)

    def change_interface(self, name: str, **changes: Any) -> None:
        current = InterfaceServices.of(self.device().interfaces[name])
        self.send(SetInterfaceServices(self.device_id, name, replace(current, **changes)))

    @staticmethod
    def selected_rows(table: QTableWidget) -> set[int]:
        return {index.row() for index in table.selectedIndexes()}

    # --- state -------------------------------------------------------------------------------

    def refresh(self, project: Project) -> None:
        self.project = project
        if self.device_id not in project.devices:
            self.reject()
            return
        device = self.device()
        self.setWindowTitle(self.tr("IP Services — %1").replace("%1", device.hostname))
        for page in self.pages.values():
            page.refresh(device)
