"""Topologies for the DHCP, ACL, NAT and HSRP tests."""

from __future__ import annotations

import uuid

from netrix.app.commands import (
    InterfaceServices,
    SetAcls,
    SetDhcpServer,
    SetHostDhcp,
    SetInterfaceServices,
    SetNat,
)
from netrix.core.model import (
    Acl,
    AclEntry,
    AddressRange,
    CableType,
    DhcpConfig,
    DhcpPool,
    HsrpGroup,
)
from netrix.core.model.services import NatConfig
from tests.unit.core.helpers_topology import Lab

G0, G1 = "GigabitEthernet0/0", "GigabitEthernet0/1"
PC = "FastEthernet0"


def services(lab: Lab, device: uuid.UUID, interface: str, **settings: object) -> None:
    lab.service.execute(SetInterfaceServices(device, interface, InterfaceServices(**settings)))


def acl(lab: Lab, device: uuid.UUID, *acls: Acl) -> None:
    lab.service.execute(SetAcls(device, acls))


def nat(lab: Lab, device: uuid.UUID, **settings: object) -> None:
    lab.service.execute(SetNat(device, NatConfig(**settings)))


def dhcp(lab: Lab, device: uuid.UUID, network: str, router: str | None,
         *excluded: tuple[str, str]) -> None:
    lab.service.execute(SetDhcpServer(device, DhcpConfig(
        pools=[DhcpPool(name="LAN", network=network, default_router=router,
                        dns_server="8.8.8.8")],
        excluded=[AddressRange(first=a, last=b) for a, b in excluded])))


def use_dhcp(lab: Lab, *devices: uuid.UUID) -> None:
    for device in devices:
        lab.service.execute(SetHostDhcp(device, True))


def permit(**fields: object) -> AclEntry:
    return AclEntry(action="permit", **fields)


def deny(**fields: object) -> AclEntry:
    return AclEntry(action="deny", **fields)


def internet() -> tuple[Lab, dict[str, uuid.UUID]]:
    """PC (private LAN) — R1 (NAT edge) — ISP — web server. The ISP has no route to the LAN."""
    lab = Lab()
    ids = {"pc": lab.add("generic.pc"), "r1": lab.add("cisco.isr.1941"),
           "isp": lab.add("cisco.isr.1941"), "web": lab.add("generic.server")}
    lab.link(ids["pc"], PC, ids["r1"], G0, CableType.COPPER_CROSSOVER)
    lab.link(ids["r1"], G1, ids["isp"], G0, CableType.COPPER_CROSSOVER)
    lab.link(ids["isp"], G1, ids["web"], PC, CableType.COPPER_CROSSOVER)
    lab.ip(ids["pc"], PC, "192.168.1.10/24")
    lab.gateway(ids["pc"], "192.168.1.1")
    lab.ip(ids["r1"], G0, "192.168.1.1/24")
    lab.ip(ids["r1"], G1, "203.0.113.2/28")
    lab.ip(ids["isp"], G0, "203.0.113.1/28")
    lab.ip(ids["isp"], G1, "198.51.100.1/24")
    lab.ip(ids["web"], PC, "198.51.100.10/24")
    lab.gateway(ids["web"], "198.51.100.1")
    lab.route(ids["r1"], "0.0.0.0/0", "203.0.113.1")
    return lab, ids


def redundant_gateways() -> tuple[Lab, dict[str, uuid.UUID]]:
    """PC — switch — R1 and R2 (HSRP, 192.168.1.1) — core router with a server behind it."""
    lab = Lab()
    ids = {"r1": lab.add("cisco.isr.1941"), "r2": lab.add("cisco.isr.1941"),
           "core": lab.add("cisco.isr.2911"), "s": lab.add("cisco.catalyst.2960-24tt"),
           "pc": lab.add("generic.pc"), "server": lab.add("generic.server")}
    lab.link(ids["pc"], PC, ids["s"], "FastEthernet0/1")
    lab.link(ids["r1"], G0, ids["s"], G1)
    lab.link(ids["r2"], G0, ids["s"], "GigabitEthernet0/2")
    lab.link(ids["r1"], G1, ids["core"], G0, CableType.COPPER_CROSSOVER)
    lab.link(ids["r2"], G1, ids["core"], G1, CableType.COPPER_CROSSOVER)
    lab.link(ids["server"], PC, ids["core"], "GigabitEthernet0/2",
             CableType.COPPER_CROSSOVER)
    lab.ip(ids["pc"], PC, "192.168.1.10/24")
    lab.gateway(ids["pc"], "192.168.1.1")
    lab.ip(ids["server"], PC, "10.9.0.10/24")
    lab.gateway(ids["server"], "10.9.0.1")
    lab.ip(ids["r1"], G0, "192.168.1.2/24")
    lab.ip(ids["r2"], G0, "192.168.1.3/24")
    lab.ip(ids["r1"], G1, "10.0.1.2/30")
    lab.ip(ids["r2"], G1, "10.0.2.2/30")
    lab.ip(ids["core"], G0, "10.0.1.1/30")
    lab.ip(ids["core"], G1, "10.0.2.1/30")
    lab.ip(ids["core"], "GigabitEthernet0/2", "10.9.0.1/24")
    for router in ("r1", "r2", "core"):
        lab.ospf(ids[router], "0.0.0.0/0")
    group = {"group": 1, "virtual_ip": "192.168.1.1", "preempt": True}
    services(lab, ids["r1"], G0, hsrp=(HsrpGroup(priority=110, track_interface=G1,
                                                 track_decrement=20, **group),))
    services(lab, ids["r2"], G0, hsrp=(HsrpGroup(**group),))
    return lab, ids
