from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsScene, QGraphicsView
from PySide6.QtGui import QColor, QPen, QPainter, QTransform, QUndoCommand, QUndoStack
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from core.graph import Connection, Graph
from core.localization import Translator
from core.registry import NodeRegistry
from nodes.base import NodeInstance
from ui.editor.graphics import NodeItem, EdgeItem, SocketItem, make_wire_path


GraphState = tuple[dict[str, NodeInstance], list[Connection]]


class GraphSnapshotCommand(QUndoCommand):
    def __init__(self, scene: NodeEditorScene, before: GraphState,
                 after: GraphState, text: str) -> None:
        super().__init__(text)
        self.scene_owner: NodeEditorScene = scene
        self.before: GraphState = before
        self.after: GraphState = after
        self.initial_redo: bool = True

    def undo(self):
        self.scene_owner.restore_graph_state(self.before)

    def redo(self):
        if self.initial_redo:
            self.initial_redo = False
            return
        self.scene_owner.restore_graph_state(self.after)

class NodePropertyCommand(QUndoCommand):
    def __init__(self, scene: NodeEditorScene, node_id: str, key: str,
                 old_present: bool, old_value: Any, new_value: Any,
                 text: str) -> None:
        super().__init__(text)
        self.scene_owner: NodeEditorScene = scene
        self.node_id: str = node_id
        self.key: str = key
        self.old_present: bool = old_present
        self.old_value: Any = deepcopy(old_value)
        self.new_value: Any = deepcopy(new_value)
        self.initial_redo: bool = True

    def id(self):
        return 1

    def undo(self):
        node = self.scene_owner.graph.nodes[self.node_id]
        if self.old_present:
            node.properties[self.key] = deepcopy(self.old_value)
        else:
            node.properties.pop(self.key, None)
        self.scene_owner.refresh_node_socket_tooltips(self.node_id)
        self.scene_owner.history_applied.emit()

    def redo(self):
        self.scene_owner.graph.nodes[self.node_id].properties[self.key] = deepcopy(self.new_value)
        self.scene_owner.refresh_node_socket_tooltips(self.node_id)
        if self.initial_redo:
            self.initial_redo = False
        else:
            self.scene_owner.history_applied.emit()

    def mergeWith(self, other):
        if (not isinstance(other, NodePropertyCommand) or self.scene_owner is not other.scene_owner
                or self.node_id != other.node_id or self.key != other.key):
            return False
        self.new_value = deepcopy(other.new_value)
        return True

