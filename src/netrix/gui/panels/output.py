"""Bottom panel: generated CLI, validation findings and analysis output."""

from __future__ import annotations

import uuid

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QBrush, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.core.model import Project
from netrix.core.validation import Finding, Severity
from netrix.gui.explain import finding_texts, severity_name
from netrix.gui.theme import dark

MAX_PROBLEM_WIDTH = 560

SEVERITY_COLOURS = {
    Severity.ERROR: dark.ERROR,
    Severity.WARNING: dark.WARNING,
    Severity.INFO: dark.TEXT_MUTED,
}


class CliView(QWidget):
    """Generated configuration with copy and save buttons. The text is read-only."""

    save_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.text = QPlainTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.hint = QLabel(self)
        self.hint.setWordWrap(True)
        self.copy_button = QPushButton(self)
        self.save_button = QPushButton(self)
        for button in (self.copy_button, self.save_button):
            button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy)
        self.save_button.clicked.connect(self.save_requested)
        bar = QHBoxLayout()
        bar.addWidget(self.hint, 1)
        bar.addWidget(self.copy_button)
        bar.addWidget(self.save_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(bar)
        layout.addWidget(self.text)

    def set_text(self, text: str) -> None:
        self.text.setPlainText(text)
        for button in (self.copy_button, self.save_button):
            button.setEnabled(bool(text.strip()))

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text.toPlainText())


class OutputPanel(QTabWidget):
    """Tabs for CLI output, findings and analysis."""

    finding_activated = Signal(object)  # device id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cli = CliView(self)
        self.cli_view = self.cli.text
        self.findings_view = QTreeWidget(self)
        self.findings_view.setColumnCount(5)
        self.findings_view.setRootIsDecorated(False)
        self.findings_view.setAlternatingRowColors(True)
        self.findings_view.itemActivated.connect(self._activated)
        self.analysis_view = QPlainTextEdit(self)
        self.analysis_view.setReadOnly(True)
        self.analysis_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.analysis_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.addTab(self.cli, "")
        self.addTab(self.findings_view, "")
        self.addTab(self.analysis_view, "")
        self._findings: list[Finding] = []
        self._project: Project | None = None
        self.retranslate()

    def show_findings(self, project: Project, findings: list[Finding]) -> None:
        self._findings, self._project = findings, project
        self._fill_findings()

    def _fill_findings(self) -> None:
        self.findings_view.clear()
        project = self._project
        for finding in self._findings:
            problem, suggestion = finding_texts(finding)
            device = project.devices.get(finding.device_id) if (
                project and finding.device_id) else None
            item = QTreeWidgetItem([
                severity_name(finding.severity), device.hostname if device else "",
                finding.interface or "", problem, suggestion,
            ])
            item.setForeground(0, QBrush(SEVERITY_COLOURS[finding.severity]))
            item.setData(0, Qt.ItemDataRole.UserRole, finding.device_id)
            for column in (3, 4):
                item.setToolTip(column, item.text(column))
            self.findings_view.addTopLevelItem(item)
        for column in range(4):
            self.findings_view.resizeColumnToContents(column)
        if self.findings_view.columnWidth(3) > MAX_PROBLEM_WIDTH:
            self.findings_view.setColumnWidth(3, MAX_PROBLEM_WIDTH)
        self._update_tab_title()

    def _activated(self, item: QTreeWidgetItem, _column: int) -> None:
        device_id = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(device_id, uuid.UUID):
            self.finding_activated.emit(device_id)

    def _update_tab_title(self) -> None:
        errors = sum(1 for f in self._findings if f.severity is Severity.ERROR)
        title = self.tr("Findings")
        self.setTabText(1, f"{title} ({len(self._findings)})" if self._findings else title)
        self.tabBar().setTabTextColor(1, dark.ERROR if errors else dark.TEXT)

    def retranslate(self) -> None:
        self.setTabText(0, self.tr("CLI Commands"))
        self.setTabText(2, self.tr("Analysis"))
        self.findings_view.setHeaderLabels([
            self.tr("Severity"), self.tr("Device"), self.tr("Interface"),
            self.tr("Problem"), self.tr("Suggestion"),
        ])
        self.cli.copy_button.setText(self.tr("Copy"))
        self.cli.save_button.setText(self.tr("Save to File…"))
        self.cli.hint.setText(self.tr(
            "Select routers or switches and press F6 to generate their configuration. "
            "Netrix never sends commands to a device: review them, then paste."))
        self._fill_findings()

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)
