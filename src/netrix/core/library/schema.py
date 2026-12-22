"""Schema of device and module definition files (``netrix/data/devices/*.yaml``)."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from netrix.core.model.interface import InterfaceKind, Medium
from netrix.core.model.naming import CANONICAL_TYPES

_RANGE = re.compile(r"^((?:\d+/)*)(\d+)(?:-(\d+))?$")


class Category(StrEnum):
    ROUTER = "router"
    SWITCH = "switch"
    END_DEVICE = "end_device"
    SERVER = "server"
    WIRELESS = "wireless"


class Feature(StrEnum):
    """Capabilities that gate analysis and CLI generation. Unknown names are rejected."""

    SWITCHPORT = "switchport"
    VLAN_DATABASE = "vlan_database"
    TRUNK_ENCAPSULATION_COMMAND = "trunk_encapsulation_command"  # needs `encapsulation dot1q`
    SVI_MANAGEMENT = "svi_management"
    IP_ROUTING = "ip_routing"
    STATIC_ROUTING = "static_routing"
    SUBINTERFACE_DOT1Q = "subinterface_dot1q"
    SERIAL_CLOCKING = "serial_clocking"
    HSRP = "hsrp"
    ACL = "acl"
    DHCP_SERVER = "dhcp_server"
    NAT = "nat"
    OSPF = "ospf"
    EIGRP = "eigrp"
    HOST_IP_SETTINGS = "host_ip_settings"
    WIRELESS_AP = "wireless_ap"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PortGroup(_Strict):
    """A run of ports, e.g. ``FastEthernet`` ``0/1-24`` → FastEthernet0/1 … FastEthernet0/24.

    In a module definition the numbers are relative to the slot: ``0-1`` in slot ``0/0`` gives
    Serial0/0/0 and Serial0/0/1. Devices whose ports are not IOS-named (e.g. "Port 0" on an access
    point) list ``names`` instead of ``type``/``numbers``.
    """

    type: str | None = None
    numbers: str | None = None
    names: list[str] | None = None
    medium: Medium
    speed_mbps: float = Field(gt=0)

    @model_validator(mode="after")
    def _one_form(self) -> Self:
        if self.names is not None:
            if self.type is not None or self.numbers is not None:
                msg = "use either names or type+numbers"
                raise ValueError(msg)
            return self
        if self.type not in CANONICAL_TYPES:
            msg = f"unknown interface type {self.type!r}"
            raise ValueError(msg)
        if self.numbers is None or not _RANGE.match(self.numbers):
            msg = f"bad port range {self.numbers!r}; expected e.g. '0/1-24' or '0'"
            raise ValueError(msg)
        return self

    def expand(self, slot: str | None = None) -> list[str]:
        """Return the canonical interface names in this group."""
        if self.names is not None:
            return list(self.names)
        assert self.numbers is not None  # checked by the validator
        match = _RANGE.match(self.numbers)
        assert match is not None
        prefix, first, last = match.group(1), int(match.group(2)), match.group(3)
        end = int(last) if last is not None else first
        base = f"{slot}/" if slot else ""
        return [f"{self.type}{base}{prefix}{n}" for n in range(first, end + 1)]


class VirtualInterface(_Strict):
    """An interface that exists by default without a port, e.g. ``Vlan1`` on a switch."""

    name: str
    kind: Literal[InterfaceKind.SVI, InterfaceKind.LOOPBACK]


class SlotDef(_Strict):
    name: str = Field(pattern=r"^\d+(?:/\d+)*$")
    accepts: list[str] = Field(min_length=1)


class IosInfo(_Strict):
    """Software the definition targets. ``verified`` is True only after checking real output."""

    family: str
    version: str
    image: str
    verified: bool = False


class DeviceDefinition(_Strict):
    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=r"^[a-z0-9]+(?:[._-][a-z0-9]+)+$")
    version: int = Field(ge=1)
    manufacturer: str
    model: str
    display_name: str
    category: Category
    config_kind: Literal["router", "switch", "host", "access_point"]
    hostname_prefix: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9-]{0,20}$")
    ios: IosInfo | None = None
    default_admin_up: bool
    features: frozenset[Feature] = frozenset()
    ports: list[PortGroup] = Field(min_length=1)
    virtual_interfaces: list[VirtualInterface] = Field(default_factory=list)
    slots: list[SlotDef] = Field(default_factory=list)
    sources: list[str] = Field(min_length=1)

    def has(self, feature: Feature) -> bool:
        return feature in self.features

    @model_validator(mode="after")
    def _unique_names(self) -> Self:
        names = [n for group in self.ports for n in group.expand()]
        names += [v.name for v in self.virtual_interfaces]
        duplicates = {n for n in names if names.count(n) > 1}
        if duplicates:
            msg = f"duplicate interface names: {sorted(duplicates)}"
            raise ValueError(msg)
        slot_names = [s.name for s in self.slots]
        if len(slot_names) != len(set(slot_names)):
            msg = "duplicate slot names"
            raise ValueError(msg)
        return self


class ModuleDefinition(_Strict):
    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=r"^[A-Z0-9][A-Z0-9-]*$")
    version: int = Field(ge=1)
    description: str
    ports: list[PortGroup] = Field(min_length=1)
    sources: list[str] = Field(min_length=1)
