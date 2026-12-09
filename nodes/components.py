from dataclasses import dataclass, field
from typing import Any

from nodes.base import PropertyDefinition


@dataclass
class ComponentDefinition:
    component_id: str
    title_key: str
    allowed_types: tuple[str, ...]
    defaults: dict[str, Any] = field(default_factory=dict)
    properties: tuple[PropertyDefinition, ...] = ()


class ComponentRegistry:
    def __init__(self) -> None:
        self.definitions: dict[str, ComponentDefinition] = {}

    def register(self, definition: ComponentDefinition) -> None:
        self.definitions[definition.component_id] = definition

    def get(self, component_id: str) -> ComponentDefinition:
        return self.definitions[component_id]

    def for_type(self, element_type: str) -> list[ComponentDefinition]:
        return [d for d in self.definitions.values() if element_type in d.allowed_types]


def create_default_component_registry() -> ComponentRegistry:
    registry = ComponentRegistry()
    registry.register(ComponentDefinition("minecraft:health", "component.health",
        ("entity",), {"value": 20, "max": 20},
        (PropertyDefinition("value", "property.current_health", "number", 20, minimum=0),
         PropertyDefinition("max", "property.max_health", "number", 20, minimum=1))))
    registry.register(ComponentDefinition("minecraft:movement", "component.movement",
        ("entity",), {"value": 0.25},
        (PropertyDefinition("value", "property.movement_speed", "number", 0.25, minimum=0),)))
    registry.register(ComponentDefinition("minecraft:damage", "component.damage",
        ("item",), {"value": 1},
        (PropertyDefinition("value", "property.damage", "number", 1, minimum=0),)))
    registry.register(ComponentDefinition("minecraft:destructible_by_mining", "component.destructible",
        ("block",), {"seconds_to_destroy": 1.5},
        (PropertyDefinition("seconds_to_destroy", "property.seconds_to_destroy", "number", 1.5, minimum=0),)))
    return registry
