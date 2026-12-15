"""Netrix dark theme: Fusion style, a dark palette and a small style sheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

BACKGROUND = QColor("#1e2127")
SURFACE = QColor("#262a31")
SURFACE_ALT = QColor("#2d323a")
BORDER = QColor("#3a404a")
TEXT = QColor("#e6e9ef")
TEXT_MUTED = QColor("#9aa3b2")
ACCENT = QColor("#3d8bfd")
CANVAS = QColor("#1a1d22")
GRID_MINOR = QColor("#23272e")
GRID_MAJOR = QColor("#2c313a")

_STYLE_SHEET = f"""
QMainWindow::separator {{ background: {BORDER.name()}; width: 1px; height: 1px; }}
QDockWidget::title {{ background: {SURFACE_ALT.name()}; padding: 6px 8px; }}
QToolBar {{ background: {SURFACE.name()}; border: none; spacing: 2px; padding: 4px; }}
QStatusBar {{ background: {SURFACE.name()}; color: {TEXT_MUTED.name()}; }}
QTabBar::tab {{ background: {SURFACE.name()}; padding: 6px 14px; border: none; }}
QTabBar::tab:selected {{
    background: {SURFACE_ALT.name()}; border-bottom: 2px solid {ACCENT.name()};
}}
QTreeView, QPlainTextEdit, QListView {{ background: {SURFACE.name()}; border: none; }}
"""


def apply_dark_theme(app: QApplication) -> None:
    """Apply the dark theme to the whole application."""
    app.setStyle("Fusion")
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: BACKGROUND,
        QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: SURFACE,
        QPalette.ColorRole.AlternateBase: SURFACE_ALT,
        QPalette.ColorRole.ToolTipBase: SURFACE_ALT,
        QPalette.ColorRole.ToolTipText: TEXT,
        QPalette.ColorRole.PlaceholderText: TEXT_MUTED,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.Button: SURFACE_ALT,
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.BrightText: QColor("#ff6b6b"),
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: QColor("#ffffff"),
        QPalette.ColorRole.Link: ACCENT,
    }
    for role, color in roles.items():
        palette.setColor(role, color)
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                 QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, TEXT_MUTED)
    app.setPalette(palette)
    app.setStyleSheet(_STYLE_SHEET)
