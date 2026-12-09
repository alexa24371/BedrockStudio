from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QGraphicsObject, QGraphicsEllipseItem, QGraphicsPathItem, QGraphicsItem, QMenu
from PySide6.QtGui import QColor, QBrush, QPen, QPainter, QPainterPath, QFontMetrics
from PySide6.QtCore import QPointF, Qt, QRectF
from core.graph import Connection
from core.localization import Translator
from nodes.base import NodeDefinition, NodeInstance, PortDefinition

if TYPE_CHECKING:
    from ui.editor.canvas import NodeEditorScene

CATEGORY_COLOURS: dict[str, str] = {
    "Events": "#334155", "Actions": "#14532d", "Conditions": "#713f12",
    "Flow": "#1e3a8a", "Data": "#164e63", "Math": "#581c87"
}

def make_wire_path(start: QPointF, end: QPointF) -> QPainterPath:
    distance = max(55, abs(end.x() - start.x()) / 2)
    direction = 1 if end.x() >= start.x() else -1
    path = QPainterPath(start)
    path.cubicTo(start.x() + direction * distance, start.y(),
                 end.x() - direction * distance, end.y(), end.x(), end.y())
    return path

class SocketItem(QGraphicsEllipseItem):
    def __init__(self, node_id: str, port: PortDefinition, direction: str,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(-7, -7, 14, 14, parent)
        self.node_id: str = node_id
        self.port: PortDefinition = port
        self.direction: str = direction
        self.dragging: bool = False
        colour = "#22c55e" if port.kind == "execution" else "#3b82f6"
        self.setBrush(QBrush(QColor(colour)))
        self.setPen(QPen(QColor("#ffffff"), 1))
        self.setZValue(4)
        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.direction == "output":
            self.dragging = True
            scene = self.scene()
            if scene and hasattr(scene, "begin_wire"):
                scene.begin_wire(self)
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event):
        if self.dragging:
            scene = self.scene()
            if scene and hasattr(scene, "move_wire"):
                scene.move_wire(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragging:
            scene = self.scene()
            if scene and hasattr(scene, "finish_wire"):
                scene.finish_wire(event.scenePos())
            self.dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def hoverEnterEvent(self, event):
        self.setScale(1.35)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setScale(1.0)
        super().hoverLeaveEvent(event)

class NodeItem(QGraphicsObject):
    WIDTH: int = 230

    def __init__(self, node: NodeInstance, definition: NodeDefinition,
                 translator: Translator) -> None:
        super().__init__()
        self.node: NodeInstance = node
        self.definition: NodeDefinition = definition
        self.translator: Translator = translator
        self.visible_outputs: tuple[PortDefinition, ...] = definition.outputs_for(
            node.properties)
        self.has_display_value: bool = bool(definition.display_property)
        self.port_start_y: int = 77 if self.has_display_value else 62
        self.height: float = max(
            100, self.port_start_y + max(
                len(definition.inputs), len(self.visible_outputs)) * 25 + 10)
        self.sockets: dict[tuple[str, str], SocketItem] = {}
        self.edges: list[EdgeItem] = []
        self._move_state: tuple[dict[str, NodeInstance], list[Connection]] | None = None
        self.setPos(node.x, node.y)
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
                      QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
                      QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setZValue(1)
        self.create_sockets()

    def tr(self, key: str, fallback: str) -> str:
        return self.translator.text(key) if key else fallback

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.WIDTH, self.height)

    def create_sockets(self) -> None:
        for index, port in enumerate(self.definition.inputs):
            socket = SocketItem(self.node.id, port, "input", self)
            socket.setPos(0, 62 + index * 25)
            socket.setToolTip(self.socket_tooltip(port, "input"))
            self.sockets[("input", port.name)] = socket
        for index, port in enumerate(self.visible_outputs):
            socket = SocketItem(self.node.id, port, "output", self)
            socket.setPos(self.WIDTH, self.port_start_y + index * 25)
            socket.setToolTip(self.socket_tooltip(port, "output"))
            self.sockets[("output", port.name)] = socket

    def socket_tooltip(self, port: PortDefinition, direction: str) -> str:
        data_type = port.data_type
        if direction == "output" and port.name in self.definition.dynamic_output_types:
            choices = self.definition.dynamic_output_types[port.name]
            data_type = choices.get(
                self.node.properties.get(self.definition.dynamic_output_property), "any")
        key = f"port.type.{data_type}" if port.kind == "data" else "port.kind.execution"
        if self.translator:
            return self.translator.text(key)
        return f"{port.kind}: {data_type}"

    def refresh_socket_tooltips(self) -> None:
        for (direction, _), socket in self.sockets.items():
            socket.setToolTip(self.socket_tooltip(socket.port, direction))

    def port_label(self, port: PortDefinition) -> str:
        key = self.definition.output_label_keys.get(
            port.name, f"port.{self.definition.type_id}.{port.name}")
        return self.translator.text(key) if self.translator else port.label

    def display_value_text(self) -> str:
        if not self.has_display_value:
            return ""
        value = self.node.properties.get(self.definition.display_property, "")
        property_definition = next(
            (prop for prop in self.definition.property_definitions
             if prop.name == self.definition.display_property),
            None)
        if property_definition and property_definition.editor == "choice":
            label_key = next(
                (key for choice, key in property_definition.choices
                 if choice == value),
                None)
            if label_key:
                return self.translator.text(label_key)
        if isinstance(value, bool):
            return self.tr(
                "value.true" if value else "value.false",
                "True" if value else "False")
        return str(value)

    def contextMenuEvent(self, event):
        if self.definition.category != "Events":
            event.ignore()
            return
        scene = self.scene()
        readers = {
            "entity": ("data.get_entity_attribute", "entity"),
            "player": ("data.get_player_attribute", "player"),
            "item": ("data.get_item_attribute", "item"),
            "block": ("data.get_block_attribute", "block"),
            "vector3": ("data.get_location_attribute", "location"),
            "world": ("data.get_world_attribute", "world"),
            "dimension": ("data.get_dimension_attribute", "dimension"),
        }
        menu = QMenu()
        submenu = menu.addMenu(self.translator.text("editor.add_attribute_reader"))
        for port in self.visible_outputs:
            reader = readers.get(port.data_type) if port.kind == "data" else None
            if not reader:
                continue
            source_label = self.translator.text(
                f"port.{self.definition.type_id}.{port.name}")
            action = submenu.addAction(self.translator.text(
                "editor.context_reader_action", source=source_label))
            action.triggered.connect(
                lambda checked=False, source=port.name, node_type=reader[0], target=reader[1]:
                    scene.add_context_attribute_reader(
                        self.node.id, source, node_type, target))
        if submenu.isEmpty():
            event.ignore()
            return
        menu.exec(event.screenPos())
        event.accept()

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(CATEGORY_COLOURS.get(self.definition.category, "#334155")))
        painter.setPen(QPen(QColor("#38bdf8" if self.isSelected() else "#64748b"), 2))
        painter.drawRoundedRect(self.boundingRect(), 10, 10)
        painter.setPen(QColor("#cbd5e1"))
        category = self.tr(self.definition.category_key, self.definition.category).upper()
        painter.drawText(QRectF(12, 8, self.WIDTH-24, 18), Qt.AlignmentFlag.AlignLeft, category)
        title = self.tr(self.definition.title_key, self.definition.title)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(12, 29, self.WIDTH-24, 24), Qt.AlignmentFlag.AlignLeft, title)
        if self.has_display_value:
            metrics = QFontMetrics(painter.font())
            preview = metrics.elidedText(
                self.display_value_text(), Qt.TextElideMode.ElideRight, self.WIDTH - 24)
            painter.setPen(QColor("#7dd3fc"))
            painter.drawText(
                QRectF(12, 51, self.WIDTH - 24, 21),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                preview)
            painter.setPen(QColor("#ffffff"))
        for index, port in enumerate(self.definition.inputs):
            painter.drawText(QRectF(12, self.port_start_y - 10 + index*25, 105, 22), Qt.AlignmentFlag.AlignVCenter,
                             self.translator.text(f"port.{self.definition.type_id}.{port.name}") if self.translator else port.label)
        for index, port in enumerate(self.visible_outputs):
            painter.drawText(QRectF(self.WIDTH-112, self.port_start_y - 10 + index*25, 100, 22),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             self.port_label(port))

    def mousePressEvent(self, event):
        scene = self.scene()
        if event.button() == Qt.MouseButton.LeftButton and hasattr(scene, "capture_graph_state"):
            self._move_state = scene.capture_graph_state()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self._move_state is not None:
            scene = self.scene()
            before, self._move_state = self._move_state, None
            if scene and hasattr(scene, "record_graph_change"):
                scene.record_graph_change(before, "history.move_nodes")

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.node.x, self.node.y = self.pos().x(), self.pos().y()
            for edge in self.edges:
                edge.update_path()
        return super().itemChange(change, value)

