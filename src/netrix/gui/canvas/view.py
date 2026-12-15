"""Topology workspace: scene kept in sync with the model, view with zoom, pan, drop and connect."""

from __future__ import annotations

import math
import uuid

from PySide6.QtCore import QLineF, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsSceneMouseEvent,
    QGraphicsView,
    QWidget,
)

from netrix.core.library import DeviceRegistry
from netrix.core.model import Point, Project
from netrix.core.model.patch import ChangeSet
from netrix.gui.canvas.items import DeviceItem, LinkItem, snap
from netrix.gui.panels.library import DEVICE_MIME
from netrix.gui.theme import dark

GRID_STEP = 20  # scene units between minor grid lines
MAJOR_EVERY = 5  # a major line every N minor lines
MIN_ZOOM = 0.2
MAX_ZOOM = 4.0
ZOOM_STEP = 1.15
SCENE_HALF_SIZE = 5000


class TopologyScene(QGraphicsScene):
    """Holds one item per device and link and mirrors the project after every change.

    The scene never edits the model: when the user finishes dragging it emits
    ``move_requested`` and the window turns that into a command.
    """

    move_requested = Signal(object)  # dict[uuid.UUID, Point]

    def __init__(self, registry: DeviceRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self.setSceneRect(QRectF(-SCENE_HALF_SIZE, -SCENE_HALF_SIZE,
                                 2 * SCENE_HALF_SIZE, 2 * SCENE_HALF_SIZE))
        self.setBackgroundBrush(dark.CANVAS)
        self.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.BspTreeIndex)
        self.device_items: dict[uuid.UUID, DeviceItem] = {}
        self.link_items: dict[uuid.UUID, LinkItem] = {}
        self._links_by_device: dict[uuid.UUID, set[uuid.UUID]] = {}
        self._project: Project | None = None
        self.draw_grid = True  # switched off while exporting an image

    # --- model sync -----------------------------------------------------------------------

    def sync(self, project: Project, changes: ChangeSet) -> None:
        """Create, update or delete items for everything in ``changes``."""
        self._project = project
        self._sync_devices(project, changes)
        self._sync_links(project, changes)
        self._links_by_device = {}
        for link in project.links.values():
            for end in link.endpoints():
                self._links_by_device.setdefault(end.device_id, set()).add(link.id)
        touched = set(changes.links)
        for device_id in changes.devices:
            touched |= self._links_by_device.get(device_id, set())
        for link_id in touched:
            if link_id in self.link_items:
                self.link_items[link_id].update_geometry(self)

    def _sync_devices(self, project: Project, changes: ChangeSet) -> None:
        for device_id in changes.devices:
            device = project.devices.get(device_id)
            item = self.device_items.get(device_id)
            if device is None:
                if item is not None:
                    self.removeItem(item)
                    del self.device_items[device_id]
            elif item is None:
                item = DeviceItem(device, self.registry.get(device.model_ref))
                self.addItem(item)
                self.device_items[device_id] = item
            else:
                item.update_from(device)

    def _sync_links(self, project: Project, changes: ChangeSet) -> None:
        for link_id in changes.links:
            link = project.links.get(link_id)
            item = self.link_items.get(link_id)
            if link is None:
                if item is not None:
                    self.removeItem(item)
                    del self.link_items[link_id]
            elif item is None:
                item = LinkItem(link)
                self.addItem(item)
                self.link_items[link_id] = item
            else:
                item.update_from(link)

    def highlight_links(self, colours: dict[uuid.UUID, QColor]) -> None:
        """Colour some links (e.g. a ping path); every other link goes back to normal."""
        for link_id, item in self.link_items.items():
            colour = colours.get(link_id)
            if item.highlight != colour:
                item.highlight = colour
                item.update()

    def reset(self, project: Project) -> None:
        for item in [*self.device_items.values(), *self.link_items.values()]:
            self.removeItem(item)
        self.device_items.clear()
        self.link_items.clear()
        self.sync(project, ChangeSet.everything(project))

    def device_moved(self, device_id: uuid.UUID) -> None:
        for link_id in self._links_by_device.get(device_id, ()):
            item = self.link_items.get(link_id)
            if item is not None:
                item.update_geometry(self)

    def selected_ids(self) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
        devices = {i.device_id for i in self.selectedItems() if isinstance(i, DeviceItem)}
        links = {i.link_id for i in self.selectedItems() if isinstance(i, LinkItem)}
        return devices, links

    def device_at(self, pos: QPointF) -> DeviceItem | None:
        for hit in self.items(pos):
            current = hit
            while current is not None and not isinstance(current, DeviceItem):
                current = current.parentItem()
            if isinstance(current, DeviceItem):
                return current
        return None

    # --- dragging ---------------------------------------------------------------------------

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() != Qt.MouseButton.LeftButton or self._project is None:
            return
        moves: dict[uuid.UUID, Point] = {}
        for item in self.selectedItems():
            if not isinstance(item, DeviceItem):
                continue
            device = self._project.devices.get(item.device_id)
            if device is None:
                continue
            x, y = snap(item.x()), snap(item.y())
            if (x, y) != (device.position.x, device.position.y):
                moves[item.device_id] = Point(x=x, y=y)
        if moves:
            self.move_requested.emit(moves)

    # --- background -------------------------------------------------------------------------

    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        super().drawBackground(painter, rect)
        if not self.draw_grid:
            return
        rect = QRectF(rect)
        left = math.floor(rect.left() / GRID_STEP) * GRID_STEP
        top = math.floor(rect.top() / GRID_STEP) * GRID_STEP
        minor = QPen(dark.GRID_MINOR, 0)
        major = QPen(dark.GRID_MAJOR, 0)
        x = left
        while x < rect.right():
            painter.setPen(major if round(x / GRID_STEP) % MAJOR_EVERY == 0 else minor)
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += GRID_STEP
        y = top
        while y < rect.bottom():
            painter.setPen(major if round(y / GRID_STEP) % MAJOR_EVERY == 0 else minor)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += GRID_STEP


