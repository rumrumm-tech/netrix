"""Validation rules. Each rule reads the project and yields findings; none of them change it.

Rules only judge what the model states. Anything that depends on software behaviour the
library cannot vouch for is reported as a warning or note, never as an error.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from functools import cached_property
from ipaddress import IPv4Address, IPv4Interface

from netrix.core.analysis.cabling import CablingError, recommend_cable
from netrix.core.analysis.l2 import Segments, forms_trunk
from netrix.core.analysis.routing import Network, ospf_of, routes_ip
from netrix.core.library import DeviceRegistry
from netrix.core.library.schema import Category
from netrix.core.model import Device, Interface, Link, Project
from netrix.core.model.device import HostConfig, RouterConfig, SwitchConfig
from netrix.core.model.interface import InterfaceKind
from netrix.core.validation.findings import Finding, Severity

E, W, I = Severity.ERROR, Severity.WARNING, Severity.INFO  # noqa: E741


@dataclass(frozen=True)
class Ctx:
    project: Project
    registry: DeviceRegistry

    @cached_property
    def segments(self) -> Segments:
        return Segments(self.project)

    @cached_property
    def network(self) -> Network:
        return Network(self.project, self.segments)

    def category(self, device: Device) -> Category | None:
        if device.model_ref not in self.registry:
            return None
        return self.registry.get(device.model_ref).category

    def peer(self, link: Link, device_id: uuid.UUID) -> tuple[Device, Interface] | None:
        end = link.b if link.a.device_id == device_id else link.a
        device = self.project.devices.get(end.device_id)
        if device is None or end.interface not in device.interfaces:
            return None
        return device, device.interfaces[end.interface]

    def ends(self, link: Link) -> tuple[tuple[Device, Interface], tuple[Device, Interface]] | None:
        out = []
        for end in link.endpoints():
            device = self.project.devices.get(end.device_id)
            if device is None or end.interface not in device.interfaces:
                return None
            out.append((device, device.interfaces[end.interface]))
        return out[0], out[1]


Rule = Callable[[Ctx], Iterable[Finding]]


def _addresses(project: Project) -> Iterator[tuple[Device, Interface, IPv4Interface]]:
    for device in project.devices.values():
        for iface in device.interfaces.values():
            if iface.ipv4 is not None:
                yield device, iface, iface.ipv4


def _f(code: str, severity: Severity, device: Device | None = None,
       iface: Interface | None = None, **params: object) -> Finding:
    values = {k: str(v) for k, v in params.items()}
    if device is not None:
        values.setdefault("hostname", device.hostname)
    if iface is not None:
        values.setdefault("interface", iface.name)
    return Finding(code, severity, device.id if device else None,
                   iface.name if iface else None, values)


def duplicate_ip(ctx: Ctx) -> Iterator[Finding]:
    """The same IPv4 address on two interfaces."""
    owners: dict[IPv4Address, list[tuple[Device, Interface]]] = defaultdict(list)
    for device, iface, address in _addresses(ctx.project):
        owners[address.ip].append((device, iface))
    for ip, users in owners.items():
        if len(users) < 2:
            continue
        for device, iface in users:
            others = ", ".join(f"{d.hostname} {i.name}" for d, i in users
                               if (d.id, i.name) != (device.id, iface.name))
            yield _f("duplicate_ip", E, device, iface, address=ip, others=others)


def overlapping_subnets(ctx: Ctx) -> Iterator[Finding]:
    """Two interfaces of one device in overlapping networks (IOS refuses the second one)."""
    for device in ctx.project.devices.values():
        nets = [(i, i.ipv4) for i in device.interfaces.values() if i.ipv4 is not None]
        nets.sort(key=lambda pair: pair[0].name)
        for index, (iface, address) in enumerate(nets):
            for other, other_address in nets[:index]:
                if address.network.overlaps(other_address.network):
                    yield _f("overlapping_subnets", E, device, iface,
                             network=address.network, other=other.name,
                             other_network=other_address.network)


def link_subnet_mismatch(ctx: Ctx) -> Iterator[Finding]:
    """Both ends of a routed link have addresses, but in different networks."""
    for link in ctx.project.links.values():
        ends = ctx.ends(link)
        if ends is None:
            continue
        (a, ai), (b, bi) = ends
        if ai.ipv4 is None or bi.ipv4 is None:
            continue
        if ai.ipv4.network != bi.ipv4.network:
            finding = _f("link_subnet_mismatch", E, a, ai, address=ai.ipv4, peer=b.hostname,
                         peer_interface=bi.name, peer_address=bi.ipv4)
            yield Finding(finding.code, finding.severity, finding.device_id, finding.interface,
                          finding.params, related=(b.id,), link_id=link.id)


def _gateway_of(device: Device) -> IPv4Address | None:
    if isinstance(device.config, HostConfig | SwitchConfig):
        return device.config.default_gateway
    return None


def gateway_checks(ctx: Ctx) -> Iterator[Finding]:
    """Default gateway: set when needed, inside the device's network, owned by some interface."""
    owners = {address.ip: (d, i) for d, i, address in _addresses(ctx.project)}
    for device in ctx.project.devices.values():
        gateway = _gateway_of(device)
        own = [i.ipv4 for i in device.interfaces.values() if i.ipv4 is not None]
        if gateway is None:
            if isinstance(device.config, HostConfig) and own:
                yield _f("gateway_missing", W, device)
            continue
        if isinstance(device.config, SwitchConfig) and device.config.ip_routing:
            continue
        if own and not any(gateway in address.network for address in own):
            yield _f("gateway_outside_subnet", E, device, gateway=gateway,
                     networks=", ".join(str(a.network) for a in own))
        elif gateway in {a.ip for a in own}:
            yield _f("gateway_is_self", E, device, gateway=gateway)
        elif gateway not in owners:
            yield _f("gateway_unknown", W, device, gateway=gateway)
        else:
            owner, owner_iface = owners[gateway]
            if ctx.category(owner) not in {Category.ROUTER, Category.SWITCH}:
                yield _f("gateway_not_router", W, device, gateway=gateway,
                         owner=owner.hostname)
            elif not owner_iface.admin_up:
                yield _f("gateway_interface_down", W, device, gateway=gateway,
                         owner=owner.hostname, owner_interface=owner_iface.name)
            elif isinstance(owner.config, SwitchConfig) and not owner.config.ip_routing:
                yield _f("gateway_switch_no_routing", W, device, gateway=gateway,
                         owner=owner.hostname)
            elif not _same_segment(ctx, device, owner, owner_iface, gateway):
                yield _f("gateway_unreachable", W, device, gateway=gateway,
                         owner=owner.hostname, owner_interface=owner_iface.name)


