"""Constrained text types shared by the model.

Free text ends up inside generated CLI (descriptions, banners, names), so control characters
and line breaks are rejected at the model boundary: a description must never be able to inject
an extra IOS command.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f  ]")
_HOSTNAME = re.compile(r"^[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_VLAN_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")

# Turkish letters that NFKD decomposition does not map to ASCII on its own.
_TRANSLIT = str.maketrans({"ı": "i", "İ": "I", "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G",
                           "ç": "c", "Ç": "C", "ö": "o", "Ö": "O", "ü": "u", "Ü": "U"})


def _single_line(value: str) -> str:
    if _CONTROL.search(value):
        msg = "line breaks and control characters are not allowed"
        raise ValueError(msg)
    return value


def _hostname(value: str) -> str:
    if not _HOSTNAME.match(value):
        msg = ("hostname must start with a letter, use only ASCII letters, digits and '-', "
               "end with a letter or digit and be at most 63 characters")
        raise ValueError(msg)
    return value


def _vlan_name(value: str) -> str:
    if not _VLAN_NAME.match(value):
        msg = "VLAN name must be 1-32 ASCII letters, digits, '_', '-' or '.'"
        raise ValueError(msg)
    return value


SingleLine = Annotated[str, StringConstraints(strip_whitespace=True, max_length=240),
                       AfterValidator(_single_line)]
"""One line of user text (descriptions, banners, SSIDs). Max 240 characters (IOS limit)."""

ShortName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
                      AfterValidator(_single_line)]
"""A short display name such as a project name."""

Hostname = Annotated[str, AfterValidator(_hostname)]
"""An IOS-compatible hostname (RFC 1123 label, ASCII only)."""

VlanName = Annotated[str, AfterValidator(_vlan_name)]
"""An IOS VLAN name without spaces."""


def suggest_hostname(text: str) -> str:
    """Turn arbitrary text into a valid hostname suggestion, e.g. ``Şube Router`` → ``Sube-Router``.

    Returns ``"Device"`` if nothing usable remains.
    """
    ascii_text = unicodedata.normalize("NFKD", text.translate(_TRANSLIT))
    ascii_text = ascii_text.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "-", ascii_text).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    cleaned = re.sub(r"^[^A-Za-z]+", "", cleaned)[:63].rstrip("-")
    return cleaned or "Device"
