"""Routing simulation: interface state, routing tables (connected, static, OSPF) and traces.

This is a teaching-grade model of IOS behaviour, not an emulator. It assumes converged
protocols, ignores timers, authentication and MTU, and treats a multi-area OSPF domain as one
link-state database (inter-area routes are marked ``O IA``). Every simplification errs towards
"reachable", and the GUI says so next to results.
"""

from __future__ import annotations

import heapq
import uuid
from collections import defaultdict
from dataclasses import dataclass, field, replace
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from typing import TYPE_CHECKING

from netrix.core.analysis import hsrp, nat
from netrix.core.analysis.acl import AclDrop, Packet, filter_packet
from netrix.core.analysis.l2 import Segments
from netrix.core.model import Device, Interface, Project
from netrix.core.model.device import HostConfig, OspfConfig, RouterConfig, SwitchConfig
from netrix.core.model.interface import InterfaceKind, Medium
from netrix.core.model.services import Protocol

if TYPE_CHECKING:
    from netrix.core.analysis.dhcp import Lease

DEFAULT = IPv4Network("0.0.0.0/0")
OSPF_REFERENCE_MBPS = 100
SERIAL_MBPS = 1.544
MAX_HOPS = 30
CLIENT_PORT = 49152  # source port of simulated TCP and UDP connections


class Source(StrEnum):
    CONNECTED = "C"
    LOCAL = "L"
    STATIC = "S"
    OSPF = "O"
    OSPF_INTER_AREA = "O IA"
    OSPF_EXTERNAL = "O*E2"
    GATEWAY = "S*"


DISTANCE = {Source.CONNECTED: 0, Source.LOCAL: 0, Source.STATIC: 1, Source.GATEWAY: 1,
            Source.OSPF: 110, Source.OSPF_INTER_AREA: 110, Source.OSPF_EXTERNAL: 110}


@dataclass(frozen=True, slots=True)
class Route:
    network: IPv4Network
    source: Source
    interface: str | None = None
    next_hop: IPv4Address | None = None
    distance: int = 0
    metric: int = 0


@dataclass(slots=True)
class RoutingTable:
    device_id: uuid.UUID
    routes: list[Route] = field(default_factory=list)

    def add(self, route: Route) -> None:
        """Keep the best route per prefix (lowest distance, then metric); ties are ECMP-dropped."""
        for index, existing in enumerate(self.routes):
            if existing.network == route.network and existing.source is not Source.LOCAL \
                    and route.source is not Source.LOCAL:
                if (route.distance, route.metric) < (existing.distance, existing.metric):
                    self.routes[index] = route
                return
        self.routes.append(route)

    def lookup(self, address: IPv4Address) -> Route | None:
        best: Route | None = None
        for route in self.routes:
            if address in route.network and (
                    best is None or route.network.prefixlen > best.network.prefixlen):
                best = route
        return best

    def sorted(self) -> list[Route]:
        return sorted(self.routes, key=lambda r: (int(r.network.network_address),
                                                  r.network.prefixlen, r.source != Source.LOCAL))


def routes_ip(device: Device) -> bool:
    """True if the device forwards packets between networks."""
    if isinstance(device.config, RouterConfig):
        return True
    return isinstance(device.config, SwitchConfig) and device.config.ip_routing


def ospf_of(device: Device) -> OspfConfig | None:
    if isinstance(device.config, RouterConfig | SwitchConfig) and routes_ip(device):
        return device.config.ospf
    return None


def interface_cost(device: Device, iface: Interface) -> int:
    """OSPF cost = reference bandwidth / interface bandwidth (IOS default reference 100 Mbps).

    Serial interfaces use the IOS default ``bandwidth 1544`` whatever the clock rate.
    """
    if iface.medium is Medium.SERIAL:
        return int(OSPF_REFERENCE_MBPS / SERIAL_MBPS)
    speed = iface.speed_mbps
    if iface.parent is not None and iface.parent in device.interfaces:
        speed = device.interfaces[iface.parent].speed_mbps
    return max(1, int(OSPF_REFERENCE_MBPS / (speed or OSPF_REFERENCE_MBPS)))