def _same_segment(ctx: Ctx, device: Device, owner: Device, owner_iface: Interface,
                  gateway: IPv4Address) -> bool:
    target = ctx.segments.segment(owner.id, owner_iface.name)
    return any(ctx.segments.segment(device.id, i.name) == target
               for i in device.interfaces.values()
               if i.ipv4 is not None and gateway in i.ipv4.network)


def host_without_address(ctx: Ctx) -> Iterator[Finding]:
    for device in ctx.project.devices.values():
        if not isinstance(device.config, HostConfig):
            continue
        for iface in device.interfaces.values():
            if iface.ipv4 is None and ctx.project.link_at(device.id, iface.name) is not None:
                yield _f("host_without_address", W, device, iface)


def router_link_checks(ctx: Ctx) -> Iterator[Finding]:
    """Router ports on a cable should be enabled and addressed (or carry sub-interfaces)."""
    for device in ctx.project.devices.values():
        if not isinstance(device.config, RouterConfig):
            continue
        children = {i.parent for i in device.interfaces.values()
                    if i.kind is InterfaceKind.SUBINTERFACE}
        for iface in device.interfaces.values():
            if ctx.project.link_at(device.id, iface.name) is None:
                continue
            if not iface.admin_up:
                yield _f("interface_shutdown", W, device, iface)
            elif iface.ipv4 is None and iface.name not in children:
                yield _f("router_port_without_address", I, device, iface)


def cable_type(ctx: Ctx) -> Iterator[Finding]:
    """The cable stored on a link differs from what the port types need."""
    for link in ctx.project.links.values():
        ends = ctx.ends(link)
        if ends is None:
            continue
        (a, ai), (b, bi) = ends
        try:
            wanted = recommend_cable(ctx.registry, a, ai, b, bi).cable
        except (CablingError, KeyError):
            continue
        if wanted is not link.cable:
            finding = _f("wrong_cable", W, a, ai, peer=b.hostname, peer_interface=bi.name,
                         cable=link.cable.value, wanted=wanted.value)
            yield Finding(finding.code, finding.severity, finding.device_id, finding.interface,
                          finding.params, related=(b.id,), link_id=link.id)


