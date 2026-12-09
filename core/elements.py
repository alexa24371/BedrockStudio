from dataclasses import dataclass, field
from uuid import uuid4

from nodes.components import ComponentRegistry


@dataclass
class Element:
    id: str
    name: str
    element_type: str
    components: dict[str, dict[str, object]] = field(default_factory=dict)

class ElementManager:
    TYPES: tuple[str, ...] = ("entity", "item", "block")

    def __init__(self) -> None:
        self.elements: dict[str, Element] = {}

    def create(self, element_type: str, name: str) -> Element:
        if element_type not in self.TYPES:
            raise ValueError("element.error.invalid_type")
        element = Element(str(uuid4()), name, element_type, {})
        self.elements[element.id] = element
        return element

    def add_component(self, element_id: str, component_id: str,
                      registry: "ComponentRegistry") -> None:
        element = self.elements[element_id]
        definition = registry.get(component_id)
        if element.element_type not in definition.allowed_types:
            raise ValueError("component.error.not_supported")
        if component_id in element.components:
            raise ValueError("component.error.already_added")
        element.components[component_id] = dict(definition.defaults)

    def remove_component(self, element_id: str, component_id: str) -> None:
        self.elements[element_id].components.pop(component_id, None)
