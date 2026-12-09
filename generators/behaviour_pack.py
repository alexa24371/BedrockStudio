
from pathlib import Path
from uuid import UUID, uuid5
from dataclasses import dataclass, field
from typing import Any
import json
import re
import zipfile

from core.compiler import GraphCompiler
from core.registry import NodeRegistry
from core.project import Project
from nodes.builtin.basic import register_basic_nodes
from generators.base import BaseGenerator


@dataclass
class GenerationResult:
    success: bool
    pack_path: Path | None = None
    files: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    mcaddon_path: Path | None = None
    report: dict[str, Any] = field(default_factory=dict)


class GenerationError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


class BehaviorPackGenerator(BaseGenerator):
    SUPPORTED_NODE_TYPES = {
        "event.player_spawn",
        "flow.if",
        "data.string",
        "data.boolean",
        "action.send_message",
        "function.entry",
        "function.call",
        "function.return",
    }

    def __init__(self, project: Project, registry: NodeRegistry | None = None) -> None:
        super().__init__(project)
        self.registry = registry or NodeRegistry()
        if registry is None:
            register_basic_nodes(self.registry)
        self.last_result: GenerationResult | None = None

    def build(self, output_directory: str | Path) -> GenerationResult:
        compiler = GraphCompiler(self.registry)
        compiled = compiler.compile(self.project)
        if not compiled.success:
            result = GenerationResult(False, errors=[
                f"generation.graph_error:{error}" for error in compiled.errors])
            self.last_result = result
            return result

        graph = self.project.graph
        unsupported = [
            node.type_id for node in graph.nodes.values()
            if node.type_id not in self.SUPPORTED_NODE_TYPES
        ]
        for script_graph in self.project.script_graph_items().values():
            if script_graph is graph:
                continue
            unsupported.extend(
                node.type_id for node in script_graph.nodes.values()
                if node.type_id not in self.SUPPORTED_NODE_TYPES
            )
        if unsupported:
            unique = list(dict.fromkeys(unsupported))
            result = GenerationResult(False, errors=[
                f"Unsupported node type: {type_id}" for type_id in unique])
            self.last_result = result
            return result

        event_nodes = [
            node for node in graph.nodes.values()
            if node.type_id == "event.player_spawn"
        ]
        if not event_nodes:
            result = GenerationResult(
                False,
                errors=["Unsupported execution graph: missing event.player_spawn root"])
            self.last_result = result
            return result

        for script_path, script_graph in self.project.script_graph_items().items():
            unreachable_errors = self._validate_execution_reachability(script_graph)
            if unreachable_errors:
                result = GenerationResult(False, errors=[
                    f"{script_path}:{error}" for error in unreachable_errors])
                self.last_result = result
                return result

        cycle_errors = self._validate_function_cycles()
        if cycle_errors:
            result = GenerationResult(False, errors=cycle_errors)
            self.last_result = result
            return result

        handlers: list[str] = []
        errors: list[str] = []
        for event in event_nodes:
            try:
                handlers.append(self._build_player_spawn_handler(graph, event.id))
            except ValueError as error:
                errors.append(str(error))
        if errors:
            result = GenerationResult(False, errors=errors)
            self.last_result = result
            return result

        functions: list[str] = []
        for script_path, script_graph in self.project.script_graph_items().items():
            for node in script_graph.nodes.values():
                if node.type_id == "function.entry":
                    try:
                        functions.append(self._build_function_entry(script_graph, node))
                    except ValueError as error:
                        errors.append(f"{script_path}:{error}")
        if errors:
            result = GenerationResult(False, errors=errors)
            self.last_result = result
            return result

        script_parts = ['import { world } from "@minecraft/server";']
        if functions:
            script_parts.append("\n\n".join(functions))
        if handlers:
            script_parts.append("\n\n".join(handlers))
        script = "\n\n".join(script_parts) + "\n"
        namespace = UUID("c9d2a8e4-8f86-4b2a-a9e1-9ca6c2dc1e5d")
        pack_name = f"{self.project.name}_BP"
        pack_path = Path(output_directory) / pack_name
        pack_path.mkdir(parents=True, exist_ok=True)

        manifest = self._create_script_manifest()
        files = {
            "manifest.json": json.dumps(manifest, indent=4) + "\n",
            "scripts/main.js": script,
        }
        self.write_json(pack_path / "manifest.json", manifest)
        script_path = pack_path / "scripts" / "main.js"
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(script, encoding="utf-8")
        (pack_path / "entities").mkdir(exist_ok=True)
        (pack_path / "items").mkdir(exist_ok=True)
        (pack_path / "blocks").mkdir(exist_ok=True)
        mcaddon_path = self._create_mcaddon(pack_path)
        report = {
            "target": "Minecraft Bedrock 1.21+",
            "script_runtime": "@minecraft/server 2.0.0",
            "pack": str(pack_path),
            "mcaddon": str(mcaddon_path),
            "files": sorted(files),
            "unsupported_nodes": [],
        }
        result = GenerationResult(
            True,
            pack_path=pack_path,
            files=files,
            mcaddon_path=mcaddon_path,
            report=report,
        )
        self.last_result = result
        return result

    def generate(self, output_directory: str | Path,
                 registry: NodeRegistry | None = None) -> Path:
        if registry is not None:
            self.registry = registry
        result = self.build(output_directory)
        if not result.success:
            raise GenerationError(result.errors)
        if result.pack_path is None:
            raise GenerationError(["generation.error.no_output"])
        return result.pack_path

    def export_mcaddon(self, output_directory: str | Path) -> GenerationResult:
        result = self.build(output_directory)
        return result

    def _create_mcaddon(self, pack_path: Path) -> Path:
        mcaddon_path = pack_path.parent / f"{pack_path.name}.mcaddon"
        with zipfile.ZipFile(
                mcaddon_path, "w", compression=zipfile.ZIP_DEFLATED,
                compresslevel=9) as archive:
            for file_path in sorted(
                    (path for path in pack_path.rglob("*") if path.is_file()),
                    key=lambda path: path.relative_to(pack_path).as_posix()):
                relative = file_path.relative_to(pack_path).as_posix()
                archive_path = f"{pack_path.name}/{relative}"
                info = zipfile.ZipInfo(archive_path, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, file_path.read_bytes())
        return mcaddon_path

    def _create_script_manifest(self) -> dict[str, Any]:
        name = f"{self.project.name} Behavior Pack"
        namespace = UUID("c9d2a8e4-8f86-4b2a-a9e1-9ca6c2dc1e5d")
        return {
            "format_version": 2,
            "header": {
                "name": name,
                "description": "Generated by Bedrock Studio",
                "uuid": str(uuid5(namespace, f"{name}:header")),
                "version": [1, 0, 0],
                "min_engine_version": [1, 21, 0],
            },
            "modules": [
                {
                    "type": "data",
                    "uuid": str(uuid5(namespace, f"{name}:module:data")),
                    "version": [1, 0, 0],
                },
                {
                    "type": "script",
                    "language": "javascript",
                    "entry": "scripts/main.js",
                    "uuid": str(uuid5(namespace, f"{name}:module:script")),
                    "version": [1, 0, 0],
                },
            ],
            "dependencies": [
                {
                    "module_name": "@minecraft/server",
                    "version": [2, 0, 0],
                }
            ],
        }

    def _outgoing(self, graph: Any, source_id: str, source_port: str) -> list[Any]:
        return [
            connection for connection in graph.connections
            if connection.source_node == source_id
            and connection.source_port == source_port
        ]

    def _incoming_source(self, graph: Any, target_id: str,
                         target_port: str) -> tuple[Any, str] | None:
        connection = next((
            connection for connection in graph.connections
            if connection.target_node == target_id
            and connection.target_port == target_port
        ), None)
        if connection is None:
            return None
        return graph.nodes.get(connection.source_node), connection.source_port

    def _validate_execution_reachability(self, graph: Any) -> list[str]:
        reachable: set[str] = set()
        pending: list[str] = [
            node.id for node in graph.nodes.values()
            if node.type_id in {"event.player_spawn", "function.entry"}
        ]
        while pending:
            node_id = pending.pop()
            if node_id in reachable:
                continue
            reachable.add(node_id)
            node = graph.nodes[node_id]
            if node.type_id == "event.player_spawn":
                ports = ("then",)
            elif node.type_id == "function.entry":
                ports = ("then",)
            elif node.type_id == "flow.if":
                if self._outgoing(graph, node_id, "else"):
                    return [
                        f"Unsupported execution path: flow.if {node_id} uses the else branch"]
                ports = ("then",)
            elif node.type_id == "function.call":
                ports = ("then",)
            elif node.type_id in {"action.send_message", "function.return"}:
                ports = ()
            else:
                ports = ()
            for port in ports:
                for connection in self._outgoing(graph, node_id, port):
                    pending.append(connection.target_node)

        execution_nodes = {
            node.id for node in graph.nodes.values()
            if node.type_id in {
                "flow.if", "action.send_message",
                "function.call", "function.return",
            }
        }
        unreachable = sorted(execution_nodes - reachable)
        return [
            f"generation.invalid_execution_path:{node_id}:unreachable_node"
            for node_id in unreachable
        ]

    def _resolve_data(self, graph: Any, target_id: str, target_port: str,
                      event_id: str, player_expression: str = "event.player") -> str:
        incoming = self._incoming_source(graph, target_id, target_port)
        if incoming is None:
            raise ValueError(
                f"generation.invalid_execution_path:{target_id}:{target_port}:missing_input")
        source, source_port = incoming
        if source is None:
            raise ValueError(
                f"generation.invalid_execution_path:{target_id}:{target_port}:missing_source")
        if source.type_id == "data.string":
            return json.dumps(str(source.properties.get("value", "")), ensure_ascii=False)
        if source.type_id == "data.boolean":
            return "true" if bool(source.properties.get("value", False)) else "false"
        if source.type_id == "event.player_spawn" and source_port == "player":
            if source.id == event_id:
                return player_expression
        if source.type_id == "event.player_spawn" and source_port == "initial_spawn":
            if source.id == event_id:
                return "event.initialSpawn"
        if source.type_id == "function.entry" and source_port == "player":
            return "player"
        raise ValueError(
            f"Unsupported data connection for node {target_id}, port {target_port}")

    def _build_player_spawn_handler(self, graph: Any, event_id: str) -> str:
        body_lines: list[str] = []
        execution_targets = self._outgoing(graph, event_id, "then")
        if not execution_targets:
            raise ValueError(
                f"generation.invalid_execution_path:{event_id}:player_spawn:no_then_output")

        for connection in execution_targets:
            target = graph.nodes.get(connection.target_node)
            if target is None:
                raise ValueError(
                    f"generation.invalid_execution_path:{event_id}:missing_target")
            body_lines.extend(self._build_execution_node(
                graph, target, event_id, 1, "event.player"))

        body = "\n" if not body_lines else "\n" + "\n".join(body_lines)
        return (
            "world.afterEvents.playerSpawn.subscribe((event) => {"
            f"{body}\n"
            "});"
        )

    def _build_execution_node(self, graph: Any, node: Any,
                              event_id: str, indent_level: int,
                              player_expression: str = "event.player") -> list[str]:
        indent = "    " * indent_level
        if node.type_id == "flow.if":
            condition = self._resolve_data(
                graph, node.id, "condition", event_id, player_expression)
            true_targets = self._outgoing(graph, node.id, "then")
            if not true_targets:
                raise ValueError(
                    f"generation.invalid_execution_path:{node.id}:if:no_then_output")
            lines = [f"{indent}if ({condition}) {{"]
            for connection in true_targets:
                target = graph.nodes.get(connection.target_node)
                if target is None:
                    raise ValueError(
                        f"generation.invalid_execution_path:{node.id}:if:missing_target")
                for line in self._build_execution_node(
                        graph, target, event_id, indent_level + 1,
                        player_expression):
                    lines.append(line)
            lines.append(f"{indent}}}")
            return lines
        if node.type_id == "action.send_message":
            player = self._resolve_data(
                graph, node.id, "player", event_id, player_expression)
            message = self._resolve_data(
                graph, node.id, "message", event_id, player_expression)
            line = f"{indent}{player}.sendMessage({message});"
            return [line]
        if node.type_id == "function.call":
            name = str(node.properties.get("function_name", "")).strip()
            if not name:
                raise ValueError(
                    f"generation.invalid_execution_path:{node.id}:function_call:missing_name")
            function_name = self._javascript_identifier(name)
            line = f"{indent}{function_name}({player_expression});"
            return [line]
        if node.type_id == "function.return":
            return [f"{indent}return;"]
        raise ValueError(
            f"Unsupported execution node: {node.type_id}")

    def _javascript_identifier(self, name: str) -> str:
        identifier = re.sub(r"[^A-Za-z0-9_$]", "_", name)
        if not identifier:
            identifier = "bedrockFunction"
        if identifier[0].isdigit():
            identifier = "_" + identifier
        return identifier

    def _function_definitions(self) -> dict[str, tuple[Any, Any]]:
        definitions: dict[str, tuple[Any, Any]] = {}
        for script_graph in self.project.script_graph_items().values():
            for node in script_graph.nodes.values():
                if node.type_id == "function.entry":
                    name = str(node.properties.get("name", "")).strip()
                    if name:
                        definitions[name] = (script_graph, node)
        return definitions

    def _validate_function_cycles(self) -> list[str]:
        definitions = self._function_definitions()
        graph_names: dict[str, set[str]] = {}
        for name, (graph, entry) in definitions.items():
            called_names: set[str] = set()
            pending = [
                connection.target_node
                for connection in graph.connections
                if connection.source_node == entry.id
                and connection.source_port == "then"
            ]
            visited: set[str] = set()
            while pending:
                node_id = pending.pop()
                if node_id in visited or node_id not in graph.nodes:
                    continue
                visited.add(node_id)
                node = graph.nodes[node_id]
                if node.type_id == "function.call":
                    called_name = str(
                        node.properties.get("function_name", "")).strip()
                    if called_name:
                        called_names.add(called_name)
                for port in ("then",):
                    pending.extend(
                        connection.target_node
                        for connection in graph.connections
                        if connection.source_node == node_id
                        and connection.source_port == port
                    )
            graph_names[name] = called_names

        cyclic: set[str] = set()

        def visit(name: str, stack: list[str]) -> None:
            if name in stack:
                cyclic.update(stack[stack.index(name):])
                return
            if name not in definitions:
                return
            for called_name in graph_names.get(name, set()):
                visit(called_name, stack + [name])

        for name in definitions:
            visit(name, [])
        return [
            f"function.error.recursive_call:{name}"
            for name in sorted(cyclic)
        ]

    def _build_function_entry(self, graph: Any, entry: Any) -> str:
        name = str(entry.properties.get("name", "")).strip()
        if not name:
            raise ValueError(
                f"generation.invalid_execution_path:{entry.id}:function_entry:missing_name")
        function_name = self._javascript_identifier(name)
        body_lines: list[str] = []
        for connection in self._outgoing(graph, entry.id, "then"):
            target = graph.nodes.get(connection.target_node)
            if target is None:
                raise ValueError(
                    f"generation.invalid_execution_path:{entry.id}:missing_target")
            body_lines.extend(self._build_execution_node(
                graph, target, entry.id, 1, "player"))
        body = "\n" if not body_lines else "\n" + "\n".join(body_lines)
        return (
            f"function {function_name}(player) {{{body}\n"
            "}"
        )
