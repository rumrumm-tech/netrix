"""Cable engine: which cable fits two ports, and which ports are still free.

Copper Ethernet follows the classic MDI/MDI-X rule: routers and hosts are MDI, switches and
access points are MDI-X. Like-to-like needs a crossover cable, unlike needs straight-through.
(Modern Auto-MDIX hides this on real gear; Packet Tracer and CCNA exams still expect it.)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from netrix.core.library import Category, DeviceRegistry
from netrix.core.model import CableType, Device, Interface, Medium, Project


class Reason(StrEnum):
    """Why a cable was chosen; the GUI explains it in Education mode."""

    SERIAL = "serial"
    FIBER = "fiber"
    LIKE_DEVICES = "like_devices"
    UNLIKE_DEVICES = "unlike_devices"


class CablingError(ValueError):
    """The two ports cannot be connected with any cable."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CableRecommendation:
    cable: CableType
    reason: Reason
    dce_on_first: bool = False


_MDIX_CATEGORIES = {Category.SWITCH, Category.WIRELESS}


def _is_mdix(registry: DeviceRegistry, device: Device) -> bool:
    return registry.get(device.model_ref).category in _MDIX_CATEGORIES


def recommend_cable(registry: DeviceRegistry, a: Device, a_port: Interface,
                    b: Device, b_port: Interface) -> CableRecommendation:
    """Recommend a cable between two ports or raise :class:`CablingError`."""
    media = {a_port.medium, b_port.medium}
    if Medium.WIRELESS in media or Medium.VIRTUAL in media:
        raise CablingError("not_cable_port")
    if media == {Medium.SERIAL}:
        return CableRecommendation(CableType.SERIAL, Reason.SERIAL, dce_on_first=True)
    if Medium.SERIAL in media:
        raise CablingError("medium_mismatch")
    if media == {Medium.FIBER}:
        return CableRecommendation(CableType.FIBER, Reason.FIBER)
    if Medium.FIBER in media:
        raise CablingError("medium_mismatch")
    if _is_mdix(registry, a) == _is_mdix(registry, b):
        return CableRecommendation(CableType.COPPER_CROSSOVER, Reason.LIKE_DEVICES)
    return CableRecommendation(CableType.COPPER_STRAIGHT, Reason.UNLIKE_DEVICES)


def free_ports(project: Project, device: Device) -> list[Interface]:
    """Connectable ports of ``device`` that no link uses, in definition order."""
    used = {end.interface for link in project.links.values() for end in link.endpoints()
            if end.device_id == device.id}
    return [i for i in device.interfaces.values()
            if i.is_connectable and i.medium is not Medium.WIRELESS and i.name not in used]


def compatible_free_ports(project: Project, registry: DeviceRegistry, a: Device,
                          a_port: Interface, b: Device) -> list[Interface]:
    """Free ports of ``b`` that can be cabled to ``a_port``."""
    result = []
    for port in free_ports(project, b):
        try:
            recommend_cable(registry, a, a_port, b, port)
        except CablingError:
            continue
        result.append(port)
    return result
