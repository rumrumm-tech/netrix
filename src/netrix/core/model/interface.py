"""Interfaces: physical ports, sub-interfaces, SVIs and loopbacks."""

from __future__ import annotations

from enum import StrEnum
from ipaddress import IPv4Address, IPv4Interface, IPv6Interface
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from netrix.core.model.base import ModelBase, VlanId
from netrix.core.model.services import HsrpGroup, ServiceName
from netrix.core.model.text import SingleLine


class InterfaceKind(StrEnum):
    PHYSICAL = "physical"
    SUBINTERFACE = "subinterface"
    SVI = "svi"
    LOOPBACK = "loopback"


class Medium(StrEnum):
    """Physical medium of a port; drives cable recommendations."""

    COPPER = "copper"
    FIBER = "fiber"
    SERIAL = "serial"
    WIRELESS = "wireless"
    VIRTUAL = "virtual"


SwitchportMode = Literal["dynamic_auto", "dynamic_desirable", "access", "trunk"]


class Switchport(ModelBase):
    """Layer-2 port settings. ``allowed_vlans=None`` means all VLANs (the IOS default)."""

    mode: SwitchportMode = "dynamic_auto"
    access_vlan: VlanId = 1
    native_vlan: VlanId = 1
    allowed_vlans: list[VlanId] | None = Field(default=None, max_length=4094)

    @field_validator("allowed_vlans")
    @classmethod
    def _sorted_unique(cls, value: list[int] | None) -> list[int] | None:
        return None if value is None else sorted(set(value))


class Interface(ModelBase):
    """One interface of a device. The name is the canonical IOS name and is unique per device."""

    name: str = Field(min_length=1, max_length=64)
    kind: InterfaceKind = InterfaceKind.PHYSICAL
    medium: Medium = Medium.COPPER
    speed_mbps: float | None = Field(default=None, gt=0, le=400_000)
    parent: str | None = None
    module_slot: str | None = None
    admin_up: bool = False
    description: SingleLine | None = None
    ipv4: IPv4Interface | None = None
    ipv6: list[IPv6Interface] = Field(default_factory=list, max_length=16)
    switchport: Switchport | None = None
    dot1q_vlan: VlanId | None = None
    acl_in: ServiceName | None = None
    acl_out: ServiceName | None = None
    nat: Literal["inside", "outside"] | None = None
    helper_addresses: list[IPv4Address] = Field(default_factory=list, max_length=16)
    hsrp: list[HsrpGroup] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.kind is InterfaceKind.SUBINTERFACE:
            if not self.parent:
                msg = f"sub-interface {self.name} needs a parent interface"
                raise ValueError(msg)
            if self.switchport is not None:
                msg = f"sub-interface {self.name} cannot be a switchport"
                raise ValueError(msg)
        elif self.parent is not None:
            msg = f"only sub-interfaces have a parent ({self.name})"
            raise ValueError(msg)
        if self.dot1q_vlan is not None and self.kind is not InterfaceKind.SUBINTERFACE:
            msg = f"dot1Q encapsulation is only valid on sub-interfaces ({self.name})"
            raise ValueError(msg)
        if self.switchport is not None and self.ipv4 is not None:
            msg = f"{self.name} cannot be a switchport and have an IP address"
            raise ValueError(msg)
        if len({g.group for g in self.hsrp}) != len(self.hsrp):
            msg = f"{self.name}: an HSRP group is listed twice"
            raise ValueError(msg)
        return self

    @property
    def is_connectable(self) -> bool:
        """True for ports a cable can plug into."""
        return self.kind is InterfaceKind.PHYSICAL and self.medium is not Medium.VIRTUAL
