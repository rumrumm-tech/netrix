"""Plain tables about a project, shared by the CSV export and the report."""

from __future__ import annotations

from dataclasses import dataclass

from netrix.core.config.generator import natural_key
from netrix.core.library import DeviceRegistry
from netrix.core.model import Device, HostConfig, Interface, Project


@dataclass(frozen=True, slots=True)
class AddressRow:
    hostname: str
    model: str
    interface: str
    address: str
    mask: str
    prefix: str
    vlan: str
    state: str
    connected_to: str
    description: str


@dataclass(frozen=True, slots=True)
class LinkRow:
    a: str
    b: str
    cable: str


@dataclass(frozen=True, slots=True)
class DeviceRow:
    hostname: str
    model: str
    category: str
    software: str
    interfaces: int
    links: int


def _devices(project: Project) -> list[Device]:
    return sorted(project.devices.values(), key=lambda d: natural_key(d.hostname))


def _model(registry: DeviceRegistry, device: Device) -> str:
    if device.model_ref in registry:
        return registry.get(device.model_ref).display_name
    return device.model_ref


def _peer(project: Project, device: Device, iface: Interface) -> str:
    link = project.link_at(device.id, iface.parent or iface.name)
    if link is None:
        return ""
    end = link.b if link.a.device_id == device.id else link.a
    other = project.devices.get(end.device_id)
    return f"{other.hostname} {end.interface}" if other else ""


def _vlan(iface: Interface) -> str:
    if iface.dot1q_vlan is not None:
        return f"dot1Q {iface.dot1q_vlan}"
    sp = iface.switchport
    if sp is None:
        return ""
    if sp.mode == "access":
        return f"access {sp.access_vlan}"
    if sp.mode == "trunk":
        return "trunk"
    return sp.mode.replace("_", " ")


def address_rows(project: Project, registry: DeviceRegistry, *, all_ports: bool = False
                 ) -> list[AddressRow]:
    """One row per interface with an address, a VLAN role, a cable or a description."""
    rows = []
    for device in _devices(project):
        dhcp = isinstance(device.config, HostConfig) and device.config.dhcp
        for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
            peer = _peer(project, device, iface)
            vlan = _vlan(iface)
            if not all_ports and iface.ipv4 is None and not peer and not iface.description \
                    and iface.dot1q_vlan is None:
                continue
            address = iface.ipv4
            rows.append(AddressRow(
                device.hostname, _model(registry, device), iface.name,
                str(address.ip) if address else ("DHCP" if dhcp and peer else ""),
                str(address.netmask) if address else "",
                f"/{address.network.prefixlen}" if address else "", vlan,
                "up" if iface.admin_up else "shutdown", peer, iface.description or ""))
    return rows


def link_rows(project: Project) -> list[LinkRow]:
    rows = []
    for link in project.links.values():
        a, b = project.devices.get(link.a.device_id), project.devices.get(link.b.device_id)
        if a is None or b is None:
            continue
        rows.append(LinkRow(f"{a.hostname} {link.a.interface}", f"{b.hostname} {link.b.interface}",
                            link.cable.value))
    return sorted(rows, key=lambda r: natural_key(r.a))


def device_rows(project: Project, registry: DeviceRegistry) -> list[DeviceRow]:
    rows = []
    links = [end.device_id for link in project.links.values() for end in link.endpoints()]
    for device in _devices(project):
        definition = registry.get(device.model_ref) if device.model_ref in registry else None
        software = f"IOS {definition.ios.version}" if definition and definition.ios else ""
        rows.append(DeviceRow(device.hostname, _model(registry, device),
                              definition.category.value if definition else "", software,
                              len(device.interfaces), links.count(device.id)))
    return rows
