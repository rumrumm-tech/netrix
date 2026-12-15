"""Turns ProjectService notifications into Qt signals for widgets."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from netrix.app.project_service import ProjectService
from netrix.core.model.patch import ChangeSet


class ProjectBridge(QObject):
    """Qt-side view of a :class:`ProjectService`.

    ``changed`` carries the ChangeSet; ``history_changed`` fires when undo/redo availability or
    the modified flag may have changed.
    """

    changed = Signal(object)
    history_changed = Signal()

    def __init__(self, service: ProjectService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self._unsubscribe = service.subscribe(self._on_change)

    def _on_change(self, changes: ChangeSet) -> None:
        self.changed.emit(changes)
        self.history_changed.emit()

    def notify_saved(self) -> None:
        """Call after saving so the modified indicator updates."""
        self.history_changed.emit()

    def detach(self) -> None:
        self._unsubscribe()
