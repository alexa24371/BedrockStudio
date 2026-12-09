from dataclasses import dataclass, field
from typing import Any, Literal

PortKind = Literal["execution", "data"]
PropertyEditor = Literal[
    "text", "number", "integer", "boolean", "choice", "multi_choice"]


@dataclass
class PortDefinition:
    name: str
    label: str
    kind: PortKind = "execution"
    data_type: str = "any"

@dataclass
class PropertyDefinition:
    name: str
    label_key: str
    editor: PropertyEditor = "text"
    default: Any = None
    choices: tuple[tuple[str, str], ...] = ()
    minimum: float | None = None
    maximum: float | None = None


@dataclass
class NodeDefinition:
    type_id: str
    title: str
    category: str
    inputs: tuple[PortDefinition, ...] = ()
    outputs: tuple[PortDefinition, ...] = ()
    default_properties: dict[str, Any] = field(default_factory=dict)
    description: str = ""
    title_key: str = ""
    category_key: str = ""
    description_key: str = ""
    property_definitions: tuple[PropertyDefinition, ...] = ()
    context_values: dict[str, str] = field(default_factory=dict)
    dynamic_output_types: dict[str, dict[str, str]] = field(default_factory=dict)
    dynamic_output_property: str = "attribute"
    configurable_output_property: str = ""
    output_label_keys: dict[str, str] = field(default_factory=dict)
    display_property: str = ""
    api_reference: str = ""
    api_signature: str = ""
    api_documentation: str = ""

    def outputs_for(self, properties: dict[str, Any]) -> tuple[PortDefinition, ...]:
        property_name = self.configurable_output_property
        if not property_name:
            return self.outputs
        selected = properties.get(
            property_name, self.default_properties.get(property_name, []))
        if not isinstance(selected, (list, tuple)):
            return tuple(port for port in self.outputs if port.kind == "execution")
        if any(not isinstance(name, str) for name in selected):
            return tuple(port for port in self.outputs if port.kind == "execution")
        selected_names = set(selected)
        return tuple(
            port for port in self.outputs
            if port.kind == "execution" or port.name in selected_names)


@dataclass
class NodeInstance:
    id: str
    type_id: str
    x: float
    y: float
    properties: dict[str, Any] = field(default_factory=dict)
