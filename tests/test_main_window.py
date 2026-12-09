import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QSettings
from PySide6.QtWidgets import QApplication, QCheckBox

from app.main_window import MainWindow
from core.project import Project, ProjectManager
from ui.panels.project_manager import ProjectManagerPanel
from ui.editor.canvas import NodeEditorView


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_settings(self, directory):
        return QSettings(str(Path(directory) / "window.ini"), QSettings.Format.IniFormat)

    def test_project_manager_opens_visual_script_graph_and_graph_round_trips(self):
        with tempfile.TemporaryDirectory() as directory:
            window = MainWindow(settings=self.make_settings(directory))
            self.assertIsInstance(window.project_manager, ProjectManagerPanel)
            self.assertNotIn("explorer", vars(window))

            window.project_manager.create_file_requested.emit("scripts/helpers.js")
            window.project_manager.create_directory_requested.emit("scripts/helpers")
            path = "scripts/helpers.js"
            view = window.script_views[path]
            self.assertIsInstance(view, NodeEditorView)
            self.assertIsNot(view, window.script_views["scripts/main"])
            graph = window.project.graph_for_script(path)
            self.assertIs(window.script_scenes[path].graph, graph)
            window.script_scenes[path].add_node("event.entity_load", QPointF(40, 60))
            self.assertEqual(len(window.script_scenes[path].node_items), 1)
            self.assertIn("scripts/helpers", window.project.directories)

            path = ProjectManager.save(
                window.project, Path(directory) / "roundtrip.bsp")
            loaded = ProjectManager.load(path)
            self.assertEqual(loaded.main_script_path, "scripts/main")
            self.assertEqual(
                [node.type_id for node in
                 loaded.graph_for_script("scripts/helpers.js").nodes.values()],
                ["event.entity_load"])
            window.set_project(loaded, str(path))
            window.open_script_file("scripts/helpers.js")
            self.assertIsInstance(window.script_views["scripts/helpers.js"], NodeEditorView)
            self.assertEqual(
                [node.type_id for node in
                 window.scene.graph.nodes.values()],
                ["event.entity_load"])
            window.close()

    def test_starter_graph_has_player_spawn_message_and_exact_text(self):
        with tempfile.TemporaryDirectory() as directory:
            window = MainWindow(settings=self.make_settings(directory))
            graph = window.project.graph
            event = next(node for node in graph.nodes.values()
                         if node.type_id == "event.player_spawn")
            condition = next(node for node in graph.nodes.values()
                             if node.type_id == "flow.if")
            message = next(node for node in graph.nodes.values()
                           if node.type_id == "action.send_message")
            text = next(node for node in graph.nodes.values()
                        if node.type_id == "data.string")
            self.assertEqual(text.properties["value"], "Hello, Welcome to this world!")
            self.assertCountEqual(
                [(connection.source_node, connection.source_port,
                  connection.target_node, connection.target_port)
                 for connection in graph.connections],
                [(event.id, "initial_spawn", condition.id, "condition"),
                 (event.id, "then", condition.id, "execute"),
                 (condition.id, "then", message.id, "execute"),
                 (event.id, "player", message.id, "player"),
                 (text.id, "value", message.id, "message")])
            self.assertEqual(window.project.main_script_path, "scripts/main")
            self.assertEqual(window.pages.tabText(0), "main")
            self.assertEqual(graph.validate(window.registry), [])
            window.close()

    def test_loading_an_empty_project_receives_the_starter_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            window = MainWindow(settings=self.make_settings(directory))
            window.set_project(Project("Empty"))
            self.assertEqual(len(window.project.graph.nodes), 4)
            self.assertEqual(len(window.project.graph.connections), 5)
            self.assertEqual(window.project.graph.validate(window.registry), [])
            window.close()

    def test_view_actions_restore_docks_and_layout_settings_can_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory) / "window.ini"
            settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
            window = MainWindow(settings=settings)
            window.show()
            self.app.processEvents()

            view_menu = next(
                action.menu() for action in window.menuBar().actions()
                if action.text() == window.tr("menu.view"))
            view_controls = (
                ("panel.node_library", "view.show_node_library"),
                ("panel.project_manager", "view.show_project_manager"),
                ("panel.inspector", "view.show_inspector"),
            )
            for dock_key, action_key in view_controls:
                dock = window.docks[dock_key]
                action = next(
                    item for item in view_menu.actions()
                    if item.text() == window.tr(action_key))
                dock.hide()
                self.app.processEvents()
                self.assertTrue(dock.isHidden())
                action.trigger()
                self.app.processEvents()
                self.assertFalse(dock.isHidden())

            window.resize(1100, 700)
            saved_size = window.size()
            window.docks["panel.project_manager"].hide()
            window.save_window_layout()
            restored = MainWindow(
                settings=QSettings(str(settings_path), QSettings.Format.IniFormat))
            self.app.processEvents()
            self.assertTrue(restored.docks["panel.project_manager"].isHidden())
            self.assertFalse(restored.docks["panel.node_library"].isHidden())
            self.assertTrue(settings.value(MainWindow.SETTINGS_GEOMETRY_KEY))
            self.assertEqual(restored.height(), saved_size.height())
            restored_view_menu = next(
                action.menu() for action in restored.menuBar().actions()
                if action.text() == restored.tr("menu.view"))
            reset_action = next(
                action for action in restored_view_menu.actions()
                if action.text() == restored.tr("menu.reset_ui_layout"))
            reset_action.trigger()
            self.app.processEvents()
            self.assertTrue(all(not dock.isHidden() for dock in restored.docks.values()))
            self.assertEqual(
                restored.dockWidgetArea(restored.docks["panel.node_library"]).name,
                "LeftDockWidgetArea")
            self.assertEqual(
                restored.dockWidgetArea(restored.docks["panel.project_manager"]).name,
                "LeftDockWidgetArea")
            self.assertEqual(
                restored.dockWidgetArea(restored.docks["panel.inspector"]).name,
                "RightDockWidgetArea")
            window.close()
            restored.close()

    def test_language_selection_retranslates_and_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory) / "window.ini"
            window = MainWindow(settings=self.make_settings(directory))
            language_menu = next(
                action.menu() for action in window.view_menu.actions()
                if action.menu() is not None
                and action.menu().title() == window.tr("menu.language"))
            language_action = next(
                action for action in language_menu.actions()
                if action.text() == "繁體中文")
            language_action.trigger()

            self.assertEqual(window.windowTitle(), "Bedrock Studio")
            self.assertEqual(window.tr("menu.view"), "檢視")
            self.assertTrue(language_action.isChecked())
            self.assertEqual(window.library.search.placeholderText(), "搜尋節點...")
            self.assertEqual(
                window.translator.text("element.add_entity"), "＋實體")
            window.save_window_layout()
            window.close()

            restored = MainWindow(
                settings=QSettings(str(settings_path), QSettings.Format.IniFormat))
            self.assertEqual(restored.translator.language, "zh_TW")
            self.assertEqual(restored.tr("menu.view"), "檢視")
            self.assertEqual(
                restored.docks["panel.project_manager"].windowTitle(), "專案管理員")
            restored.close()

    def test_inspector_port_toggle_updates_active_graph_and_removes_wire(self):
        with tempfile.TemporaryDirectory() as directory:
            window = MainWindow(settings=self.make_settings(directory))
            event = next(
                node for node in window.project.graph.nodes.values()
                if node.type_id == "event.player_spawn")
            item = window.scene.node_items[event.id]
            item.setSelected(True)
            player_checkbox = next(
                checkbox for checkbox in window.inspector.findChildren(QCheckBox)
                if checkbox.text() == "Player")

            player_checkbox.setChecked(False)

            self.assertNotIn(
                ("output", "player"), window.scene.node_items[event.id].sockets)
            self.assertFalse(any(
                connection.source_node == event.id
                and connection.source_port == "player"
                for connection in window.project.graph.connections))
            window.close()


if __name__ == "__main__":
    unittest.main()
