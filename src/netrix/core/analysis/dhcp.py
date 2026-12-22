"""Simulated DHCP: which address every DHCP client would get.

:func:`simulate` returns a :class:`Network` whose project has the leases filled in, so routing,
ping and validation treat DHCP clients like any other host. The stored project never changes.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface

from netrix.core.analysis.acl import Packet, filter_packet
from netrix.core.analysis.routing import Network
from netrix.core.config.generator import natural_key
from netrix.core.model import Device, Interface, Project
from netrix.core.model.device import HostConfig, RouterConfig, SwitchConfig
from netrix.core.model.services import DhcpConfig, DhcpPool, Protocol

DISCOVER = Packet(IPv4Address("0.0.0.0"), IPv4Address("255.255.255.255"), Protocol.UDP,
                  port=67, source_port=68)


@dataclass(frozen=True, slots=True)
class Lease:
    """The outcome for one client. ``status``: ok, no_server, no_pool, exhausted, blocked,
    relay_unreachable or not_connected."""

    client: uuid.UUID
    interface: str
    status: str
    address: IPv4Interface | None = None
    server: uuid.UUID | None = None
    pool: DhcpPool | None = None
    relay: uuid.UUID | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def dhcp_of(device: Device) -> DhcpConfig | None:
    if isinstance(device.config, RouterConfig | SwitchConfig) and device.config.dhcp.pools:
        return device.config.dhcp
    return None


def is_client(device: Device) -> bool:
    return isinstance(device.config, HostConfig) and device.config.dhcp


def simulate(project: Project) -> Network:
    """The network as it behaves once every DHCP client has asked for an address."""
    clients = sorted((d for d in project.devices.values() if is_client(d)),
                     key=lambda d: natural_key(d.hostname))
    if not clients:
        return Network(project)
    bare = _with_leases(project, clients, {})
    network = Network(bare)
    allocator = _Allocator(network)
    leases = {client.id: allocator.lease(bare.devices[client.id]) for client in clients}
    result = Network(_with_leases(project, clients, leases), network.segments)
    result.leases = leases
    return result


def _with_leases(project: Project, clients: list[Device], leases: dict[uuid.UUID, Lease]
                 ) -> Project:
    devices = dict(project.devices)
    for client in clients:
        lease = leases.get(client.id)
        interfaces = {
            name: iface.model_copy(update={
                "ipv4": lease.address if lease is not None and name == lease.interface else None})
            for name, iface in client.interfaces.items()}
        pool = lease.pool if lease is not None else None
        config = client.config.model_copy(update={
            "default_gateway": pool.default_router if pool else None,
            "dns_server": pool.dns_server if pool else None})
        devices[client.id] = client.model_copy(update={"interfaces": interfaces,
                                                       "config": config})
    return project.model_copy(update={"devices": devices})


class _Allocator:
    def __init__(self, network: Network) -> None:
        self.network = network
        self.project = network.project
        self.used = {i.ipv4.ip for d in self.project.devices.values()
                     for i in d.interfaces.values() if i.ipv4 is not None}
        self.used |= {g.virtual_ip for d in self.project.devices.values()
                      for i in d.interfaces.values() for g in i.hsrp}

    def _on_segment(self, client: Device, port: str) -> Iterator[tuple[Device, Interface,
                                                                        IPv4Interface]]:
        segment = self.network.segments.segment(client.id, port)
        devices = sorted(self.project.devices.values(), key=lambda d: natural_key(d.hostname))
        for device in devices:
            if device.id == client.id:
                continue
            for iface, address in self.network.addressed(device):
                if self.network.segments.segment(device.id, iface.name) == segment:
                    yield device, iface, address

    def lease(self, client: Device) -> Lease:
        port = next((i.name for i in client.interfaces.values()
                     if self.network.is_up(client, i)), None)
        if port is None:
            first = next(iter(client.interfaces), "")
            return Lease(client.id, first, "not_connected")
        problem = "no_server"
        for device, iface, address in self._on_segment(client, port):
            dhcp = dhcp_of(device)
            if dhcp is None and not iface.helper_addresses:
                continue
            if filter_packet(device, iface.name, "in", DISCOVER) is not None:
                problem = "blocked"
                continue
            if dhcp is not None:
                result = self._offer(client, port, device, address)
                if result.ok:
                    return result
                problem = result.status
            for helper in iface.helper_addresses:
                result = self._relay(client, port, device, address, helper)
                if result.ok:
                    return result
                problem = result.status
        return Lease(client.id, port, problem)

    def _relay(self, client: Device, port: str, relay: Device, giaddr: IPv4Interface,
               helper: IPv4Address) -> Lease:
        """``ip helper-address``: the router forwards the request with its own address."""
        result = self.network.ping(relay, helper, Protocol.UDP, 67)
        server = self.project.devices.get(result.there.end) if result.there.end else None
        if not result.ok or server is None:
            return Lease(client.id, port, "relay_unreachable", relay=relay.id)
        if dhcp_of(server) is None:
            return Lease(client.id, port, "no_server", relay=relay.id)
        return self._offer(client, port, server, giaddr, relay.id)

    def _offer(self, client: Device, port: str, server: Device, gateway: IPv4Interface,
               relay: uuid.UUID | None = None) -> Lease:
        dhcp = dhcp_of(server)
        assert dhcp is not None  # callers checked
        pool = next((p for p in dhcp.pools if gateway.ip in p.network), None)
        if pool is None:
            return Lease(client.id, port, "no_pool", server=server.id, relay=relay)
        address = self._free(pool, dhcp)
        if address is None:
            return Lease(client.id, port, "exhausted", server=server.id, pool=pool, relay=relay)
        self.used.add(address)
        return Lease(client.id, port, "ok",
                     IPv4Interface(f"{address}/{pool.network.prefixlen}"),
                     server.id, pool, relay)

    def _free(self, pool: DhcpPool, dhcp: DhcpConfig) -> IPv4Address | None:
        """First free address. Excluded ranges are skipped whole, so big pools stay fast."""
        candidate = int(pool.network.network_address) + 1
        last = int(pool.network.broadcast_address) - 1
        while candidate <= last:
            address = IPv4Address(candidate)
            blocking = [r for r in dhcp.excluded if address in r]
            if blocking:
                candidate = max(int(r.last) for r in blocking) + 1
            elif address in self.used:
                candidate += 1
            else:
                return address
        return None