class EdgeHandleItem(QGraphicsEllipseItem):
    def __init__(self, edge: EdgeItem, endpoint: str) -> None:
        super().__init__(-6, -6, 12, 12)
        self.edge: EdgeItem = edge
        self.endpoint: str = endpoint
        self.dragging: bool = False
        self.setBrush(QBrush(QColor("#f8fafc")))
        self.setPen(QPen(QColor("#0f172a"), 1))
        self.setZValue(10)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip(edge.scene_owner.translator.text("editor.reconnect_endpoint"))
        self.setVisible(False)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.edge.scene_owner.begin_reconnect(self.edge, self.endpoint)
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.edge.scene_owner.move_wire(event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragging:
            self.edge.scene_owner.finish_wire(event.scenePos())
            self.dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

class EdgeItem(QGraphicsPathItem):
    def __init__(self, source: SocketItem, target: SocketItem, connection_id: str,
                 scene_owner: NodeEditorScene) -> None:
        super().__init__()
        self.source: SocketItem = source
        self.target: SocketItem = target
        self.connection_id: str = connection_id
        self.scene_owner: NodeEditorScene = scene_owner
        colour = "#22c55e" if source.port.kind == "execution" else "#60a5fa"
        self.setPen(QPen(QColor(colour), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        self.setZValue(-1)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        source.parentItem().edges.append(self)
        target.parentItem().edges.append(self)
        self.source_handle: EdgeHandleItem = EdgeHandleItem(self, "source")
        self.target_handle: EdgeHandleItem = EdgeHandleItem(self, "target")
        self.update_path()

    def itemChange(self, change, value):
        result = super().itemChange(change, value)
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.source_handle.setVisible(bool(value))
            self.target_handle.setVisible(bool(value))
        return result

    def set_endpoints(self, source: SocketItem, target: SocketItem) -> None:
        for socket in (self.source, self.target):
            node_item = socket.parentItem()
            if self in node_item.edges:
                node_item.edges.remove(self)
        self.source, self.target = source, target
        for socket in (source, target):
            if self not in socket.parentItem().edges:
                socket.parentItem().edges.append(self)
        self.update_path()

    def update_path(self) -> None:
        start, end = self.source.scenePos(), self.target.scenePos()
        self.setPath(make_wire_path(start, end))
        self.source_handle.setPos(start)
        self.target_handle.setPos(end)

    def contextMenuEvent(self, event):
        menu = QMenu()
        action = menu.addAction(self.scene_owner.translator.text("editor.disconnect"))
        if menu.exec(event.screenPos()) == action:
            self.scene_owner.disconnect_connection(self.connection_id)
        event.accept()
