"""Access list evaluation: first match wins, and what no entry matches is denied."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from typing import Literal

from netrix.core.model import Device
from netrix.core.model.device import RouterConfig, SwitchConfig
from netrix.core.model.services import ANY, Acl, AclEntry, Protocol


@dataclass(frozen=True, slots=True)
class Packet:
    """The header fields an ACL or NAT looks at."""

    source: IPv4Address
    destination: IPv4Address
    protocol: Protocol = Protocol.ICMP
    port: int | None = None  # destination port
    source_port: int | None = None
    icmp_type: Literal["echo", "echo-reply"] | None = None
    established: bool = False


@dataclass(frozen=True, slots=True)
class AclDrop:
    """Which access list stopped a packet. ``line`` is 1-based; None is the implicit deny."""

    acl: str
    interface: str
    direction: Literal["in", "out"]
    line: int | None
    text: str


def matches(entry: AclEntry, packet: Packet) -> bool:
    return (entry.protocol in {Protocol.IP, packet.protocol}
            and packet.source in entry.source
            and packet.destination in entry.destination
            and (entry.port is None or entry.port == packet.port)
            and (entry.icmp_type is None or entry.icmp_type == packet.icmp_type)
            and (not entry.established or packet.established))


def evaluate(acl: Acl, packet: Packet) -> tuple[bool, int | None]:
    """(permitted, index of the matching entry). IOS lets everything through an empty ACL."""
    if not acl.entries:
        return True, None
    for index, entry in enumerate(acl.entries):
        if matches(entry, packet):
            return entry.action == "permit", index
    return False, None


def find_acl(device: Device, name: str | None) -> Acl | None:
    if name is None or not isinstance(device.config, RouterConfig | SwitchConfig):
        return None
    return next((a for a in device.config.acls if a.name == name), None)


def filter_packet(device: Device, interface: str, direction: Literal["in", "out"],
                  packet: Packet) -> AclDrop | None:
    """The drop if the ACL on ``interface`` denies ``packet``. A missing ACL permits all."""
    iface = device.interfaces[interface]
    acl = find_acl(device, iface.acl_in if direction == "in" else iface.acl_out)
    if acl is None:
        return None
    permitted, index = evaluate(acl, packet)
    if permitted:
        return None
    text = entry_text(acl.entries[index], acl.kind) if index is not None else ""
    return AclDrop(acl.name, interface, direction, None if index is None else index + 1, text)


def covers(first: AclEntry, second: AclEntry) -> bool:
    """True if every packet ``second`` matches is already matched by ``first``."""
    return (first.protocol in {Protocol.IP, second.protocol}
            and second.source.subnet_of(first.source)
            and second.destination.subnet_of(first.destination)
            and first.port in {None, second.port}
            and first.icmp_type in {None, second.icmp_type}
            and (not first.established or second.established))


def shadowed_entries(acl: Acl) -> list[tuple[int, int]]:
    """(entry, earlier entry) indexes where the later entry can never match."""
    found = []
    for later, entry in enumerate(acl.entries):
        for earlier in range(later):
            if covers(acl.entries[earlier], entry):
                found.append((later, earlier))
                break
    return found


def address_text(network: IPv4Network) -> str:
    """IOS form of an address match: ``any``, ``host a.b.c.d`` or address and wildcard."""
    if network == ANY:
        return "any"
    if network.prefixlen == 32:
        return f"host {network.network_address}"
    return f"{network.network_address} {network.hostmask}"


def entry_text(entry: AclEntry, kind: str) -> str:
    """The entry as IOS writes it, without the ``access-list`` prefix."""
    if kind == "standard":
        return f"{entry.action} {address_text(entry.source)}"
    text = (f"{entry.action} {entry.protocol.value} {address_text(entry.source)} "
            f"{address_text(entry.destination)}")
    if entry.port is not None:
        text += f" eq {entry.port}"
    if entry.icmp_type is not None:
        text += f" {entry.icmp_type}"
    if entry.established:
        text += " established"
    return text
