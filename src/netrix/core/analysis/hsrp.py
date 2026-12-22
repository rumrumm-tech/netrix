"""Which router is active in each HSRP group.

The model assumes a settled network. The router with the highest configured priority (then the
highest address) became active at start-up; interface tracking then lowers priorities, and
another router only takes over from a running one if it has ``preempt``.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from ipaddress import IPv4Address

from netrix.core.analysis.l2 import Segments
from netrix.core.model import Device, Interface, Project
from netrix.core.model.services import HsrpGroup


@dataclass(frozen=True, slots=True)
class HsrpMember:
    device: Device
    interface: Interface
    group: HsrpGroup
    address: IPv4Address
    priority: int  # after tracking
    active: bool = False


@dataclass(frozen=True, slots=True)
class HsrpState:
    """One group on one segment. ``members`` starts with the active router."""

    group: int
    virtual_ip: IPv4Address
    members: tuple[HsrpMember, ...]

    @property
    def active(self) -> HsrpMember:
        return self.members[0]


def hsrp_states(project: Project, segments: Segments,
                is_up: Callable[[Device, Interface], bool]) -> list[HsrpState]:
    found: dict[tuple[Hashable, int, IPv4Address], list[HsrpMember]] = defaultdict(list)
    for device in project.devices.values():
        for iface in device.interfaces.values():
            if not iface.hsrp or iface.ipv4 is None or not is_up(device, iface):
                continue
            for group in iface.hsrp:
                key = (segments.segment(device.id, iface.name), group.group, group.virtual_ip)
                found[key].append(HsrpMember(
                    device, iface, group, iface.ipv4.ip,
                    _effective_priority(device, group, is_up)))
    states = [HsrpState(number, virtual_ip, _elect(members))
              for (_segment, number, virtual_ip), members in found.items()]
    return sorted(states, key=lambda s: (s.group, s.virtual_ip))


def _effective_priority(device: Device, group: HsrpGroup,
                        is_up: Callable[[Device, Interface], bool]) -> int:
    if group.track_interface is None:
        return group.priority
    tracked = device.interfaces.get(group.track_interface)
    if tracked is not None and is_up(device, tracked):
        return group.priority
    return max(0, group.priority - group.track_decrement)


def _elect(members: list[HsrpMember]) -> tuple[HsrpMember, ...]:
    first = max(members, key=lambda m: (m.group.priority, m.address))
    challengers = [m for m in members if m.group.preempt and m.priority > first.priority]
    active = max(challengers, key=lambda m: (m.priority, m.address), default=first)
    rest = sorted((m for m in members if m is not active),
                  key=lambda m: (m.priority, m.address), reverse=True)
    marked = HsrpMember(active.device, active.interface, active.group, active.address,
                        active.priority, active=True)
    return (marked, *rest)


def virtual_owners(states: list[HsrpState]) -> dict[IPv4Address, list[tuple[Device, Interface]]]:
    """Virtual address → the interface that answers for it."""
    owners: dict[IPv4Address, list[tuple[Device, Interface]]] = defaultdict(list)
    for state in states:
        owners[state.virtual_ip].append((state.active.device, state.active.interface))
    return owners


def active_addresses(states: list[HsrpState]) -> dict[uuid.UUID, set[IPv4Address]]:
    result: dict[uuid.UUID, set[IPv4Address]] = defaultdict(set)
    for state in states:
        result[state.active.device.id].add(state.virtual_ip)
    return result
