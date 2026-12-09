from typing import Callable, Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QInputDialog, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)
from core.localization import Translator


class ProjectManagerPanel(QWidget):
    create_directory_requested = Signal(str)
    create_file_requested = Signal(str)
    remove_path_requested = Signal(str, bool)
    file_selected = Signal(str)

    KIND_ROLE: int = int(Qt.ItemDataRole.UserRole)
    PATH_ROLE: int = KIND_ROLE + 1

    def __init__(self, translator: Translator) -> None:
        super().__init__()
        self.translator: Translator = translator
        self.tr: Callable[..., str] = translator.text
        self._directories: list[str] = []
        self._files: dict[str, str] = {}
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.add_directory_button: QPushButton = QPushButton(
            self.tr("project_manager.add_directory"))
        self.add_file_button: QPushButton = QPushButton(
            self.tr("project_manager.add_file"))
        self.remove_button: QPushButton = QPushButton(self.tr("project_manager.remove"))
        controls.addWidget(self.add_directory_button)
        controls.addWidget(self.add_file_button)
        controls.addWidget(self.remove_button)
        layout.addLayout(controls)

        self.tree: QTreeWidget = QTreeWidget()
        self.tree.setHeaderHidden(True)
        layout.addWidget(self.tree)
        self.add_directory_button.clicked.connect(self.request_directory)
        self.add_file_button.clicked.connect(self.request_file)
        self.remove_button.clicked.connect(self.remove_selected)
        self.tree.itemClicked.connect(self.item_clicked)
        self.tree.itemActivated.connect(self.item_activated)

    def refresh(self, directories: Iterable[str], files: dict[str, str]) -> None:
        self._directories = list(directories)
        self._files = dict(files)
        self.tree.clear()
        items_by_path = {}
        for path in sorted(self._directories, key=lambda value: (value.count("/"), value)):
            parent_path = path.rpartition("/")[0]
            item = QTreeWidgetItem([path.rsplit("/", 1)[-1]])
            item.setData(0, self.KIND_ROLE, "directory")
            item.setData(0, self.PATH_ROLE, path)
            parent = items_by_path.get(parent_path)
            if parent:
                parent.addChild(item)
            else:
                self.tree.addTopLevelItem(item)
            items_by_path[path] = item

        for path in sorted(self._files):
            parent_path, _, name = path.rpartition("/")
            item = QTreeWidgetItem([name or path])
            item.setData(0, self.KIND_ROLE, "file")
            item.setData(0, self.PATH_ROLE, path)
            parent = items_by_path.get(parent_path)
            if parent:
                parent.addChild(item)
            else:
                self.tree.addTopLevelItem(item)
        self.tree.expandAll()

    def retranslate(self) -> None:
        self.add_directory_button.setText(self.tr("project_manager.add_directory"))
        self.add_file_button.setText(self.tr("project_manager.add_file"))
        self.remove_button.setText(self.tr("project_manager.remove"))
        self.refresh(self._directories, self._files)

    def selected_directory(self) -> str:
        item = self.tree.currentItem()
        if item is None:
            return "scripts"
        path = item.data(0, self.PATH_ROLE)
        if item.data(0, self.KIND_ROLE) == "directory":
            return path
        return path.rpartition("/")[0] or "scripts"

    def request_directory(self) -> None:
        name, accepted = QInputDialog.getText(
            self, self.tr("project_manager.directory_title"),
            self.tr("project_manager.directory_prompt"))
        if accepted and name.strip():
            path = f"{self.selected_directory()}/{name.strip()}"
            self.create_directory_requested.emit(path)

    def request_file(self) -> None:
        name, accepted = QInputDialog.getText(
            self, self.tr("project_manager.file_title"),
            self.tr("project_manager.file_prompt"), text="main")
        if accepted and name.strip():
            path = f"{self.selected_directory()}/{name.strip()}"
            self.create_file_requested.emit(path)

    def remove_selected(self) -> None:
        item = self.tree.currentItem()
        if item is not None:
            self.remove_path_requested.emit(
                item.data(0, self.PATH_ROLE),
                item.data(0, self.KIND_ROLE) == "directory")

    def item_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        self.open_file_item(item)

    def item_activated(self, item: QTreeWidgetItem, column: int) -> None:
        self.open_file_item(item)

    def open_file_item(self, item: QTreeWidgetItem) -> None:
        if item.data(0, self.KIND_ROLE) == "file":
            self.file_selected.emit(item.data(0, self.PATH_ROLE))
