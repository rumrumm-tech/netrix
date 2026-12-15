"""Cisco interface names: parsing abbreviations into canonical names and back.

``gi0/1``, ``G0/1`` and ``GigabitEthernet 0/1`` all become ``GigabitEthernet0/1``. As in IOS,
a type may be abbreviated to any prefix that is unique among the known types.
"""

from __future__ import annotations

import re

CANONICAL_TYPES: tuple[str, ...] = (
    "Ethernet",
    "FastEthernet",
    "GigabitEthernet",
    "TenGigabitEthernet",
    "Serial",
    "Vlan",
    "Loopback",
    "Port-channel",
)

SHORT_FORMS: dict[str, str] = {
    "Ethernet": "Et",
    "FastEthernet": "Fa",
    "GigabitEthernet": "Gi",
    "TenGigabitEthernet": "Te",
    "Serial": "Se",
    "Vlan": "Vl",
    "Loopback": "Lo",
    "Port-channel": "Po",
}

_NAME = re.compile(r"^\s*([A-Za-z][A-Za-z-]*)\s*(\d+(?:/\d+)*)(?:\.(\d+))?\s*$")


class InterfaceNameError(ValueError):
    """Raised when an interface name cannot be parsed or is ambiguous."""


def resolve_type(prefix: str) -> str:
    """Resolve an abbreviated interface type (``gi``, ``f``, ``Se``) to its canonical name."""
    lowered = prefix.lower()
    exact = [t for t in CANONICAL_TYPES if t.lower() == lowered]
    if exact:
        return exact[0]
    matches = [t for t in CANONICAL_TYPES if t.lower().startswith(lowered)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        msg = f"unknown interface type: {prefix!r}"
        raise InterfaceNameError(msg)
    msg = f"ambiguous interface type {prefix!r}: {', '.join(matches)}"
    raise InterfaceNameError(msg)


def normalize(name: str) -> str:
    """Return the canonical form of ``name``, e.g. ``gi0/1.20`` → ``GigabitEthernet0/1.20``."""
    match = _NAME.match(name)
    if not match:
        msg = f"not an interface name: {name!r}"
        raise InterfaceNameError(msg)
    kind, numbers, sub = match.groups()
    canonical = f"{resolve_type(kind)}{numbers}"
    return f"{canonical}.{int(sub)}" if sub is not None else canonical


def short(name: str) -> str:
    """Return the short display form, e.g. ``GigabitEthernet0/1`` → ``Gi0/1``."""
    canonical = normalize(name)
    for kind, abbreviation in SHORT_FORMS.items():
        if canonical.startswith(kind) and canonical[len(kind)].isdigit():
            return abbreviation + canonical[len(kind):]
    return canonical  # pragma: no cover - every canonical type has a short form


def split_subinterface(name: str) -> tuple[str, int | None]:
    """Split ``GigabitEthernet0/0.10`` into (``GigabitEthernet0/0``, 10)."""
    canonical = normalize(name)
    base, _, sub = canonical.partition(".")
    return base, (int(sub) if sub else None)
