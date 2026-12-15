"""Import a device from ``show running-config`` output, as one undoable command."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from pydantic import ValidationError

from netrix.app.commands import Command, CommandError, Context, next_hostname
from netrix.core.io.cli_import import apply_running_config, guess_model
from netrix.core.io.running_config import Note, RunningConfig, parse_running_config
from netrix.core.library import create_device
from netrix.core.model import Device, Origin, OriginSource, Point, Project, VlanDef
from netrix.core.model.patch import Patch


@dataclass(frozen=True, slots=True)
class ImportPlan:
    patch: Patch
    device_id: uuid.UUID
    hostname: str
    model_ref: str
    created: bool
    new_vlans: tuple[int, ...]
    notes: tuple[Note, ...]


def _find(project: Project, hostname: str | None) -> Device | None:
    if not hostname:
        return None
    wanted = hostname.lower()
    return next((d for d in project.devices.values() if d.hostname.lower() == wanted), None)


def plan_import(ctx: Context, text: str, position: Point, *, model_ref: str | None = None,
                device_id: uuid.UUID | None = None) -> ImportPlan:
    """Work out the patch for importing ``text``.

    The device with the same hostname is updated; otherwise a new device is created, of
    ``model_ref`` or of the model guessed from the interface names.
    """
    cfg: RunningConfig = parse_running_config(text)
    if cfg.is_empty:
        raise CommandError("import_empty")
    existing = _find(ctx.project, cfg.hostname)
    created = existing is None
    if existing is not None:
        device = existing
    else:
        model = model_ref or guess_model(cfg, ctx.registry)
        if model is None or model not in ctx.registry:
            raise CommandError("import_unknown_model", hostname=cfg.hostname or "?")
        definition = ctx.registry.get(model)
        hostname = cfg.hostname or next_hostname(ctx.project, definition.hostname_prefix)
        device = create_device(definition, hostname, position).model_copy(update={
            "id": device_id or uuid.uuid4(),
            "origin": Origin(source=OriginSource.CLI_IMPORT)})
    try:
        updated, notes = apply_running_config(device, cfg, ctx.registry)
    except (ValidationError, ValueError) as exc:
        raise CommandError("import_invalid", reason=str(exc).splitlines()[0]) from exc
    vlans: dict[int, VlanDef | None] = {}
    for vlan_id, name in sorted(cfg.vlans.items()):
        current = ctx.project.vlans.get(vlan_id)
        if current is None:
            vlans[vlan_id] = VlanDef(id=vlan_id, name=name or f"VLAN{vlan_id:04d}")
        elif name and name != current.name:
            vlans[vlan_id] = VlanDef(id=vlan_id, name=name)
    patch = Patch(devices={updated.id: updated}, vlans=vlans)
    return ImportPlan(patch, updated.id, updated.hostname, updated.model_ref, created,
                      tuple(v for v in vlans if v not in ctx.project.vlans),
                      tuple(sorted([*cfg.notes, *notes], key=lambda n: (n.line == 0, n.line))))


@dataclass(frozen=True)
class ImportRunningConfig(Command):
    text: str
    position: Point = field(default_factory=Point)
    model_ref: str | None = None
    device_id: uuid.UUID = field(default_factory=uuid.uuid4)
    code = "import_running_config"

    def plan(self, ctx: Context) -> Patch:
        return plan_import(ctx, self.text, self.position, model_ref=self.model_ref,
                           device_id=self.device_id).patch
