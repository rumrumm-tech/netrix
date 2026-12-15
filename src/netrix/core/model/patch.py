"""Patches: the unit of change applied to a project.

A patch lists the new value for every touched entry (``None`` removes it). Applying a patch
first checks structural integrity on the would-be state and only then commits, so a rejected
patch leaves the project untouched. :func:`inverse` captures the current values of the same
entries, which is exactly what undo needs.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field

from netrix.core.model.device import Device
from netrix.core.model.link import Link
from netrix.core.model.project import Project, VlanDef, check_integrity
from netrix.core.model.text import ShortName


@dataclass(frozen=True)
class Patch:
    devices: Mapping[uuid.UUID, Device | None] = field(default_factory=dict)
    links: Mapping[uuid.UUID, Link | None] = field(default_factory=dict)
    vlans: Mapping[int, VlanDef | None] = field(default_factory=dict)
    name: ShortName | None = None

    @property
    def is_empty(self) -> bool:
        return not (self.devices or self.links or self.vlans or self.name is not None)


@dataclass(frozen=True)
class ChangeSet:
    """What a patch touched, for listeners (canvas, panels, analysis)."""

    devices: frozenset[uuid.UUID] = frozenset()
    links: frozenset[uuid.UUID] = frozenset()
    vlans: frozenset[int] = frozenset()
    project: bool = False

    @classmethod
    def of(cls, patch: Patch) -> ChangeSet:
        return cls(frozenset(patch.devices), frozenset(patch.links), frozenset(patch.vlans),
                   patch.name is not None)

    @classmethod
    def everything(cls, project: Project) -> ChangeSet:
        return cls(frozenset(project.devices), frozenset(project.links),
                   frozenset(project.vlans), True)


def _merged[K, V](current: Mapping[K, V], changes: Mapping[K, V | None]) -> dict[K, V]:
    result = dict(current)
    for key, value in changes.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = value
    return result


def inverse(project: Project, patch: Patch) -> Patch:
    """The patch that restores the entries ``patch`` would change."""
    return Patch(
        devices={k: project.devices.get(k) for k in patch.devices},
        links={k: project.links.get(k) for k in patch.links},
        vlans={k: project.vlans.get(k) for k in patch.vlans},
        name=project.name if patch.name is not None else None,
    )


def apply_patch(project: Project, patch: Patch) -> ChangeSet:
    """Apply ``patch`` in place. Raises IntegrityError (project unchanged) if invalid."""
    devices = _merged(project.devices, patch.devices)
    links = _merged(project.links, patch.links)
    vlans = _merged(project.vlans, patch.vlans)
    check_integrity(devices, links, vlans)
    # Entries were validated when they were built; write the containers without re-running
    # whole-project validation a second time.
    project.__dict__["devices"] = devices
    project.__dict__["links"] = links
    project.__dict__["vlans"] = vlans
    if patch.name is not None:
        project.name = patch.name
    return ChangeSet.of(patch)
