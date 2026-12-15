"""Layer-2 segments (broadcast domains) across switches, VLANs, trunks and sub-interfaces.

Every layer-3 interface (host NIC, router port or sub-interface, SVI) is placed in a segment.
Two interfaces in the same segment can reach each other without a router. The model follows
IOS defaults: DTP between switches (Netrix's ``_TRUNK_PAIRS``), routers and hosts never
negotiate, a shut port carries nothing, and untagged frames on a trunk join the native VLAN of
each end (so a native VLAN mismatch merges two VLANs, as it does on real switches).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from netrix.core.model import Device, Interface, Project
from netrix.core.model.interface import InterfaceKind

Key = tuple[str, uuid.UUID, object]

TRUNK_PAIRS = frozenset({
    ("trunk", "trunk"), ("trunk", "dynamic_auto"), ("trunk", "dynamic_desirable"),
    ("dynamic_desirable", "dynamic_auto"), ("dynamic_desirable", "dynamic_desirable"),
})


def forms_trunk(mode_a: str, mode_b: str) -> bool:
    return (mode_a, mode_b) in TRUNK_PAIRS or (mode_b, mode_a) in TRUNK_PAIRS


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[Key, Key] = {}

    def find(self, key: Key) -> Key:
        self.parent.setdefault(key, key)
        root = key
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[key] != root:
            self.parent[key], key = root, self.parent[key]
        return root

    def union(self, a: Key, b: Key) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


@dataclass(frozen=True, slots=True)
class _Side:
    """How one end of a link attaches: untagged key and, for trunks, tagged keys per VLAN."""

    untagged: Key | None
    tagged: dict[int, Key]


def _l3(device: Device, iface: Interface) -> Key:
    return ("if", device.id, iface.name)


def _vlan(device: Device, vlan: int) -> Key:
    return ("sw", device.id, vlan)


class Segments:
    """Union-find over interfaces and per-switch VLANs. Build once per analysis."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self._uf = _UnionFind()
        self._has_switch: set[Key] = set()
        self._universe = self._vlan_universe()
        for link in project.links.values():
            self._link(link.a.device_id, link.a.interface, link.b.device_id, link.b.interface)
        for device in project.devices.values():
            for iface in device.interfaces.values():
                if iface.kind is InterfaceKind.SVI and iface.admin_up:
                    number = iface.name.removeprefix("Vlan")
                    if number.isdigit():
                        self._uf.union(_l3(device, iface), _vlan(device, int(number)))
        for key in list(self._uf.parent):
            if key[0] == "sw":
                self._has_switch.add(self._uf.find(key))

    def _vlan_universe(self) -> set[int]:
        vlans = set(self.project.vlans) | {1}
        for device in self.project.devices.values():
            for iface in device.interfaces.values():
                if iface.switchport is not None:
                    vlans |= {iface.switchport.access_vlan, iface.switchport.native_vlan}
                    vlans |= set(iface.switchport.allowed_vlans or ())
                if iface.dot1q_vlan is not None:
                    vlans.add(iface.dot1q_vlan)
                if iface.kind is InterfaceKind.SVI and iface.name[4:].isdigit():
                    vlans.add(int(iface.name[4:]))
        return vlans

    def _side(self, device: Device, iface: Interface, peer: Interface) -> _Side:
        sp = iface.switchport
        if sp is None:
            tagged = {i.dot1q_vlan: _l3(device, i) for i in device.interfaces.values()
                      if i.parent == iface.name and i.dot1q_vlan is not None and i.admin_up}
            return _Side(_l3(device, iface), tagged)
        if peer.switchport is None:
            trunk = sp.mode == "trunk"  # routers and hosts never negotiate (no DTP)
        else:
            trunk = forms_trunk(sp.mode, peer.switchport.mode)
        if trunk:
            allowed = set(sp.allowed_vlans) if sp.allowed_vlans is not None else self._universe
            return _Side(_vlan(device, sp.native_vlan),
                         {v: _vlan(device, v) for v in allowed & self._universe})
        return _Side(_vlan(device, sp.access_vlan), {})

    def _link(self, a_id: uuid.UUID, a_name: str, b_id: uuid.UUID, b_name: str) -> None:
        a, b = self.project.devices.get(a_id), self.project.devices.get(b_id)
        if a is None or b is None:
            return
        ai, bi = a.interfaces.get(a_name), b.interfaces.get(b_name)
        if ai is None or bi is None or not (ai.admin_up and bi.admin_up):
            return
        sa, sb = self._side(a, ai, bi), self._side(b, bi, ai)
        if sa.untagged is not None and sb.untagged is not None:
            self._uf.union(sa.untagged, sb.untagged)
        for vlan in sa.tagged.keys() & sb.tagged.keys():
            self._uf.union(sa.tagged[vlan], sb.tagged[vlan])

    def segment(self, device_id: uuid.UUID, interface: str) -> Key:
        return self._uf.find(("if", device_id, interface))

    def switched(self, segment: Key) -> bool:
        """True if the segment runs through at least one switch VLAN."""
        return segment in self._has_switch
