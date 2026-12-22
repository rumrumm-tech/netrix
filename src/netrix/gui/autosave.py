"""Writes the recovery file shortly after changes and tells which old ones are orphaned."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, QTimer

from netrix.app.project_service import ProjectService
from netrix.app.recovery import RecoveredWork, RecoveryStore
from netrix.gui.bridge import ProjectBridge

log = logging.getLogger(__name__)

AUTOSAVE_DELAY_MS = 3000


def _lock(file: Path) -> QLockFile:
    lock = QLockFile(str(file) + ".lock")
    lock.setStaleLockTime(0)  # stale only if the process that made it is gone
    return lock


class AutoSaver(QObject):
    """Autosave of one window. The lock tells other Netrix windows that this one is alive."""

    def __init__(self, service: ProjectService, bridge: ProjectBridge, store: RecoveryStore,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self.store = store
        self._lock: QLockFile | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(AUTOSAVE_DELAY_MS)
        self.timer.timeout.connect(self.write_now)
        bridge.history_changed.connect(self._changed)

    def _changed(self) -> None:
        if not self.service.is_modified:
            self.clear()
        elif not self.timer.isActive():  # keep running, so constant edits still get saved
            self.timer.start()

    def write_now(self) -> None:
        self.timer.stop()
        if not self.service.is_modified:
            return
        try:
            self.store.directory.mkdir(parents=True, exist_ok=True)
            if self._lock is None:
                self._lock = _lock(self.store.file)
                self._lock.tryLock(0)
            self.store.write(self.service.project, self.service.path)
        except OSError as exc:  # autosave must never disturb the user's work
            log.warning("autosave failed", extra={"error": str(exc)})

    def clear(self) -> None:
        self.timer.stop()
        self.store.clear()

    def close(self) -> None:
        """Normal exit: nothing to recover."""
        self.clear()
        if self._lock is not None:
            self._lock.unlock()
            self._lock = None

    def orphans(self) -> list[RecoveredWork]:
        """Work left by windows that no longer run, newest first. Unreadable files are kept."""
        found = []
        for file in self.store.others():
            lock = _lock(file)
            if not lock.tryLock(0):
                continue  # another Netrix window is using it
            lock.unlock()
            work = self.store.read(file)
            if work is not None:
                found.append(work)
        return found
