import json
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QByteArray, Qt, QSettings, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QDockWidget, QFileDialog, QMainWindow, QMessageBox, QWidget,
    QTabWidget,
)

from core.compiler import GraphCompiler
from core.elements import Element
from core.localization import Translator
from core.project import Project, ProjectManager
from core.registry import NodeRegistry
from generators.behaviour_pack import BehaviorPackGenerator, GenerationError
from nodes.builtin.basic import register_basic_nodes
from nodes.components import ComponentRegistry, create_default_component_registry
from ui.editor.canvas import NodeEditorScene, NodeEditorView
from ui.editor.graphics import NodeItem
from ui.panels.inspector import Inspector
from ui.panels.node_library import NodeLibrary
from ui.panels.project_manager import ProjectManagerPanel


class MainWindow(QMainWindow):
    SETTINGS_GEOMETRY_KEY: str = "window/geometry"
    SETTINGS_STATE_KEY: str = "window/state"
    SETTINGS_LANGUAGE_KEY: str = "window/language"
    SETTINGS_VERSION: int = 1

    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings: QSettings = settings if settings is not None else QSettings()
        language = str(self.settings.value(self.SETTINGS_LANGUAGE_KEY, "en_US"))
        supported = {code for code, _ in Translator.SUPPORTED_LANGUAGES}
        if language not in supported:
            language = "en_US"
        self.translator: Translator = Translator(language)
        self.tr: Callable[..., str] = self.translator.text
        self.setWindowTitle(self.tr("app.title"))
        self.resize(1500, 900)

        self.registry: NodeRegistry = NodeRegistry()
        register_basic_nodes(self.registry)
        self.component_registry: ComponentRegistry = create_default_component_registry()
        self.project: Project = Project("My First Add-on")
        self.project.add_script_file("scripts/main")
        self.project_path: str | None = None
        self.compiler: GraphCompiler = GraphCompiler(self.registry)
        self.create_starter_graph()

        scene = NodeEditorScene(self.project.graph, self.registry, self.translator)
        self.scene: NodeEditorScene | None = scene
        self.connect_scene(scene)
        editor = NodeEditorView(scene)
        self.editor: NodeEditorView | None = editor
        main_script_path = self.project.main_script_path
        if main_script_path is None:
            raise RuntimeError("The starter script path was not created.")
        self.pages: QTabWidget = QTabWidget()
        self.pages.setTabsClosable(True)
        self.pages.addTab(editor, main_script_path.rsplit("/", 1)[-1])
        self.pages.setTabToolTip(0, main_script_path)
        self.pages.tabCloseRequested.connect(self.close_page)
        self.pages.currentChanged.connect(self.activate_script_page)
        self.setCentralWidget(self.pages)
        self.script_views: dict[str, NodeEditorView] = {main_script_path: editor}
        self.script_scenes: dict[str, NodeEditorScene] = {main_script_path: scene}

        self.library: NodeLibrary = NodeLibrary(self.registry, self.translator)
        self.project_manager: ProjectManagerPanel = ProjectManagerPanel(self.translator)
        self.inspector: Inspector = Inspector(self.translator, self.component_registry)
        self.docks: dict[str, QDockWidget] = {}
        self.add_panel("panel.node_library", self.library, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.add_panel("panel.project_manager", self.project_manager,
                       Qt.DockWidgetArea.LeftDockWidgetArea)
        self.add_panel("panel.inspector", self.inspector, Qt.DockWidgetArea.RightDockWidgetArea)
        self.library.node_requested.connect(self.add_node)
        self.project_manager.create_directory_requested.connect(self.create_directory)
        self.project_manager.create_file_requested.connect(self.create_script_file)
        self.project_manager.remove_path_requested.connect(self.remove_project_path)
        self.project_manager.file_selected.connect(self.open_script_file)
        self.inspector.component_add_requested.connect(self.add_component)
        self.inspector.component_remove_requested.connect(self.remove_component)
        self.inspector.node_property_changed.connect(self.change_node_property)
        self.create_menus()
        self.refresh_project_manager()
        self.restore_window_layout()
        self.statusBar().showMessage(self.tr("app.ready"))
        self._fit_graph_timer: QTimer = QTimer(self)
        self._fit_graph_timer.setSingleShot(True)
        self._fit_graph_timer.timeout.connect(editor.fit_graph)
        self._fit_graph_timer.start(0)

    def create_starter_graph(self) -> None:
        event = self.project.graph.add_node(self.registry, "event.player_spawn", 80, 120)
        condition = self.project.graph.add_node(self.registry, "flow.if", 420, 120)
        message = self.project.graph.add_node(self.registry, "action.send_message", 760, 120)
        text = self.project.graph.add_node(self.registry, "data.string", 420, 370)
        text.properties["value"] = "Hello, Welcome to this world!"
        self.project.graph.connect(self.registry, event.id, "then", condition.id, "execute")
        self.project.graph.connect(
            self.registry, event.id, "initial_spawn", condition.id, "condition")
        self.project.graph.connect(self.registry, condition.id, "then", message.id, "execute")
        self.project.graph.connect(self.registry, event.id, "player", message.id, "player")
        self.project.graph.connect(self.registry, text.id, "value", message.id, "message")

    def add_panel(self, title_key: str, widget: QWidget,
                  area: Qt.DockWidgetArea) -> QDockWidget:
        dock = QDockWidget(self.tr(title_key), self)
        dock.setObjectName(title_key)
        dock.setWidget(widget)
        self.addDockWidget(area, dock)
        self.docks[title_key] = dock
        return dock

    def add_node(self, type_id: str) -> None:
        if self.scene is None or self.editor is None:
            return
        position = self.editor.mapToScene(self.editor.viewport().rect().center())
        self.scene.add_node(type_id, position)

    def connect_scene(self, scene: NodeEditorScene) -> None:
        scene.message_callback = self.status_message
        scene.selectionChanged.connect(self.update_inspector)
        scene.history_applied.connect(self.refresh_node_inspector)
        if hasattr(self, "undo_action"):
            scene.undo_stack.canUndoChanged.connect(self.update_history_actions)
            scene.undo_stack.canRedoChanged.connect(self.update_history_actions)

    def disconnect_scene(self, scene: NodeEditorScene) -> None:
        scene.selectionChanged.disconnect(self.update_inspector)
        scene.history_applied.disconnect(self.refresh_node_inspector)
        if hasattr(self, "undo_action"):
            scene.undo_stack.canUndoChanged.disconnect(self.update_history_actions)
            scene.undo_stack.canRedoChanged.disconnect(self.update_history_actions)

    def activate_script_page(self, index: int) -> None:
        view = self.pages.widget(index) if index >= 0 else None
        path = next((path for path, page in self.script_views.items()
                     if page is view), None)
        self.editor = view
        self.scene = self.script_scenes.get(path) if path is not None else None
        self.update_inspector()
        self.update_history_actions()

    def update_inspector(self) -> None:
        if self.scene is None:
            self.inspector.inspect_node(None, None)
            return
        selected = next((item for item in self.scene.selectedItems()
                         if isinstance(item, NodeItem)), None)
        if selected is None:
            self.inspector.inspect_node(None, None)
        else:
            self.inspector.inspect_node(
                selected.node, self.registry.get(selected.node.type_id))

    def refresh_node_inspector(self) -> None:
        if self.scene and any(isinstance(item, NodeItem) for item in self.scene.selectedItems()):
            self.update_inspector()

    def change_node_property(self, node_id: str, key: str, value: Any) -> None:
        if self.scene is not None:
            self.scene.set_node_property(node_id, key, value)

    def update_history_actions(self, *_: object) -> None:
        if not hasattr(self, "undo_action"):
            return
        self.undo_action.setEnabled(
            self.scene is not None and self.scene.undo_stack.canUndo())
        self.redo_action.setEnabled(
            self.scene is not None and self.scene.undo_stack.canRedo())

    def refresh_project_manager(self) -> None:
        self.project_manager.refresh(self.project.directories, self.project.files)

    def create_directory(self, path: str) -> None:
        try:
            self.project.add_directory(path)
            self.refresh_project_manager()
            self.status_message(self.tr("project_manager.folder_created"))
        except ValueError as error:
            QMessageBox.warning(
                self, self.tr("project_manager.error_title"), self.tr(str(error)))

    def create_script_file(self, path: str) -> None:
        try:
            path = self.project.add_script_file(path)
            self.refresh_project_manager()
            self.open_script_file(path)
        except ValueError as error:
            QMessageBox.warning(
                self, self.tr("project_manager.error_title"), self.tr(str(error)))

    def remove_project_path(self, path: str, is_directory: bool) -> None:
        key = ("project_manager.confirm_remove_directory" if is_directory
               else "project_manager.confirm_remove_file")
        answer = QMessageBox.question(
            self, self.tr("project_manager.remove"), self.tr(key),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.project.remove_path(path)
            for open_path in tuple(self.script_views):
                if open_path == path or (is_directory and open_path.startswith(path + "/")):
                    view = self.script_views.pop(open_path)
                    scene = self.script_scenes.pop(open_path, None)
                    if scene is not None:
                        self.disconnect_scene(scene)
                    tab_index = self.pages.indexOf(view)
                    if tab_index >= 0:
                        self.pages.removeTab(tab_index)
                    view.deleteLater()
            self.refresh_project_manager()
        except ValueError as error:
            QMessageBox.warning(
                self, self.tr("project_manager.error_title"), self.tr(str(error)))

    def open_script_file(self, path: str) -> None:
        if path not in self.project.files:
            QMessageBox.warning(
                self, self.tr("project_manager.error_title"),
                self.tr("project_manager.file_missing"))
            return
        existing = self.script_views.get(path)
        if existing is not None:
            self.pages.setCurrentWidget(existing)
            return
        graph = self.project.graph_for_script(path)
        scene = NodeEditorScene(graph, self.registry, self.translator)
        self.connect_scene(scene)
        view = NodeEditorView(scene)
        self.script_scenes[path] = scene
        self.script_views[path] = view
        index = self.pages.addTab(view, path.rsplit("/", 1)[-1])
        self.pages.setTabToolTip(index, path)
        self.pages.setCurrentWidget(view)
        view.fit_graph()

    def close_page(self, index: int) -> None:
        page = self.pages.widget(index)
        for path, view in tuple(self.script_views.items()):
            if view is page:
                del self.script_views[path]
                scene = self.script_scenes.pop(path, None)
                if scene is not None:
                    self.disconnect_scene(scene)
                break
        self.pages.removeTab(index)
        page.deleteLater()

    def add_component(self, component_id: str) -> None:
        element = self.inspector.current_object
        if not isinstance(element, Element):
            return
        try:
            self.project.elements.add_component(
                element.id, component_id, self.component_registry)
            self.inspector.inspect_element(element)
        except (KeyError, ValueError) as error:
            QMessageBox.warning(self, self.tr("dialog.component_error"), self.tr(str(error)))

    def remove_component(self, component_id: str) -> None:
        element = self.inspector.current_object
        if not isinstance(element, Element):
            return
        self.project.elements.remove_component(element.id, component_id)
        self.inspector.inspect_element(element)

    def save_project(self) -> None:
        if not self.project_path:
            path, _ = QFileDialog.getSaveFileName(
                self, self.tr("file.save_title"), "", self.tr("file.project_filter"))
            if not path:
                return
            self.project_path = path if path.lower().endswith(".bsp") else path + ".bsp"
        try:
            self.project_path = str(ProjectManager.save(self.project, self.project_path))
            self.status_message(self.tr("file.saved"))
        except Exception as error:
            QMessageBox.critical(self, self.tr("dialog.save_error"), str(error))

    def load_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self.tr("file.open_title"), "", self.tr("file.project_filter"))
        if not path:
            return
        try:
            project = ProjectManager.load(path)
            errors = []
            for graph in project.script_graph_items().values():
                for node in graph.nodes.values():
                    self.registry.get(node.type_id)
                errors.extend(graph.validate(self.registry))
            if errors:
                raise ValueError("\n".join(self.tr(error) for error in errors))
            self.set_project(project, path)
            self.status_message(self.tr("file.loaded"))
        except Exception as error:
            message = str(error)
            if message.startswith("project.error."):
                message = self.tr(message)
            QMessageBox.critical(self, self.tr("dialog.load_error"), message)

    def set_project(self, project: Project, path: str | None = None) -> None:
        self.project, self.project_path = project, path
        if self.project.main_script_path is None:
            if self.project.files:
                self.project.bind_main_script(sorted(self.project.files)[0])
            else:
                self.project.add_script_file("scripts/main")
        main_script_path = self.project.main_script_path
        if main_script_path is None:
            raise RuntimeError("The project has no main script path.")
        if not self.project.graph.nodes:
            self.create_starter_graph()
        self.clear_script_pages()
        scene = NodeEditorScene(self.project.graph, self.registry, self.translator)
        self.scene = scene
        self.connect_scene(scene)
        editor = NodeEditorView(scene)
        self.editor = editor
        self.script_views[main_script_path] = editor
        self.script_scenes[main_script_path] = scene
        self.pages.addTab(editor, main_script_path.rsplit("/", 1)[-1])
        self.pages.setTabToolTip(0, main_script_path)
        self.pages.setCurrentIndex(0)
        self.refresh_project_manager()
        self.inspector.inspect_node(None, None)

    def clear_script_pages(self) -> None:
        for scene in self.script_scenes.values():
            self.disconnect_scene(scene)
        for index in reversed(range(self.pages.count())):
            page = self.pages.widget(index)
            self.pages.removeTab(index)
            page.deleteLater()
        self.script_views.clear()
        self.script_scenes.clear()
        self.scene = None
        self.editor = None

    def export_intermediate(self) -> None:
        result = self.compiler.compile(self.project)
        if not result.success:
            QMessageBox.warning(
                self, self.tr("compile.failed"),
                "\n".join(self.tr(error) for error in result.errors))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.tr("compile.export_title"), "compiled-project.json",
            self.tr("file.json_filter"))
        if not path:
            return
        Path(path).write_text(json.dumps(result.output, indent=4), encoding="utf-8")
        self.status_message(self.tr("compile.exported"))

    def build_behavior_pack(self) -> None:
        output_directory = QFileDialog.getExistingDirectory(
            self, self.tr("compile.build_title"),
            str(Path.home()))
        if not output_directory:
            return
        generator = BehaviorPackGenerator(self.project, self.registry)
        try:
            pack_path = generator.generate(output_directory)
        except GenerationError as error:
            messages = "\n".join(error.errors)
            QMessageBox.warning(
                self, self.tr("compile.build_failed"), messages)
            return
        except Exception as error:
            QMessageBox.critical(
                self, self.tr("compile.build_failed"), str(error))
            return
        mcaddon = generator.last_result.mcaddon_path if generator.last_result else None
        location = mcaddon if mcaddon is not None else pack_path
        self.status_message(
            f"{self.tr('compile.build_success')}: {location}")

    def create_menus(self) -> None:
        self.file_menu = self.menuBar().addMenu("")
        self.edit_menu = self.menuBar().addMenu("")
        self.view_menu = self.menuBar().addMenu("")
        self.file_actions: dict[str, QAction] = {}
        self.edit_actions: dict[str, QAction] = {}
        self.view_actions: dict[str, QAction] = {}

        for key, callback in (
                ("menu.save", self.save_project),
                ("menu.open", self.load_project),
                ("menu.export", self.export_intermediate),
                ("menu.build", self.build_behavior_pack),
                ("menu.exit", self.close)):
            action = QAction(self)
            action.triggered.connect(callback)
            self.file_actions[key] = action
        self.file_menu.addAction(self.file_actions["menu.save"])
        self.file_menu.addAction(self.file_actions["menu.open"])
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.file_actions["menu.export"])
        self.file_menu.addAction(self.file_actions["menu.build"])
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.file_actions["menu.exit"])

        self.undo_action: QAction = QAction(self.tr("menu.undo"), self)
        self.undo_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Undo))
        self.undo_action.triggered.connect(self.undo_active)
        self.redo_action: QAction = QAction(self.tr("menu.redo"), self)
        self.redo_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Redo))
        self.redo_action.triggered.connect(self.redo_active)
        self.edit_menu.addAction(self.undo_action)
        self.edit_menu.addAction(self.redo_action)
        if self.scene is None:
            raise RuntimeError("The main graph scene was not created.")
        self.scene.undo_stack.canUndoChanged.connect(self.update_history_actions)
        self.scene.undo_stack.canRedoChanged.connect(self.update_history_actions)
        self.update_history_actions()
        for key, callback, shortcut in (
                ("menu.duplicate_selected", self.duplicate_active_selected, "Ctrl+D"),
                ("menu.delete_selected", self.delete_active_selected, "Delete")):
            action = QAction(self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            self.edit_actions[key] = action
        self.edit_menu.addSeparator()
        for action in self.edit_actions.values():
            self.edit_menu.addAction(action)

        for key, callback, shortcut in (
                ("menu.fit_graph", self.fit_active_graph, "Ctrl+Shift+F"),
                ("menu.reset_view", self.reset_view, "Ctrl+0")):
            action = QAction(self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            self.view_actions[key] = action
        self.view_menu.addAction(self.view_actions["menu.fit_graph"])
        self.view_menu.addAction(self.view_actions["menu.reset_view"])
        self.view_menu.addSeparator()
        for key, action_key in (
                ("panel.node_library", "view.show_node_library"),
                ("panel.project_manager", "view.show_project_manager"),
                ("panel.inspector", "view.show_inspector")):
            action = self.docks[key].toggleViewAction()
            self.view_actions[action_key] = action
            self.view_menu.addAction(action)
        self.view_menu.addSeparator()
        reset_action = QAction(self)
        reset_action.triggered.connect(self.reset_ui_layout)
        self.view_actions["menu.reset_ui_layout"] = reset_action
        self.view_menu.addAction(reset_action)
        self.view_menu.addSeparator()
        self.language_menu = self.view_menu.addMenu("")
        self.language_actions: dict[str, QAction] = {}
        self.language_action_group = QActionGroup(self)
        self.language_action_group.setExclusive(True)
        for language, label_key in Translator.SUPPORTED_LANGUAGES:
            action = QAction(self)
            action.setCheckable(True)
            action.triggered.connect(
                lambda checked=False, selected=language: self.set_language(selected))
            self.language_action_group.addAction(action)
            self.language_actions[language] = action
            self.language_menu.addAction(action)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(self.tr("app.title"))
        self.file_menu.setTitle(self.tr("menu.file"))
        self.edit_menu.setTitle(self.tr("menu.edit"))
        self.view_menu.setTitle(self.tr("menu.view"))
        for key, action in self.file_actions.items():
            action.setText(self.tr(key))
        for key, action in self.edit_actions.items():
            action.setText(self.tr(key))
        self.undo_action.setText(self.tr("menu.undo"))
        self.redo_action.setText(self.tr("menu.redo"))
        for key, action in self.view_actions.items():
            if key.startswith("view.show_"):
                action.setText(self.tr(key))
            else:
                action.setText(self.tr(key))
        self.language_menu.setTitle(self.tr("menu.language"))
        for language, label_key in Translator.SUPPORTED_LANGUAGES:
            action = self.language_actions[language]
            action.setText(self.tr(label_key))
            action.setChecked(self.translator.language == language)
        for key, dock in self.docks.items():
            dock.setWindowTitle(self.tr(key))
        self.library.retranslate()
        self.project_manager.retranslate()
        self.inspector.retranslate()
        for scene in self.script_scenes.values():
            scene.rebuild()
        self.update_history_actions()

    def set_language(self, language: str) -> None:
        self.translator.set_language(language)
        self.settings.setValue(self.SETTINGS_LANGUAGE_KEY, language)
        self.settings.sync()
        self.retranslate_ui()

    def _apply_default_dock_layout(self) -> None:
        library = self.docks["panel.node_library"]
        project = self.docks["panel.project_manager"]
        inspector = self.docks["panel.inspector"]
        for dock in (library, project, inspector):
            self.removeDockWidget(dock)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, library)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, project)
        self.splitDockWidget(library, project, Qt.Orientation.Vertical)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, inspector)
        self.resizeDocks([library, project], [420, 420], Qt.Orientation.Vertical)
        self.resizeDocks([library, inspector], [300, 360], Qt.Orientation.Horizontal)
        for dock in (library, project, inspector):
            dock.show()

    def restore_window_layout(self) -> None:
        self._apply_default_dock_layout()
        geometry = self.settings.value(self.SETTINGS_GEOMETRY_KEY)
        state = self.settings.value(self.SETTINGS_STATE_KEY)
        if geometry:
            self.restoreGeometry(QByteArray(geometry))
        if state:
            self.restoreState(QByteArray(state), self.SETTINGS_VERSION)

    def save_window_layout(self) -> None:
        self.settings.setValue(self.SETTINGS_GEOMETRY_KEY, self.saveGeometry())
        self.settings.setValue(
            self.SETTINGS_STATE_KEY, self.saveState(self.SETTINGS_VERSION))
        self.settings.sync()

    def reset_ui_layout(self) -> None:
        self._apply_default_dock_layout()
        self.resize(1500, 900)
        self.status_message(self.tr("view.layout_reset"))

    def reset_view(self) -> None:
        if self.editor is not None:
            self.editor.reset_view()

    def fit_active_graph(self) -> None:
        if self.editor is not None:
            self.editor.fit_graph()

    def duplicate_active_selected(self) -> None:
        if self.scene is not None:
            self.scene.duplicate_selected()

    def delete_active_selected(self) -> None:
        if self.scene is not None:
            self.scene.delete_selected()

    def undo_active(self) -> None:
        if self.scene is not None:
            self.scene.undo_stack.undo()

    def redo_active(self) -> None:
        if self.scene is not None:
            self.scene.undo_stack.redo()

    def status_message(self, message: str) -> None:
        self.statusBar().showMessage(message, 4000)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._fit_graph_timer.stop()
        self.save_window_layout()
        for scene in self.script_scenes.values():
            self.disconnect_scene(scene)
        self.scene = None
        self.editor = None
        super().closeEvent(event)