class Network:
    """Everything needed to answer routing questions about one project state."""

    def __init__(self, project: Project, segments: Segments | None = None) -> None:
        self.project = project
        self.segments = segments or Segments(project)
        self.leases: dict[uuid.UUID, Lease] = {}  # filled in by dhcp.simulate
        self._up = {(d.id, i.name): self._oper_up(d, i)
                    for d in project.devices.values() for i in d.interfaces.values()}
        self.owners: dict[IPv4Address, list[tuple[Device, Interface]]] = defaultdict(list)
        for device in project.devices.values():
            for iface in device.interfaces.values():
                if iface.ipv4 is not None and self.is_up(device, iface):
                    self.owners[iface.ipv4.ip].append((device, iface))
        self.hsrp = hsrp.hsrp_states(project, self.segments, self.is_up)
        for virtual_ip, routers in hsrp.virtual_owners(self.hsrp).items():
            self.owners[virtual_ip].extend(routers)
        self._virtual = hsrp.active_addresses(self.hsrp)
        self.tables: dict[uuid.UUID, RoutingTable] = {}
        for device in project.devices.values():
            self.tables[device.id] = self._base_table(device)
        self._add_static_routes()
        self._add_ospf_routes()

    # --- interface state -------------------------------------------------------------------

    def _oper_up(self, device: Device, iface: Interface) -> bool:
        if not iface.admin_up:
            return False
        if iface.kind is InterfaceKind.LOOPBACK:
            return True
        if iface.kind is InterfaceKind.SUBINTERFACE:
            parent = device.interfaces.get(iface.parent or "")
            return parent is not None and self._oper_up(device, parent)
        if iface.kind is InterfaceKind.SVI:
            return self._svi_up(device, iface)
        link = self.project.link_at(device.id, iface.name)
        if link is None:
            return False
        end = link.b if link.a.device_id == device.id else link.a
        peer = self.project.devices.get(end.device_id)
        peer_iface = peer.interfaces.get(end.interface) if peer else None
        return peer_iface is not None and peer_iface.admin_up

    def _svi_up(self, device: Device, iface: Interface) -> bool:
        number = iface.name.removeprefix("Vlan")
        if not number.isdigit():
            return False
        vlan = int(number)
        if vlan != 1 and vlan not in self.project.vlans:
            return False
        for port in device.interfaces.values():
            sp = port.switchport
            if sp is None or not port.admin_up or self.project.link_at(device.id, port.name) \
                    is None:
                continue
            if (sp.mode == "access" and sp.access_vlan == vlan) or sp.mode != "access":
                return True
        return False

    def is_up(self, device: Device, iface: Interface) -> bool:
        return self._up.get((device.id, iface.name), False)

    def addressed(self, device: Device) -> list[tuple[Interface, IPv4Interface]]:
        return [(i, i.ipv4) for i in device.interfaces.values()
                if i.ipv4 is not None and self.is_up(device, i)]

    # --- tables ----------------------------------------------------------------------------

    def _base_table(self, device: Device) -> RoutingTable:
        table = RoutingTable(device.id)
        for iface, address in self.addressed(device):
            table.add(Route(address.network, Source.CONNECTED, iface.name))
            if address.network.prefixlen < 32:
                table.add(Route(IPv4Network(f"{address.ip}/32"), Source.LOCAL, iface.name))
        gateway = None
        if isinstance(device.config, HostConfig) or (
                isinstance(device.config, SwitchConfig) and not device.config.ip_routing):
            gateway = device.config.default_gateway
        if gateway is not None:
            out = table.lookup(gateway)
            if out is not None and out.source is Source.CONNECTED:
                table.add(Route(DEFAULT, Source.GATEWAY, out.interface, gateway,
                                DISTANCE[Source.GATEWAY]))
        return table

    def _add_static_routes(self) -> None:
        for device in self.project.devices.values():
            if not routes_ip(device) or not isinstance(device.config,
                                                       RouterConfig | SwitchConfig):
                continue
            table = self.tables[device.id]
            for static in device.config.static_routes:
                out: str | None = None
                if static.exit_interface is not None:
                    iface = device.interfaces.get(static.exit_interface)
                    if iface is None or not self.is_up(device, iface):
                        continue
                    out = iface.name
                if static.next_hop is not None:
                    via = table.lookup(static.next_hop)
                    if via is None or via.source is not Source.CONNECTED:
                        continue
                    out = out or via.interface
                table.add(Route(static.network, Source.STATIC, out, static.next_hop,
                                static.distance))

    # --- OSPF ------------------------------------------------------------------------------

    def ospf_interfaces(self, device: Device) -> list[tuple[Interface, IPv4Interface, int]]:
        """(interface, address, area) for each up interface an OSPF network statement covers."""
        ospf = ospf_of(device)
        if ospf is None:
            return []
        found = []
        for iface, address in self.addressed(device):
            for statement in ospf.networks:
                if address.ip in statement.network:
                    found.append((iface, address, statement.area))
                    break
        return found

    def ospf_neighbors(self) -> dict[uuid.UUID, list[tuple[uuid.UUID, Interface, Interface,
                                                         int]]]:
        """Adjacencies: device → [(neighbour id, own interface, neighbour interface, cost)]."""
        enabled = []
        for device in self.project.devices.values():
            ospf = ospf_of(device)
            if ospf is None:
                continue
            for iface, address, area in self.ospf_interfaces(device):
                if iface.name not in ospf.passive_interfaces:
                    enabled.append((device, iface, address, area))
        by_segment: dict[object, list[tuple[Device, Interface, IPv4Interface, int]]] = \
            defaultdict(list)
        for entry in enabled:
            by_segment[self.segments.segment(entry[0].id, entry[1].name)].append(entry)
        graph: dict[uuid.UUID, list[tuple[uuid.UUID, Interface, Interface, int]]] = \
            defaultdict(list)
        for members in by_segment.values():
            for a, ai, aa, area_a in members:
                for b, bi, ba, area_b in members:
                    if a.id != b.id and aa.network == ba.network and area_a == area_b:
                        graph[a.id].append((b.id, ai, bi, interface_cost(a, ai)))
        return graph

    def _add_ospf_routes(self) -> None:
        graph = self.ospf_neighbors()
        devices = self.project.devices
        for device in devices.values():
            if ospf_of(device) is None:
                continue
            own_areas = {area for _i, _a, area in self.ospf_interfaces(device)}
            first_hop = self._dijkstra(device.id, graph)
            table = self.tables[device.id]
            for other_id, (cost, out_iface, via_iface) in first_hop.items():
                other = devices[other_id]
                for iface, address, area in self.ospf_interfaces(other):
                    metric = cost + interface_cost(other, iface)
                    source = Source.OSPF if area in own_areas else Source.OSPF_INTER_AREA
                    table.add(Route(address.network, source, out_iface.name,
                                    via_iface.ipv4.ip if via_iface.ipv4 else None,
                                    DISTANCE[source], metric))
                ospf = ospf_of(other)
                if ospf is not None and ospf.default_originate and any(
                        r.network == DEFAULT for r in self.tables[other_id].routes
                        if r.source is Source.STATIC):
                    table.add(Route(DEFAULT, Source.OSPF_EXTERNAL, out_iface.name,
                                    via_iface.ipv4.ip if via_iface.ipv4 else None,
                                    DISTANCE[Source.OSPF_EXTERNAL], 1))

    @staticmethod
    def _dijkstra(start: uuid.UUID, graph: dict[uuid.UUID, list[tuple[uuid.UUID, Interface,
                                                                       Interface, int]]]
                  ) -> dict[uuid.UUID, tuple[int, Interface, Interface]]:
        """Shortest path cost and the first hop (own interface, neighbour interface)."""
        best: dict[uuid.UUID, tuple[int, Interface, Interface]] = {}
        heap: list[tuple[int, str, uuid.UUID, Interface | None, Interface | None]] = [
            (0, str(start), start, None, None)]
        seen: set[uuid.UUID] = set()
        while heap:
            cost, _key, node, out_iface, via_iface = heapq.heappop(heap)
            if node in seen:
                continue
            seen.add(node)
            if node != start and out_iface is not None and via_iface is not None:
                best[node] = (cost, out_iface, via_iface)
            for neighbour, own, theirs, edge in graph.get(node, []):
                if neighbour not in seen:
                    hop = (own, theirs) if node == start else (out_iface, via_iface)
                    heapq.heappush(heap, (cost + edge, str(neighbour), neighbour, *hop))
        return best

    # --- forwarding ------------------------------------------------------------------------

    def owner_in_segment(self, address: IPv4Address, device: Device, iface_name: str
                         ) -> tuple[Device, Interface] | None:
        segment = self.segments.segment(device.id, iface_name)
        for owner, iface in self.owners.get(address, []):
            if self.segments.segment(owner.id, iface.name) == segment:
                return owner, iface
        return None

    def _proxy_router(self, device: Device, iface_name: str, destination: IPv4Address
                      ) -> tuple[Device, Interface] | None:
        """A route that names only an exit interface: the router on the other side takes the
        packet (point-to-point serial, or proxy ARP on Ethernet) if it has a route onwards."""
        segment = self.segments.segment(device.id, iface_name)
        for other in self.project.devices.values():
            if other.id == device.id or not routes_ip(other):
                continue
            for iface, _address in self.addressed(other):
                if self.segments.segment(other.id, iface.name) == segment and \
                        self.tables[other.id].lookup(destination) is not None:
                    return other, iface
        return None

    def source_address(self, device: Device, destination: IPv4Address) -> IPv4Address | None:
        route = self.tables[device.id].lookup(destination)
        if route is None or route.interface is None:
            return None
        iface = device.interfaces.get(route.interface)
        return iface.ipv4.ip if iface is not None and iface.ipv4 is not None else None

    def _nat_owner(self, address: IPv4Address, device: Device, iface_name: str
                   ) -> tuple[Device, Interface] | None:
        """A NAT router on the segment that answers ARP for a translated address."""
        segment = self.segments.segment(device.id, iface_name)
        for other in self.project.devices.values():
            if other.id == device.id or nat.nat_of(other) is None:
                continue
            for iface, _address in self.addressed(other):
                if self.segments.segment(other.id, iface.name) == segment and \
                        nat.answers_for(other, iface.name, address):
                    return other, iface
        return None

    def _is_local(self, device: Device, address: IPv4Address) -> bool:
        return address in self._virtual.get(device.id, ()) or \
            any(a.ip == address for _i, a in self.addressed(device))

    def _next(self, device: Device, route: Route, interface: str, destination: IPv4Address
              ) -> tuple[Device, Interface] | None:
        target = route.next_hop or destination
        found = self.owner_in_segment(target, device, interface) \
            or self._nat_owner(target, device, interface)
        if found is None and route.next_hop is None and route.source is not Source.CONNECTED:
            found = self._proxy_router(device, interface, destination)
        return found

    def trace(  # noqa: PLR0911 - one exit per outcome
            self, source: Device, destination: IPv4Address, packet: Packet | None = None,
            session: nat.NatSession | None = None) -> Trace:
        """Follow one packet hop by hop. IOS order: ACL in, NAT (outside → inside), routing,
        NAT (inside → outside), ACL out. A router does not filter packets it creates itself."""
        if packet is None:
            own = self.source_address(source, destination) or IPv4Address(0)
            packet = Packet(own, destination, icmp_type="echo")
        state: Packet = packet
        session = session if session is not None else nat.NatSession()
        hops: list[Hop] = []
        current, inbound = source, None
        visited: set[uuid.UUID] = set()

        def stop(status: str, drop: AclDrop | None = None) -> Trace:
            return Trace(hops, status, current.id, state, drop)

        for _ in range(MAX_HOPS):
            before = state
            if inbound is not None:
                drop = filter_packet(current, inbound, "in", state)
                if drop is not None:
                    return stop("acl_denied", drop)
                state = nat.translate_destination(current, inbound, state, session)
            if self._is_local(current, state.destination):
                return stop("delivered")
            if current.id in visited:
                return stop("loop")
            visited.add(current.id)
            if hops and not routes_ip(current):
                return stop("not_a_router")
            route = self.tables[current.id].lookup(state.destination)
            if route is None or route.interface is None:
                return stop("no_route")
            if inbound is not None:
                state = nat.translate_source(current, inbound, route.interface, state, session)
                drop = filter_packet(current, route.interface, "out", state)
                if drop is not None:
                    return stop("acl_denied", drop)
            found = self._next(current, route, route.interface, state.destination)
            target = route.next_hop or state.destination
            hops.append(Hop(current.id, route.interface, route.source, target,
                            found[0].id if found else None,
                            found[1].name if found else None, _translation(before, state)))
            if found is None:
                return stop("host_unreachable" if target == state.destination
                            else "next_hop_unreachable")
            current, inbound = found[0], found[1].name
        return stop("ttl_exceeded")

    def ping(self, source: Device, destination: IPv4Address,
             protocol: Protocol = Protocol.ICMP, port: int | None = None) -> Ping:
        """Send one packet and its reply. TCP and UDP test one destination port instead."""
        src_ip = self.source_address(source, destination)
        client = CLIENT_PORT if port is not None else None
        icmp = protocol is Protocol.ICMP
        request = Packet(src_ip or IPv4Address(0), destination, protocol, port, client,
                         "echo" if icmp else None)
        session = nat.NatSession()
        there = self.trace(source, destination, request, session)
        if not there.ok or there.end is None or src_ip is None or there.packet is None:
            return Ping(there, None)
        seen = there.packet
        reply = Packet(seen.destination, seen.source, protocol, client, port,
                       "echo-reply" if icmp else None, protocol is Protocol.TCP)
        back = self.trace(self.project.devices[there.end], reply.destination, reply, session)
        answer = back.packet
        if back.ok and answer is not None:
            if back.end != source.id:
                back = replace(back, status="misdelivered")
            elif answer.source != destination:
                back = replace(back, status="reply_translated")
        return Ping(there, back)


def _translation(before: Packet, after: Packet) -> tuple[IPv4Address, IPv4Address] | None:
    if before.source != after.source:
        return before.source, after.source
    if before.destination != after.destination:
        return before.destination, after.destination
    return None


@dataclass(frozen=True, slots=True)
class Hop:
    device_id: uuid.UUID
    interface: str
    source: Source
    next_hop: IPv4Address
    next_device: uuid.UUID | None
    next_interface: str | None = None
    translated: tuple[IPv4Address, IPv4Address] | None = None  # NAT: (before, after)


@dataclass(frozen=True, slots=True)
class Trace:
    hops: list[Hop]
    status: str
    end: uuid.UUID | None
    packet: Packet | None = None  # as it looked at the end, after any NAT
    drop: AclDrop | None = None

    @property
    def ok(self) -> bool:
        return self.status == "delivered"


@dataclass(frozen=True, slots=True)
class Ping:
    there: Trace
    back: Trace | None

    @property
    def ok(self) -> bool:
        return self.there.ok and self.back is not None and self.back.ok
