from core.project import Project
from core.registry import NodeRegistry


class GraphValidator:
    def __init__(self, registry: NodeRegistry) -> None:
        self.registry: NodeRegistry = registry

    def validate(self, project: Project) -> list[str]:
        errors = list(project.graph.validate(self.registry))
        for node in project.graph.nodes.values():
            definition = self.registry.get(node.type_id)
            for prop in definition.property_definitions:
                if prop.minimum is not None and node.properties.get(prop.name, prop.default) is not None:
                    if node.properties.get(prop.name, prop.default) < prop.minimum:
                        errors.append(f"node.error.property_min:{node.id}:{prop.name}")
                if prop.maximum is not None and node.properties.get(prop.name, prop.default) is not None:
                    if node.properties.get(prop.name, prop.default) > prop.maximum:
                        errors.append(f"node.error.property_max:{node.id}:{prop.name}")
        return errors
