from copy import deepcopy
from dataclasses import dataclass
from uuid import uuid4
from core.registry import NodeRegistry
from nodes.base import NodeInstance, PortDefinition

@dataclass
class Connection:
    id: str
    source_node: str
    source_port: str
    target_node: str
    target_port: str


_DATA_TYPE_PARENTS: dict[str, tuple[str, ...]] = {
    "player": ("entity",),
    "boolean": ("scalar", "dynamic_property_value"),
    "number": ("scalar", "dynamic_property_value"),
    "string": ("scalar", "dynamic_property_value"),
    "vector3": ("dynamic_property_value",),
}


def _data_type_compatible(source_type: str, target_type: str) -> bool:
    if source_type == "any" or target_type == "any":
        return True
    pending = [source_type]
    visited: set[str] = set()
    while pending:
        current = pending.pop()
        if current == target_type:
            return True
        if current not in visited:
            visited.add(current)
            pending.extend(_DATA_TYPE_PARENTS.get(current, ()))
    return False


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, NodeInstance] = {}
        self.connections: list[Connection] = []

    def add_node(self, registry: NodeRegistry, type_id: str,
                 x: float = 0, y: float = 0) -> NodeInstance:
        definition = registry.get(type_id)
        node = NodeInstance(str(uuid4()), type_id, x, y, deepcopy(definition.default_properties))
        self.nodes[node.id] = node
        return node

    def remove_node(self, node_id: str) -> None:
        self.nodes.pop(node_id, None)
        self.connections = [c for c in self.connections
                            if c.source_node != node_id and c.target_node != node_id]

    def duplicate_nodes(self, node_ids: list[str], offset: float = 40
                        ) -> tuple[list[NodeInstance], list[Connection]]:
        selected_ids = list(dict.fromkeys(node_id for node_id in node_ids if node_id in self.nodes))
        id_map = {node_id: str(uuid4()) for node_id in selected_ids}
        duplicates = []
        for node_id in selected_ids:
            duplicate = deepcopy(self.nodes[node_id])
            duplicate.id = id_map[node_id]
            duplicate.x += offset
            duplicate.y += offset
            self.nodes[duplicate.id] = duplicate
            duplicates.append(duplicate)

        connections = []
        for connection in tuple(self.connections):
            if connection.source_node in id_map and connection.target_node in id_map:
                duplicate = Connection(
                    str(uuid4()), id_map[connection.source_node], connection.source_port,
                    id_map[connection.target_node], connection.target_port)
                self.connections.append(duplicate)
                connections.append(duplicate)
        return duplicates, connections

    def disconnect(self, connection_id: str) -> bool:
        before = len(self.connections)
        self.connections = [c for c in self.connections if c.id != connection_id]
        return len(self.connections) != before

    def get_port(self, registry: NodeRegistry, node_id: str, port_name: str,
                 direction: str) -> PortDefinition | None:
        node = self.nodes[node_id]
        definition = registry.get(node.type_id)
        ports = (definition.outputs_for(node.properties)
                 if direction == "output" else definition.inputs)
        return next((p for p in ports if p.name == port_name), None)

    def get_port_data_type(self, registry: NodeRegistry, node_id: str,
                           port: PortDefinition, direction: str) -> str:
        if port.kind != "data" or direction != "output":
            return port.data_type
        definition = registry.get(self.nodes[node_id].type_id)
        choices = definition.dynamic_output_types.get(port.name)
        if choices is None:
            return port.data_type
        return choices.get(
            self.nodes[node_id].properties.get(definition.dynamic_output_property), "any")

    def _dynamic_output_error(self, registry: NodeRegistry, node_id: str) -> str | None:
        definition = registry.get(self.nodes[node_id].type_id)
        if any(self.nodes[node_id].properties.get(definition.dynamic_output_property) not in choices
               for choices in definition.dynamic_output_types.values()):
            return "graph.error.invalid_attribute"
        for prop in definition.property_definitions:
            if prop.editor == "choice":
                value = self.nodes[node_id].properties.get(prop.name, prop.default)
                if value not in {choice for choice, _ in prop.choices}:
                    return "graph.error.invalid_choice"
            elif prop.editor == "multi_choice":
                value = self.nodes[node_id].properties.get(prop.name, prop.default)
                choices = {choice for choice, _ in prop.choices}
                if (not isinstance(value, (list, tuple))
                        or any(not isinstance(choice, str) or choice not in choices
                               for choice in value)):
                    return "graph.error.invalid_choice"
        return None

    def connect(self, registry: NodeRegistry, source_node: str, source_port: str,
                target_node: str, target_port: str) -> Connection:
        error = self._connection_error(registry, source_node, source_port, target_node, target_port)
        if error:
            raise ValueError(error)
        connection = Connection(str(uuid4()), source_node, source_port, target_node, target_port)
        self.connections.append(connection)
        return connection

    def reconnect(self, registry: NodeRegistry, connection_id: str, source_node: str,
                  source_port: str, target_node: str, target_port: str) -> Connection:
        connection = next((item for item in self.connections if item.id == connection_id), None)
        if connection is None:
            raise ValueError("graph.error.connection_invalid")
        error = self._connection_error(registry, source_node, source_port, target_node, target_port,
                                       ignore_connection_id=connection_id)
        if error:
            raise ValueError(error)
        connection.source_node = source_node
        connection.source_port = source_port
        connection.target_node = target_node
        connection.target_port = target_port
        return connection

    def _connection_error(self, registry: NodeRegistry, source_node: str, source_port: str,
                          target_node: str, target_port: str,
                          ignore_connection_id: str | None = None) -> str | None:
        if source_node not in self.nodes or target_node not in self.nodes:
            return "graph.error.missing_node"
        if source_node == target_node:
            return "graph.error.self_connection"
        try:
            source = self.get_port(registry, source_node, source_port, "output")
            target = self.get_port(registry, target_node, target_port, "input")
        except (KeyError, TypeError):
            return "graph.error.unknown_node_type"
        if source is None or target is None:
            return "graph.error.invalid_port"
        for node_id in (source_node, target_node):
            dynamic_error = self._dynamic_output_error(registry, node_id)
            if dynamic_error:
                return dynamic_error
        if source.kind != target.kind:
            return "graph.error.port_kind"
        source_type = self.get_port_data_type(registry, source_node, source, "output")
        target_type = self.get_port_data_type(registry, target_node, target, "input")
        if source.kind == "data" and not _data_type_compatible(source_type, target_type):
            return "graph.error.data_type"
        if any(c.id != ignore_connection_id and c.target_node == target_node and c.target_port == target_port
               for c in self.connections):
            return "graph.error.input_occupied"
        return None

    def validate(self, registry: NodeRegistry) -> list[str]:
        errors: list[str] = []
        occupied: set[tuple[str, str]] = set()
        unknown_node_types: set[str] = set()
        for node_id, node in self.nodes.items():
            if not isinstance(node_id, str) or node.id != node_id:
                errors.append("graph.error.node_id_mismatch")
            try:
                definition = registry.get(node.type_id)
            except (KeyError, TypeError):
                errors.append("graph.error.unknown_node_type")
                unknown_node_types.add(node_id)
                continue
            if any(node.properties.get(definition.dynamic_output_property) not in choices
                   for choices in definition.dynamic_output_types.values()):
                errors.append("graph.error.invalid_attribute")
            for prop in definition.property_definitions:
                if (prop.editor == "choice"
                        and prop.name != definition.dynamic_output_property):
                    value = node.properties.get(prop.name, prop.default)
                    if value not in {choice for choice, _ in prop.choices}:
                        errors.append("graph.error.invalid_choice")
                elif prop.editor == "multi_choice":
                    value = node.properties.get(prop.name, prop.default)
                    choices = {choice for choice, _ in prop.choices}
                    if (not isinstance(value, (list, tuple))
                            or any(not isinstance(choice, str) or choice not in choices
                                   for choice in value)):
                        errors.append("graph.error.invalid_choice")

        connection_ids = set()
        for c in self.connections:
            if not isinstance(c.id, str) or not c.id:
                errors.append("graph.error.invalid_connection_id")
            elif c.id in connection_ids:
                errors.append("graph.error.duplicate_connection_id")
            else:
                connection_ids.add(c.id)
            if (not isinstance(c.source_node, str) or not isinstance(c.target_node, str)
                    or c.source_node not in self.nodes or c.target_node not in self.nodes):
                errors.append("graph.error.missing_node")
                continue
            if c.source_node in unknown_node_types or c.target_node in unknown_node_types:
                continue
            if c.source_node == c.target_node:
                errors.append("graph.error.self_connection")
            source = self.get_port(registry, c.source_node, c.source_port, "output")
            target = self.get_port(registry, c.target_node, c.target_port, "input")
            if source is None or target is None:
                errors.append("graph.error.invalid_port")
                continue
            if source.kind != target.kind:
                errors.append("graph.error.port_kind")
            source_type = self.get_port_data_type(registry, c.source_node, source, "output")
            target_type = self.get_port_data_type(registry, c.target_node, target, "input")
            if source.kind == "data" and not _data_type_compatible(source_type, target_type):
                errors.append("graph.error.data_type")
            key = (c.target_node, c.target_port)
            if key in occupied:
                errors.append("graph.error.input_occupied")
            occupied.add(key)
        return errors
