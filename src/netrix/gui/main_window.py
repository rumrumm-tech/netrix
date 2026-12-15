"""Main window: toolbar, menus, device library, workspace, properties and output panels."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStyle,
    QToolBar,
    QWidget,
)

from netrix import APP_NAME, TAGLINE, __version__
from netrix.app.settings import Language, Settings, SettingsStore, UserMode
from netrix.core.library import DeviceRegistry
from netrix.gui.canvas.view import TopologyScene, TopologyView
from netrix.gui.i18n import LanguageManager
from netrix.gui.panels.library import DeviceLibraryPanel
from netrix.gui.panels.output import OutputPanel
from netrix.gui.panels.properties import PropertiesPanel


class MainWindow(QMainWindow):
    """Top-level window. Holds no networking logic; it only wires widgets and services."""

    def __init__(
        self,
        settings: Settings,
        store: SettingsStore,
        languages: LanguageManager,
        registry: DeviceRegistry,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self._store = store
        self._languages = languages
        self.registry = registry
        self.setObjectName("mainWindow")
        self.resize(1400, 860)

        self.scene = TopologyScene(self)
        self.view = TopologyView(self.scene, self)
        self.setCentralWidget(self.view)

        self.library_panel = DeviceLibraryPanel(registry, self)
        self.properties_panel = PropertiesPanel(self)
        self.output_panel = OutputPanel(self)
        self.library_dock = self._dock("libraryDock", self.library_panel,
                                       Qt.DockWidgetArea.LeftDockWidgetArea)
        self.properties_dock = self._dock("propertiesDock", self.properties_panel,
                                          Qt.DockWidgetArea.RightDockWidgetArea)
        self.output_dock = self._dock("outputDock", self.output_panel,
                                      Qt.DockWidgetArea.BottomDockWidgetArea)

        self._create_actions()
        self._create_menus()
        self._create_toolbar()
        self.zoom_label = QLabel(self)
        self.mode_label = QLabel(self)
        self.statusBar().addPermanentWidget(self.mode_label)
        self.statusBar().addPermanentWidget(self.zoom_label)
        self.view.zoom_changed.connect(self._update_zoom_label)
        self.retranslate()

    # --- construction ------------------------------------------------------------------

    def _dock(self, name: str, widget: QWidget, area: Qt.DockWidgetArea) -> QDockWidget:
        dock = QDockWidget(self)
        dock.setObjectName(name)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                         | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(area, dock)
        return dock

    def _action(self, icon: QStyle.StandardPixmap | None = None,
                shortcut: QKeySequence.StandardKey | str | None = None,
                *, enabled: bool = True) -> QAction:
        action = QAction(self)
        if icon is not None:
            action.setIcon(self.style().standardIcon(icon))
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        action.setEnabled(enabled)
        return action

    def _create_actions(self) -> None:
        sp = QStyle.StandardPixmap
        keys = QKeySequence.StandardKey
        # Actions whose feature is not implemented yet stay disabled: the UI never claims
        # to do something it cannot.
        self.act_new = self._action(sp.SP_FileIcon, keys.New, enabled=False)
        self.act_open = self._action(sp.SP_DialogOpenButton, keys.Open, enabled=False)
        self.act_save = self._action(sp.SP_DialogSaveButton, keys.Save, enabled=False)
        self.act_import = self._action(sp.SP_ArrowDown, enabled=False)
        self.act_export = self._action(sp.SP_ArrowUp, enabled=False)
        self.act_undo = self._action(sp.SP_ArrowBack, keys.Undo, enabled=False)
        self.act_redo = self._action(sp.SP_ArrowForward, keys.Redo, enabled=False)
        self.act_zoom_in = self._action(None, keys.ZoomIn)
        self.act_zoom_out = self._action(None, keys.ZoomOut)
        self.act_zoom_reset = self._action(None, "Ctrl+0")
        self.act_analyze = self._action(sp.SP_BrowserReload, "F5", enabled=False)
        self.act_generate = self._action(sp.SP_FileDialogDetailedView, "F6", enabled=False)
        self.act_quit = self._action(None, keys.Quit)
        self.act_about = self._action(None)

        self.act_zoom_in.triggered.connect(self.view.zoom_in)
        self.act_zoom_out.triggered.connect(self.view.zoom_out)
        self.act_zoom_reset.triggered.connect(self.view.reset_zoom)
        self.act_quit.triggered.connect(self.close)
        self.act_about.triggered.connect(self._show_about)

        self.language_group = QActionGroup(self)
        self.act_lang = {lang: self._checkable(self.language_group, lang == self.settings.language)
                         for lang in Language}
        for lang, action in self.act_lang.items():
            action.triggered.connect(lambda _=False, lang=lang: self.change_language(lang))

        self.mode_group = QActionGroup(self)
        self.act_mode = {mode: self._checkable(self.mode_group, mode == self.settings.mode)
                         for mode in UserMode}
        for mode, action in self.act_mode.items():
            action.triggered.connect(lambda _=False, mode=mode: self.change_mode(mode))

    def _checkable(self, group: QActionGroup, checked: bool) -> QAction:
        action = QAction(self)
        action.setCheckable(True)
        action.setChecked(checked)
        group.addAction(action)
        return action

    def _create_menus(self) -> None:
        bar = self.menuBar()
        self.menu_file = bar.addMenu("")
        self.menu_file.addActions([self.act_new, self.act_open, self.act_save])
        self.menu_file.addSeparator()
        self.menu_file.addActions([self.act_import, self.act_export])
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_quit)
        self.menu_edit = bar.addMenu("")
        self.menu_edit.addActions([self.act_undo, self.act_redo])
        self.menu_view = bar.addMenu("")
        self.menu_view.addActions([self.act_zoom_in, self.act_zoom_out, self.act_zoom_reset])
        self.menu_view.addSeparator()
        for dock in (self.library_dock, self.properties_dock, self.output_dock):
            self.menu_view.addAction(dock.toggleViewAction())
        self.menu_tools = bar.addMenu("")
        self.menu_tools.addActions([self.act_analyze, self.act_generate])
        self.menu_settings = bar.addMenu("")
        self.menu_language = QMenu(self)
        self.menu_language.addActions(list(self.act_lang.values()))
        self.menu_mode = QMenu(self)
        self.menu_mode.addActions(list(self.act_mode.values()))
        self.menu_settings.addMenu(self.menu_language)
        self.menu_settings.addMenu(self.menu_mode)
        self.menu_help = bar.addMenu("")
        self.menu_help.addAction(self.act_about)

    def _create_toolbar(self) -> None:
        self.toolbar = QToolBar(self)
        self.toolbar.setObjectName("mainToolbar")
        self.toolbar.setMovable(False)
        self.toolbar.addActions([self.act_new, self.act_open, self.act_save])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_import, self.act_export])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_undo, self.act_redo])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_zoom_out, self.act_zoom_reset, self.act_zoom_in])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_analyze, self.act_generate])
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

    # --- behaviour ---------------------------------------------------------------------

    def change_language(self, language: Language) -> None:
        """Switch the UI language at runtime and remember the choice."""
        self.settings.language = language
        self._languages.set_language(language)
        self.act_lang[language].setChecked(True)
        self._store.save(self.settings)

    def change_mode(self, mode: UserMode) -> None:
        """Switch between Education and Professional presentation modes."""
        self.settings.mode = mode
        self.act_mode[mode].setChecked(True)
        self._store.save(self.settings)
        self._update_mode_label()

    def _update_zoom_label(self, zoom: float | None = None) -> None:
        value = self.view.zoom if zoom is None else zoom
        self.zoom_label.setText(self.tr("Zoom: %1%").replace("%1", str(round(value * 100))))

    def _update_mode_label(self) -> None:
        names = {UserMode.EDUCATION: self.tr("Education mode"),
                 UserMode.PROFESSIONAL: self.tr("Professional mode")}
        self.mode_label.setText(names[self.settings.mode])

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            self.tr("About Netrix"),
            f"<b>{APP_NAME}</b> {__version__}<br>{TAGLINE}<br><br>"
            + self.tr("Network topology design and configuration assistant.")
            + "<br>" + self.tr("Open source under the MIT licence.")
            + "<br><br>" + self.tr("Netrix is not affiliated with Cisco Systems."),
        )

    def retranslate(self) -> None:
        """Set every visible string; called at start-up and on language change."""
        self.setWindowTitle(f"{APP_NAME} — {TAGLINE}")
        self.library_dock.setWindowTitle(self.tr("Device Library"))
        self.properties_dock.setWindowTitle(self.tr("Properties"))
        self.output_dock.setWindowTitle(self.tr("Configuration and Analysis"))
        self.toolbar.setWindowTitle(self.tr("Main Toolbar"))
        texts = {
            self.act_new: self.tr("&New Project"), self.act_open: self.tr("&Open Project…"),
            self.act_save: self.tr("&Save Project"), self.act_import: self.tr("&Import…"),
            self.act_export: self.tr("&Export…"), self.act_undo: self.tr("&Undo"),
            self.act_redo: self.tr("&Redo"), self.act_zoom_in: self.tr("Zoom &In"),
            self.act_zoom_out: self.tr("Zoom &Out"), self.act_zoom_reset: self.tr("&Actual Size"),
            self.act_analyze: self.tr("&Analyze Topology"),
            self.act_generate: self.tr("&Generate Configuration"),
            self.act_quit: self.tr("&Quit"), self.act_about: self.tr("&About Netrix"),
            self.act_lang[Language.TURKISH]: "Türkçe",
            self.act_lang[Language.ENGLISH]: "English",
            self.act_mode[UserMode.EDUCATION]: self.tr("&Education"),
            self.act_mode[UserMode.PROFESSIONAL]: self.tr("&Professional"),
        }
        for action, text in texts.items():
            action.setText(text)
        self.menu_file.setTitle(self.tr("&File"))
        self.menu_edit.setTitle(self.tr("&Edit"))
        self.menu_view.setTitle(self.tr("&View"))
        self.menu_tools.setTitle(self.tr("&Tools"))
        self.menu_settings.setTitle(self.tr("&Settings"))
        self.menu_language.setTitle(self.tr("&Language"))
        self.menu_mode.setTitle(self.tr("&Mode"))
        self.menu_help.setTitle(self.tr("&Help"))
        self._update_zoom_label()
        self._update_mode_label()
        self.statusBar().showMessage(self.tr("Ready"))

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._store.save(self.settings)
        super().closeEvent(event)


def active_window() -> MainWindow | None:
    """Return the running main window, if any (used by tests and dialogs)."""
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, MainWindow):
            return widget
    return None
