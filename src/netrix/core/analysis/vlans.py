"""Parsing VLAN lists typed by the user, e.g. ``10,20-22`` (the IOS ``allowed vlan`` form)."""

from __future__ import annotations

MAX_VLAN = 4094


class VlanListError(ValueError):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


def parse_vlan_list(text: str) -> list[int] | None:
    """``""``/``all`` → None (all VLANs), ``none`` → [], otherwise the sorted VLAN numbers."""
    cleaned = text.strip().lower().replace(" ", "")
    if cleaned in {"", "all"}:
        return None
    if cleaned == "none":
        return []
    vlans: set[int] = set()
    for part in cleaned.split(","):
        low, dash, high = part.partition("-")
        if not low.isdigit() or (dash and not high.isdigit()):
            raise VlanListError(part or text)
        start, end = int(low), int(high) if dash else int(low)
        if not 1 <= start <= end <= MAX_VLAN:
            raise VlanListError(part)
        vlans.update(range(start, end + 1))
    return sorted(vlans)
