"""Runtime UI language switching with Qt translators.

Source strings are English. Turkish comes from ``netrix/data/i18n/netrix_tr.qm``; Qt's own
dialog strings come from the ``qtbase`` catalogue shipped with PySide6.
"""

from __future__ import annotations

import logging
from importlib import resources
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QLibraryInfo, QLocale, QTranslator

from netrix.app.settings import Language

log = logging.getLogger(__name__)


def translations_dir() -> Path:
    """Directory holding Netrix's compiled ``.qm`` catalogues."""
    return Path(str(resources.files("netrix") / "data" / "i18n"))


class LanguageManager:
    """Installs and removes translators so the whole UI follows one language."""

    def __init__(self, app: QCoreApplication) -> None:
        self._app = app
        self._translators: list[QTranslator] = []
        self.language: Language = Language.ENGLISH

    def set_language(self, language: Language) -> bool:
        """Switch to ``language``. Returns False if its catalogue is missing (UI stays English)."""
        for translator in self._translators:
            self._app.removeTranslator(translator)
        self._translators.clear()
        self.language = language
        QLocale.setDefault(QLocale(language.value))
        if language is Language.ENGLISH:
            self._deliver_language_change()
            return True

        ok = True
        own = QTranslator(self._app)
        if own.load(f"netrix_{language.value}", str(translations_dir())):
            self._install(own)
        else:
            log.warning("missing translation catalogue", extra={"language": language.value})
            ok = False
        qt = QTranslator(self._app)
        qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if qt.load(f"qtbase_{language.value}", qt_dir):
            self._install(qt)
        self._deliver_language_change()
        return ok

    @staticmethod
    def _deliver_language_change() -> None:
        # Qt posts LanguageChange to widgets; deliver it now so the UI is consistent as soon
        # as this method returns.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LanguageChange)

    def _install(self, translator: QTranslator) -> None:
        self._app.installTranslator(translator)
        self._translators.append(translator)

