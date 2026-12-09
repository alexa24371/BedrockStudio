from typing import Any, Callable

from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QScrollArea, QLineEdit
from PySide6.QtCore import Signal

from core.localization import Translator
from core.registry import NodeRegistry


class NodeLibrary(QWidget):
    node_requested = Signal(str)

    def __init__(self, registry: NodeRegistry, translator: Translator) -> None:
        super().__init__()
        self.registry: NodeRegistry = registry
        self.translator: Translator = translator
        self.tr: Callable[..., str] = translator.text
        self.layout: QVBoxLayout = QVBoxLayout(self)
        self.search: QLineEdit = QLineEdit()
        self.search.setPlaceholderText(self.tr("library.search"))
        self.search.textChanged.connect(self.build_library)
        self.layout.addWidget(self.search)
        self.scroll: QScrollArea = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.content: QWidget = QWidget()
        self.content_layout: QVBoxLayout = QVBoxLayout(self.content)
        self.scroll.setWidget(self.content)
        self.layout.addWidget(self.scroll)
        self._query: str = ""
        self.build_library()

    def build_library(self, *_: Any) -> None:
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        query = self.search.text().lower()
        self._query = query
        categories = {}
        for definition in self.registry.all():
            title = self.tr(definition.title_key or definition.title)
            category = self.tr(definition.category_key or definition.category)
            search_text = " ".join(
                (title, category, definition.type_id, definition.api_reference)).lower()
            if query and query not in search_text:
                continue
            categories.setdefault(category, []).append((definition, title))
        for category, definitions in categories.items():
            self.content_layout.addWidget(QLabel(category.upper()))
            for definition, title in definitions:
                button = QPushButton(title)
                tooltip = self.tr(
                    definition.description_key or definition.description,
                    api_reference=definition.api_reference,
                    api_signature=definition.api_signature)
                if definition.api_reference:
                    tooltip += (f"\n\n{self.tr('node.api_reference')}: "
                                f"{definition.api_reference}")
                    if definition.api_signature:
                        tooltip += (f"\n{self.tr('node.api_signature')}: "
                                    f"{definition.api_signature}")
                    if definition.api_documentation:
                        tooltip += (f"\n{self.tr('node.api_documentation')}: "
                                    f"{definition.api_documentation}")
                    tooltip += f"\n\n{self.tr('node.prototype_notice')}"
                button.setToolTip(tooltip)
                button.clicked.connect(lambda checked=False, type_id=definition.type_id: self.node_requested.emit(type_id))
                self.content_layout.addWidget(button)
        self.content_layout.addStretch()

    def retranslate(self) -> None:
        self.search.setPlaceholderText(self.tr("library.search"))
        self.build_library()
