"""User settings, stored as a small JSON file in the platform's config directory."""

from __future__ import annotations

import json
import logging
from enum import StrEnum
from pathlib import Path

import platformdirs
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from netrix import APP_ID
from netrix.core.io.files import atomic_write_text, read_text_limited

log = logging.getLogger(__name__)

SETTINGS_FILE = "settings.json"
_MAX_SETTINGS_BYTES = 256 * 1024
_MAX_RECENT = 10


class Language(StrEnum):
    """User interface language."""

    TURKISH = "tr"
    ENGLISH = "en"


class UserMode(StrEnum):
    """Presentation mode. The core produces the same results in both modes."""

    EDUCATION = "education"
    PROFESSIONAL = "professional"


class LineEnding(StrEnum):
    """Line ending used when CLI configurations are exported to files."""

    LF = "lf"
    CRLF = "crlf"


class Settings(BaseModel):
    """Persistent user preferences. Unknown keys are ignored so newer files still load."""

    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    language: Language = Language.TURKISH
    mode: UserMode = UserMode.EDUCATION
    export_line_ending: LineEnding = LineEnding.LF
    recent_projects: list[str] = Field(default_factory=list, max_length=_MAX_RECENT)

    def add_recent(self, path: str) -> None:
        """Move ``path`` to the top of the recent-projects list."""
        items = [p for p in self.recent_projects if p != path]
        self.recent_projects = [path, *items][:_MAX_RECENT]


def default_config_dir() -> Path:
    """Return the per-user configuration directory for Netrix."""
    return Path(platformdirs.user_config_dir(APP_ID, appauthor=False))


class SettingsStore:
    """Loads and saves :class:`Settings`. A damaged file falls back to defaults."""

    def __init__(self, directory: Path | None = None) -> None:
        self.path = (directory or default_config_dir()) / SETTINGS_FILE

    def load(self) -> Settings:
        """Read settings from disk, returning defaults if the file is missing or invalid."""
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(read_text_limited(self.path, _MAX_SETTINGS_BYTES))
            return Settings.model_validate(data)
        except (OSError, ValueError, ValidationError) as exc:
            log.warning("settings file ignored", extra={"path": str(self.path), "error": str(exc)})
            return Settings()

    def save(self, settings: Settings) -> None:
        """Write settings atomically."""
        atomic_write_text(self.path, settings.model_dump_json(indent=2) + "\n")