class TopologyView(QGraphicsView):
    """Zoom (Ctrl+wheel), pan (middle button), drop from the library, and connect mode."""

    zoom_changed = Signal(float)
    device_dropped = Signal(str, object)  # model id, Point
    connect_clicked = Signal(object, object)  # DeviceItem, QPoint (global) for the port menu
    connect_cancelled = Signal()

    def __init__(self, scene: TopologyScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self.topology_scene = scene
        self.setRenderHints(QPainter.RenderHint.Antialiasing
                            | QPainter.RenderHint.TextAntialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.SmartViewportUpdate)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setAcceptDrops(True)
        self._panning = False
        self._pan_origin = QPointF()
        self.connect_mode = False
        self._rubber: QGraphicsLineItem | None = None
        self.centerOn(0, 0)

    # --- zoom -------------------------------------------------------------------------------

    @property
    def zoom(self) -> float:
        return self.transform().m11()

    def set_zoom(self, factor: float) -> None:
        factor = max(MIN_ZOOM, min(MAX_ZOOM, factor))
        current = self.zoom
        if math.isclose(factor, current):
            return
        self.scale(factor / current, factor / current)
        self.zoom_changed.emit(self.zoom)

    def zoom_in(self) -> None:
        self.set_zoom(self.zoom * ZOOM_STEP)

    def zoom_out(self) -> None:
        self.set_zoom(self.zoom / ZOOM_STEP)

    def reset_zoom(self) -> None:
        self.set_zoom(1.0)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.zoom_in()
            else:
                self.zoom_out()
            event.accept()
            return
        super().wheelEvent(event)

    # --- connect mode -----------------------------------------------------------------------

    def set_connect_mode(self, enabled: bool) -> None:
        self.connect_mode = enabled
        self.setDragMode(QGraphicsView.DragMode.NoDrag if enabled
                         else QGraphicsView.DragMode.RubberBandDrag)
        self.viewport().setCursor(Qt.CursorShape.CrossCursor if enabled
                                  else Qt.CursorShape.ArrowCursor)
        if not enabled:
            self.end_rubber_band()

    def start_rubber_band(self, origin: QPointF) -> None:
        self.end_rubber_band()
        self._rubber = QGraphicsLineItem(QLineF(origin, origin))
        self._rubber.setPen(QPen(dark.ACCENT, 1.5, Qt.PenStyle.DashLine))
        self._rubber.setZValue(100)
        self.topology_scene.addItem(self._rubber)

    def end_rubber_band(self) -> None:
        if self._rubber is not None:
            self.topology_scene.removeItem(self._rubber)
            self._rubber = None

    # --- mouse ------------------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_origin = event.position()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if self.connect_mode and event.button() == Qt.MouseButton.LeftButton:
            item = self.topology_scene.device_at(self.mapToScene(event.position().toPoint()))
            if item is not None:
                self.connect_clicked.emit(item, event.globalPosition().toPoint())
            event.accept()
            return
        if self.connect_mode and event.button() == Qt.MouseButton.RightButton:
            self.connect_cancelled.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            delta = event.position() - self._pan_origin
            self._pan_origin = event.position()
            h, v = self.horizontalScrollBar(), self.verticalScrollBar()
            h.setValue(h.value() - round(delta.x()))
            v.setValue(v.value() - round(delta.y()))
            event.accept()
            return
        if self._rubber is not None:
            line = self._rubber.line()
            line.setP2(self.mapToScene(event.position().toPoint()))
            self._rubber.setLine(line)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton and self._panning:
            self._panning = False
            self.viewport().setCursor(Qt.CursorShape.CrossCursor if self.connect_mode
                                      else Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self.connect_mode:
            self.connect_cancelled.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # --- drop from library ------------------------------------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasFormat(DEVICE_MIME):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if event.mimeData().hasFormat(DEVICE_MIME):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if not event.mimeData().hasFormat(DEVICE_MIME):
            super().dropEvent(event)
            return
        model_id = bytes(event.mimeData().data(DEVICE_MIME).data()).decode("utf-8")
        pos = self.mapToScene(event.position().toPoint())
        self.device_dropped.emit(model_id, Point(x=snap(pos.x()), y=snap(pos.y())))
        event.acceptProposedAction()
