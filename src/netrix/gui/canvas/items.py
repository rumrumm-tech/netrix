"""Graphics items for devices and links. Glyphs are drawn in code (no vendor artwork)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsObject,
    QGraphicsSimpleTextItem,
    QStyle,
    QStyleOptionGraphicsItem,
    QWidget,
)

from netrix.core.library import Category, DeviceDefinition, Feature
from netrix.core.model import CableType, Device, Link
from netrix.core.model.naming import InterfaceNameError, short
from netrix.gui.theme import dark

if TYPE_CHECKING:
    from netrix.gui.canvas.view import TopologyScene

ICON = 56.0
GRID = 20.0
CATEGORY_COLORS = {
    Category.ROUTER: QColor("#46fc88"),
    Category.SWITCH: QColor("#3ad7e0"),
    Category.END_DEVICE: QColor("#b3c7bb"),
    Category.SERVER: QColor("#b197fc"),
    Category.WIRELESS: QColor("#fd9843"),
}
CABLE_STYLES = {
    CableType.COPPER_STRAIGHT: (QColor("#9fc4ad"), Qt.PenStyle.SolidLine),
    CableType.COPPER_CROSSOVER: (QColor("#9fc4ad"), Qt.PenStyle.DashLine),
    CableType.SERIAL: (QColor("#ff6b6b"), Qt.PenStyle.DashDotLine),
    CableType.FIBER: (QColor("#fd9843"), Qt.PenStyle.SolidLine),
    CableType.CONSOLE: (QColor("#74c0fc"), Qt.PenStyle.DotLine),
    CableType.WIRELESS: (QColor("#fd9843"), Qt.PenStyle.DotLine),
}


def snap(value: float) -> float:
    return round(value / GRID) * GRID


def short_name(name: str) -> str:
    try:
        return short(name)
    except InterfaceNameError:
        return name


class DeviceItem(QGraphicsObject):
    """A device: glyph, hostname label and selection outline. Position = model position."""

    def __init__(self, device: Device, definition: DeviceDefinition) -> None:
        super().__init__()
        self.device_id: uuid.UUID = device.id
        self.definition = definition
        self.color = CATEGORY_COLORS[definition.category]
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable
                      | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
                      | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setAcceptHoverEvents(True)
        self.setZValue(10)
        self.label = QGraphicsSimpleTextItem(self)
        self.label.setBrush(dark.TEXT)
        self.update_from(device)

    def update_from(self, device: Device) -> None:
        self.hostname = device.hostname
        self.label.setText(device.hostname)
        width = self.label.boundingRect().width()
        self.label.setPos(-width / 2, ICON / 2 + 4)
        self.setToolTip(f"{device.hostname}\n{self.definition.display_name}")
        self.setPos(device.position.x, device.position.y)

    def boundingRect(self) -> QRectF:
        return QRectF(-ICON / 2 - 4, -ICON / 2 - 4, ICON + 8, ICON + 8)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(QRectF(-ICON / 2, -ICON / 2, ICON, ICON), 10, 10)
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QRectF(-ICON / 2, -ICON / 2, ICON, ICON)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.setPen(QPen(dark.ACCENT if selected else dark.BORDER, 2 if selected else 1))
        painter.setBrush(QBrush(dark.SURFACE_ALT))
        painter.drawRoundedRect(body, 10, 10)
        painter.setPen(QPen(self.color, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        _GLYPHS[self.definition.category](painter, self.definition)

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            scene = self.scene()
            if scene is not None:
                scene.device_moved(self.device_id)  # type: ignore[attr-defined]
        return super().itemChange(change, value)


def _arrow(p: QPainter, start: QPointF, end: QPointF) -> None:
    line = QLineF(start, end)
    p.drawLine(line)
    head = line.unitVector()
    back = QPointF(-head.dx() * 4, -head.dy() * 4)
    side = QPointF(-head.dy() * 3, head.dx() * 3)
    p.drawLine(end, end + back + side)
    p.drawLine(end, end + back - side)


def _router(p: QPainter, _: DeviceDefinition) -> None:
    p.drawEllipse(QPointF(0, 0), 17, 17)
    _arrow(p, QPointF(-11, -11), QPointF(-3, -3))  # in
    _arrow(p, QPointF(11, 11), QPointF(3, 3))  # in
    _arrow(p, QPointF(3, -3), QPointF(11, -11))  # out
    _arrow(p, QPointF(-3, 3), QPointF(-11, 11))  # out


def _switch(p: QPainter, definition: DeviceDefinition) -> None:
    p.drawRoundedRect(QRectF(-18, -12, 36, 24), 4, 4)
    for y, sign in ((-4, 1), (4, -1)):
        p.drawLine(QPointF(-11, y), QPointF(11, y))
        head = QPointF(11 * sign, y)
        p.drawLine(head, head + QPointF(-4 * sign, -3))
        p.drawLine(head, head + QPointF(-4 * sign, 3))
    if definition.has(Feature.IP_ROUTING):
        font = QFont()
        font.setPixelSize(9)
        font.setBold(True)
        p.setFont(font)
        p.drawText(QRectF(-20, 13, 40, 12), Qt.AlignmentFlag.AlignCenter, "L3")


def _end_device(p: QPainter, definition: DeviceDefinition) -> None:
    if definition.model == "Laptop":
        p.drawRoundedRect(QRectF(-14, -12, 28, 18), 2, 2)
        p.drawPolygon(QPolygonF([QPointF(-19, 9), QPointF(19, 9), QPointF(15, 14),
                                 QPointF(-15, 14)]))
        return
    p.drawRoundedRect(QRectF(-16, -15, 32, 22), 2, 2)
    p.drawLine(QPointF(0, 7), QPointF(0, 13))
    p.drawLine(QPointF(-9, 14), QPointF(9, 14))


def _server(p: QPainter, _: DeviceDefinition) -> None:
    p.drawRoundedRect(QRectF(-12, -18, 24, 36), 3, 3)
    for y in (-10, -3, 4):
        p.drawLine(QPointF(-7, y), QPointF(7, y))
    p.drawEllipse(QPointF(0, 12), 1.5, 1.5)


def _wireless(p: QPainter, _: DeviceDefinition) -> None:
    p.drawRoundedRect(QRectF(-16, 4, 32, 12), 3, 3)
    p.drawLine(QPointF(0, 4), QPointF(0, -4))
    for radius in (6, 11, 16):
        p.drawArc(QRectF(-radius, -4 - radius, 2 * radius, 2 * radius), 45 * 16, 90 * 16)


_GLYPHS = {
    Category.ROUTER: _router,
    Category.SWITCH: _switch,
    Category.END_DEVICE: _end_device,
    Category.SERVER: _server,
    Category.WIRELESS: _wireless,
}


class LinkItem(QGraphicsLineItem):
    """A cable between two device items, with short port names near each end."""

    def __init__(self, link: Link) -> None:
        super().__init__()
        self.link_id: uuid.UUID = link.id
        self.highlight: QColor | None = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setZValue(1)
        self.label_a = QGraphicsSimpleTextItem(self)
        self.label_b = QGraphicsSimpleTextItem(self)
        font = QFont()
        font.setPixelSize(10)
        for label in (self.label_a, self.label_b):
            label.setFont(font)
            label.setBrush(dark.TEXT_MUTED)
        self.update_from(link)

    def update_from(self, link: Link) -> None:
        self.link = link
        color, style = CABLE_STYLES[link.cable]
        self._pen = QPen(color, 1.6, style, Qt.PenCapStyle.RoundCap)
        self.setPen(self._pen)
        self.label_a.setText(short_name(link.a.interface))
        self.label_b.setText(short_name(link.b.interface))

    def update_geometry(self, scene: TopologyScene) -> None:
        a = scene.device_items.get(self.link.a.device_id)
        b = scene.device_items.get(self.link.b.device_id)
        if a is None or b is None:
            return
        line = QLineF(a.pos(), b.pos())
        self.setLine(line)
        length = line.length()
        if length < 1:
            return
        # Labels sit just outside the device glyphs, beside the line (not on top of hostnames).
        distance = min(ICON * 0.5 + 26, length * 0.4)
        ux, uy = line.dx() / length, line.dy() / length
        nx, ny = -uy, ux
        if nx < 0 or (nx == 0 and ny < 0):
            nx, ny = -nx, -ny
        for label, start, sign in ((self.label_a, line.p1(), 1), (self.label_b, line.p2(), -1)):
            rect = label.boundingRect()
            cx = start.x() + sign * ux * distance + nx * (rect.width() / 2 + 3)
            cy = start.y() + sign * uy * distance + ny * (rect.height() / 2 + 1)
            label.setPos(cx - rect.width() / 2, cy - rect.height() / 2)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem,
              widget: QWidget | None = None) -> None:
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        pen = QPen(self._pen)
        if self.highlight is not None:
            pen.setColor(self.highlight)
            pen.setStyle(Qt.PenStyle.SolidLine)
            pen.setWidthF(4)
        if selected:
            pen.setColor(dark.ACCENT)
            pen.setWidthF(3)
        painter.setPen(pen)
        painter.drawLine(self.line())

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        line = self.line()
        if line.length() == 0:
            return path
        normal = line.normalVector().unitVector()
        offset = QPointF(normal.dx() * 5, normal.dy() * 5)
        path.addPolygon(QPolygonF([line.p1() + offset, line.p2() + offset,
                                   line.p2() - offset, line.p1() - offset]))
        return path
