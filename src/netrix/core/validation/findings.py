"""Findings: network problems the validator reports. Codes are stable; the GUI translates them."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import IntEnum


class Severity(IntEnum):
    """Ordered so that sorting puts errors first."""

    ERROR = 0
    WARNING = 1
    INFO = 2


@dataclass(frozen=True, slots=True)
class Finding:
    """One problem. ``params`` holds plain strings for the message (hostnames, addresses …)."""

    code: str
    severity: Severity
    device_id: uuid.UUID | None = None
    interface: str | None = None
    params: dict[str, str] = field(default_factory=dict, compare=False, hash=False)
    related: tuple[uuid.UUID, ...] = ()
    link_id: uuid.UUID | None = None

    def sort_key(self) -> tuple[int, str, str, str]:
        return (self.severity, self.code, self.params.get("hostname", ""), self.interface or "")
