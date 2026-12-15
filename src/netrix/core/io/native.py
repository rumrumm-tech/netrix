"""Native ``.netrix`` project files: versioned JSON, validated on load, written atomically."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from netrix.core.io.files import FileTooLargeError, atomic_write_text, read_text_limited
from netrix.core.model.migrations import MigrationError, NewerVersionError, migrate
from netrix.core.model.project import Project

log = logging.getLogger(__name__)

FILE_SUFFIX = ".netrix"
MAX_PROJECT_BYTES = 20 * 1024 * 1024
_MAX_REPORTED_ERRORS = 20


@dataclass
class ProjectFileError(Exception):
    """A project file could not be opened. ``details`` lists field-level problems."""

    reason: str
    path: str
    details: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        lines = [f"{self.path}: {self.reason}", *self.details]
        return "\n".join(lines)


def dumps(project: Project) -> str:
    """Serialize a project to its file representation."""
    return project.model_dump_json(indent=2) + "\n"


def loads(text: str, path: str = "<memory>") -> Project:
    """Parse, migrate and validate project file text."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProjectFileError("not valid JSON", path, [str(exc)]) from exc
    except RecursionError as exc:
        raise ProjectFileError("the project is nested too deeply", path) from exc
    if not isinstance(data, dict):
        raise ProjectFileError("not a Netrix project (top level must be an object)", path)
    try:
        data = migrate(data)
    except NewerVersionError as exc:
        raise ProjectFileError("written by a newer version of Netrix", path, [str(exc)]) from exc
    except MigrationError as exc:
        raise ProjectFileError("not a Netrix project", path, [str(exc)]) from exc
    try:
        return Project.model_validate(data)
    except ValidationError as exc:
        details = [f"{'.'.join(str(p) for p in err['loc']) or '(root)'}: {err['msg']}"
                   for err in exc.errors()[:_MAX_REPORTED_ERRORS]]
        raise ProjectFileError("the project contains invalid data", path, details) from exc
    except RecursionError as exc:
        raise ProjectFileError("the project is nested too deeply", path) from exc


def save_project(project: Project, path: Path) -> None:
    """Write ``project`` to ``path`` atomically, keeping the previous file as ``.bak``."""
    atomic_write_text(Path(path), dumps(project), backup=True)
    log.info("project saved", extra={"path": str(path), "devices": len(project.devices)})


def load_project(path: Path) -> Project:
    """Read a project file. Raises :class:`ProjectFileError` with a readable reason."""
    path = Path(path)
    try:
        text = read_text_limited(path, MAX_PROJECT_BYTES)
    except FileTooLargeError as exc:
        raise ProjectFileError("the file is too large", str(path), [str(exc)]) from exc
    except UnicodeDecodeError as exc:
        raise ProjectFileError("the file is not UTF-8 text", str(path)) from exc
    except OSError as exc:
        raise ProjectFileError("the file cannot be read", str(path), [str(exc)]) from exc
    project = loads(text, str(path))
    log.info("project loaded", extra={"path": str(path), "devices": len(project.devices)})
    return project
