"""Turn a parsed running-config into a Netrix device (new or updated).

The imported text is authoritative for every interface it lists and for routing settings
(static routes, OSPF, ACLs, DHCP, NAT). Interfaces it does not mention keep their current settings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from netrix.core.io.running_config import Note, ParsedInterface, RunningConfig
from netrix.core.library import Category, DeviceDefinition, DeviceRegistry, Feature
from netrix.core.library.factory import ModuleError, install_module
from netrix.core.model import (
    Device,
    Interface,
    InterfaceKind,
    Medium,
    RouterConfig,
    SwitchConfig,
    Switchport,
)
from netrix.core.model.services import DhcpConfig

_SLOT_PORT = re.compile(r"^Serial(\d+/\d+)/\d+$")


@dataclass(frozen=True, slots=True)
class _Candidate:
    definition: DeviceDefinition
    missing: int
    preference: int


def _physical(cfg: RunningConfig) -> list[str]:
    return [name for name in cfg.interfaces
            if "." not in name and not name.startswith(("Vlan", "Loopback", "Port-channel"))]


def _all_port_names(definition: DeviceDefinition, registry: DeviceRegistry) -> set[str]:
    names = {name for group in definition.ports for name in group.expand()}
    for slot in definition.slots:
        for module_id in slot.accepts:
            module = registry.module(module_id)
            for group in module.ports:
                names.update(group.expand(slot.name))
    return names


_SWITCH_NAME = re.compile(r"^(switch|sw|s\d|dsw|asw|csw|l3)", re.IGNORECASE)


def _looks_like_switch(cfg: RunningConfig) -> bool:
    if not cfg.interfaces and cfg.hostname:
        return bool(_SWITCH_NAME.match(cfg.hostname))  # nothing else to go by
    return bool(cfg.vlans) or cfg.ip_routing is not None or cfg.default_gateway is not None \
        or any(i.switchport_seen for i in cfg.interfaces.values()) \
        or any(name.startswith("Vlan") and name != "Vlan1" for name in cfg.interfaces) \
        or any(name.startswith("FastEthernet0/") for name in cfg.interfaces)


def _needs_layer3(cfg: RunningConfig) -> bool:
    return bool(cfg.ip_routing) or any(i.trunk_encapsulation for i in cfg.interfaces.values()) \
        or (cfg.ospf is not None) or bool(cfg.static_routes) or sum(
            1 for name, i in cfg.interfaces.items() if name.startswith("Vlan") and i.ipv4) > 1


def guess_model(cfg: RunningConfig, registry: DeviceRegistry) -> str | None:
    """Pick the smallest built-in router or switch whose ports cover the configuration."""
    switch = _looks_like_switch(cfg)
    wanted = Category.SWITCH if switch else Category.ROUTER
    names = _physical(cfg)
    candidates = []
    for definition in registry.by_category(wanted):
        ports = _all_port_names(definition, registry)
        missing = sum(1 for name in names if name not in ports)
        preference = len(ports)
        if switch and _needs_layer3(cfg) and not definition.has(Feature.IP_ROUTING):
            preference += 10_000
        candidates.append(_Candidate(definition, missing, preference))
    if not candidates:
        return None
    best = min(candidates, key=lambda c: (c.missing, c.preference, c.definition.id))
    return best.definition.id if best.missing == 0 else None


def _install_modules(device: Device, cfg: RunningConfig, registry: DeviceRegistry,
                     notes: list[Note]) -> Device:
    definition = registry.get(device.model_ref)
    for name, parsed in cfg.interfaces.items():
        match = _SLOT_PORT.match(name.partition(".")[0])
        if name.partition(".")[0] in device.interfaces or match is None:
            continue
        slot = match.group(1)
        slot_def = next((s for s in definition.slots if s.name == slot), None)
        if slot_def is None or slot in device.modules:
            continue
        try:
            device = install_module(device, registry, slot, slot_def.accepts[0])
        except ModuleError:
            notes.append(Note(parsed.line, "module_failed", name))
        else:
            notes.append(Note(parsed.line, "module_installed", f"{slot_def.accepts[0]} {slot}"))
    return device


def _switchport(parsed: ParsedInterface) -> Switchport:
    return Switchport(mode=parsed.mode or "dynamic_auto",
                      access_vlan=parsed.access_vlan, native_vlan=parsed.native_vlan,
                      allowed_vlans=parsed.allowed_vlans)


_SERVICE_FIELDS = (("acl_in", Feature.ACL, "ip access-group"),
                   ("acl_out", Feature.ACL, "ip access-group"),
                   ("nat", Feature.NAT, "ip nat"),
                   ("helper_addresses", Feature.IP_ROUTING, "ip helper-address"))


def _services(definition: DeviceDefinition, parsed: ParsedInterface,
              notes: list[Note]) -> dict[str, Any]:
    """ACL, NAT, helper and HSRP settings, without what the device does not support."""
    result: dict[str, Any] = {}
    for name, feature, command in _SERVICE_FIELDS:
        value = getattr(parsed, name)
        if value and not definition.has(feature):
            notes.append(Note(parsed.line, "routing_unsupported", f"{parsed.name}: {command}"))
            value = None
        result[name] = value or ([] if name == "helper_addresses" else None)
    groups = []
    for number, lines in sorted(parsed.standby.items()):
        try:
            group = lines.build(number)
        except ValueError:
            group = None
        if group is None:
            notes.append(Note(parsed.line, "invalid", f"{parsed.name}: standby {number}"))
        elif not definition.has(Feature.HSRP):
            notes.append(Note(parsed.line, "routing_unsupported", f"{parsed.name}: standby"))
        else:
            groups.append(group)
    result["hsrp"] = groups
    return result


def _apply_interface(device: Device, definition: DeviceDefinition, parsed: ParsedInterface,
                     interfaces: dict[str, Interface], notes: list[Note]) -> None:
    name = parsed.name
    base, _, sub = name.partition(".")
    common = {"description": parsed.description, "admin_up": not parsed.shutdown}
    services = _services(definition, parsed, notes)
    if name.startswith("Loopback"):
        notes.append(Note(parsed.line, "loopback_unsupported", name))
        return
    if sub:
        if not definition.has(Feature.SUBINTERFACE_DOT1Q) or base not in interfaces:
            notes.append(Note(parsed.line, "interface_unknown", name))
            return
        parent = interfaces[base]
        if parent.switchport is not None or parent.medium in {Medium.SERIAL, Medium.VIRTUAL}:
            notes.append(Note(parsed.line, "interface_unknown", name))
            return
        vlan = parsed.dot1q_vlan or int(sub)
        interfaces[name] = Interface(name=name, kind=InterfaceKind.SUBINTERFACE,
                                     medium=Medium.VIRTUAL, parent=base, dot1q_vlan=vlan,
                                     ipv4=parsed.ipv4, **services, **common)
        return
    if name not in interfaces:
        if name.startswith("Vlan") and definition.has(Feature.SVI_MANAGEMENT):
            interfaces[name] = Interface(name=name, kind=InterfaceKind.SVI,
                                         medium=Medium.VIRTUAL, ipv4=parsed.ipv4,
                                         **services, **common)
        elif parsed.ipv4 is not None or parsed.description or parsed.switchport_seen:
            notes.append(Note(parsed.line, "interface_unknown", name))
        # An unused default block (PT routers list "interface Vlan1 / shutdown") is no loss.
        return
    current = interfaces[name]
    data = current.model_dump()
    data.update(common)
    if current.switchport is not None:
        data["switchport"] = _switchport(parsed).model_dump()
        if parsed.ipv4 is not None:
            notes.append(Note(parsed.line, "ip_on_switchport", name))
    else:
        data["ipv4"] = parsed.ipv4
        data.update(services)
        if parsed.switchport_seen:
            notes.append(Note(parsed.line, "switchport_on_routed_port", name))
    if parsed.dot1q_vlan is not None:
        notes.append(Note(parsed.line, "dot1q_on_main_interface", name))
    interfaces[name] = Interface.model_validate(data)


def _service_config(config: RouterConfig | SwitchConfig, cfg: RunningConfig,
                    definition: DeviceDefinition, interfaces: dict[str, Interface],
                    notes: list[Note]) -> dict[str, object]:
    updates: dict[str, object] = {"acls": cfg.acls, "dhcp": cfg.dhcp}
    if cfg.acls and not definition.has(Feature.ACL):
        notes.append(Note(0, "routing_unsupported", "access-list"))
        updates["acls"] = []
    if (cfg.dhcp.pools or cfg.dhcp.excluded) and not definition.has(Feature.DHCP_SERVER):
        notes.append(Note(0, "routing_unsupported", "ip dhcp"))
        updates["dhcp"] = DhcpConfig()
    if isinstance(config, RouterConfig):
        rules = []
        for rule in cfg.nat.rules:
            if rule.interface is not None and rule.interface not in interfaces:
                notes.append(Note(0, "interface_unknown", f"ip nat … {rule.interface}"))
            else:
                rules.append(rule)
        updates["nat"] = cfg.nat.model_copy(update={"rules": rules})
    elif not cfg.nat.is_empty:
        notes.append(Note(0, "routing_unsupported", "ip nat"))
    return updates


def apply_running_config(  # noqa: PLR0912, PLR0915 - one branch per configuration area
        device: Device, cfg: RunningConfig, registry: DeviceRegistry
) -> tuple[Device, list[Note]]:
    """Return ``device`` updated from ``cfg`` and notes about what could not be applied."""
    notes: list[Note] = []
    definition = registry.get(device.model_ref)
    device = _install_modules(device, cfg, registry, notes)
    interfaces = dict(device.interfaces)
    for parsed in cfg.interfaces.values():
        if "." in parsed.name:
            continue  # after their parents, so a parent's role is known
        _apply_interface(device, definition, parsed, interfaces, notes)
    for parsed in cfg.interfaces.values():
        if "." in parsed.name:
            _apply_interface(device, definition, parsed, interfaces, notes)

    config = device.config
    updates: dict[str, object] = {}
    if isinstance(config, RouterConfig | SwitchConfig):
        routing = isinstance(config, RouterConfig) or definition.has(Feature.IP_ROUTING)
        routes = []
        for route in cfg.static_routes:
            if route.exit_interface is not None and route.exit_interface not in interfaces:
                notes.append(Note(0, "route_interface_unknown", str(route.network)))
            else:
                routes.append(route)
        if routes and not routing:
            notes.append(Note(0, "routing_unsupported", "ip route"))
            routes = []
        updates["static_routes"] = routes
        ospf = cfg.ospf
        if ospf is not None and not definition.has(Feature.OSPF):
            notes.append(Note(0, "routing_unsupported", "router ospf"))
            ospf = None
        if ospf is not None:
            unknown = [n for n in ospf.passive_interfaces if n not in interfaces]
            for name in unknown:
                notes.append(Note(0, "interface_unknown", f"passive-interface {name}"))
            ospf = ospf.model_copy(update={"passive_interfaces": [
                n for n in ospf.passive_interfaces if n in interfaces]})
        updates["ospf"] = ospf
        updates |= _service_config(config, cfg, definition, interfaces, notes)
        updates["banner_motd"] = cfg.banner_motd
        updates["domain_name"] = cfg.domain_name
    if isinstance(config, SwitchConfig):
        if cfg.ip_routing is not None:
            if cfg.ip_routing and not definition.has(Feature.IP_ROUTING):
                notes.append(Note(0, "routing_unsupported", "ip routing"))
            else:
                updates["ip_routing"] = cfg.ip_routing
        updates["default_gateway"] = cfg.default_gateway
    elif cfg.default_gateway is not None:
        notes.append(Note(0, "routing_unsupported", "ip default-gateway"))
    if cfg.vlans and not definition.has(Feature.VLAN_DATABASE):
        notes.append(Note(0, "vlans_ignored", ", ".join(map(str, sorted(cfg.vlans)))))

    data = device.model_dump()
    data["interfaces"] = {k: v.model_dump() for k, v in interfaces.items()}
    data["config"] = config.model_copy(update=updates).model_dump()
    if cfg.hostname:
        data["hostname"] = cfg.hostname
    return Device.model_validate(data), notes
