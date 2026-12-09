import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from core.localization import Translator
from ui.panels.project_manager import ProjectManagerPanel


class ProjectManagerPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_refresh_builds_file_tree_and_emits_selected_project_path(self):
        panel = ProjectManagerPanel(Translator())
        panel.refresh(
            {"scripts", "scripts/helpers"},
            {"scripts/main.js": "", "scripts/helpers/player.js": ""},
        )
        root = panel.tree.topLevelItem(0)
        self.assertEqual(root.text(0), "scripts")
        self.assertEqual(root.childCount(), 2)

        main_file = next(
            root.child(index) for index in range(root.childCount())
            if root.child(index).text(0) == "main.js")
        selected_paths = []
        panel.file_selected.connect(selected_paths.append)
        panel.tree.itemClicked.emit(main_file, 0)
        self.assertEqual(selected_paths, ["scripts/main.js"])
        panel.tree.setCurrentItem(main_file)
        self.assertEqual(panel.selected_directory(), "scripts")
        panel.close()


if __name__ == "__main__":
    unittest.main()
