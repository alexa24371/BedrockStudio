import json
from pathlib import Path
import re
from core.graph import Graph, Connection
from core.elements import Element, ElementManager
from nodes.base import NodeInstance
from typing import Any

LEGACY_ATTRIBUTE_NODES = {
    "data.get_health": ("data.get_entity_attribute", "health", "health"),
    "data.get_max_health": ("data.get_entity_attribute", "max_health", "max_health"),
    "data.get_entity_type": ("data.get_entity_attribute", "typeId", "type_id"),
    "data.get_item_type": ("data.get_item_attribute", "typeId", "type_id"),
    "data.get_player_name": ("data.get_player_attribute", "name", "name"),
    "data.entity_location": ("data.get_entity_attribute", "location", "location"),
    "data.entity_velocity": ("data.get_entity_attribute", "getVelocity", "velocity"),
    "data.entity_rotation": ("data.get_entity_attribute", "getRotation", "rotation"),
    "data.player_level": ("data.get_player_attribute", "level", "level"),
    "data.player_total_xp": ("data.get_player_attribute", "getTotalXp", "experience"),
    "data.world_time": ("data.get_world_attribute", "getTimeOfDay", "time"),
}

LEGACY_ATTRIBUTE_VALUES = {
    "data.get_entity_attribute": {"type_id": "typeId"},
    "data.get_player_attribute": {"type_id": "typeId"},
    "data.get_item_attribute": {"type_id": "typeId", "count": "amount"},
    "data.get_block_attribute": {
        "type_id": "typeId", "is_air": "isAir", "is_liquid": "isLiquid",
        "is_waterlogged": "isWaterlogged"},
    "data.get_dimension_attribute": {"localization_key": "localizationKey"},
    "data.get_world_attribute": {"time": "getTimeOfDay"},
}

ATTRIBUTE_READER_DEFAULTS = {
    "data.get_entity_attribute": ["health"],
    "data.get_player_attribute": ["name"],
    "data.get_item_attribute": ["typeId"],
    "data.get_block_attribute": ["typeId"],
    "data.get_entity_location": ["x", "y", "z"],
    "data.get_location_attribute": ["x", "y", "z"],
    "data.get_dimension_attribute": ["id"],
    "data.get_world_attribute": ["seed"],
}

