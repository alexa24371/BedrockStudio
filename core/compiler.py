from typing import Any

from core.context import EventContext
from core.graph import Graph, Connection
from core.project import Project
from core.registry import NodeRegistry
from nodes.base import NodeInstance

class CompilationResult:
    def __init__(self, success: bool, output: dict[str, Any] | None = None,
                 errors: list[str] | None = None) -> None:
        self.success: bool = success
        self.output: dict[str, Any] = output or {}
        self.errors: list[str] = errors or []

class GraphCompiler:
    """Produces Bedrock Studio's intermediate representation, not Bedrock JSON yet."""
    def __init__(self, registry: NodeRegistry) -> None:
        self.registry: NodeRegistry = registry

    def compile(self, project: Project) -> CompilationResult:
        graphs = project.script_graph_items()
        if not graphs:
            graphs = {"": project.graph}
        function_targets, errors = self._function_targets(graphs)
        for graph in graphs.values():
            errors.extend(graph.validate(self.registry))
        if errors:
            return CompilationResult(False, errors=errors)
        scripts = [
            {"path": path, **self._compile_graph(graph, function_targets)}
            for path, graph in graphs.items()
        ]
        main_script = self._compile_graph(project.graph, function_targets)
        output = {
            "format": "bedrock-studio-intermediate",
            "generation_status": "intermediate_only",
            "project": project.name,
            "elements": [{"id": e.id, "name": e.name, "type": e.element_type,
                          "components": e.components} for e in project.elements.elements.values()],
            "nodes": main_script["nodes"],
            "connections": main_script["connections"],
            "scripts": scripts,
        }
        return CompilationResult(True, output)

    def _function_targets(self, graphs: dict[str, Graph]
                          ) -> tuple[dict[str, tuple[str, str]], list[str]]:
        definitions: dict[str, tuple[str, str]] = {}
        errors: list[str] = []
        for path, graph in graphs.items():
            for node in graph.nodes.values():
                if node.type_id != "function.entry":
                    continue
                value = node.properties.get("name")
                name = value.strip() if isinstance(value, str) else ""
                if not name:
                    errors.append("function.error.invalid_name")
                elif name in definitions:
                    errors.append("function.error.duplicate_name")
                else:
                    definitions[name] = (path, node.id)
        for path, graph in graphs.items():
            has_entry = any(
                node.type_id == "function.entry"
                for node in graph.nodes.values()
            )
            if not has_entry:
                for node in graph.nodes.values():
                    if node.type_id == "function.return":
                        errors.append("function.error.return_outside_entry")
        for graph in graphs.values():
            for node in graph.nodes.values():
                if node.type_id != "function.call":
                    continue
                value = node.properties.get("function_name")
                name = value.strip() if isinstance(value, str) else ""
                if not name:
                    errors.append("function.error.invalid_name")
                elif name not in definitions:
                    errors.append("function.error.missing_definition")
        graph_calls: dict[str, set[str]] = {}
        for name, (path, node_id) in definitions.items():
            graph = graphs.get(path)
            entry = graph.nodes.get(node_id) if graph is not None else None
            called: set[str] = set()
            if graph is not None and entry is not None:
                pending = [
                    connection.target_node
                    for connection in graph.connections
                    if connection.source_node == entry.id
                    and connection.source_port == "then"
                ]
                visited: set[str] = set()
                while pending:
                    call_id = pending.pop()
                    if call_id in visited or call_id not in graph.nodes:
                        continue
                    visited.add(call_id)
                    call = graph.nodes[call_id]
                    if call.type_id == "function.call":
                        target_name = str(
                            call.properties.get("function_name", "")).strip()
                        if target_name:
                            called.add(target_name)
                    pending.extend(
                        connection.target_node
                        for connection in graph.connections
                        if connection.source_node == call_id
                        and connection.source_port == "then"
                    )
            graph_calls[name] = called

        cyclic: set[str] = set()

        def visit(name: str, stack: list[str]) -> None:
            if name in stack:
                cyclic.update(stack[stack.index(name):])
                return
            for called_name in graph_calls.get(name, set()):
                visit(called_name, stack + [name])

        for name in definitions:
            visit(name, [])
        if cyclic:
            for name in sorted(cyclic):
                errors.append("function.error.recursive_call")
        return definitions, errors

    def _compile_graph(self, graph: Graph,
                       function_targets: dict[str, tuple[str, str]]) -> dict[str, Any]:
        nodes = [self._compile_node(node) for node in graph.nodes.values()]
        for compiled, node in zip(nodes, graph.nodes.values()):
            if node.type_id == "function.call":
                value = node.properties.get("function_name")
                name = value.strip() if isinstance(value, str) else ""
                target = function_targets.get(name)
                if target is not None:
                    compiled["function_target"] = {
                        "script": target[0],
                        "node_id": target[1],
                    }
        connections = [
            {"id": connection.id,
             "kind": self._connection_kind(graph, connection),
             "from": connection.source_node,
             "from_port": connection.source_port,
             "to": connection.target_node,
             "to_port": connection.target_port}
            for connection in graph.connections
        ]
        return {"nodes": nodes, "connections": connections}

    def _compile_node(self, node: NodeInstance) -> dict[str, Any]:
        definition = self.registry.get(node.type_id)
        compiled = {
            "id": node.id,
            "type": node.type_id,
            "properties": node.properties,
            "event_context": self._context_for(node.type_id),
        }
        if definition.api_reference:
            compiled["api_reference"] = definition.api_reference
            compiled["script_api_status"] = "compiler_pending"
        if definition.api_signature:
            compiled["api_signature"] = definition.api_signature
        if definition.api_documentation:
            compiled["api_documentation"] = definition.api_documentation
        return compiled

    def _context_for(self, type_id: str) -> dict[str, str]:
        definition = self.registry.get(type_id)
        context = EventContext()
        for name, data_type in definition.context_values.items():
            context.expose(name, data_type)
        return context.values

    def _connection_kind(self, graph: Graph, connection: Connection) -> str:
        node = graph.nodes[connection.source_node]
        source = self.registry.get(node.type_id)
        port = next(
            p for p in source.outputs_for(node.properties)
            if p.name == connection.source_port)
        return port.kind
