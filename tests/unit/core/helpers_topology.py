"""A small builder for topologies used by the validation and generator tests."""

from __future__ import annotations

import uuid
from ipaddress import IPv4Address, IPv4Interface

from netrix.app.commands import (
    AddDevice,
    AddSubinterface,
    AddSvi,
    Connect,
    InstallModule,
    SetDefaultGateway,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
    SetIpRouting,
    SetSwitchport,
    SetVlan,
)
from netrix.app.project_service import ProjectService
from netrix.core.library import DeviceRegistry
from netrix.core.model import CableType, Endpoint, Point
from netrix.core.model.interface import Switchport

REGISTRY = DeviceRegistry.builtin()


class Lab:
    def __init__(self) -> None:
        self.service = ProjectService(REGISTRY)

    @property
    def project(self):
        return self.service.project

    def add(self, model: str) -> uuid.UUID:
        command = AddDevice(model, Point())
        self.service.execute(command)
        return command.device_id

    def module(self, device: uuid.UUID, slot: str = "0/0", module: str = "HWIC-2T") -> None:
        self.service.execute(InstallModule(device, slot, module))

    def link(self, a: uuid.UUID, a_port: str, b: uuid.UUID, b_port: str,
             cable: CableType = CableType.COPPER_STRAIGHT) -> None:
        dce = "a" if cable is CableType.SERIAL else None
        self.service.execute(Connect(Endpoint(device_id=a, interface=a_port),
                                     Endpoint(device_id=b, interface=b_port), cable, dce))

    def ip(self, device: uuid.UUID, port: str, address: str, *, up: bool = True) -> None:
        self.service.execute(SetInterfaceIPv4(device, port, IPv4Interface(address)))
        self.service.execute(SetInterfaceState(device, port, up))

    def up(self, device: uuid.UUID, port: str, value: bool = True) -> None:
        self.service.execute(SetInterfaceState(device, port, value))

    def describe(self, device: uuid.UUID, port: str, text: str) -> None:
        self.service.execute(SetInterfaceDescription(device, port, text))

    def gateway(self, device: uuid.UUID, address: str) -> None:
        self.service.execute(SetDefaultGateway(device, IPv4Address(address)))

    def switchport(self, device: uuid.UUID, port: str, **settings: object) -> None:
        self.service.execute(SetSwitchport(device, port, Switchport(**settings)))

    def sub(self, device: uuid.UUID, parent: str, vlan: int, address: str) -> str:
        self.service.execute(AddSubinterface(device, parent, vlan))
        name = f"{parent}.{vlan}"
        self.service.execute(SetInterfaceIPv4(device, name, IPv4Interface(address)))
        return name

    def svi(self, device: uuid.UUID, vlan: int, address: str) -> str:
        self.service.execute(AddSvi(device, vlan))
        self.service.execute(SetInterfaceIPv4(device, f"Vlan{vlan}", IPv4Interface(address)))
        return f"Vlan{vlan}"

    def routing(self, device: uuid.UUID, enabled: bool = True) -> None:
        self.service.execute(SetIpRouting(device, enabled))

    def vlan(self, vlan_id: int, name: str) -> None:
        self.service.execute(SetVlan(vlan_id, name))


def office() -> tuple[Lab, dict[str, uuid.UUID]]:
    """Router — switch — two PCs, correctly addressed: no errors or warnings expected."""
    lab = Lab()
    ids = {"r": lab.add("cisco.isr.1941"), "s": lab.add("cisco.catalyst.2960-24tt"),
           "pc1": lab.add("generic.pc"), "pc2": lab.add("generic.pc")}
    lab.link(ids["r"], "GigabitEthernet0/0", ids["s"], "GigabitEthernet0/1")
    lab.link(ids["pc1"], "FastEthernet0", ids["s"], "FastEthernet0/1")
    lab.link(ids["pc2"], "FastEthernet0", ids["s"], "FastEthernet0/2")
    lab.ip(ids["r"], "GigabitEthernet0/0", "192.168.1.1/24")
    for n, pc in enumerate(("pc1", "pc2"), start=10):
        lab.ip(ids[pc], "FastEthernet0", f"192.168.1.{n}/24")
        lab.gateway(ids[pc], "192.168.1.1")
    return lab, ids


def router_on_a_stick() -> tuple[Lab, dict[str, uuid.UUID]]:
    """VLAN 10 and 20 on one switch, routed by a 2911 on a trunk: no findings expected."""
    lab = Lab()
    ids = {"r": lab.add("cisco.isr.2911"), "s": lab.add("cisco.catalyst.2960-24tt"),
           "pc10": lab.add("generic.pc"), "pc20": lab.add("generic.pc")}
    lab.vlan(10, "Ogrenci")
    lab.vlan(20, "Ogretmen")
    lab.link(ids["r"], "GigabitEthernet0/0", ids["s"], "GigabitEthernet0/1")
    lab.link(ids["pc10"], "FastEthernet0", ids["s"], "FastEthernet0/1")
    lab.link(ids["pc20"], "FastEthernet0", ids["s"], "FastEthernet0/2")
    lab.up(ids["r"], "GigabitEthernet0/0")
    lab.sub(ids["r"], "GigabitEthernet0/0", 10, "192.168.10.1/24")
    lab.sub(ids["r"], "GigabitEthernet0/0", 20, "192.168.20.1/24")
    lab.switchport(ids["s"], "GigabitEthernet0/1", mode="trunk")
    lab.switchport(ids["s"], "FastEthernet0/1", mode="access", access_vlan=10)
    lab.switchport(ids["s"], "FastEthernet0/2", mode="access", access_vlan=20)
    lab.ip(ids["pc10"], "FastEthernet0", "192.168.10.10/24")
    lab.gateway(ids["pc10"], "192.168.10.1")
    lab.ip(ids["pc20"], "FastEthernet0", "192.168.20.10/24")
    lab.gateway(ids["pc20"], "192.168.20.1")
    return lab, ids


def layer3_switch() -> tuple[Lab, dict[str, uuid.UUID]]:
    """A 3560 routing between VLAN 10 and 20 with SVIs: no findings expected."""
    lab = Lab()
    ids = {"s": lab.add("cisco.catalyst.3560-24ps"), "pc10": lab.add("generic.pc"),
           "pc20": lab.add("generic.pc")}
    lab.vlan(10, "A")
    lab.vlan(20, "B")
    lab.routing(ids["s"])
    lab.svi(ids["s"], 10, "10.10.0.1/24")
    lab.svi(ids["s"], 20, "10.20.0.1/24")
    lab.link(ids["pc10"], "FastEthernet0", ids["s"], "FastEthernet0/1")
    lab.link(ids["pc20"], "FastEthernet0", ids["s"], "FastEthernet0/2")
    lab.switchport(ids["s"], "FastEthernet0/1", mode="access", access_vlan=10)
    lab.switchport(ids["s"], "FastEthernet0/2", mode="access", access_vlan=20)
    lab.ip(ids["pc10"], "FastEthernet0", "10.10.0.10/24")
    lab.gateway(ids["pc10"], "10.10.0.1")
    lab.ip(ids["pc20"], "FastEthernet0", "10.20.0.10/24")
    lab.gateway(ids["pc20"], "10.20.0.1")
    return lab, ids
