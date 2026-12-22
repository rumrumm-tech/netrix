"""Parsing of single ACL, NAT, DHCP and HSRP lines of a running-config.

Every function raises :class:`ValueError` (pydantic's ValidationError included) or
:class:`IndexError` when a line uses something Netrix does not model; the caller turns that into
a note with the line number.
"""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from typing import Any

from netrix.core.model.naming import normalize
from netrix.core.model.services import (
    ANY,
    AclEntry,
    AddressRange,
    HsrpGroup,
    NatPool,
    NatRule,
    StaticNat,
)

PORT_NAMES = {
    "ftp-data": 20, "ftp": 21, "telnet": 23, "smtp": 25, "domain": 53, "bootps": 67,
    "bootpc": 68, "tftp": 69, "www": 80, "pop3": 110, "ntp": 123, "snmp": 161, "syslog": 514,
}


class UnsupportedLineError(ValueError):
    """The line is valid IOS but uses an option Netrix does not model."""


def wildcard_network(address: str, wildcard: str) -> IPv4Network:
    """``192.168.1.0 0.0.0.255`` → network. Wildcards with gaps are not supported."""
    bits = int(IPv4Address(wildcard))
    if bits & (bits + 1):
        raise UnsupportedLineError(wildcard)
    return IPv4Network(f"{address}/{32 - bits.bit_length()}", strict=False)


def _take_address(words: list[str]) -> IPv4Network:
    first = words.pop(0)
    if first == "any":
        return ANY
    if first == "host":
        return IPv4Network(f"{words.pop(0)}/32")
    return wildcard_network(first, words.pop(0))


def _port(text: str) -> int:
    return PORT_NAMES[text] if text in PORT_NAMES else int(text)


def acl_entry(text: str, kind: str) -> AclEntry:
    """``permit tcp any host 10.0.0.1 eq www`` (after any sequence number)."""
    words = text.lower().split()
    if words and words[0].isdigit():
        words.pop(0)
    data: dict[str, Any] = {"action": words.pop(0)}
    if words and words[-1] in {"log", "log-input"}:
        words.pop()
    if kind == "standard":
        if len(words) == 1 and words[0] != "any":
            words.insert(0, "host")
        data["source"] = _take_address(words)
    else:
        data["protocol"] = words.pop(0)
        data["source"] = _take_address(words)
        data["destination"] = _take_address(words)
        if words and words[0] == "eq":
            data["port"] = _port(words[1])
            words = words[2:]
        elif words and data["protocol"] == "icmp":
            data["icmp_type"] = words.pop(0)
        if words == ["established"]:
            data["established"] = True
            words = []
    if words:
        raise UnsupportedLineError(text)
    return AclEntry.model_validate(data)


def excluded_range(words: list[str]) -> AddressRange:
    if not 1 <= len(words) <= 2:
        raise UnsupportedLineError(" ".join(words))
    return AddressRange(first=IPv4Address(words[0]), last=IPv4Address(words[-1]))


def nat_line(words: list[str]) -> StaticNat | NatPool | NatRule:
    """The words after ``ip nat``."""
    lowered = [w.lower() for w in words]
    if lowered[0] == "pool" and len(words) == 6:
        if lowered[4] == "netmask":
            length = IPv4Network(f"0.0.0.0/{IPv4Address(words[5])}").prefixlen
        elif lowered[4] == "prefix-length":
            length = int(words[5])
        else:
            raise UnsupportedLineError(" ".join(words))
        return NatPool(name=words[1], first=IPv4Address(words[2]), last=IPv4Address(words[3]),
                       prefix_length=length)
    if lowered[:3] == ["inside", "source", "static"] and len(words) == 5:
        return StaticNat(inside_local=IPv4Address(words[3]),
                         inside_global=IPv4Address(words[4]))
    if lowered[:3] == ["inside", "source", "list"] and lowered[4] in {"interface", "pool"}:
        rest = words[5:]
        overload = rest[-1].lower() == "overload"
        target = "".join(rest[:-1] if overload else rest)
        if lowered[4] == "interface":  # IOS always overloads an interface
            return NatRule(acl=words[3], interface=normalize(target), overload=True)
        return NatRule(acl=words[3], pool=target, overload=overload)
    raise UnsupportedLineError(" ".join(words))


@dataclass(slots=True)
class StandbyLines:
    """Collects the ``standby`` lines of one group; they may come in any order."""

    virtual_ip: IPv4Address | None = None
    priority: int = 100
    preempt: bool = False
    track_interface: str | None = None
    track_decrement: int = 10

    def read(self, words: list[str]) -> None:
        lowered = [w.lower() for w in words]
        match lowered:
            case ["ip", address]:
                self.virtual_ip = IPv4Address(address)
            case ["priority", value]:
                self.priority = int(value)
            case ["preempt"]:
                self.preempt = True
            case ["track", *rest] if rest and not rest[0].isdigit():
                # "Gi0/0 20", or "GigabitEthernet 0/0 20" as people type it
                numbers = rest[1:]
                name = rest[0]
                if numbers and not name[-1].isdigit():
                    name += numbers.pop(0)
                self.track_interface = normalize(name)
                self.track_decrement = int(numbers.pop(0)) if numbers else 10
                if numbers:
                    raise UnsupportedLineError(" ".join(words))
            case _:
                raise UnsupportedLineError(" ".join(words))

    def build(self, group: int) -> HsrpGroup | None:
        if self.virtual_ip is None:
            return None
        return HsrpGroup(group=group, virtual_ip=self.virtual_ip, priority=self.priority,
                         preempt=self.preempt, track_interface=self.track_interface,
                         track_decrement=self.track_decrement)
