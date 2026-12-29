"""Narrative profile input shared by character and narrative agents."""
from dataclasses import asdict, dataclass, field


@dataclass
class EntityNode:
    uuid: str
    name: str
    labels: list[str]
    summary: str
    attributes: dict
    related_edges: list[dict] = field(default_factory=list)
    related_nodes: list[dict] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)

    def get_entity_type(self):
        return next((key for key in self.labels if key not in {"Entity", "Node"}), None)