class NodeEditorScene(QGraphicsScene):
    history_applied = Signal()

    def __init__(self, graph: Graph, registry: NodeRegistry,
                 translator: Translator) -> None:
        super().__init__()
        self.graph: Graph = graph
        self.registry: NodeRegistry = registry
        self.translator: Translator = translator
        self.node_items: dict[str, NodeItem] = {}
        self.edge_items: dict[str, EdgeItem] = {}
        self.undo_stack: QUndoStack = QUndoStack(self)
        self.pending_socket: SocketItem | None = None
        self.preview: QGraphicsPathItem | None = None
        self.pending_reconnection: tuple[str, str] | None = None
        self.message_callback: Callable[[str], None] = lambda message: None
        self.setSceneRect(-3000, -3000, 6000, 6000)
        self.rebuild()

    def tr(self, key: str) -> str:
        return self.translator.text(key)

    def capture_graph_state(self) -> GraphState:
        return deepcopy((self.graph.nodes, self.graph.connections))

    def record_graph_change(self, before: GraphState, description_key: str) -> None:
        after = self.capture_graph_state()
        if before != after:
            self.undo_stack.push(GraphSnapshotCommand(
                self, before, after, self.tr(description_key)))

    def set_node_property(self, node_id: str, key: str, value: Any) -> None:
        node = self.graph.nodes[node_id]
        definition = self.registry.get(node.type_id)
        old_present = key in node.properties
        old_value = node.properties.get(key)
        if old_present and old_value == value:
            return
        if key == definition.configurable_output_property:
            before = self.capture_graph_state()
            selected_nodes = [
                item.node.id for item in self.selectedItems()
                if isinstance(item, NodeItem)]
            node.properties[key] = deepcopy(value)
            self.graph.connections = [
                connection for connection in self.graph.connections
                if (connection.source_node != node_id
                    or any(port.name == connection.source_port
                           for port in definition.outputs_for(node.properties)))
            ]
            self.rebuild()
            for selected_id in selected_nodes:
                item = self.node_items.get(selected_id)
                if item:
                    item.setSelected(True)
            self.record_graph_change(before, "history.change_property")
            return
        self.undo_stack.push(NodePropertyCommand(
            self, node_id, key, old_present, old_value, value,
            self.tr("history.change_property")))

    def refresh_node_socket_tooltips(self, node_id: str) -> None:
        item = self.node_items.get(node_id)
        if item:
            item.refresh_socket_tooltips()
            item.update()

    def restore_graph_state(self, state: GraphState) -> None:
        self.graph.nodes, self.graph.connections = deepcopy(state)
        self.rebuild()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        super().drawBackground(painter, rect)
        grid = 25
        left = int(rect.left()) - int(rect.left()) % grid
        top = int(rect.top()) - int(rect.top()) % grid
        painter.setPen(QPen(QColor("#263244"), 0.5))
        for x in range(left, int(rect.right()), grid):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(top, int(rect.bottom()), grid):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

    def rebuild(self) -> None:
        self.clear()
        self.node_items, self.edge_items = {}, {}
        self.pending_socket = self.preview = None
        self.pending_reconnection = None
        for node in self.graph.nodes.values():
            self._create_node_item(node)
        for connection in self.graph.connections:
            self._create_edge_item(connection)

    def _create_node_item(self, node: NodeInstance) -> NodeItem:
        item = NodeItem(node, self.registry.get(node.type_id), self.translator)
        self.addItem(item)
        self.node_items[node.id] = item
        return item

    def add_node(self, type_id: str, position: QPointF) -> NodeItem:
        before = self.capture_graph_state()
        position = self._available_node_position(position)
        node = self.graph.add_node(self.registry, type_id, position.x(), position.y())
        item = self._create_node_item(node)
        self.record_graph_change(before, "history.add_node")
        return item

    def _available_node_position(self, position: QPointF) -> QPointF:
        candidate = QPointF(position)
        offset = 24
        while any(abs(node.x - candidate.x()) < 16
                  and abs(node.y - candidate.y()) < 16
                  for node in self.graph.nodes.values()):
            candidate += QPointF(offset, offset)
        return candidate

    def remove_node(self, node_id: str) -> None:
        before = self.capture_graph_state()
        self.graph.remove_node(node_id)
        self.rebuild()
        self.record_graph_change(before, "history.delete_node")

    def duplicate_selected(self) -> list[NodeInstance]:
        node_ids = [item.node.id for item in self.selectedItems() if isinstance(item, NodeItem)]
        if not node_ids:
            return []
        before = self.capture_graph_state()
        duplicates, _ = self.graph.duplicate_nodes(node_ids)
        self.rebuild()
        for node in duplicates:
            self.node_items[node.id].setSelected(True)
        self.record_graph_change(before, "history.duplicate_nodes")
        return duplicates

    def add_context_attribute_reader(self, event_node_id: str, source_port: str,
                                     reader_type: str, target_port: str) -> NodeItem | None:
        event_node = self.graph.nodes[event_node_id]
        source_definition = self.registry.get(event_node.type_id)
        port_index = next(
            (index for index, port in enumerate(
                source_definition.outputs_for(event_node.properties))
             if port.name == source_port and port.kind == "data"),
            None)
        if port_index is None:
            raise ValueError("graph.error.invalid_port")

        before = self.capture_graph_state()
        position = QPointF(event_node.x + 340, event_node.y + 35 + port_index * 25)
        reader = self.graph.add_node(
            self.registry, reader_type, position.x(), position.y())
        try:
            self.graph.connect(
                self.registry, event_node_id, source_port, reader.id, target_port)
        except ValueError as error:
            self.restore_graph_state(before)
            self.message_callback(self.tr(str(error)))
            return None

        self.rebuild()
        self.node_items[reader.id].setSelected(True)
        self.record_graph_change(before, "history.add_attribute_reader")
        self.message_callback(self.tr("editor.attribute_reader_added"))
        return self.node_items[reader.id]

    def _create_edge_item(self, connection: Connection) -> None:
        source_node, target_node = self.node_items[connection.source_node], self.node_items[connection.target_node]
        source = source_node.sockets[("output", connection.source_port)]
        target = target_node.sockets[("input", connection.target_port)]
        edge = EdgeItem(source, target, connection.id, self)
        self.addItem(edge)
        self.addItem(edge.source_handle)
        self.addItem(edge.target_handle)
        self.edge_items[connection.id] = edge

    def begin_wire(self, socket: SocketItem) -> None:
        self.pending_reconnection = None
        self.pending_socket = socket
        self.preview = QGraphicsPathItem()
        self.preview.setPen(QPen(QColor("#eab308"), 2, Qt.PenStyle.DashLine))
        self.preview.setZValue(5)
        self.addItem(self.preview)
        self.move_wire(socket.scenePos())

    def begin_reconnect(self, edge: EdgeItem, endpoint: str) -> None:
        if endpoint not in ("source", "target"):
            raise ValueError(f"Unknown wire endpoint: {endpoint}")
        self.pending_reconnection = (edge.connection_id, endpoint)
        self.pending_socket = edge.target if endpoint == "source" else edge.source
        self.preview = QGraphicsPathItem()
        self.preview.setPen(QPen(QColor("#eab308"), 2, Qt.PenStyle.DashLine))
        self.preview.setZValue(5)
        self.addItem(self.preview)
        self.move_wire(self.pending_socket.scenePos())

    def move_wire(self, position: QPointF) -> None:
        if self.pending_socket is None or self.preview is None:
            return
        if self.pending_reconnection and self.pending_reconnection[1] == "source":
            start, end = position, self.pending_socket.scenePos()
        else:
            start, end = self.pending_socket.scenePos(), position
        self.preview.setPath(make_wire_path(start, end))

    def finish_wire(self, position: QPointF) -> None:
        source = self.pending_socket
        reconnection = self.pending_reconnection
        items = self.items(position, Qt.ItemSelectionMode.IntersectsItemShape,
                           Qt.SortOrder.DescendingOrder, QTransform())
        socket = next((item for item in items if isinstance(item, SocketItem)), None)
        if self.preview is not None:
            self.removeItem(self.preview)
            self.preview = None
        self.pending_socket = None
        self.pending_reconnection = None
        if reconnection:
            connection_id, endpoint = reconnection
            edge = self.edge_items.get(connection_id)
            expected_direction = "output" if endpoint == "source" else "input"
            if edge is None or socket is None or socket.direction != expected_direction:
                self.message_callback(self.tr("connection.drop_on_matching_socket"))
                return
            before = self.capture_graph_state()
            new_source = socket if endpoint == "source" else edge.source
            new_target = socket if endpoint == "target" else edge.target
            try:
                connection = self.graph.reconnect(
                    self.registry, connection_id,
                    new_source.node_id, new_source.port.name,
                    new_target.node_id, new_target.port.name)
                edge.set_endpoints(
                    self.node_items[connection.source_node].sockets[("output", connection.source_port)],
                    self.node_items[connection.target_node].sockets[("input", connection.target_port)])
                self.record_graph_change(before, "history.reconnect")
                self.message_callback(self.tr("connection.reconnected"))
            except ValueError as error:
                self.message_callback(self.tr(str(error)))
            return
        if source is None or socket is None or socket.direction != "input":
            self.message_callback(self.tr("connection.drop_on_input"))
            return
        before = self.capture_graph_state()
        try:
            connection = self.graph.connect(self.registry, source.node_id, source.port.name,
                                             socket.node_id, socket.port.name)
            self._create_edge_item(connection)
            self.record_graph_change(before, "history.connect")
            self.message_callback(self.tr("connection.created"))
        except ValueError as error:
            self.message_callback(self.tr(str(error)))

    def disconnect_connection(self, connection_id: str) -> None:
        before = self.capture_graph_state()
        if self.graph.disconnect(connection_id):
            edge = self.edge_items.pop(connection_id, None)
            if edge:
                for node_item in (edge.source.parentItem(), edge.target.parentItem()):
                    if edge in node_item.edges:
                        node_item.edges.remove(edge)
                self.removeItem(edge.source_handle)
                self.removeItem(edge.target_handle)
                self.removeItem(edge)
            self.record_graph_change(before, "history.disconnect")
            self.message_callback(self.tr("connection.disconnected"))

    def delete_selected(self) -> None:
        selected = list(self.selectedItems())
        node_ids = [item.node.id for item in selected if isinstance(item, NodeItem)]
        edge_ids = [item.connection_id for item in selected if isinstance(item, EdgeItem)]
        if not node_ids and not edge_ids:
            return
        before = self.capture_graph_state()
        for edge_id in edge_ids:
            self.graph.disconnect(edge_id)
        for node_id in node_ids:
            self.graph.remove_node(node_id)
        self.rebuild()
        self.record_graph_change(before, "history.delete_selection")

    def select_all(self) -> None:
        for item in self.items():
            if isinstance(item, (NodeItem, EdgeItem)):
                item.setSelected(True)

