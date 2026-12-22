"""ProjectService: owns the open project, applies commands and notifies listeners."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from netrix.app.commands import Command, CommandError, Context
from netrix.app.undo import Entry, UndoStack
from netrix.core.io.native import FILE_SUFFIX, load_project, save_project
from netrix.core.library import DeviceRegistry
from netrix.core.model import Project
from netrix.core.model.patch import ChangeSet, apply_patch, inverse
from netrix.core.model.project import IntegrityError

log = logging.getLogger(__name__)

Listener = Callable[[ChangeSet], None]


class ProjectService:
    """The single entry point for changing a project. The GUI only calls this."""

    def __init__(self, registry: DeviceRegistry, project: Project | None = None) -> None:
        self.registry = registry
        self.project = project or Project(name="Untitled")
        self.path: Path | None = None
        self.history = UndoStack()
        self._listeners: list[Listener] = []

    # --- listeners ------------------------------------------------------------------------

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        """Call ``listener`` after every change. Returns an unsubscribe function."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _notify(self, changes: ChangeSet) -> None:
        for listener in list(self._listeners):
            listener(changes)

    # --- commands -------------------------------------------------------------------------

    def execute(self, command: Command) -> ChangeSet:
        """Plan and apply ``command``; raises CommandError and leaves the project unchanged."""
        forward = command.plan(Context(self.project, self.registry))
        if forward.is_empty:
            return ChangeSet()
        backward = inverse(self.project, forward)
        try:
            changes = apply_patch(self.project, forward)
        except IntegrityError as exc:
            raise CommandError("integrity", reason=str(exc)) from exc
        self.history.push(Entry(command, forward, backward))
        self._touch()
        log.info("command", extra={"command": command.code})
        self._notify(changes)
        return changes

    def undo(self) -> ChangeSet | None:
        entry = self.history.take_undo()
        if entry is None:
            return None
        changes = apply_patch(self.project, entry.backward)
        self._touch()
        self._notify(changes)
        return changes

    def redo(self) -> ChangeSet | None:
        entry = self.history.take_redo()
        if entry is None:
            return None
        changes = apply_patch(self.project, entry.forward)
        self._touch()
        self._notify(changes)
        return changes

    def _touch(self) -> None:
        self.project.__dict__["modified_at"] = datetime.now(UTC)

    # --- files ----------------------------------------------------------------------------

    @property
    def is_modified(self) -> bool:
        return not self.history.is_clean

    def new_project(self, name: str = "Untitled") -> None:
        self._replace(Project(name=name), None)

    def open(self, path: Path) -> None:
        """Load a project file (ProjectFileError on failure; the current project stays)."""
        self._replace(load_project(path), Path(path))

    def restore(self, project: Project, path: Path | None) -> None:
        """Show recovered work. It counts as unsaved, and saving goes to its original file."""
        self._replace(project, path, saved=False)

    def save(self, path: Path | None = None) -> Path:
        """Save to ``path`` (or the current path). Adds the .netrix suffix if missing."""
        target = Path(path) if path is not None else self.path
        if target is None:
            msg = "no file name given"
            raise ValueError(msg)
        if target.suffix != FILE_SUFFIX:
            target = target.with_name(target.name + FILE_SUFFIX)
        save_project(self.project, target)
        self.path = target
        self.history.mark_clean()
        return target

    def _replace(self, project: Project, path: Path | None, *, saved: bool = True) -> None:
        self.project = project
        self.path = path
        self.history.clear()
        if not saved:
            self.history.mark_dirty()
        self._notify(ChangeSet.everything(project))
