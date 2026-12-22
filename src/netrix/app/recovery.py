"""Autosave: keeps unsaved work in a recovery folder so a crash loses at most a few seconds.

Each running window owns one file. It is removed on save and on a normal exit, so a file that
is still there when Netrix starts, and whose window is gone, holds work that was lost. The
user's own ``.netrix`` file is never written here.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import platformdirs

from netrix import APP_ID
from netrix.core.io.files import atomic_write_text, read_text_limited
from netrix.core.io.native import MAX_PROJECT_BYTES, ProjectFileError, dumps, loads
from netrix.core.model import Project

log = logging.getLogger(__name__)

RECOVERY_SUFFIX = ".recovery.json"


def default_recovery_dir() -> Path:
    return Path(platformdirs.user_data_dir(APP_ID, appauthor=False)) / "recovery"


@dataclass(frozen=True, slots=True)
class RecoveredWork:
    file: Path
    saved_at: datetime
    original: Path | None  # the .netrix file the work belongs to, if it was ever saved
    project: Project


class RecoveryStore:
    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or default_recovery_dir()
        self.file = self.directory / f"{uuid.uuid4().hex}{RECOVERY_SUFFIX}"

    def write(self, project: Project, original: Path | None) -> None:
        """Store the current state. Raises OSError if the disk refuses it."""
        atomic_write_text(self.file, json.dumps({
            "saved_at": datetime.now(UTC).isoformat(),
            "original": str(original) if original is not None else None,
            "project": dumps(project),
        }, ensure_ascii=False))

    def clear(self) -> None:
        """Forget this window's autosave: the work is saved or was discarded on purpose."""
        self.discard(self.file)

    @staticmethod
    def discard(file: Path) -> None:
        try:
            file.unlink(missing_ok=True)
        except OSError as exc:
            log.warning("recovery file not removed", extra={"path": str(file), "error": str(exc)})

    def others(self) -> list[Path]:
        """Autosaves of other windows, newest first."""
        if not self.directory.is_dir():
            return []
        found = [p for p in self.directory.glob(f"*{RECOVERY_SUFFIX}") if p != self.file]
        return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)

    @staticmethod
    def read(file: Path) -> RecoveredWork | None:
        """The work in ``file``, or None if it cannot be read."""
        try:
            # JSON inside JSON escapes quotes and line breaks, so allow for some growth.
            data = json.loads(read_text_limited(file, MAX_PROJECT_BYTES * 2))
            original = data["original"]
            return RecoveredWork(file, datetime.fromisoformat(data["saved_at"]),
                                 Path(original) if original else None,
                                 loads(data["project"], str(file)))
        except (OSError, ValueError, KeyError, TypeError, ProjectFileError) as exc:
            log.warning("recovery file ignored", extra={"path": str(file), "error": str(exc)})
            return None
