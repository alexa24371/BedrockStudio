
from nodes.base import NodeDefinition


class NodeRegistry:

    def __init__(self) -> None:
        self._definitions: dict[str, NodeDefinition] = {}

    def register(self, definition: NodeDefinition) -> None:

        if definition.type_id in self._definitions:
            raise ValueError(
                f"Node already registered: {definition.type_id}"
            )

        self._definitions[definition.type_id] = definition

    def get(self, type_id: str) -> NodeDefinition:

        if type_id not in self._definitions:
            raise KeyError(
                f"Unknown node type: {type_id}"
            )

        return self._definitions[type_id]

    def all(self) -> list[NodeDefinition]:
        return list(self._definitions.values())

    def by_category(self, category: str) -> list[NodeDefinition]:

        return [
            node
            for node in self._definitions.values()
            if node.category == category
        ]