class NodeEditorView(QGraphicsView):
    def __init__(self, scene: NodeEditorScene) -> None:
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#111827"))
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.panning: bool = False
        self.last_position: QPoint | None = None

    def wheelEvent(self, event):
        self.scale(1.15 if event.angleDelta().y() > 0 else 1/1.15,
                   1.15 if event.angleDelta().y() > 0 else 1/1.15)

    def fit_graph(self) -> None:
        bounds = None
        for item in self.scene().node_items.values():
            node_bounds = item.mapRectToScene(item.boundingRect())
            bounds = node_bounds if bounds is None else bounds.united(node_bounds)
        if bounds is None:
            self.reset_view()
            return
        bounds = bounds.adjusted(-70, -70, 70, 70)
        self.resetTransform()
        self.fitInView(bounds, Qt.AspectRatioMode.KeepAspectRatio)

    def reset_view(self) -> None:
        self.resetTransform()
        nodes = list(self.scene().node_items.values())
        if not nodes:
            self.centerOn(0, 0)
            return
        bounds = nodes[0].mapRectToScene(nodes[0].boundingRect())
        for item in nodes[1:]:
            bounds = bounds.united(item.mapRectToScene(item.boundingRect()))
        self.centerOn(bounds.center())

    def keyPressEvent(self, event):
        if (event.key() == Qt.Key.Key_A
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.scene().select_all()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.scene().delete_selected()
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.panning, self.last_position = True, event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.panning:
            current = event.position().toPoint()
            delta = current - self.last_position
            self.last_position = current
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value()-delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)
