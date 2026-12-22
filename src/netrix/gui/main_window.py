"""Main window: toolbar, menus, device library, workspace, properties and output panels.

The window holds no networking logic. It turns user gestures into commands, runs them through
the ProjectService and shows the results.
"""

from __future__ import annotations

import uuid
from ipaddress import IPv4Address
from pathlib import Path

from PySide6.QtCore import QDateTime, QEvent, QLocale, QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QColor, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStyle,
    QTabWidget,
    QToolBar,
    QToolButton,
    QWidget,
)

from netrix import APP_NAME, TAGLINE, __version__
from netrix.app.cli_import import ImportPlan, ImportRunningConfig, plan_import
from netrix.app.commands import (
    AddDevice,
    Command,
    CommandError,
    Connect,
    Context,
    RemoveSelection,
)
from netrix.app.commands import MoveDevices as MoveDevicesCommand
from netrix.app.image_import import AddRecognizedTopology, ProposedDevice
from netrix.app.project_service import ProjectService
from netrix.app.recovery import RecoveredWork, RecoveryStore
from netrix.app.settings import Language, Settings, SettingsStore, UserMode
from netrix.core.analysis.cabling import (
    CablingError,
    compatible_free_ports,
    free_ports,
    recommend_cable,
)
from netrix.core.analysis.dhcp import simulate
from netrix.core.analysis.routing import Ping, Trace
from netrix.core.config import ConfigGenerator, GenerationError
from netrix.core.config.generator import natural_key
from netrix.core.io.files import atomic_write_text
from netrix.core.io.native import FILE_SUFFIX, ProjectFileError
from netrix.core.io.running_config import split_configs
from netrix.core.library import DeviceRegistry
from netrix.core.model import Device, Endpoint, Interface, Point
from netrix.core.model.patch import ChangeSet
from netrix.core.model.services import Protocol
from netrix.core.validation import Finding, Severity, summarize, validate
from netrix.core.vision import recognize as vision
from netrix.core.vision.recognize import Recognition
from netrix.gui import export
from netrix.gui.analysis_text import matrix_text, ping_text, routing_table_text, services_text
from netrix.gui.autosave import AutoSaver
from netrix.gui.bridge import ProjectBridge
from netrix.gui.canvas.items import DeviceItem, snap
from netrix.gui.canvas.view import TopologyScene, TopologyView
from netrix.gui.dialogs.cli_import import CliImportDialog
from netrix.gui.dialogs.image_import import ImageImportDialog
from netrix.gui.dialogs.ping import PingDialog
from netrix.gui.dialogs.routing import RoutingDialog
from netrix.gui.dialogs.services import ServicesDialog
from netrix.gui.explain import render_config
from netrix.gui.i18n import LanguageManager
from netrix.gui.icons import app_icon, icon_path
from netrix.gui.import_text import import_report
from netrix.gui.messages import cable_name, cable_reason, cabling_error, command_name, error_text
from netrix.gui.panels.library import DeviceLibraryPanel
from netrix.gui.panels.output import OutputPanel
from netrix.gui.panels.properties import PropertiesPanel
from netrix.gui.panels.vlans import VlanPanel
from netrix.gui.theme import dark

ANALYSIS_DELAY_MS = 250
STATUS_TIMEOUT_MS = 8000


