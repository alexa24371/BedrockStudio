from dataclasses import dataclass, field

@dataclass
class EventContext:
    """Describes values made available by an event to downstream data nodes."""
    values: dict[str, str] = field(default_factory=dict)

    def expose(self, name: str, data_type: str) -> None:
        self.values[name] = data_type

    def get_type(self, name: str) -> str | None:
        return self.values.get(name)
