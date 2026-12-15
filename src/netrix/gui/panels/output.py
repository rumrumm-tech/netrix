"""Bottom panel: generated CLI, validation findings and analysis output."""

from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QPlainTextEdit, QTabWidget, QTreeWidget, QWidget


class OutputPanel(QTabWidget):
    """Tabs for CLI output, findings and analysis."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cli_view = QPlainTextEdit(self)
        self.cli_view.setReadOnly(True)
        self.cli_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.findings_view = QTreeWidget(self)
        self.findings_view.setColumnCount(5)
        self.findings_view.setRootIsDecorated(False)
        self.analysis_view = QPlainTextEdit(self)
        self.analysis_view.setReadOnly(True)
        self.addTab(self.cli_view, "")
        self.addTab(self.findings_view, "")
        self.addTab(self.analysis_view, "")
        self.retranslate()

    def retranslate(self) -> None:
        self.setTabText(0, self.tr("CLI Commands"))
        self.setTabText(1, self.tr("Findings"))
        self.setTabText(2, self.tr("Analysis"))
        self.findings_view.setHeaderLabels([
            self.tr("Severity"), self.tr("Device"), self.tr("Interface"),
            self.tr("Problem"), self.tr("Suggestion"),
        ])

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