def vlan_checks(ctx: Ctx) -> Iterator[Finding]:
    """Access VLANs must exist in the project's VLAN list (VLAN 1 always exists)."""
    known = set(ctx.project.vlans) | {1}
    for device in ctx.project.devices.values():
        for iface in device.interfaces.values():
            sp = iface.switchport
            if sp is None:
                continue
            if sp.mode == "access" and sp.access_vlan not in known:
                yield _f("vlan_undefined", W, device, iface, vlan=sp.access_vlan)
            if sp.mode == "trunk" and sp.allowed_vlans is not None:
                missing = [v for v in sp.allowed_vlans if v not in known]
                if missing:
                    yield _f("trunk_vlan_undefined", I, device, iface,
                             vlans=", ".join(map(str, missing)))


def switch_link_checks(ctx: Ctx) -> Iterator[Finding]:
    """Switch-to-switch links: trunk negotiation and native VLAN agreement."""
    for link in ctx.project.links.values():
        ends = ctx.ends(link)
        if ends is None:
            continue
        (a, ai), (b, bi) = ends
        if ai.switchport is None or bi.switchport is None:
            continue
        modes = (ai.switchport.mode, bi.switchport.mode)
        trunk = forms_trunk(*modes)
        if "access" in modes and "trunk" in modes:
            code, sev = "trunk_access_mismatch", E
        elif modes == ("dynamic_auto", "dynamic_auto"):
            code, sev = "trunk_not_negotiated", I
        elif trunk and ai.switchport.native_vlan != bi.switchport.native_vlan:
            code, sev = "native_vlan_mismatch", W
        elif modes == ("access", "access") and \
                ai.switchport.access_vlan != bi.switchport.access_vlan:
            code, sev = "access_vlan_mismatch", W
        else:
            continue
        finding = _f(code, sev, a, ai, peer=b.hostname, peer_interface=bi.name,
                     mode=modes[0], peer_mode=modes[1],
                     native=ai.switchport.native_vlan, peer_native=bi.switchport.native_vlan,
                     vlan=ai.switchport.access_vlan, peer_vlan=bi.switchport.access_vlan)
        yield Finding(finding.code, finding.severity, finding.device_id, finding.interface,
                      finding.params, related=(b.id,), link_id=link.id)


def subinterface_checks(ctx: Ctx) -> Iterator[Finding]:
    """Router-on-a-stick: VLAN defined, parent port enabled, switch side a trunk."""
    known = set(ctx.project.vlans) | {1}
    for device in ctx.project.devices.values():
        for iface in device.interfaces.values():
            if iface.kind is not InterfaceKind.SUBINTERFACE or iface.parent is None:
                continue
            parent = device.interfaces.get(iface.parent)
            if parent is None:
                continue
            if iface.dot1q_vlan is not None and iface.dot1q_vlan not in known:
                yield _f("subinterface_vlan_undefined", W, device, iface, vlan=iface.dot1q_vlan)
            if not parent.admin_up:
                yield _f("subinterface_parent_down", W, device, iface, parent=parent.name)
            link = ctx.project.link_at(device.id, parent.name)
            peer = ctx.peer(link, device.id) if link is not None else None
            if peer is None:
                continue
            peer_device, peer_iface = peer
            sp = peer_iface.switchport
            if sp is not None and sp.mode != "trunk":
                yield _f("router_on_stick_needs_trunk", W, device, iface,
                         peer=peer_device.hostname, peer_interface=peer_iface.name)
            elif sp is not None and sp.allowed_vlans is not None and \
                    iface.dot1q_vlan not in sp.allowed_vlans:
                yield _f("trunk_blocks_vlan", W, device, iface, vlan=iface.dot1q_vlan,
                         peer=peer_device.hostname, peer_interface=peer_iface.name)


def svi_checks(ctx: Ctx) -> Iterator[Finding]:
    known = set(ctx.project.vlans) | {1}
    for device in ctx.project.devices.values():
        for iface in device.interfaces.values():
            if iface.kind is not InterfaceKind.SVI:
                continue
            number = iface.name.removeprefix("Vlan")
            if number.isdigit() and int(number) not in known:
                yield _f("svi_vlan_undefined", W, device, iface, vlan=number)
            if iface.ipv4 is not None and not iface.admin_up:
                yield _f("svi_shutdown", W, device, iface)


