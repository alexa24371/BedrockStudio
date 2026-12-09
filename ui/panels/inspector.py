from typing import Any, Callable

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit,
    QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox, QGroupBox, QPushButton,
    QHBoxLayout, QScrollArea)
from PySide6.QtCore import Qt, Signal

from core.elements import Element
from core.localization import Translator
from nodes.base import NodeDefinition, NodeInstance, PropertyDefinition
from nodes.components import ComponentRegistry


class Inspector(QWidget):
    component_add_requested = Signal(str)
    component_remove_requested = Signal(str)
    node_property_changed = Signal(str, str, object)

    def __init__(self, translator: Translator,
                 component_registry: ComponentRegistry | None = None) -> None:
        super().__init__()
        self.tr: Callable[..., str] = translator.text
        self.component_registry: ComponentRegistry | None = component_registry
        self.root: QVBoxLayout = QVBoxLayout(self)
        self.scroll_area: QScrollArea = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.content: QWidget = QWidget()
        self.content_layout: QVBoxLayout = QVBoxLayout(self.content)
        self.heading: QLabel = QLabel(self.tr("inspector.title"))
        self.content_layout.addWidget(self.heading)
        self.node_description: QLabel = QLabel()
        self.node_description.setWordWrap(True)
        self.content_layout.addWidget(self.node_description)
        self.form_host: QWidget = QWidget()
        self.form: QFormLayout = QFormLayout(self.form_host)
        self.content_layout.addWidget(self.form_host)
        self.content_layout.addStretch()
        self.scroll_area.setWidget(self.content)
        self.root.addWidget(self.scroll_area)
        self.current_object: NodeInstance | Element | None = None
        self.current_node_definition: NodeDefinition | None = None

    def clear_form(self) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)

    def add_property(self, layout: QFormLayout, definition: PropertyDefinition,
                     values: dict[str, Any],
                     changed: Callable[[str, Any], None]) -> None:
        value = values.get(definition.name, definition.default)
        if definition.editor == "boolean":
            editor = QCheckBox()
            editor.setChecked(bool(value))
            editor.toggled.connect(lambda v, key=definition.name: changed(key, v))
        elif definition.editor == "choice":
            editor = QComboBox()
            for option_value, option_label in definition.choices:
                editor.addItem(self.tr(option_label), option_value)
            index = editor.findData(value)
            if index >= 0: editor.setCurrentIndex(index)
            editor.currentIndexChanged.connect(lambda _, w=editor, key=definition.name: changed(key, w.currentData()))
        elif definition.editor == "multi_choice":
            editor = QWidget()
            choices_layout = QVBoxLayout(editor)
            choices_layout.setContentsMargins(0, 0, 0, 0)
            selected = ({option for option in value if isinstance(option, str)}
                        if isinstance(value, (list, tuple)) else set())
            checkboxes: list[tuple[str, QCheckBox]] = []
            for option_value, option_label in definition.choices:
                checkbox = QCheckBox(self.tr(option_label))
                checkbox.setChecked(option_value in selected)
                choices_layout.addWidget(checkbox)
                checkboxes.append((option_value, checkbox))

            def emit_selected(_: bool = False, key: str = definition.name) -> None:
                changed(key, [
                    option for option, checkbox in checkboxes
                    if checkbox.isChecked()])

            for _, checkbox in checkboxes:
                checkbox.toggled.connect(emit_selected)
        elif definition.editor in ("number", "integer"):
            if definition.editor == "integer":
                editor = QSpinBox()
                editor.setRange(int(definition.minimum if definition.minimum is not None else -999999),
                                int(definition.maximum if definition.maximum is not None else 999999))
                editor.setValue(int(value or 0))
            else:
                editor = QDoubleSpinBox()
                editor.setDecimals(4)
                editor.setRange(float(definition.minimum if definition.minimum is not None else -1e9),
                                float(definition.maximum if definition.maximum is not None else 1e9))
                editor.setValue(float(value or 0))
            editor.valueChanged.connect(lambda v, key=definition.name: changed(key, v))
        else:
            editor = QLineEdit(str(value if value is not None else ""))
            editor.textChanged.connect(lambda v, key=definition.name: changed(key, v))
        layout.addRow(self.tr(definition.label_key), editor)

    def inspect_node(self, node: NodeInstance | None,
                     definition: NodeDefinition | None) -> None:
        self.clear_form()
        self.current_object = node
        self.current_node_definition = definition
        if node is None or definition is None:
            self.heading.setText(self.tr("inspector.title"))
            self.node_description.clear()
            self.form.addRow(QLabel(self.tr("inspector.select_node")))
            return
        self.heading.setText(self.tr(definition.title_key or definition.title))
        description_key = definition.description_key or definition.description
        if description_key:
            self.node_description.setText(self.tr(
                description_key,
                api_reference=definition.api_reference,
                api_signature=definition.api_signature))
        else:
            self.node_description.setText(self.tr("inspector.node_description_missing"))
        for prop in definition.property_definitions:
            self.add_property(self.form, prop, node.properties,
                              lambda key, value, node_id=node.id:
                                  self.node_property_changed.emit(node_id, key, value))

    def inspect_element(self, element: Element | None) -> None:
        self.clear_form()
        self.current_object = element
        self.current_node_definition = None
        self.node_description.clear()
        if element is None:
            self.heading.setText(self.tr("inspector.title"))
            self.form.addRow(QLabel(self.tr("inspector.select_element")))
            return
        self.heading.setText(f"{element.name} — {self.tr('element.' + element.element_type)}")
        if self.component_registry is None:
            return
        available = [d for d in self.component_registry.for_type(element.element_type)
                     if d.component_id not in element.components]
        if available:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            combo = QComboBox()
            for definition in available:
                combo.addItem(self.tr(definition.title_key), definition.component_id)
            add = QPushButton(self.tr("component.add"))
            add.clicked.connect(lambda: self.component_add_requested.emit(combo.currentData()))
            row_layout.addWidget(combo)
            row_layout.addWidget(add)
            self.form.addRow(self.tr("component.add_component"), row)
        for component_id, values in element.components.items():
            definition = self.component_registry.get(component_id)
            group = QGroupBox(self.tr(definition.title_key))
            layout = QFormLayout(group)
            remove = QPushButton(self.tr("component.remove"))
            remove.clicked.connect(lambda checked=False, cid=component_id: self.component_remove_requested.emit(cid))
            layout.addRow(remove)
            self.form.addRow(group)
            for prop in definition.properties:
                self.add_property(layout, prop, values,
                                  lambda key, value, d=values: d.__setitem__(key, value))

    def retranslate(self) -> None:
        if isinstance(self.current_object, NodeInstance):
            self.inspect_node(self.current_object, self.current_node_definition)
        elif isinstance(self.current_object, Element):
            self.inspect_element(self.current_object)
        else:
            self.inspect_node(None, None)

