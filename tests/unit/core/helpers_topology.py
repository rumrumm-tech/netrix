"""A small builder for topologies used by the validation and generator tests."""

from __future__ import annotations

import uuid
from ipaddress import IPv4Address, IPv4Interface

from netrix.app.commands import (
    AddDevice,
    Connect,
    InstallModule,
    SetDefaultGateway,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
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
