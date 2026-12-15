"""IPv4 helpers used by the editor and, from M4 on, by the addressing engine."""

from __future__ import annotations

from ipaddress import AddressValueError, IPv4Address, IPv4Interface, NetmaskValueError


class AddressInputError(ValueError):
    """The text is not an IPv4 address with a prefix length or mask."""


def parse_interface_address(text: str) -> IPv4Interface | None:
    """Parse ``192.168.1.1/24`` or ``192.168.1.1 255.255.255.0``. Empty text means no address.

    Network and broadcast addresses are rejected for prefixes shorter than /31, because an
    interface cannot use them.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        return None
    if " " in cleaned:
        address, _, mask = cleaned.partition(" ")
        cleaned = f"{address}/{mask}"
    if "/" not in cleaned:
        msg = "add a prefix length (/24) or a subnet mask (255.255.255.0)"
        raise AddressInputError(msg)
    try:
        iface = IPv4Interface(cleaned)
    except (AddressValueError, NetmaskValueError, ValueError) as exc:
        raise AddressInputError(str(exc)) from exc
    network = iface.network
    if network.prefixlen < 31 and iface.ip in (network.network_address,
                                                 network.broadcast_address):
        msg = f"{iface.ip} is the network or broadcast address of {network}"
        raise AddressInputError(msg)
    return iface


def parse_address(text: str) -> IPv4Address | None:
    """Parse a plain IPv4 address such as a default gateway. Empty text means none."""
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        return IPv4Address(cleaned)
    except AddressValueError as exc:
        raise AddressInputError(str(exc)) from exc
