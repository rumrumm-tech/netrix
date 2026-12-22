"""Devices and their per-category configuration."""

from __future__ import annotations

import uuid
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Network
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from netrix.core.model.base import ModelBase, Point, new_id
from netrix.core.model.interface import Interface
from netrix.core.model.services import Acl, DhcpConfig, NatConfig
from netrix.core.model.text import Hostname, SingleLine


class OriginSource(StrEnum):
    USER = "user"
    CLI_IMPORT = "cli_import"
    PKT_IMPORT = "pkt_import"
    IMAGE_IMPORT = "image_import"


class Origin(ModelBase):
    """Where an object came from; image imports carry a confidence and a review flag."""

    source: OriginSource = OriginSource.USER
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    needs_review: bool = False


class StaticRoute(ModelBase):
    """``ip route <network> <next hop | exit interface> [distance]``."""

    network: IPv4Network
    next_hop: IPv4Address | None = None
    exit_interface: str | None = None
    distance: int = Field(default=1, ge=1, le=255)

    @model_validator(mode="after")
    def _has_target(self) -> Self:
        if self.next_hop is None and self.exit_interface is None:
            msg = "a static route needs a next hop or an exit interface"
            raise ValueError(msg)
        return self

    @property
    def is_default(self) -> bool:
        return self.network.prefixlen == 0


class OspfNetwork(ModelBase):
    """``network <address> <wildcard> area <area>``: interfaces inside join OSPF."""

    network: IPv4Network
    area: int = Field(default=0, ge=0, le=4294967295)


class OspfConfig(ModelBase):
    """Single-process OSPFv2 as taught in CCNA labs."""

    process_id: int = Field(default=1, ge=1, le=65535)
    router_id: IPv4Address | None = None
    networks: list[OspfNetwork] = Field(default_factory=list, max_length=1000)
    passive_interfaces: list[str] = Field(default_factory=list, max_length=1024)
    default_originate: bool = False


class RouterConfig(ModelBase):
    kind: Literal["router"] = "router"
    static_routes: list[StaticRoute] = Field(default_factory=list, max_length=1000)
    ospf: OspfConfig | None = None
    banner_motd: SingleLine | None = None
    domain_name: SingleLine | None = None
    acls: list[Acl] = Field(default_factory=list, max_length=500)
    dhcp: DhcpConfig = Field(default_factory=DhcpConfig)
    nat: NatConfig = Field(default_factory=NatConfig)


class SwitchConfig(ModelBase):
    kind: Literal["switch"] = "switch"
    ip_routing: bool = False
    default_gateway: IPv4Address | None = None
    static_routes: list[StaticRoute] = Field(default_factory=list, max_length=1000)
    ospf: OspfConfig | None = None
    banner_motd: SingleLine | None = None
    domain_name: SingleLine | None = None
    acls: list[Acl] = Field(default_factory=list, max_length=500)
    dhcp: DhcpConfig = Field(default_factory=DhcpConfig)


class HostConfig(ModelBase):
    """PCs, laptops and servers. Their IP address lives on the interface.

    With ``dhcp`` the address, gateway and DNS server come from a simulated lease (see
    ``core/analysis/dhcp.py``) and are not stored.
    """

    kind: Literal["host"] = "host"
    default_gateway: IPv4Address | None = None
    dns_server: IPv4Address | None = None
    dhcp: bool = False


class AccessPointConfig(ModelBase):
    """Wireless settings. The passphrase is never stored in the project file."""

    kind: Literal["access_point"] = "access_point"
    ssid: SingleLine | None = Field(default=None, max_length=32)
    security: Literal["open", "wpa2_psk"] = "open"
    channel: int = Field(default=1, ge=1, le=13)


DeviceConfig = Annotated[
    RouterConfig | SwitchConfig | HostConfig | AccessPointConfig,
    Field(discriminator="kind"),
]


class Device(ModelBase):
    """A device placed in the topology. Capabilities come from the library via ``model_ref``."""

    id: uuid.UUID = Field(default_factory=new_id)
    model_ref: str = Field(min_length=1, max_length=80)
    definition_version: int = Field(ge=1)
    hostname: Hostname
    position: Point = Field(default_factory=Point)
    modules: dict[str, str] = Field(default_factory=dict, max_length=16)
    interfaces: dict[str, Interface] = Field(default_factory=dict, max_length=1024)
    config: DeviceConfig
    origin: Origin = Field(default_factory=Origin)

    @model_validator(mode="after")
    def _interfaces_consistent(self) -> Self:
        for key, iface in self.interfaces.items():
            if key != iface.name:
                msg = f"interface key {key!r} does not match its name {iface.name!r}"
                raise ValueError(msg)
            if iface.parent is not None and iface.parent not in self.interfaces:
                msg = f"{iface.name}: parent interface {iface.parent!r} does not exist"
                raise ValueError(msg)
            if iface.module_slot is not None and iface.module_slot not in self.modules:
                msg = f"{iface.name}: slot {iface.module_slot!r} has no module installed"
                raise ValueError(msg)
        return self
