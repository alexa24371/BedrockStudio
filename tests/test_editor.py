import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QTimer, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QMenu, QPushButton, QScrollArea,
)

from core.graph import Graph
from core.localization import Translator
from core.registry import NodeRegistry
from nodes.builtin.basic import register_basic_nodes
from ui.editor.canvas import NodeEditorScene, NodeEditorView
from ui.panels.inspector import Inspector
from ui.panels.node_library import NodeLibrary


class BedrockStudioEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_wire_preview_can_connect_and_disconnect(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        source_node = graph.add_node(registry, "event.entity_spawn")
        target_node = graph.add_node(registry, "data.get_entity_attribute", 400, 0)
        scene = NodeEditorScene(graph, registry, Translator())
        source = scene.node_items[source_node.id].sockets[("output", "entity")]
        target = scene.node_items[target_node.id].sockets[("input", "entity")]

        scene.begin_wire(source)
        self.assertIsNotNone(scene.preview)
        scene.move_wire(target.scenePos())
        scene.finish_wire(target.scenePos())

        self.assertEqual(len(graph.connections), 1)
        connection_id = graph.connections[0].id
        self.assertIn(connection_id, scene.edge_items)
        scene.disconnect_connection(connection_id)
        self.assertEqual(graph.connections, [])
        self.assertNotIn(connection_id, scene.edge_items)

    def test_selected_wire_endpoints_can_be_reconnected(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        source_a = graph.add_node(registry, "event.entity_spawn")
        source_b = graph.add_node(registry, "event.entity_spawn", 0, 250)
        target_a = graph.add_node(registry, "data.get_entity_attribute", 400, 0)
        target_b = graph.add_node(registry, "data.get_entity_attribute", 400, 250)
        connection = graph.connect(
            registry, source_a.id, "entity", target_a.id, "entity")
        scene = NodeEditorScene(graph, registry, Translator())
        view = NodeEditorView(scene)
        view.resize(1000, 800)
        view.show()
        self.app.processEvents()
        edge = scene.edge_items[connection.id]
        edge.setSelected(True)
        self.app.processEvents()
        self.assertTrue(edge.source_handle.isVisible())
        self.assertTrue(edge.target_handle.isVisible())

        target_b_socket = scene.node_items[target_b.id].sockets[("input", "entity")]
        QTest.mousePress(
            view.viewport(), Qt.MouseButton.LeftButton,
            pos=view.mapFromScene(edge.target_handle.scenePos()))
        self.app.processEvents()
        self.assertIsNotNone(scene.preview)
        QTest.mouseMove(view.viewport(), view.mapFromScene(target_b_socket.scenePos()), 10)
        QTest.mouseRelease(
            view.viewport(), Qt.MouseButton.LeftButton,
            pos=view.mapFromScene(target_b_socket.scenePos()))
        self.app.processEvents()
        self.assertEqual(connection.target_node, target_b.id)
        self.assertIs(edge.target, target_b_socket)

        source_b_socket = scene.node_items[source_b.id].sockets[("output", "entity")]
        QTest.mousePress(
            view.viewport(), Qt.MouseButton.LeftButton,
            pos=view.mapFromScene(edge.source_handle.scenePos()))
        self.app.processEvents()
        self.assertIsNotNone(scene.preview)
        QTest.mouseMove(view.viewport(), view.mapFromScene(source_b_socket.scenePos()), 10)
        QTest.mouseRelease(
            view.viewport(), Qt.MouseButton.LeftButton,
            pos=view.mapFromScene(source_b_socket.scenePos()))
        self.app.processEvents()
        self.assertEqual(connection.source_node, source_b.id)
        self.assertIs(edge.source, source_b_socket)
        self.assertIn(connection.id, scene.edge_items)
        view.close()

    def test_undo_redo_restores_nodes_and_wire_edits(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        source = graph.add_node(registry, "event.entity_spawn")
        target_a = graph.add_node(registry, "data.get_entity_attribute", 400, 0)
        target_b = graph.add_node(registry, "data.get_entity_attribute", 400, 200)
        scene = NodeEditorScene(graph, registry, Translator())

        added = scene.add_node("data.number", QPointF(800, 100))
        added_id = added.node.id
        scene.undo_stack.undo()
        self.assertNotIn(added_id, graph.nodes)
        scene.undo_stack.redo()
        self.assertIn(added_id, graph.nodes)

        source_socket = scene.node_items[source.id].sockets[("output", "entity")]
        target_a_socket = scene.node_items[target_a.id].sockets[("input", "entity")]
        scene.begin_wire(source_socket)
        scene.finish_wire(target_a_socket.scenePos())
        connection_id = graph.connections[0].id
        scene.undo_stack.undo()
        self.assertEqual(graph.connections, [])
        scene.undo_stack.redo()
        self.assertEqual(graph.connections[0].id, connection_id)

        edge = scene.edge_items[connection_id]
        target_b_socket = scene.node_items[target_b.id].sockets[("input", "entity")]
        scene.begin_reconnect(edge, "target")
        scene.finish_wire(target_b_socket.scenePos())
        self.assertEqual(graph.connections[0].target_node, target_b.id)
        scene.undo_stack.undo()
        self.assertEqual(graph.connections[0].target_node, target_a.id)
        scene.undo_stack.redo()
        self.assertEqual(graph.connections[0].target_node, target_b.id)

        scene.disconnect_connection(connection_id)
        self.assertEqual(graph.connections, [])
        scene.undo_stack.undo()
        self.assertEqual(graph.connections[0].id, connection_id)
        scene.undo_stack.redo()
        self.assertEqual(graph.connections, [])

    def test_node_move_is_undoable(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        node = graph.add_node(registry, "data.number", 100, 100)
        scene = NodeEditorScene(graph, registry, Translator())
        view = NodeEditorView(scene)
        view.resize(900, 700)
        view.show()
        self.app.processEvents()
        item = scene.node_items[node.id]
        original = (node.x, node.y)
        start = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        end = start + QPoint(55, 35)

        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view.viewport(), end, 10)
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.app.processEvents()
        moved = (node.x, node.y)
        self.assertNotEqual(moved, original)

        scene.undo_stack.undo()
        restored = graph.nodes[node.id]
        self.assertEqual((restored.x, restored.y), original)
        scene.undo_stack.redo()
        restored = graph.nodes[node.id]
        self.assertEqual((restored.x, restored.y), moved)
        view.close()

    def test_node_property_edits_merge_and_are_undoable(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        node = graph.add_node(registry, "data.number")
        scene = NodeEditorScene(graph, registry, Translator())

        scene.set_node_property(node.id, "value", 11)
        scene.set_node_property(node.id, "value", 12)
        self.assertEqual(node.properties["value"], 12)
        self.assertEqual(scene.undo_stack.count(), 1)

        scene.undo_stack.undo()
        self.assertEqual(node.properties["value"], 10)
        scene.undo_stack.redo()
        self.assertEqual(node.properties["value"], 12)

    def test_attribute_reader_configuration_controls_typed_output_sockets(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        node = graph.add_node(registry, "data.get_entity_attribute")
        scene = NodeEditorScene(graph, registry, Translator())
        item = scene.node_items[node.id]
        self.assertEqual({port.name for port in item.visible_outputs}, {"health"})
        self.assertEqual(item.sockets[("output", "health")].toolTip(), "Number value")
        scene.set_node_property(node.id, "attributes", ["typeId", "isSneaking"])
        item = scene.node_items[node.id]
        self.assertEqual(
            {port.name for port in item.visible_outputs}, {"typeId", "isSneaking"})
        self.assertEqual(item.sockets[("output", "typeId")].toolTip(), "Text value")
        self.assertEqual(item.sockets[("output", "isSneaking")].toolTip(),
                         "Boolean value")
        scene.undo_stack.undo()
        item = scene.node_items[node.id]
        self.assertEqual({port.name for port in item.visible_outputs}, {"health"})
        self.assertEqual(item.sockets[("output", "health")].toolTip(), "Number value")

    def test_hiding_a_connected_event_output_removes_and_undo_restores_wire(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        event = graph.add_node(registry, "event.player_spawn")
        message = graph.add_node(registry, "action.send_message", 400, 0)
        connection = graph.connect(
            registry, event.id, "player", message.id, "player")
        scene = NodeEditorScene(graph, registry, Translator())

        scene.set_node_property(event.id, "enabled_outputs", ["initial_spawn"])
        self.assertEqual(graph.connections, [])
        self.assertNotIn(
            ("output", "player"), scene.node_items[event.id].sockets)
        scene.undo_stack.undo()
        self.assertEqual([item.id for item in graph.connections], [connection.id])
        self.assertIn(("output", "player"), scene.node_items[event.id].sockets)
        scene.undo_stack.redo()
        self.assertEqual(graph.connections, [])
        self.assertNotIn(
            ("output", "player"), scene.node_items[event.id].sockets)

    def test_constant_nodes_display_configured_values(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        number = graph.add_node(registry, "data.number")
        text = graph.add_node(registry, "data.string", 300, 0)
        boolean = graph.add_node(registry, "data.boolean", 600, 0)
        number.properties["value"] = 42.5
        text.properties["value"] = "Hello, Welcome to this world!"
        scene = NodeEditorScene(graph, registry, Translator())

        self.assertEqual(scene.node_items[number.id].display_value_text(), "42.5")
        self.assertEqual(
            scene.node_items[text.id].display_value_text(),
            "Hello, Welcome to this world!")
        self.assertEqual(scene.node_items[boolean.id].display_value_text(), "True")
        scene.set_node_property(number.id, "value", 99)
        self.assertEqual(
            scene.node_items[number.id].display_value_text(), "99")
        chinese_scene = NodeEditorScene(graph, registry, Translator("zh_TW"))
        self.assertEqual(chinese_scene.node_items[boolean.id].display_value_text(), "真")
        boolean.properties["value"] = False
        self.assertEqual(chinese_scene.node_items[boolean.id].display_value_text(), "假")

    def test_function_and_dimension_properties_are_displayed_on_nodes(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        definition = graph.add_node(registry, "function.entry")
        call = graph.add_node(registry, "function.call", 300, 0)
        dimension = graph.add_node(registry, "data.get_dimension", 600, 0)
        definition.properties["name"] = "send_welcome"
        call.properties["function_name"] = "send_welcome"
        scene = NodeEditorScene(graph, registry, Translator())

        self.assertEqual(scene.node_items[definition.id].display_value_text(),
                         "send_welcome")
        self.assertEqual(scene.node_items[call.id].display_value_text(),
                         "send_welcome")
        self.assertEqual(scene.node_items[dimension.id].display_value_text(),
                         "Overworld")
        dimension.properties["dimension_id"] = "the_end"
        self.assertEqual(scene.node_items[dimension.id].display_value_text(),
                         "The End")

    def test_inspector_content_is_in_a_scrollable_area(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        node = Graph().add_node(registry, "event.player_interact_with_block")
        inspector = Inspector(Translator())
        inspector.inspect_node(node, registry.get(node.type_id))
        inspector.resize(260, 180)
        inspector.show()
        self.app.processEvents()

        self.assertIsInstance(inspector.scroll_area, QScrollArea)
        self.assertTrue(inspector.scroll_area.widgetResizable())
        self.assertIs(inspector.scroll_area.widget(), inspector.content)
        self.assertEqual(
            inspector.scroll_area.verticalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.assertGreater(
            inspector.scroll_area.verticalScrollBar().maximum(), 0)
        inspector.close()

    def test_nodes_added_at_the_same_position_get_a_small_offset(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        scene = NodeEditorScene(graph, registry, Translator())
        location = QPointF(100, 100)

        nodes = [
            scene.add_node(type_id, location).node
            for type_id in ("data.number", "data.number", "data.string")
        ]

        positions = [(node.x, node.y) for node in nodes]
        self.assertEqual(len(set(positions)), 3)
        self.assertEqual(positions[0], (100, 100))
        self.assertEqual(positions[1], (124, 124))
        self.assertEqual(positions[2], (148, 148))

    def test_inspector_multi_choice_emits_selected_ports(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        node = Graph().add_node(registry, "event.player_spawn")
        inspector = Inspector(Translator())
        changes = []
        inspector.node_property_changed.connect(
            lambda node_id, key, value: changes.append((node_id, key, value)))

        inspector.inspect_node(node, registry.get(node.type_id))
        player_checkbox = next(
            checkbox for checkbox in inspector.findChildren(QCheckBox)
            if checkbox.text() == "Player")
        player_checkbox.setChecked(False)

        self.assertEqual(changes[-1], (
            node.id, "enabled_outputs", ["initial_spawn"]))

    def test_inspector_displays_translated_node_description(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        translator = Translator()
        node = Graph().add_node(registry, "action.entity_try_teleport")
        inspector = Inspector(translator)

        inspector.inspect_node(node, registry.get(node.type_id))

        description = inspector.node_description.text()
        self.assertIn("Entity.tryTeleport", description)
        self.assertIn("tryTeleport(location: Vector3", description)
        self.assertIn("Compiler integration is planned for a later stage.", description)

    def test_multi_selection_duplicates_nodes_and_internal_wires(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        event = graph.add_node(registry, "event.entity_spawn")
        branch = graph.add_node(registry, "flow.if", 300, 0)
        graph.connect(registry, event.id, "then", branch.id, "execute")
        scene = NodeEditorScene(graph, registry, Translator())
        scene.node_items[event.id].setSelected(True)
        scene.node_items[branch.id].setSelected(True)

        duplicates = scene.duplicate_selected()
        self.assertEqual(len(duplicates), 2)
        self.assertEqual(len(graph.nodes), 4)
        self.assertEqual(len(graph.connections), 2)
        duplicate_ids = {node.id for node in duplicates}
        duplicate_connection = next(
            connection for connection in graph.connections
            if connection.source_node in duplicate_ids and connection.target_node in duplicate_ids)
        self.assertTrue(all(scene.node_items[node.id].isSelected() for node in duplicates))
        self.assertEqual(graph.validate(registry), [])

        scene.undo_stack.undo()
        self.assertEqual(len(graph.nodes), 2)
        self.assertEqual(len(graph.connections), 1)
        scene.undo_stack.redo()
        self.assertEqual(len(graph.nodes), 4)
        self.assertIn(duplicate_connection.id, scene.edge_items)

    def test_event_adds_preconnected_object_attribute_reader(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        event = graph.add_node(registry, "event.item_use", 50, 50)
        scene = NodeEditorScene(graph, registry, Translator())
        view = NodeEditorView(scene)
        view.resize(900, 600)
        view.show()
        self.app.processEvents()
        event_item = scene.node_items[event.id]
        position = view.mapFromScene(
            event_item.mapToScene(event_item.boundingRect().center()))

        def choose_item_reader():
            menus = [widget for widget in self.app.topLevelWidgets()
                     if isinstance(widget, QMenu) and widget.isVisible()]
            if not menus:
                return
            menu = menus[-1]
            submenu = menu.actions()[0].menu()
            action = next(
                action for action in submenu.actions()
                if action.text() == "Add Item Stack attribute reader")
            action.trigger()
            menu.close()

        QTimer.singleShot(100, choose_item_reader)
        context_event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, position,
            view.viewport().mapToGlobal(position))
        self.app.sendEvent(view.viewport(), context_event)
        self.app.processEvents()

        reader_item = next(
            item for item in scene.node_items.values()
            if item.node.type_id == "data.get_item_attribute")
        reader = reader_item.node
        self.assertEqual(reader.properties["attributes"], ["typeId"])
        self.assertEqual(len(graph.connections), 1)
        connection = graph.connections[0]
        self.assertEqual(connection.source_port, "item_stack")
        self.assertEqual(connection.target_node, reader.id)
        self.assertEqual(connection.target_port, "item")
        self.assertIn(connection.id, scene.edge_items)

        scene.undo_stack.undo()
        self.assertEqual(len(graph.nodes), 1)
        self.assertEqual(graph.connections, [])
        scene.undo_stack.redo()
        self.assertEqual(len(graph.nodes), 2)
        self.assertEqual(len(graph.connections), 1)
        view.close()

    def test_block_event_adds_preconnected_block_attribute_reader(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        event = graph.add_node(registry, "event.player_break_block", 50, 50)
        scene = NodeEditorScene(graph, registry, Translator())
        view = NodeEditorView(scene)
        view.resize(900, 600)
        view.show()
        self.app.processEvents()
        event_item = scene.node_items[event.id]
        position = view.mapFromScene(
            event_item.mapToScene(event_item.boundingRect().center()))

        def choose_block_reader():
            menus = [widget for widget in self.app.topLevelWidgets()
                     if isinstance(widget, QMenu) and widget.isVisible()]
            if not menus:
                return
            menu = menus[-1]
            submenu = menu.actions()[0].menu()
            action = next(
                action for action in submenu.actions()
                if action.text() == "Add Block attribute reader")
            action.trigger()
            menu.close()

        QTimer.singleShot(100, choose_block_reader)
        context_event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, position,
            view.viewport().mapToGlobal(position))
        self.app.sendEvent(view.viewport(), context_event)
        self.app.processEvents()

        reader = next(
            item.node for item in scene.node_items.values()
            if item.node.type_id == "data.get_block_attribute")
        connection = graph.connections[0]
        self.assertEqual(connection.source_port, "block")
        self.assertEqual(connection.target_node, reader.id)
        self.assertEqual(connection.target_port, "block")
        self.assertEqual(graph.validate(registry), [])
        view.close()

    def test_ctrl_a_selects_graph_items_and_view_actions_frame_nodes(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        graph = Graph()
        event = graph.add_node(registry, "event.entity_spawn", -900, -400)
        branch = graph.add_node(registry, "flow.if", 1100, 700)
        graph.connect(registry, event.id, "then", branch.id, "execute")
        scene = NodeEditorScene(graph, registry, Translator())
        view = NodeEditorView(scene)
        view.resize(900, 650)
        view.show()
        self.app.processEvents()

        QTest.keyClick(view, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(
            sum(item.isSelected() for item in scene.node_items.values()), 2)
        self.assertEqual(
            sum(item.isSelected() for item in scene.edge_items.values()), 1)

        view.fit_graph()
        self.assertLess(view.transform().m11(), 1)
        bounds = scene.node_items[event.id].mapRectToScene(
            scene.node_items[event.id].boundingRect()).united(
                scene.node_items[branch.id].mapRectToScene(
                    scene.node_items[branch.id].boundingRect()))
        viewport_center = view.viewport().rect().center()
        self.assertLess(
            (view.mapFromScene(bounds.center()) - viewport_center).manhattanLength(), 5)

        view.reset_view()
        self.assertAlmostEqual(view.transform().m11(), 1.0)
        self.assertLess(
            (view.mapFromScene(bounds.center()) - viewport_center).manhattanLength(), 5)
        view.close()

    def test_node_library_searches_and_displays_script_api_reference(self):
        registry = NodeRegistry()
        register_basic_nodes(registry)
        library = NodeLibrary(registry, Translator())
        library.search.setText("world.afterEvents.playerSpawn")

        buttons = []
        for index in range(library.content_layout.count()):
            widget = library.content_layout.itemAt(index).widget()
            if isinstance(widget, QPushButton):
                buttons.append(widget)
        self.assertEqual(len(buttons), 1)
        self.assertEqual(buttons[0].text(), "On Player Spawn")
        self.assertIn("world.afterEvents.playerSpawn", buttons[0].toolTip())
        library.close()


if __name__ == "__main__":
    unittest.main()