class MainWindow(QMainWindow):
    """Top-level window."""

    def __init__(
        self,
        settings: Settings,
        store: SettingsStore,
        languages: LanguageManager,
        registry: DeviceRegistry,
        *,
        service: ProjectService | None = None,
        recovery: RecoveryStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self._store = store
        self._languages = languages
        self.registry = registry
        self.service = service or ProjectService(registry)
        self.bridge = ProjectBridge(self.service, self)
        self.autosaver = AutoSaver(self.service, self.bridge, recovery, self) \
            if recovery is not None else None
        self._connect_source: tuple[uuid.UUID, str] | None = None
        self.generator = ConfigGenerator(registry)
        self.findings: list[Finding] = []
        self._cli_scope: list[uuid.UUID] | None = None
        self.routing_dialog: RoutingDialog | None = None
        self.services_dialog: ServicesDialog | None = None
        self.pt_guide_box: QMessageBox | None = None
        self._analysis_timer = QTimer(self)
        self._analysis_timer.setSingleShot(True)
        self._analysis_timer.setInterval(ANALYSIS_DELAY_MS)
        self._analysis_timer.timeout.connect(self.refresh_analysis)
        self.setObjectName("mainWindow")
        self.resize(1400, 860)

        self.scene = TopologyScene(registry, self)
        self.view = TopologyView(self.scene, self)
        self.setCentralWidget(self.view)

        self.library_panel = DeviceLibraryPanel(registry, self)
        self.vlan_panel = VlanPanel(self)
        self.properties_panel = PropertiesPanel(registry, self)
        self.output_panel = OutputPanel(self)
        # Library and VLANs share the left side as two tabs at the top (no close buttons).
        self.sidebar = QTabWidget(self)
        self.sidebar.setObjectName("sidebarTabs")
        self.sidebar.setDocumentMode(True)
        self.sidebar.addTab(self.library_panel, "")
        self.sidebar.addTab(self.vlan_panel, "")
        self.library_dock = self._dock("libraryDock", self.sidebar,
                                       Qt.DockWidgetArea.LeftDockWidgetArea)
        self.library_dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.library_dock.setTitleBarWidget(QWidget(self.library_dock))
        self.properties_dock = self._dock("propertiesDock", self.properties_panel,
                                          Qt.DockWidgetArea.RightDockWidgetArea)
        self.output_dock = self._dock("outputDock", self.output_panel,
                                      Qt.DockWidgetArea.BottomDockWidgetArea)

        self._create_actions()
        self._create_menus()
        self._create_toolbar()
        self._create_status_labels()
        self._wire()
        self.scene.reset(self.service.project)
        self.vlan_panel.show_project(self.service.project)
        self.retranslate()
        self.refresh_analysis()

    # --- construction ------------------------------------------------------------------

    def _create_status_labels(self) -> None:
        self.zoom_label = QLabel(self)
        self.mode_label = QLabel(self)
        self.findings_label = QLabel(self)
        self.statusBar().addPermanentWidget(self.findings_label)
        self.statusBar().addPermanentWidget(self.mode_label)
        self.statusBar().addPermanentWidget(self.zoom_label)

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
        self.act_new = self._action(sp.SP_FileIcon, keys.New)
        self.act_open = self._action(sp.SP_DialogOpenButton, keys.Open)
        self.act_save = self._action(sp.SP_DialogSaveButton, keys.Save)
        self.act_save_as = self._action(None, keys.SaveAs)
        self.act_import = self._action(sp.SP_ArrowDown)
        self.act_import_files = self._action(None, "Ctrl+I")
        self.act_import_paste = self._action(None, "Ctrl+Shift+I")
        self.act_pt_guide = self._action(None)
        self.act_import_image = self._action(None)
        self.act_export = self._action(sp.SP_ArrowUp)
        self.act_export_png = self._action(None, "Ctrl+E")
        self.act_export_svg = self._action(None)
        self.act_export_configs = self._action(None, "Ctrl+Shift+E")
        self.act_export_html = self._action(None)
        self.act_export_pdf = self._action(None)
        self.act_export_csv = self._action(None)
        self.act_analyze = self._action(sp.SP_BrowserReload, "F5")
        self.act_generate = self._action(sp.SP_FileDialogDetailedView, "F6")
        self.act_route_table = self._action(None, "F7")
        self.act_services = self._action(None, "F8")
        self.act_ping = self._action(sp.SP_MediaPlay, "Ctrl+P")
        self.act_matrix = self._action(None, "Ctrl+Shift+P")
        self.act_undo = self._action(sp.SP_ArrowBack, keys.Undo)
        self.act_redo = self._action(sp.SP_ArrowForward, keys.Redo)
        self.act_delete = self._action(sp.SP_TrashIcon, keys.Delete)
        self.act_connect = self._action(sp.SP_CommandLink, "C")
        self.act_connect.setCheckable(True)
        self.act_zoom_in = self._action(None, keys.ZoomIn)
        self.act_zoom_out = self._action(None, keys.ZoomOut)
        self.act_zoom_reset = self._action(None, "Ctrl+0")
        self.act_quit = self._action(None, keys.Quit)
        self.setWindowIcon(app_icon())
        self.act_about = self._action(None)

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
        self.menu_file.addActions([self.act_new, self.act_open, self.act_save, self.act_save_as])
        self.menu_file.addSeparator()
        self.menu_export = QMenu(self)
        self.menu_export.addActions([self.act_export_png, self.act_export_svg])
        self.menu_export.addSeparator()
        self.menu_export.addAction(self.act_export_configs)
        self.menu_export.addSeparator()
        self.menu_export.addActions([self.act_export_html, self.act_export_pdf,
                                     self.act_export_csv])
        self.act_export.setMenu(self.menu_export)
        self.menu_import = QMenu(self)
        self.menu_import.addActions([self.act_import_files, self.act_import_paste,
                                     self.act_import_image])
        self.menu_import.addSeparator()
        self.menu_import.addAction(self.act_pt_guide)
        self.act_import.setMenu(self.menu_import)
        self.menu_file.addActions([self.act_import, self.act_export])
        self.menu_file.addSeparator()
        self.menu_file.addAction(self.act_quit)
        self.menu_edit = bar.addMenu("")
        self.menu_edit.addActions([self.act_undo, self.act_redo])
        self.menu_edit.addSeparator()
        self.menu_edit.addActions([self.act_connect, self.act_delete])
        self.menu_view = bar.addMenu("")
        self.menu_view.addActions([self.act_zoom_in, self.act_zoom_out, self.act_zoom_reset])
        self.menu_view.addSeparator()
        for dock in (self.properties_dock, self.output_dock):
            self.menu_view.addAction(dock.toggleViewAction())
        self.menu_tools = bar.addMenu("")
        self.menu_tools.addActions([self.act_analyze, self.act_generate])
        self.menu_tools.addSeparator()
        self.menu_tools.addActions([self.act_route_table, self.act_services, self.act_ping,
                                    self.act_matrix])
        self.menu_settings = bar.addMenu("")
        self.menu_language = QMenu(self)
        self.menu_language.addActions(list(self.act_lang.values()))
        self.menu_mode = QMenu(self)
        self.menu_mode.addActions(list(self.act_mode.values()))
        self.menu_settings.addMenu(self.menu_language)
        self.menu_settings.addMenu(self.menu_mode)
        self.menu_help = bar.addMenu("")
        self.menu_help.addAction(self.act_pt_guide)
        self.menu_help.addAction(self.act_about)

    def _create_toolbar(self) -> None:
        self.toolbar = QToolBar(self)
        self.toolbar.setObjectName("mainToolbar")
        self.toolbar.setMovable(False)
        self.toolbar.addActions([self.act_new, self.act_open, self.act_save])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_import, self.act_export])
        for action in (self.act_import, self.act_export):
            button = self.toolbar.widgetForAction(action)
            if isinstance(button, QToolButton):
                button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_undo, self.act_redo])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_connect, self.act_delete])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_zoom_out, self.act_zoom_reset, self.act_zoom_in])
        self.toolbar.addSeparator()
        self.toolbar.addActions([self.act_analyze, self.act_generate, self.act_ping])
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

    def _wire(self) -> None:
        self.act_new.triggered.connect(self.new_project)
        self.act_open.triggered.connect(self.open_project)
        self.act_save.triggered.connect(self.save_project)
        self.act_save_as.triggered.connect(self.save_project_as)
        self.act_undo.triggered.connect(self.undo)
        self.act_redo.triggered.connect(self.redo)
        self.act_delete.triggered.connect(self.delete_selection)
        self.act_connect.toggled.connect(self.set_connect_mode)
        self.act_zoom_in.triggered.connect(self.view.zoom_in)
        self.act_zoom_out.triggered.connect(self.view.zoom_out)
        self.act_zoom_reset.triggered.connect(self.view.reset_zoom)
        self.act_quit.triggered.connect(self.close)
        self.act_about.triggered.connect(self._show_about)
        self.view.zoom_changed.connect(self._update_zoom_label)
        self.view.device_dropped.connect(self.add_device)
        self.view.connect_clicked.connect(self._connect_clicked)
        self.view.connect_cancelled.connect(self._cancel_connect)
        self.library_panel.activated.connect(self._add_at_centre)
        self.scene.move_requested.connect(
            lambda moves: self.run_command(MoveDevicesCommand(moves)))
        self.scene.selectionChanged.connect(self._selection_changed)
        self.properties_panel.command_requested.connect(self.run_command)
        self.vlan_panel.command_requested.connect(self.run_command)
        self.properties_panel.input_error.connect(self._show_error)
        self.bridge.changed.connect(self._project_changed)
        self.act_analyze.triggered.connect(self.analyze)
        self.act_generate.triggered.connect(self.generate_config)
        self.act_route_table.triggered.connect(self.show_routing_table)
        self.act_services.triggered.connect(self.show_services)
        self.act_ping.triggered.connect(self.ping)
        self.act_matrix.triggered.connect(self.reachability_matrix)
        self.properties_panel.routing_requested.connect(self.open_routing_dialog)
        self.properties_panel.services_requested.connect(self.open_services_dialog)
        self.output_panel.finding_activated.connect(self.focus_device)
        self.act_import_files.triggered.connect(self.import_config_files)
        self.act_import_paste.triggered.connect(self.paste_config)
        self.act_pt_guide.triggered.connect(lambda _=False: self.show_pt_guide())
        self.act_import_image.triggered.connect(self.import_image)
        for action, kind in ((self.act_export_png, "png"), (self.act_export_svg, "svg"),
                             (self.act_export_configs, "zip"), (self.act_export_html, "html"),
                             (self.act_export_pdf, "pdf"), (self.act_export_csv, "csv")):
            action.triggered.connect(lambda _=False, kind=kind: self.export(kind))
        self.output_panel.cli.save_requested.connect(self.save_config)
        self.bridge.history_changed.connect(self._update_history_state)

    # --- commands ----------------------------------------------------------------------

    def run_command(self, command: Command) -> bool:
        """Execute ``command``; show a translated message if it is rejected."""
        try:
            self.service.execute(command)
        except CommandError as exc:
            self._show_error(error_text(exc))
            return False
        return True

    def _show_error(self, text: str) -> None:
        self.statusBar().showMessage(text, STATUS_TIMEOUT_MS)
        QMessageBox.warning(self, APP_NAME, text)

    def add_device(self, model_id: str, position: Point) -> uuid.UUID | None:
        command = AddDevice(model_id, position)
        return command.device_id if self.run_command(command) else None

    def _add_at_centre(self, model_id: str) -> None:
        centre = self.view.mapToScene(self.view.viewport().rect().center())
        self.add_device(model_id, Point(x=snap(centre.x()), y=snap(centre.y())))

    def delete_selection(self) -> None:
        devices, links = self.scene.selected_ids()
        if devices or links:
            self.run_command(RemoveSelection(frozenset(devices), frozenset(links)))

    def undo(self) -> None:
        self.service.undo()

    def redo(self) -> None:
        self.service.redo()

    def _project_changed(self, changes: ChangeSet) -> None:
        self.scene.sync(self.service.project, changes)
        self.properties_panel.project = self.service.project
        self.properties_panel.refresh()
        self.vlan_panel.show_project(self.service.project)
        self.scene.highlight_links({})
        if self.routing_dialog is not None:
            self.routing_dialog.refresh(self.service.project)
        if self.services_dialog is not None:
            self.services_dialog.refresh(self.service.project)
        self._analysis_timer.start()

    def _selection_changed(self) -> None:
        devices, links = self.scene.selected_ids()
        self.properties_panel.show_selection(self.service.project, devices, links)

    def _update_history_state(self) -> None:
        history = self.service.history
        self.act_undo.setEnabled(history.can_undo)
        self.act_redo.setEnabled(history.can_redo)
        undo_text, redo_text = self.tr("&Undo"), self.tr("&Redo")
        if history.can_undo:
            undo_text += f": {command_name(history.undo_code)}"
        if history.can_redo:
            redo_text += f": {command_name(history.redo_code)}"
        self.act_undo.setText(undo_text)
        self.act_redo.setText(redo_text)
        name = self.service.path.name if self.service.path else self.tr("Untitled")
        star = "*" if self.service.is_modified else ""
        self.setWindowTitle(f"{name}{star} — {APP_NAME}")

    # --- connecting --------------------------------------------------------------------

    def set_connect_mode(self, enabled: bool) -> None:
        self.act_connect.setChecked(enabled)
        self.view.set_connect_mode(enabled)
        self._connect_source = None
        if enabled:
            self.statusBar().showMessage(self.tr("Connect: click the first device."))
        else:
            self.statusBar().clearMessage()

    def _cancel_connect(self) -> None:
        if self._connect_source is not None:
            self._connect_source = None
            self.view.end_rubber_band()
            self.statusBar().showMessage(self.tr("Connect: click the first device."))
        else:
            self.set_connect_mode(False)

    def choose_port(self, ports: list[Interface], where: QPoint) -> str | None:
        """Ask the user for a port. Tests replace this method."""
        menu = QMenu(self)
        for port in ports:
            action = menu.addAction(port.name)
            action.setData(port.name)
        chosen = menu.exec(where)
        return str(chosen.data()) if chosen is not None else None

    def _connect_clicked(self, item: DeviceItem, where: QPoint) -> None:
        device = self.service.project.devices.get(item.device_id)
        if device is None:
            return
        if self._connect_source is None:
            self._choose_first_port(item, device, where)
        elif self._connect_source[0] != device.id:
            self._choose_second_port(device, where)

    def _choose_first_port(self, item: DeviceItem, device: Device, where: QPoint) -> None:
        ports = free_ports(self.service.project, device)
        if not ports:
            self.statusBar().showMessage(
                self.tr("%1 has no free ports.").replace("%1", device.hostname),
                STATUS_TIMEOUT_MS)
            return
        port = self.choose_port(ports, where)
        if port is None:
            return
        self._connect_source = (device.id, port)
        self.view.start_rubber_band(item.pos())
        self.statusBar().showMessage(self.tr("Connect: click the second device."))

    def _choose_second_port(self, device: Device, where: QPoint) -> None:
        assert self._connect_source is not None
        source_id, source_port = self._connect_source
        project = self.service.project
        source = project.devices[source_id]
        ports = compatible_free_ports(project, self.registry, source,
                                      source.interfaces[source_port], device)
        if not ports:
            self.statusBar().showMessage(
                self.tr("%1 has no free port that fits %2.")
                .replace("%1", device.hostname).replace("%2", source_port), STATUS_TIMEOUT_MS)
            return
        port = self.choose_port(ports, where)
        if port is None:
            return
        self.connect_ports(source_id, source_port, device.id, port)
        self._connect_source = None
        self.view.end_rubber_band()

    def connect_ports(self, a_id: uuid.UUID, a_port: str, b_id: uuid.UUID, b_port: str) -> bool:
        """Connect two ports with the recommended cable and explain the choice."""
        project = self.service.project
        a, b = project.devices[a_id], project.devices[b_id]
        try:
            rec = recommend_cable(self.registry, a, a.interfaces[a_port], b, b.interfaces[b_port])
        except CablingError as exc:
            self._show_error(cabling_error(exc.code))
            return False
        command = Connect(Endpoint(device_id=a_id, interface=a_port),
                          Endpoint(device_id=b_id, interface=b_port), rec.cable,
                          dce_end="a" if rec.dce_on_first else None)
        if not self.run_command(command):
            return False
        message = self.tr("Connected with: %1").replace("%1", cable_name(rec.cable))
        if self.settings.mode is UserMode.EDUCATION:
            message += " — " + cable_reason(rec.reason)
        self.statusBar().showMessage(message, STATUS_TIMEOUT_MS * 2)
        return True

    # --- files -------------------------------------------------------------------------

    def maybe_save(self) -> bool:
        """Ask to save unsaved changes. Returns False if the user cancels."""
        if not self.service.is_modified:
            return True
        buttons = (QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                   | QMessageBox.StandardButton.Cancel)
        answer = QMessageBox.question(self, APP_NAME,
                                      self.tr("The project has unsaved changes. Save them?"),
                                      buttons)
        if answer == QMessageBox.StandardButton.Save:
            return self.save_project()
        return answer == QMessageBox.StandardButton.Discard

    def new_project(self) -> None:
        if self.maybe_save():
            self.service.new_project(self.tr("Untitled"))
            self._project_replaced()

    def open_project(self, path: Path | None = None) -> bool:
        if not self.maybe_save():
            return False
        if path is None:
            name, _ = QFileDialog.getOpenFileName(
                self, self.tr("Open Project"), "", self.tr("Netrix projects (*%1)")
                .replace("%1", FILE_SUFFIX))
            if not name:
                return False
            path = Path(name)
        try:
            self.service.open(path)
        except ProjectFileError as exc:
            QMessageBox.warning(self, APP_NAME, self.tr("The project could not be opened.")
                                + "\n\n" + str(exc))
            return False
        self._project_replaced()
        self.settings.add_recent(str(path))
        self._store.save(self.settings)
        return True

    def ask_recovery(self, work: RecoveredWork) -> bool | None:
        """Offer unsaved work from a crash. True: open it, False: delete it, None: later."""
        name = work.original.name if work.original is not None else work.project.name
        when = QLocale().toString(QDateTime.fromSecsSinceEpoch(int(work.saved_at.timestamp())),
                                  QLocale.FormatType.ShortFormat)
        box = QMessageBox(QMessageBox.Icon.Question, APP_NAME, self.tr(
            "Netrix did not close properly last time. Unsaved work was found:\n\n"
            "%1 (%2 devices, autosaved %3)\n\nDo you want to recover it?")
            .replace("%1", name).replace("%2", str(len(work.project.devices)))
            .replace("%3", when), parent=self)
        recover = box.addButton(self.tr("Recover"), QMessageBox.ButtonRole.AcceptRole)
        delete = box.addButton(self.tr("Delete"), QMessageBox.ButtonRole.DestructiveRole)
        later = box.addButton(self.tr("Ask Later"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(recover)
        box.setEscapeButton(later)
        box.exec()
        clicked = box.clickedButton()
        return True if clicked is recover else False if clicked is delete else None

    def offer_recovery(self) -> bool:
        """After a crash: let the user get unsaved work back. True if some was opened."""
        if self.autosaver is None:
            return False
        for work in self.autosaver.orphans():
            answer = self.ask_recovery(work)
            if answer is False:
                self.autosaver.store.discard(work.file)
            elif answer:
                self.service.restore(work.project, work.original)
                self._project_replaced()
                self.autosaver.write_now()  # safe in this window's file before the old one goes
                self.autosaver.store.discard(work.file)
                self.statusBar().showMessage(
                    self.tr("Work recovered. Save the project to keep it."),
                    STATUS_TIMEOUT_MS * 2)
                return True
        return False

    def _project_replaced(self) -> None:
        self.scene.reset(self.service.project)
        self.vlan_panel.show_project(self.service.project)
        self._update_history_state()
        self._cli_scope = None
        self.output_panel.cli.set_text("")
        self.refresh_analysis()

    # --- analysis and configuration -----------------------------------------------------

    def refresh_analysis(self) -> None:
        """Re-run validation (debounced after every change) and refresh generated CLI."""
        self._analysis_timer.stop()
        self.findings = validate(self.service.project, self.registry)
        self.output_panel.show_findings(self.service.project, self.findings)
        self._update_findings_label()
        if self._cli_scope is not None:
            self._show_config(self._cli_scope)

    def analyze(self) -> None:
        self.refresh_analysis()
        self.output_dock.show()
        self.output_panel.setCurrentIndex(1)

    def _update_findings_label(self) -> None:
        counts = summarize(self.findings)
        if not self.findings:
            self.findings_label.setText(self.tr("No problems found"))
            return
        self.findings_label.setText(
            self.tr("%1 errors, %2 warnings, %3 notes")
            .replace("%1", str(counts[Severity.ERROR]))
            .replace("%2", str(counts[Severity.WARNING]))
            .replace("%3", str(counts[Severity.INFO])))

    def generate_config(self) -> None:
        """Generate CLI for the selected routers/switches, or for all of them."""
        selected, _links = self.scene.selected_ids()
        devices = self.service.project.devices
        scope = [d for d in selected if d in devices and self.generator.supports(devices[d])]
        if not scope:
            scope = [d.id for d in devices.values() if self.generator.supports(d)]
        if not scope:
            self.statusBar().showMessage(
                self.tr("Add a router or switch to generate a configuration."),
                STATUS_TIMEOUT_MS)
            return
        self._cli_scope = scope
        self._show_config(scope)
        self.output_dock.show()
        self.output_panel.setCurrentIndex(0)

    def _show_config(self, scope: list[uuid.UUID]) -> None:
        project = self.service.project
        explain = self.settings.mode is UserMode.EDUCATION
        blocks: list[tuple[str, str]] = []
        for device_id in scope:
            if device_id not in project.devices:
                continue
            try:
                result = self.generator.generate(project, device_id)
            except GenerationError as exc:
                blocks.append(("", f"! {exc.code}"))
                continue
            blocks.append((result.hostname, render_config(result.lines, explain=explain)))
        blocks.sort(key=lambda block: block[0])
        separator = "\n" + "!" * 60 + "\n\n"
        self.output_panel.cli.set_text(separator.join(text for _name, text in blocks))

    def save_config(self) -> None:
        text = self.output_panel.cli.text.toPlainText()
        if not text.strip():
            return
        name, _ = QFileDialog.getSaveFileName(
            self, self.tr("Save Configuration"), self.service.project.name + ".txt",
            self.tr("Text files (*.txt)"))
        if not name:
            return
        try:
            atomic_write_text(Path(name), text)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, self.tr("The file could not be saved.")
                                + "\n\n" + str(exc))
            return
        self.statusBar().showMessage(self.tr("Saved: %1").replace("%1", name),
                                     STATUS_TIMEOUT_MS)

    # --- import ---------------------------------------------------------------------------

    MAX_IMPORT_BYTES = 2_000_000

    def ask_import_files(self) -> list[Path]:
        """Ask which configuration files to import (tests replace this)."""
        names, _ = QFileDialog.getOpenFileNames(
            self, self.tr("Import Running Configuration"), "",
            self.tr("Configuration files (*.txt *.cfg *.conf *.log);;All files (*)"))
        return [Path(name) for name in names]

    def ask_pasted_config(self) -> tuple[str, str | None] | None:
        """Show the paste dialog; returns (text, model or None) (tests replace this)."""
        dialog = CliImportDialog(self.registry, self)
        if dialog.exec() != CliImportDialog.DialogCode.Accepted:
            return None
        return dialog.text(), dialog.model_ref()

    def import_config_files(self) -> None:
        sources: list[tuple[str, str]] = []
        packet_tracer = False
        for path in self.ask_import_files():
            try:
                if path.stat().st_size > self.MAX_IMPORT_BYTES:
                    raise OSError(self.tr("The file is too large."))
                text = path.read_bytes().decode("utf-8", errors="replace")
            except OSError as exc:
                QMessageBox.warning(self, APP_NAME, self.tr("The file could not be read.")
                                    + "\n\n" + str(exc))
                continue
            if path.suffix.lower() in {".pkt", ".pka"} or text.startswith("\x00") \
                    or "\x00" in text[:4096]:
                packet_tracer = True
                continue
            sources.append((path.name, text))
        if packet_tracer:
            self.show_pt_guide(self.tr("Packet Tracer files are encrypted and cannot be read directly. Import the devices' running configurations instead:"))  # noqa: E501
        if sources:
            self.import_configs(sources)

    def paste_config(self) -> None:
        answer = self.ask_pasted_config()
        if answer is not None and answer[0].strip():
            self.import_configs([(self.tr("Pasted text"), answer[0])], answer[1])

    def _free_position(self) -> Point:
        devices = self.service.project.devices.values()
        if not devices:
            return Point()
        right = max(d.position.x for d in devices)
        top = min(d.position.y for d in devices)
        return Point(x=snap(right + 180.0), y=snap(top))

    def pt_guide_text(self) -> str:
        return self.tr("<ol><li>In Packet Tracer, click a router or switch and open the <b>CLI</b> tab.</li><li>Type <code>enable</code>, then <code>terminal length 0</code>, then <code>show running-config</code>.</li><li>Press <b>Copy</b> under the CLI window.</li><li>In Netrix choose File → Import → Paste Running Configuration (Ctrl+Shift+I) and paste. You can paste several devices one after another.</li><li>Draw the cables on the canvas, and enter PC addresses from their Desktop → IP Configuration.</li></ol>")  # noqa: E501

    def show_pt_guide(self, intro: str = "") -> None:
        """Non-modal help on bringing a Packet Tracer topology into Netrix."""
        box = QMessageBox(QMessageBox.Icon.Information, self.tr("Import from Packet Tracer"),
                          "", QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText((f"<p>{intro}</p>" if intro else "") + self.pt_guide_text())
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.open()
        self.pt_guide_box = box

    def import_configs(self, sources: list[tuple[str, str]], model_ref: str | None = None
                       ) -> list[ImportPlan]:
        """Import each text as one undoable step and show a report."""
        results: list[tuple[str, ImportPlan | str]] = []
        plans: list[ImportPlan] = []
        expanded = []
        for name, text in sources:
            parts = split_configs(text)
            expanded += [(name if len(parts) == 1 else f"{name} ({n})", part)
                         for n, part in enumerate(parts, start=1)]
        for name, text in expanded:
            position = self._free_position()
            try:
                plan = plan_import(Context(self.service.project, self.registry), text, position,
                                   model_ref=model_ref)
                self.service.execute(ImportRunningConfig(text, position, model_ref,
                                                         plan.device_id))
            except CommandError as exc:
                results.append((name, error_text(exc)))
                continue
            plans.append(plan)
            results.append((name, plan))
        self._show_analysis(import_report(results, self.registry))
        if plans:
            self.focus_device(plans[-1].device_id)
        return plans

    def ask_image_file(self) -> Path | None:
        """Ask for a picture of a topology (tests replace this)."""
        name, _ = QFileDialog.getOpenFileName(
            self, self.tr("Topology from Image"), "",
            self.tr("Images (*.png *.jpg *.jpeg *.bmp *.webp)"))
        return Path(name) if name else None

    def review_recognition(self, recognition: Recognition
                           ) -> tuple[list[tuple[int, str, str]], bool] | None:
        """Let the user check the proposals (tests replace this)."""
        dialog = ImageImportDialog(recognition, self.registry, self)
        if dialog.exec() != ImageImportDialog.DialogCode.Accepted:
            return None
        return dialog.selection()

    def import_image(self) -> bool:
        if not vision.available():
            self._show_error(self.tr("Image recognition is not included in this installation."))
            return False
        path = self.ask_image_file()
        recognition = self._recognize(path) if path is not None else None
        if recognition is None:
            return False
        answer = self.review_recognition(recognition)
        if answer is None or not answer[0]:
            return False
        rows, with_links = answer
        command = self._recognized_command(recognition, rows, with_links)
        planned = command.plan_with_skipped(Context(self.service.project, self.registry))
        if not self.run_command(command):
            return False
        message = self.tr("%1 devices and %2 connections were added from the image. Check them: names, models and ports are guesses.").replace("%1", str(len(command.devices))).replace("%2", str(len(planned[0].links)))  # noqa: E501
        if planned[1]:
            message += " " + self.tr("%1 connections were skipped because no free matching ports were left.").replace("%1", str(len(planned[1])))  # noqa: E501
        self.statusBar().showMessage(message, STATUS_TIMEOUT_MS * 3)
        self._show_analysis(message)
        return True

    def _recognize(self, path: Path) -> Recognition | None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            recognition = vision.recognize(path)
        except (vision.ImageReadError, vision.VisionUnavailableError, OSError):
            recognition = None
        finally:
            QApplication.restoreOverrideCursor()
        if recognition is None:
            self._show_error(self.tr("The image could not be read."))
        elif not recognition.devices:
            self._show_error(self.tr("No device names (such as Router0, SW1 or PC2) were found in the image."))  # noqa: E501
            return None
        return recognition

    def _recognized_command(self, recognition: Recognition, rows: list[tuple[int, str, str]],
                            with_links: bool) -> AddRecognizedTopology:
        height = vision.typical_label_height(recognition.devices)
        scale = 14.0 / max(height, 1.0)
        origin = self._free_position() if self.service.project.devices else Point()
        left = min(recognition.devices[i].x for i, _n, _m in rows)
        top = min(recognition.devices[i].y for i, _n, _m in rows)
        index_of = {row: n for n, (row, _name, _model) in enumerate(rows)}
        proposals = tuple(
            ProposedDevice(name, model, Point(
                x=snap(origin.x + (recognition.devices[i].x - left) * scale),
                y=snap(origin.y + (recognition.devices[i].y - top) * scale)),
                recognition.devices[i].confidence)
            for i, name, model in rows)
        links = tuple((index_of[link.a], index_of[link.b]) for link in recognition.links
                      if with_links and link.a in index_of and link.b in index_of)
        return AddRecognizedTopology(proposals, links)

    # --- export ---------------------------------------------------------------------------

    def ask_export_path(self, kind: str) -> Path | None:
        """Ask where to save an export (tests replace this)."""
        titles = {
            "png": (self.tr("Export Topology Image"), self.tr("PNG images (*.png)")),
            "svg": (self.tr("Export Topology Image"), self.tr("SVG images (*.svg)")),
            "zip": (self.tr("Export Configuration Bundle"), self.tr("ZIP archives (*.zip)")),
            "html": (self.tr("Export Report"), self.tr("Web pages (*.html)")),
            "pdf": (self.tr("Export Report"), self.tr("PDF documents (*.pdf)")),
            "csv": (self.tr("Export Address Table"), self.tr("CSV files (*.csv)")),
        }
        title, file_filter = titles[kind]
        base = self.service.path.with_suffix("") if self.service.path else Path(
            self.service.project.name.replace("/", "_").replace("\\", "_"))
        suffix = {"zip": "-config.zip", "csv": "-addresses.csv"}.get(kind, f".{kind}")
        name, _ = QFileDialog.getSaveFileName(self, title, str(base) + suffix, file_filter)
        if not name:
            return None
        path = Path(name)
        wanted = "." + kind
        return path if path.suffix.lower() == wanted else path.with_name(path.name + wanted)

    def export(self, kind: str) -> bool:
        project = self.service.project
        if not project.devices:
            self.statusBar().showMessage(self.tr("Add devices before exporting."),
                                         STATUS_TIMEOUT_MS)
            return False
        if kind == "zip" and not any(self.generator.supports(d)
                                     for d in project.devices.values()):
            self.statusBar().showMessage(
                self.tr("Add a router or switch to generate a configuration."), STATUS_TIMEOUT_MS)
            return False
        path = self.ask_export_path(kind)
        if path is None:
            return False
        self.refresh_analysis()
        explain = self.settings.mode is UserMode.EDUCATION
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if kind == "png":
                export.write_png(self.scene, path)
            elif kind == "svg":
                export.write_svg(self.scene, path, project.name)
            elif kind == "zip":
                export.write_config_bundle(path, project, self.generator, self.findings,
                                           explain=explain)
            elif kind == "csv":
                export.write_address_csv(path, project, self.registry)
            else:
                context, image = export.report_context(
                    project, self.registry, self.generator, self.findings, self.scene,
                    explain=explain, image_src=export.PDF_IMAGE if kind == "pdf" else None,
                    lang=self.settings.language.value)
                if kind == "pdf":
                    export.write_pdf_report(path, context, image)
                else:
                    export.write_html_report(path, context)
        except OSError as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, APP_NAME, self.tr("The file could not be saved.")
                                + "\n\n" + str(exc))
            return False
        QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(self.tr("Exported: %1").replace("%1", str(path)),
                                     STATUS_TIMEOUT_MS)
        return True

    # --- routing -----------------------------------------------------------------------------

    def open_routing_dialog(self, device_id: uuid.UUID) -> None:
        if self.routing_dialog is not None:
            self.routing_dialog.close()
        dialog = RoutingDialog(self.service.project, device_id, self)
        dialog.command_requested.connect(self.run_command)
        dialog.input_error.connect(self._show_error)
        dialog.finished.connect(lambda _code: setattr(self, "routing_dialog", None))
        self.routing_dialog = dialog
        dialog.show()

    def open_services_dialog(self, device_id: uuid.UUID) -> None:
        if self.services_dialog is not None:
            self.services_dialog.close()
        dialog = ServicesDialog(self.service.project, self.registry, device_id, self)
        dialog.command_requested.connect(self.run_command)
        dialog.input_error.connect(self._show_error)
        dialog.finished.connect(lambda _code: setattr(self, "services_dialog", None))
        self.services_dialog = dialog
        dialog.show()

    def _selected_device(self) -> Device | None:
        selected, _links = self.scene.selected_ids()
        if len(selected) != 1:
            return None
        return self.service.project.devices.get(next(iter(selected)))

    def _show_analysis(self, text: str) -> None:
        self.output_panel.analysis_view.setPlainText(text)
        self.output_dock.show()
        self.output_panel.setCurrentIndex(2)

    def show_routing_table(self) -> None:
        device = self._selected_device()
        if device is None:
            self.statusBar().showMessage(self.tr("Select one device to see its routing table."),
                                         STATUS_TIMEOUT_MS)
            return
        self._show_analysis(routing_table_text(simulate(self.service.project), device))

    def show_services(self) -> None:
        self._show_analysis(services_text(simulate(self.service.project)))

    def ask_ping(self) -> tuple[uuid.UUID, IPv4Address, Protocol, int | None] | None:
        """Ask for source and destination (tests replace this)."""
        selected = self._selected_device()
        project = simulate(self.service.project).project  # with DHCP addresses
        dialog = PingDialog(project, selected.id if selected else None, self)
        if dialog.exec() != PingDialog.DialogCode.Accepted:
            return None
        choice = dialog.choice()
        if choice is None:
            self._show_error(self.tr("Choose a device and a valid IPv4 address."))
        return choice

    def ping(self) -> None:
        choice = self.ask_ping()
        if choice is not None:
            self.run_ping(*choice)

    def run_ping(self, source_id: uuid.UUID, destination: IPv4Address,
                 protocol: Protocol = Protocol.ICMP, port: int | None = None) -> Ping | None:
        network = simulate(self.service.project)
        project = network.project
        source = project.devices.get(source_id)
        if source is None:
            return None
        result = network.ping(source, destination, protocol, port)
        self._show_analysis(ping_text(result, project, source, destination))
        colours: dict[uuid.UUID, QColor] = {}
        traces = [result.there] if result.back is None else [result.there, result.back]
        for trace in traces:
            colour = dark.ACCENT if trace.ok else dark.ERROR
            for link_id in self._path_links(trace):
                colours.setdefault(link_id, colour)
        self.scene.highlight_links(colours)
        if protocol is Protocol.ICMP:
            message = self.tr("Ping succeeded.") if result.ok else self.tr("Ping failed.")
        else:
            message = self.tr("The connection works.") if result.ok else self.tr(
                "The connection fails.")
        self.statusBar().showMessage(message, STATUS_TIMEOUT_MS)
        return result

    def _path_links(self, trace: Trace) -> list[uuid.UUID]:
        project = self.service.project
        found: list[uuid.UUID] = []
        for hop in trace.hops:
            ends = [(hop.device_id, hop.interface)]
            if hop.next_device is not None and hop.next_interface is not None:
                ends.append((hop.next_device, hop.next_interface))
            for device_id, name in ends:
                device = project.devices.get(device_id)
                iface = device.interfaces.get(name) if device else None
                if iface is None:
                    continue
                link = project.link_at(device_id, iface.parent or iface.name)
                if link is not None:
                    found.append(link.id)
        return found

    def reachability_matrix(self) -> None:
        network = simulate(self.service.project)
        project = network.project
        hosts = sorted((d for d in project.devices.values() if d.config.kind == "host"),
                       key=lambda d: natural_key(d.hostname))
        if len(hosts) < 2:
            self.statusBar().showMessage(self.tr("Add at least two end devices."),
                                         STATUS_TIMEOUT_MS)
            return
        text, _ok, _total = matrix_text(network, project, hosts)
        self._show_analysis(text)

    def focus_device(self, device_id: uuid.UUID) -> None:
        item = self.scene.device_items.get(device_id)
        if item is None:
            return
        self.scene.clearSelection()
        item.setSelected(True)
        self.view.centerOn(item)

    def save_project(self) -> bool:
        if self.service.path is None:
            return self.save_project_as()
        return self._save(None)

    def save_project_as(self) -> bool:
        name, _ = QFileDialog.getSaveFileName(
            self, self.tr("Save Project"), self.service.project.name + FILE_SUFFIX,
            self.tr("Netrix projects (*%1)").replace("%1", FILE_SUFFIX))
        return bool(name) and self._save(Path(name))

    def _save(self, path: Path | None) -> bool:
        try:
            saved = self.service.save(path)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, self.tr("The project could not be saved.")
                                + "\n\n" + str(exc))
            return False
        self.settings.add_recent(str(saved))
        self._store.save(self.settings)
        self.bridge.notify_saved()
        self.statusBar().showMessage(self.tr("Saved: %1").replace("%1", str(saved)),
                                     STATUS_TIMEOUT_MS)
        return True

    # --- settings ----------------------------------------------------------------------

    def change_language(self, language: Language) -> None:
        self.settings.language = language
        self._languages.set_language(language)
        self.act_lang[language].setChecked(True)
        self._store.save(self.settings)

    def change_mode(self, mode: UserMode) -> None:
        self.settings.mode = mode
        self.act_mode[mode].setChecked(True)
        self._store.save(self.settings)
        self._update_mode_label()
        if self._cli_scope is not None:
            self._show_config(self._cli_scope)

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
            f'<img src="{icon_path().as_uri()}" width="72" height="72"><br>'
            f"<b>{APP_NAME}</b> {__version__}<br>{TAGLINE}<br><br>"
            + self.tr("Network topology design and configuration assistant.")
            + "<br>" + self.tr("Open source under the MIT licence.")
            + "<br><br>" + self.tr("Netrix is not affiliated with Cisco Systems."),
        )

    def retranslate(self) -> None:
        self._update_findings_label()
        self.library_dock.setWindowTitle(self.tr("Device Library"))
        self.sidebar.setTabText(0, self.tr("Device Library"))
        self.sidebar.setTabText(1, self.tr("VLANs"))
        self.properties_dock.setWindowTitle(self.tr("Properties"))
        self.output_dock.setWindowTitle(self.tr("Configuration and Analysis"))
        self.toolbar.setWindowTitle(self.tr("Main Toolbar"))
        texts = {
            self.act_new: self.tr("&New Project"), self.act_open: self.tr("&Open Project…"),
            self.act_save: self.tr("&Save Project"), self.act_save_as: self.tr("Save &As…"),
            self.act_import: self.tr("&Import"), self.act_export: self.tr("&Export"),
            self.act_import_files: self.tr("Running Configuration from &Files…"),
            self.act_import_paste: self.tr("&Paste Running Configuration…"),
            self.act_pt_guide: self.tr("Import from Packet &Tracer…"),
            self.act_import_image: self.tr("Topology from &Image…"),
            self.act_export_png: self.tr("Topology Image (&PNG)…"),
            self.act_export_svg: self.tr("Topology Image (&SVG)…"),
            self.act_export_configs: self.tr("&Configuration Bundle (ZIP)…"),
            self.act_export_html: self.tr("&Report (HTML)…"),
            self.act_export_pdf: self.tr("Report (P&DF)…"),
            self.act_export_csv: self.tr("&Address Table (CSV)…"),
            self.act_delete: self.tr("&Delete"), self.act_connect: self.tr("&Connect Devices"),
            self.act_zoom_in: self.tr("Zoom &In"), self.act_zoom_out: self.tr("Zoom &Out"),
            self.act_zoom_reset: self.tr("&Actual Size"),
            self.act_analyze: self.tr("&Analyze Topology"),
            self.act_generate: self.tr("&Generate Configuration"),
            self.act_route_table: self.tr("&Routing Table"),
            self.act_services: self.tr("&Service Status (DHCP, HSRP, NAT, ACL)"),
            self.act_ping: self.tr("&Ping…"),
            self.act_matrix: self.tr("Reachability &Matrix"),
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
        self._update_history_state()
        self.statusBar().showMessage(self.tr("Ready"), STATUS_TIMEOUT_MS)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.retranslate()
        super().changeEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self.maybe_save():
            event.ignore()
            return
        self._store.save(self.settings)
        if self.autosaver is not None:
            self.autosaver.close()
        self.bridge.detach()
        super().closeEvent(event)


def active_window() -> MainWindow | None:
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, MainWindow):
            return widget
    return None