def segment_subnets(ctx: Ctx) -> Iterator[Finding]:
    """Addresses in one switched segment (VLAN) should share one network."""
    groups: dict[object, list[tuple[Device, Interface, IPv4Interface]]] = defaultdict(list)
    for device, iface, address in _addresses(ctx.project):
        segment = ctx.segments.segment(device.id, iface.name)
        if ctx.segments.switched(segment):
            groups[segment].append((device, iface, address))
    for members in groups.values():
        counts: dict[object, int] = defaultdict(int)
        for _d, _i, address in members:
            counts[address.network] += 1
        if len(counts) < 2:
            continue
        main = max(counts, key=lambda net: (counts[net], str(net)))
        for device, iface, address in members:
            if address.network != main:
                yield _f("segment_subnet_mismatch", W, device, iface,
                         network=address.network, expected=main)


def static_route_checks(ctx: Ctx) -> Iterator[Finding]:
    for device in ctx.project.devices.values():
        if not isinstance(device.config, RouterConfig | SwitchConfig):
            continue
        if device.config.static_routes and not routes_ip(device):
            yield _f("static_routes_ignored", W, device)
            continue
        networks = [i.ipv4.network for i in device.interfaces.values() if i.ipv4 is not None]
        for route in device.config.static_routes:
            if route.next_hop is not None and not any(route.next_hop in n for n in networks):
                yield _f("static_next_hop_unreachable", W, device,
                         network=route.network, next_hop=route.next_hop)


def _router_id(ctx: Ctx, device: Device) -> IPv4Address | None:
    ospf = ospf_of(device)
    if ospf is None:
        return None
    if ospf.router_id is not None:
        return ospf.router_id
    addressed = ctx.network.addressed(device)
    loopbacks = [a.ip for i, a in addressed if i.kind is InterfaceKind.LOOPBACK]
    candidates = loopbacks or [a.ip for _i, a in addressed]
    return max(candidates) if candidates else None


def ospf_checks(ctx: Ctx) -> Iterator[Finding]:
    network = ctx.network
    routers = [d for d in ctx.project.devices.values() if ospf_of(d) is not None]
    neighbours = network.ospf_neighbors()
    ids: dict[IPv4Address, list[Device]] = defaultdict(list)
    for device in routers:
        ospf = ospf_of(device)
        assert ospf is not None
        addresses = [i.ipv4 for i in device.interfaces.values() if i.ipv4 is not None]
        for statement in ospf.networks:
            if not any(a.ip in statement.network for a in addresses):
                yield _f("ospf_network_unused", I, device, network=statement.network,
                         area=statement.area)
        router_id = _router_id(ctx, device)
        if router_id is not None:
            ids[router_id].append(device)
        if len(routers) > 1 and network.ospf_interfaces(device) and not neighbours.get(device.id):
            yield _f("ospf_no_neighbors", W, device)
    for router_id, owners in ids.items():
        if len(owners) > 1:
            for device in owners:
                yield _f("ospf_router_id_duplicate", E, device, router_id=router_id,
                         others=", ".join(d.hostname for d in owners if d.id != device.id))
    enabled = [(d, i, a, area) for d in routers for i, a, area in network.ospf_interfaces(d)]
    for index, (a, ai, aa, area_a) in enumerate(enabled):
        for b, bi, ba, area_b in enabled[index + 1:]:
            if a.id != b.id and aa.network == ba.network and area_a != area_b and \
                    ctx.segments.segment(a.id, ai.name) == ctx.segments.segment(b.id, bi.name):
                yield _f("ospf_area_mismatch", E, a, ai, area=area_a, peer=b.hostname,
                         peer_interface=bi.name, peer_area=area_b)


def isolated_devices(ctx: Ctx) -> Iterator[Finding]:
    if len(ctx.project.devices) < 2:
        return
    connected = {end.device_id for link in ctx.project.links.values() for end in link.endpoints()}
    for device in ctx.project.devices.values():
        if device.id not in connected:
            yield _f("device_isolated", I, device)


RULES: tuple[Rule, ...] = (
    duplicate_ip, overlapping_subnets, link_subnet_mismatch, gateway_checks,
    host_without_address, router_link_checks, cable_type, vlan_checks, switch_link_checks,
    subinterface_checks, svi_checks, segment_subnets, static_route_checks, ospf_checks,
    isolated_devices,
)
