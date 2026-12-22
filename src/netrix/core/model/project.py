"""The project: root of the normalized topology model shared by every input workflow."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from ipaddress import IPv4Network
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from netrix.core.model.base import ModelBase, VlanId, new_id
from netrix.core.model.device import Device, OriginSource
from netrix.core.model.link import Endpoint, Link
from netrix.core.model.text import ShortName, SingleLine, VlanName

CURRENT_SCHEMA_VERSION = 2
MAX_DEVICES = 2000
MAX_LINKS = 8000


def _now() -> datetime:
    return datetime.now(UTC)


class IntegrityError(ValueError):
    """The topology references something that does not exist or reuses an interface."""


def check_integrity(devices: Mapping[uuid.UUID, Device], links: Mapping[uuid.UUID, Link],
                    vlans: Mapping[int, VlanDef]) -> None:
    """Structural rules every project must satisfy. Raises :class:`IntegrityError`."""
    for key, device in devices.items():
        if key != device.id:
            msg = f"device key {key} does not match device id {device.id}"
            raise IntegrityError(msg)
    for vlan_key, vlan in vlans.items():
        if vlan_key != vlan.id:
            msg = f"VLAN key {vlan_key} does not match VLAN id {vlan.id}"
            raise IntegrityError(msg)
    used: dict[tuple[uuid.UUID, str], uuid.UUID] = {}
    for key, link in links.items():
        if key != link.id:
            msg = f"link key {key} does not match link id {link.id}"
            raise IntegrityError(msg)
        for end in link.endpoints():
            _check_endpoint(devices, link.id, end)
            slot = (end.device_id, end.interface)
            if slot in used:
                msg = (f"interface {end.interface} is used by two links "
                       f"({used[slot]} and {link.id})")
                raise IntegrityError(msg)
            used[slot] = link.id


def _check_endpoint(devices: Mapping[uuid.UUID, Device], link_id: uuid.UUID,
                    end: Endpoint) -> None:
    device = devices.get(end.device_id)
    if device is None:
        msg = f"link {link_id} refers to a missing device {end.device_id}"
        raise IntegrityError(msg)
    iface = device.interfaces.get(end.interface)
    if iface is None:
        msg = f"link {link_id} refers to missing interface {device.hostname} {end.interface}"
        raise IntegrityError(msg)
    if not iface.is_connectable:
        msg = f"{device.hostname} {end.interface} is not a physical port"
        raise IntegrityError(msg)


class VlanDef(ModelBase):
    """A VLAN in the project's catalogue. Which switches carry it follows from port settings."""

    id: VlanId
    name: VlanName


class AddressPlan(ModelBase):
    """A named address block used for planning (not an interface address)."""

    name: ShortName
    network: IPv4Network


class ProjectMeta(ModelBase):
    description: SingleLine | None = None
    author: SingleLine | None = None
    source: OriginSource = OriginSource.USER


class Project(ModelBase):
    """A Netrix project. Integrity rules here are structural; network problems are findings."""

    schema_version: Literal[2] = 2
    id: uuid.UUID = Field(default_factory=new_id)
    name: ShortName
    created_at: AwareDatetime = Field(default_factory=_now)
    modified_at: AwareDatetime = Field(default_factory=_now)
    devices: dict[uuid.UUID, Device] = Field(default_factory=dict, max_length=MAX_DEVICES)
    links: dict[uuid.UUID, Link] = Field(default_factory=dict, max_length=MAX_LINKS)
    vlans: dict[int, VlanDef] = Field(default_factory=dict, max_length=4094)
    address_plans: list[AddressPlan] = Field(default_factory=list, max_length=1000)
    metadata: ProjectMeta = Field(default_factory=ProjectMeta)

    @model_validator(mode="after")
    def _integrity(self) -> Self:
        check_integrity(self.devices, self.links, self.vlans)
        return self

    # --- derived lookups (never stored) -------------------------------------------------

    def link_at(self, device_id: uuid.UUID, interface: str) -> Link | None:
        """Return the link plugged into an interface, if any."""
        for link in self.links.values():
            for end in link.endpoints():
                if end.device_id == device_id and end.interface == interface:
                    return link
        return None

    def device_by_hostname(self, hostname: str) -> Device | None:
        """Case-insensitive hostname lookup (IOS hostnames are case-insensitive)."""
        wanted = hostname.lower()
        return next((d for d in self.devices.values() if d.hostname.lower() == wanted), None)
