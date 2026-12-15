"""The Netrix application icon (the logo), shipped in ``netrix/data/icons``."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from PySide6.QtGui import QIcon


def icon_path() -> Path:
    return Path(str(resources.files("netrix") / "data" / "icons" / "netrix.png"))


def app_icon() -> QIcon:
    """The logo as a QIcon; empty if the file is missing (the app still runs)."""
    return QIcon(str(icon_path()))
