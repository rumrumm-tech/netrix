"""NAT on one packet exchange: translation table of a single simulated session."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from ipaddress import IPv4Address

from netrix.core.analysis.acl import Packet, evaluate, find_acl
from netrix.core.model import Device
from netrix.core.model.device import RouterConfig
from netrix.core.model.services import NatConfig


@dataclass(slots=True)
class NatSession:
    """Dynamic entries made on the way there, used to translate the reply back."""

    entries: dict[tuple[uuid.UUID, IPv4Address], IPv4Address] = field(default_factory=dict)


def nat_of(device: Device) -> NatConfig | None:
    if isinstance(device.config, RouterConfig) and not device.config.nat.is_empty:
        return device.config.nat
    return None


def translate_source(device: Device, inbound: str, outbound: str, packet: Packet,
                     session: NatSession) -> Packet:
    """Inside → outside: the inside local source becomes an inside global address."""
    nat = nat_of(device)
    if nat is None or device.interfaces[inbound].nat != "inside" \
            or device.interfaces[outbound].nat != "outside":
        return packet
    for static in nat.static:
        if static.inside_local == packet.source:
            return replace(packet, source=static.inside_global)
    for (router, inside_global), local in session.entries.items():
        if router == device.id and local == packet.source:
            return replace(packet, source=inside_global)
    for rule in nat.rules:
        acl = find_acl(device, rule.acl)
        if acl is None or not acl.entries or not evaluate(acl, packet)[0]:
            continue
        address: IPv4Address | None = None
        if rule.interface is not None:
            iface = device.interfaces.get(rule.interface)
            address = iface.ipv4.ip if iface is not None and iface.ipv4 is not None else None
        else:
            pool = next((p for p in nat.pools if p.name == rule.pool), None)
            address = pool.first if pool is not None else None
        if address is None:
            continue
        session.entries[device.id, address] = packet.source
        return replace(packet, source=address)
    return packet


def translate_destination(device: Device, inbound: str, packet: Packet,
                          session: NatSession) -> Packet:
    """Outside → inside: an inside global destination becomes the inside local address."""
    nat = nat_of(device)
    if nat is None or device.interfaces[inbound].nat != "outside":
        return packet
    for static in nat.static:
        if static.inside_global == packet.destination:
            return replace(packet, destination=static.inside_local)
    local = session.entries.get((device.id, packet.destination))
    return packet if local is None else replace(packet, destination=local)


def answers_for(device: Device, interface: str, address: IPv4Address) -> bool:
    """True if the router replies to ARP for a NAT address on its outside interface."""
    nat = nat_of(device)
    if nat is None or device.interfaces[interface].nat != "outside":
        return False
    used = {rule.pool for rule in nat.rules}
    return any(s.inside_global == address for s in nat.static) or \
        any(address in pool for pool in nat.pools if pool.name in used)
