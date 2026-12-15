"""Add devices and links recognised in a picture, as one undoable command."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from netrix.app.commands import Command, CommandError, Context, _hostname_taken, next_hostname
from netrix.core.analysis.cabling import CablingError, recommend_cable
from netrix.core.library import create_device
from netrix.core.model import (
    Device,
    Endpoint,
    Interface,
    Link,
    Medium,
    Origin,
    OriginSource,
    Point,
)
from netrix.core.model.patch import Patch


@dataclass(frozen=True, slots=True)
class ProposedDevice:
    hostname: str
    model_ref: str
    position: Point
    confidence: float
    device_id: uuid.UUID = field(default_factory=uuid.uuid4)


@dataclass(frozen=True)
class AddRecognizedTopology(Command):
    """Create reviewed proposals. Links get the first free compatible ports and the
    recommended cable; a link with no free compatible port pair is skipped."""

    devices: tuple[ProposedDevice, ...]
    links: tuple[tuple[int, int], ...] = ()
    code = "add_recognized_topology"

    def plan(self, ctx: Context) -> Patch:
        return self.plan_with_skipped(ctx)[0]

    def plan_with_skipped(self, ctx: Context) -> tuple[Patch, list[tuple[int, int]]]:
        if not self.devices:
            raise CommandError("import_empty")
        created: list[Device] = []
        taken: set[str] = set()
        for proposal in self.devices:
            if proposal.model_ref not in ctx.registry:
                raise CommandError("unknown_model", model=proposal.model_ref)
            definition = ctx.registry.get(proposal.model_ref)
            hostname = proposal.hostname
            if _hostname_taken(ctx.project, hostname) or hostname.lower() in taken:
                hostname = _free_name(ctx, definition.hostname_prefix, taken)
            taken.add(hostname.lower())
            device = create_device(definition, hostname, proposal.position).model_copy(update={
                "id": proposal.device_id,
                "origin": Origin(source=OriginSource.IMAGE_IMPORT,
                                 confidence=max(0.0, min(1.0, proposal.confidence)),
                                 needs_review=True)})
            created.append(device)
        links: dict[uuid.UUID, Link] = {}
        used: set[tuple[uuid.UUID, str]] = set()
        skipped = []
        for a_index, b_index in self.links:
            a, b = created[a_index], created[b_index]
            link = _cable(ctx, a, b, used)
            if link is None:
                skipped.append((a_index, b_index))
                continue
            links[link.id] = link
            used |= {(link.a.device_id, link.a.interface), (link.b.device_id, link.b.interface)}
        return Patch(devices={d.id: d for d in created}, links=links), skipped


def _free_name(ctx: Context, prefix: str, taken: set[str]) -> str:
    n = 0
    while True:
        name = f"{prefix}{n}"
        if not _hostname_taken(ctx.project, name) and name.lower() not in taken:
            return name
        n += 1


def _ports(device: Device, used: set[tuple[uuid.UUID, str]]) -> list[Interface]:
    ports = [i for i in device.interfaces.values()
             if i.is_connectable and i.medium is not Medium.WIRELESS
             and (device.id, i.name) not in used]
    # Copper before serial, and uplinks (GigabitEthernet) last on switches with FastEthernet.
    return sorted(ports, key=lambda i: (i.medium is Medium.SERIAL,
                                        i.name.startswith("GigabitEthernet")
                                        and any(p.name.startswith("FastEthernet")
                                                for p in device.interfaces.values())))


def _cable(ctx: Context, a: Device, b: Device, used: set[tuple[uuid.UUID, str]]
           ) -> Link | None:
    for a_port in _ports(a, used):
        for b_port in _ports(b, used):
            try:
                rec = recommend_cable(ctx.registry, a, a_port, b, b_port)
            except CablingError:
                continue
            return Link(a=Endpoint(device_id=a.id, interface=a_port.name),
                        b=Endpoint(device_id=b.id, interface=b_port.name), cable=rec.cable,
                        dce_end="a" if rec.dce_on_first else None)
    return None


__all__ = ["AddRecognizedTopology", "ProposedDevice", "next_hostname"]
