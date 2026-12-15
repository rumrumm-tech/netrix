"""Netrix dark theme: Fusion style, a dark palette and a small style sheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Neon green on green-black, matching the Netrix logo.
BACKGROUND = QColor("#0b120e")
SURFACE = QColor("#101a14")
SURFACE_ALT = QColor("#16241c")
BORDER = QColor("#1f3a2a")
TEXT = QColor("#e3f5ea")
TEXT_MUTED = QColor("#8aa898")
PLACEHOLDER = QColor("#55705f")
ACCENT = QColor("#2bf57a")
ACCENT_SOFT = QColor("#46fc88")
ACCENT_DIM = QColor("#0f5c31")
ON_ACCENT = QColor("#03140a")
CANVAS = QColor("#070d0a")
GRID_MINOR = QColor("#0f1913")
GRID_MAJOR = QColor("#16271d")
ERROR = QColor("#ff5d6c")
WARNING = QColor("#ffc145")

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
QLineEdit, QSpinBox, QComboBox {{
    background: {SURFACE.name()}; border: 1px solid {BORDER.name()}; border-radius: 4px;
    padding: 3px 6px;
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {ACCENT.name()}; }}
QPushButton {{
    background: {SURFACE_ALT.name()}; border: 1px solid {ACCENT_DIM.name()}; border-radius: 4px;
    padding: 5px 14px;
}}
QPushButton:hover {{ border: 1px solid {ACCENT.name()}; color: {ACCENT_SOFT.name()}; }}
QPushButton:pressed {{ background: {ACCENT_DIM.name()}; }}
QToolButton:checked {{ background: {ACCENT_DIM.name()}; border-radius: 4px; }}
QHeaderView::section {{
    background: {SURFACE_ALT.name()}; border: none; border-bottom: 1px solid {BORDER.name()};
    padding: 4px;
}}
QMenu {{ background: {SURFACE.name()}; border: 1px solid {BORDER.name()}; }}
QMenu::item:selected, QMenuBar::item:selected {{
    background: {ACCENT_DIM.name()}; color: {ACCENT_SOFT.name()};
}}
QScrollBar:vertical, QScrollBar:horizontal {{ background: {BACKGROUND.name()}; border: none; }}
QScrollBar::handle {{ background: {BORDER.name()}; border-radius: 4px; }}
QScrollBar::handle:hover {{ background: {ACCENT_DIM.name()}; }}
QCheckBox::indicator:checked {{ background: {ACCENT.name()}; border-radius: 2px; }}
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
        QPalette.ColorRole.PlaceholderText: PLACEHOLDER,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.Button: SURFACE_ALT,
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.BrightText: QColor("#ff6b6b"),
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: ON_ACCENT,
        QPalette.ColorRole.Link: ACCENT,
    }
    for role, color in roles.items():
        palette.setColor(role, color)
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                 QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, TEXT_MUTED)
    app.setPalette(palette)
    app.setStyleSheet(_STYLE_SHEET)
