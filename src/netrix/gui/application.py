"""Creates the QApplication, applies theme and language, and shows the main window."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtWidgets import QApplication

from netrix import APP_ID, APP_NAME, __version__
from netrix.app.logging_setup import configure_logging
from netrix.app.recovery import RecoveryStore
from netrix.app.settings import SettingsStore
from netrix.core.io.native import FILE_SUFFIX
from netrix.core.library import DeviceRegistry
from netrix.gui.i18n import LanguageManager
from netrix.gui.icons import app_icon
from netrix.gui.main_window import MainWindow
from netrix.gui.theme.dark import apply_dark_theme

log = logging.getLogger(__name__)


def run(argv: Sequence[str]) -> int:
    """Run the application event loop."""
    configure_logging()
    app = QApplication(list(argv))
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    apply_dark_theme(app)
    app.setWindowIcon(app_icon())

    store = SettingsStore()
    settings = store.load()
    languages = LanguageManager(app)
    languages.set_language(settings.language)

    window = MainWindow(settings, store, languages, DeviceRegistry.builtin(),
                        recovery=RecoveryStore())
    window.show()
    window.offer_recovery()
    project_files = [a for a in app.arguments()[1:] if a.lower().endswith(FILE_SUFFIX)]
    if project_files:  # "Open with" from the file manager, or `netrix lab.netrix`
        window.open_project(Path(project_files[0]))
    log.info("started", extra={"version": __version__, "platform": sys.platform})
    return app.exec()