class Project:
    def __init__(self, name: str = "Untitled Project") -> None:
        self.name: str = name
        self.version: int = 4
        self.graph: Graph = Graph()
        self.elements: ElementManager = ElementManager()
        self.directories: set[str] = set()
        self.files: dict[str, str] = {}
        self.main_script_path: str | None = None
        self.script_graphs: dict[str, Graph] = {}

    @staticmethod
    def normalize_file_path(path: str) -> str:
        if not isinstance(path, str): # type: ignore
            raise ValueError("project.error.invalid_path")
        path = path.replace("\\", "/").strip()
        if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
            raise ValueError("project.error.invalid_path")
        parts = [part for part in path.split("/") if part and part != "."]
        if (not parts or any(part == ".." for part in parts)
                or any(any(char in '<>:"|?*' for char in part) for part in parts)):
            raise ValueError("project.error.invalid_path")
        return "/".join(parts)

    def add_directory(self, path: str) -> str:
        path = self.normalize_file_path(path)
        if path in self.directories or path in self.files:
            raise ValueError("project.error.path_exists")
        parts = path.split("/")
        parents = ["/".join(parts[:index]) for index in range(1, len(parts))]
        if any(parent in self.files for parent in parents):
            raise ValueError("project.error.invalid_path")
        self.directories.update(parents)
        self.directories.add(path)
        return path

    def add_file(self, path: str, content: str = "") -> str:
        path = self.normalize_file_path(path)
        if path in self.files or path in self.directories:
            raise ValueError("project.error.path_exists")
        parts = path.split("/")
        parents = ["/".join(parts[:index]) for index in range(1, len(parts))]
        if any(parent in self.files for parent in parents):
            raise ValueError("project.error.invalid_path")
        if not isinstance(content, str): # type: ignore
            raise ValueError("project.error.invalid_file_content")
        self.directories.update(parents)
        self.files[path] = content
        return path

    def add_script_file(self, path: str) -> str:
        path = self.add_file(path)
        if self.main_script_path is None:
            self.main_script_path = path
        else:
            self.script_graphs[path] = Graph()
        return path

    def bind_main_script(self, path: str) -> Graph:
        path = self.normalize_file_path(path)
        if path not in self.files:
            raise ValueError("project.error.path_missing")
        if path == self.main_script_path:
            return self.graph
        if self.main_script_path is None:
            if path in self.script_graphs:
                self.graph = self.script_graphs.pop(path)
            self.main_script_path = path
            return self.graph
        self.script_graphs[self.main_script_path] = self.graph
        self.graph = self.script_graphs.pop(path, Graph())
        self.main_script_path = path
        return self.graph

    def graph_for_script(self, path: str) -> Graph:
        path = self.normalize_file_path(path)
        if path not in self.files:
            raise ValueError("project.error.path_missing")
        if path == self.main_script_path:
            return self.graph
        if path not in self.script_graphs:
            self.script_graphs[path] = Graph()
        return self.script_graphs[path]

    def script_graph_items(self) -> dict[str, Graph]:
        if self.main_script_path is None and self.files:
            self.bind_main_script(sorted(self.files)[0])
        graphs: dict[str, Graph] = {}
        if self.main_script_path in self.files:
            graphs[self.main_script_path] = self.graph
        for path in sorted(self.files):
            if path != self.main_script_path:
                graphs[path] = self.graph_for_script(path)
        return graphs

    def remove_path(self, path: str) -> None:
        path = self.normalize_file_path(path)
        if path in self.files:
            removed_files = {path}
        elif path in self.directories:
            prefix = path + "/"
            removed_files = {
                name for name in self.files if name.startswith(prefix)
            }
        else:
            raise ValueError("project.error.path_missing")

        if path in self.files:
            del self.files[path]
        else:
            prefix = path + "/"
            self.files = {name: content for name, content in self.files.items()
                          if not name.startswith(prefix)}
            self.directories = {
                name for name in self.directories
                if name != path and not name.startswith(prefix)
            }
        self.script_graphs = {
            name: graph for name, graph in self.script_graphs.items()
            if name not in removed_files
        }
        if self.main_script_path in removed_files:
            self.main_script_path = None
            if self.script_graphs:
                self.main_script_path = sorted(self.script_graphs)[0]
                self.graph = self.script_graphs.pop(self.main_script_path)
            else:
                self.graph = Graph()

    @staticmethod
    def _graph_to_dict(graph: Graph) -> dict[str, Any]:
        return {
            "nodes": [{"id": node.id, "type_id": node.type_id,
                       "x": node.x, "y": node.y,
                       "properties": node.properties}
                      for node in graph.nodes.values()],
            "connections": [
                {"id": connection.id, "source_node": connection.source_node,
                 "source_port": connection.source_port,
                 "target_node": connection.target_node,
                 "target_port": connection.target_port}
                for connection in graph.connections
            ],
        }

    @staticmethod
    def _graph_from_dict(graph_data: dict[str, Any]) -> Graph:
        graph = Graph()
        legacy_output_ports: dict[str, tuple[str, str]] = {}
        removed_world_nodes: set[str] = set()
        for item in graph_data.get("nodes", []):
            type_id = item["type_id"]
            if type_id == "data.world":
                removed_world_nodes.add(item["id"])
                continue
            properties = dict(item.get("properties", {}))
            legacy = LEGACY_ATTRIBUTE_NODES.get(type_id)
            if legacy:
                type_id, attribute, output_port = legacy
                properties["attributes"] = [attribute]
                properties.pop("attribute", None)
                legacy_output_ports[item["id"]] = (output_port, attribute)
            else:
                attribute_values = LEGACY_ATTRIBUTE_VALUES.get(type_id, {})
                attribute = properties.get("attribute")
                if attribute in attribute_values:
                    attribute = attribute_values[attribute]
                if type_id in ATTRIBUTE_READER_DEFAULTS:
                    selected = properties.get("attributes")
                    if not isinstance(selected, (list, tuple)):
                        selected = ([attribute] if attribute is not None
                                    else ATTRIBUTE_READER_DEFAULTS[type_id])
                    properties["attributes"] = list(selected)
                    properties.pop("attribute", None)
                    attribute_output = (
                        properties["attributes"][0]
                        if properties["attributes"]
                        else ATTRIBUTE_READER_DEFAULTS[type_id][0])
                    legacy_output_ports[item["id"]] = ("value", attribute_output)
            node = NodeInstance(item["id"], type_id, item.get("x", 0),
                                item.get("y", 0), properties)
            graph.nodes[node.id] = node
        for item in graph_data.get("connections", []):
            connection = Connection(**item)
            if connection.source_node in removed_world_nodes:
                continue
            target = graph.nodes.get(connection.target_node)
            if (target is not None
                    and target.type_id in {
                        "data.get_world_attribute",
                        "action.world_send_message",
                        "action.world_set_time",
                    }
                    and connection.target_port == "world"):
                continue
            if target is not None and target.type_id == "data.get_dimension":
                if connection.target_port == "world":
                    continue
                if connection.target_port == "dimension_id":
                    source = graph.nodes.get(connection.source_node)
                    if source is None or source.type_id != "data.string":
                        raise ValueError(
                            "project.error.dimension_selection_requires_constant")
                    dimension_id: str | None= source.properties.get("value")
                    if dimension_id is None:
                        raise ValueError("project.error.dimension_selection_requires_constant")
                    dimension_aliases: dict[str, str] = {
                        "minecraft:overworld": "overworld",
                        "minecraft:nether": "nether",
                        "minecraft:the_end": "the_end",
                    }
                    dimension_id = dimension_aliases.get(dimension_id, dimension_id)
                    if dimension_id not in {"overworld", "nether", "the_end"}:
                        raise ValueError("project.error.invalid_dimension_id")
                    target.properties["dimension_id"] = dimension_id
                    continue
            legacy_output = legacy_output_ports.get(connection.source_node)
            if (legacy_output is not None
                    and connection.source_port in {"value", legacy_output[0]}):
                connection.source_port = legacy_output[1]
            graph.connections.append(connection)
        return graph

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "bedrock-studio", "version": self.version, "name": self.name,
            "graph": self._graph_to_dict(self.graph),
            "scripts": {
                "main": self.main_script_path,
                "graphs": {
                    path: self._graph_to_dict(graph)
                    for path, graph in sorted(self.script_graphs.items())
                },
            },
            "elements": [{"id": e.id, "name": e.name, "element_type": e.element_type,
                          "components": e.components} for e in self.elements.elements.values()],
            "files": {
                "directories": sorted(self.directories),
                "files": dict(sorted(self.files.items())),
            }
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        if data.get("format") != "bedrock-studio":
            raise ValueError("project.error.invalid_format")
        project = cls(data.get("name", "Untitled Project"))
        project.version = data.get("version", 1)
        graph_data = data.get("graph", {})
        project.graph = cls._graph_from_dict(graph_data)
        for item in data.get("elements", []):
            element = Element(item["id"], item["name"], item["element_type"], item.get("components", {}))
            project.elements.elements[element.id] = element
        file_data = data.get("files", {})
        for path in sorted(file_data.get("directories", []), key=lambda item: item.count("/")):
            project.add_directory(path)
        for path, content in file_data.get("files", {}).items():
            project.add_file(path, content)
        script_data = data.get("scripts", {})
        main_path = script_data.get("main")
        if main_path is not None:
            main_path = project.normalize_file_path(main_path)
            if main_path not in project.files:
                raise ValueError("project.error.path_missing")
            project.main_script_path = main_path
        for path, graph_data in script_data.get("graphs", {}).items():
            path = project.normalize_file_path(path)
            if path not in project.files or path == project.main_script_path:
                raise ValueError("project.error.invalid_path")
            project.script_graphs[path] = cls._graph_from_dict(graph_data)
        return project

class ProjectManager:
    @staticmethod
    def save(project: Project, path: str | Path) -> Path:
        path = Path(path)
        if path.suffix.lower() != ".bsp":
            path = path.with_suffix(".bsp")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(project.to_dict(), indent=4), encoding="utf-8")
        return path

    @staticmethod
    def load(path: str | Path) -> Project:
        return Project.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
