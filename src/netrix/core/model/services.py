"""IP services of routers and layer 3 switches: ACLs, DHCP, NAT and HSRP."""

from __future__ import annotations

import re
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Network
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, model_validator

from netrix.core.model.base import ModelBase
from netrix.core.model.text import SingleLine

_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
ANY = IPv4Network("0.0.0.0/0")
MAX_POOL_ADDRESSES = 65536


def _token(value: str) -> str:
    if not _TOKEN.match(value):
        msg = "use 1-64 letters, digits, '_', '-' or '.', without spaces"
        raise ValueError(msg)
    return value


ServiceName = Annotated[str, AfterValidator(_token)]
"""Name of an ACL or pool: one word, so it is safe inside a command."""

Port = Annotated[int, Field(ge=1, le=65535)]


class Protocol(StrEnum):
    IP = "ip"
    ICMP = "icmp"
    TCP = "tcp"
    UDP = "udp"


class AclEntry(ModelBase):
    """One permit/deny line. A standard ACL only uses ``action`` and ``source``."""

    action: Literal["permit", "deny"]
    protocol: Protocol = Protocol.IP
    source: IPv4Network = ANY
    destination: IPv4Network = ANY
    port: Port | None = None  # destination port (``eq``)
    icmp_type: Literal["echo", "echo-reply"] | None = None
    established: bool = False

    @model_validator(mode="after")
    def _options_fit_protocol(self) -> Self:
        if self.port is not None and self.protocol not in {Protocol.TCP, Protocol.UDP}:
            msg = "only TCP and UDP entries have a port"
            raise ValueError(msg)
        if self.icmp_type is not None and self.protocol is not Protocol.ICMP:
            msg = "only ICMP entries have an ICMP type"
            raise ValueError(msg)
        if self.established and self.protocol is not Protocol.TCP:
            msg = "only TCP entries can match established connections"
            raise ValueError(msg)
        return self


def acl_kind_of_number(number: int) -> Literal["standard", "extended"] | None:
    """The kind an ACL number implies in IOS (1-99, 1300-1999 / 100-199, 2000-2699)."""
    if 1 <= number <= 99 or 1300 <= number <= 1999:
        return "standard"
    if 100 <= number <= 199 or 2000 <= number <= 2699:
        return "extended"
    return None


class Acl(ModelBase):
    """An IPv4 access list. Everything no entry matches is denied (implicit deny)."""

    name: ServiceName
    kind: Literal["standard", "extended"] = "extended"
    remark: SingleLine | None = Field(default=None, max_length=100)
    entries: list[AclEntry] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.name.isdigit():
            if acl_kind_of_number(int(self.name)) != self.kind:
                msg = (f"number {self.name} is not a {self.kind} ACL "
                       "(standard: 1-99, extended: 100-199)")
                raise ValueError(msg)
        elif not self.name[0].isalpha():
            msg = "an ACL name starts with a letter"
            raise ValueError(msg)
        if self.kind == "standard" and any(
                e.protocol is not Protocol.IP or e.destination != ANY for e in self.entries):
            msg = "a standard ACL only matches the source address"
            raise ValueError(msg)
        return self

    @property
    def is_numbered(self) -> bool:
        return self.name.isdigit()


class AddressRange(ModelBase):
    """``ip dhcp excluded-address <first> [last]``."""

    first: IPv4Address
    last: IPv4Address

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.last < self.first:
            msg = "the last address is before the first"
            raise ValueError(msg)
        return self

    def __contains__(self, address: object) -> bool:
        return isinstance(address, IPv4Address) and self.first <= address <= self.last


class DhcpPool(ModelBase):
    name: ServiceName
    network: IPv4Network
    default_router: IPv4Address | None = None
    dns_server: IPv4Address | None = None
    domain_name: ServiceName | None = None

    @model_validator(mode="after")
    def _usable(self) -> Self:
        if not 8 <= self.network.prefixlen <= 30:
            msg = "a DHCP pool needs a network between /8 and /30"
            raise ValueError(msg)
        return self


class DhcpConfig(ModelBase):
    pools: list[DhcpPool] = Field(default_factory=list, max_length=500)
    excluded: list[AddressRange] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def _unique(self) -> Self:
        _unique_names([p.name for p in self.pools])
        return self


class StaticNat(ModelBase):
    """``ip nat inside source static <inside local> <inside global>``."""

    inside_local: IPv4Address
    inside_global: IPv4Address


class NatPool(ModelBase):
    name: ServiceName
    first: IPv4Address
    last: IPv4Address
    prefix_length: int = Field(ge=8, le=30)

    @model_validator(mode="after")
    def _valid_range(self) -> Self:
        network = IPv4Network(f"{self.first}/{self.prefix_length}", strict=False)
        if self.last < self.first or self.last not in network:
            msg = "the pool's first and last address must be in one network, in order"
            raise ValueError(msg)
        if int(self.last) - int(self.first) >= MAX_POOL_ADDRESSES:
            msg = "the pool is too large"
            raise ValueError(msg)
        return self

    def __contains__(self, address: object) -> bool:
        return isinstance(address, IPv4Address) and self.first <= address <= self.last


class NatRule(ModelBase):
    """``ip nat inside source list <acl> {interface <name> | pool <name>} [overload]``."""

    acl: ServiceName
    interface: str | None = Field(default=None, max_length=64)
    pool: ServiceName | None = None
    overload: bool = True

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.interface is None) == (self.pool is None):
            msg = "a NAT rule uses either an interface or a pool"
            raise ValueError(msg)
        return self


class NatConfig(ModelBase):
    static: list[StaticNat] = Field(default_factory=list, max_length=1000)
    pools: list[NatPool] = Field(default_factory=list, max_length=100)
    rules: list[NatRule] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def _unique(self) -> Self:
        _unique_names([p.name for p in self.pools])
        for addresses in ([s.inside_local for s in self.static],
                          [s.inside_global for s in self.static]):
            if len(addresses) != len(set(addresses)):
                msg = "an address is used in two static translations"
                raise ValueError(msg)
        return self

    @property
    def is_empty(self) -> bool:
        return not (self.static or self.pools or self.rules)


class HsrpGroup(ModelBase):
    """``standby <group> ...`` on one interface (HSRP version 1)."""

    group: int = Field(default=1, ge=0, le=255)
    virtual_ip: IPv4Address
    priority: int = Field(default=100, ge=0, le=255)
    preempt: bool = False
    track_interface: str | None = Field(default=None, max_length=64)
    track_decrement: int = Field(default=10, ge=1, le=255)


def _unique_names(names: list[str]) -> None:
    if len(names) != len(set(names)):
        msg = "a name is used twice"
        raise ValueError(msg)
