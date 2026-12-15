"""Deterministic sample projects for tests."""

from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from netrix.core.library import DeviceRegistry, create_device, install_module
from netrix.core.model import (
    CableType,
    Endpoint,
    HostConfig,
    Link,
    Point,
    Project,
    StaticRoute,
    Switchport,
    VlanDef,
)


def build_sample_project(registry: DeviceRegistry, seed: int = 1905) -> Project:
    """A 50-device campus: 2 routers (serial WAN), 8 switches, 40 hosts, VLANs 10/20/30."""
    rnd = random.Random(seed)

    def uid() -> uuid.UUID:
        return uuid.UUID(int=rnd.getrandbits(128), version=4)

    stamp = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    project = Project(id=uid(), name="Örnek kampüs", created_at=stamp, modified_at=stamp)
    project.vlans = {v: VlanDef(id=v, name=n) for v, n in
                     [(10, "OGRENCI"), (20, "PERSONEL"), (30, "SUNUCU")]}
    devices = {}
    links = {}

    def add(model: str, hostname: str, x: float, y: float):
        device = create_device(registry.get(model), hostname, Point(x=x, y=y))
        device = device.model_copy(update={"id": uid()})
        devices[device.id] = device
        return device

    def connect(a, ai: str, b, bi: str, cable: CableType, *, dce: str | None = None) -> None:
        link = Link(id=uid(), a=Endpoint(device_id=a.id, interface=ai),
                    b=Endpoint(device_id=b.id, interface=bi), cable=cable, dce_end=dce)
        links[link.id] = link

    r1 = add("cisco.isr.2911", "R1", 0, 0)
    r2 = add("cisco.isr.1941", "R2", 400, 0)
    for r in (r1, r2):
        updated = install_module(r, registry, "0/0", "HWIC-2T")
        devices[r.id] = updated
    r1, r2 = devices[r1.id], devices[r2.id]
    r1.interfaces["Serial0/0/0"].ipv4 = IPv4Interface("10.0.0.1/30")
    r1.interfaces["Serial0/0/0"].admin_up = True
    r2.interfaces["Serial0/0/0"].ipv4 = IPv4Interface("10.0.0.2/30")
    r2.interfaces["Serial0/0/0"].admin_up = True
    r1.config.static_routes = [StaticRoute(network=IPv4Network("0.0.0.0/0"),
                                           next_hop=IPv4Address("10.0.0.2"))]
    connect(r1, "Serial0/0/0", r2, "Serial0/0/0", CableType.SERIAL, dce="a")

    core = add("cisco.catalyst.3560-24ps", "CORE1", 0, 150)
    core.config.ip_routing = True
    connect(r1, "GigabitEthernet0/0", core, "GigabitEthernet0/1", CableType.COPPER_STRAIGHT)
    host_index = 0
    for s in range(7):
        sw = add("cisco.catalyst.2960-24tt", f"SW{s + 1}", -300 + s * 100, 300)
        sw.interfaces["GigabitEthernet0/1"].switchport = Switchport(mode="trunk",
                                                                    allowed_vlans=[10, 20, 30])
        connect(sw, "GigabitEthernet0/1", core, f"FastEthernet0/{s + 1}",
                CableType.COPPER_CROSSOVER)
        vlan = (10, 20, 30)[s % 3]
        hosts_here = 6 if s < 5 else 5
        for h in range(hosts_here):
            host_index += 1
            model = ("generic.pc", "generic.laptop", "generic.server")[h % 3]
            host = add(model, f"H{host_index}", -300 + s * 100, 400 + h * 40)
            host.interfaces["FastEthernet0"].ipv4 = IPv4Interface(
                f"192.168.{vlan}.{10 + host_index}/24")
            host.config = HostConfig(default_gateway=IPv4Address(f"192.168.{vlan}.1"))
            port = f"FastEthernet0/{h + 1}"
            sw.interfaces[port].switchport = Switchport(mode="access", access_vlan=vlan)
            connect(host, "FastEthernet0", sw, port, CableType.COPPER_STRAIGHT)
    project.devices = devices
    project.links = links
    return Project.model_validate(project.model_dump())
