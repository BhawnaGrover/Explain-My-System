from __future__ import annotations

from dataclasses import dataclass, field

from backend.domain.value_objects.graph_relationship import (
    GraphNodeType,
    GraphRelationshipType,
)


@dataclass(slots=True)
class GraphNode:
    id: str
    node_type: GraphNodeType
    name: str
    repository_id: str
    file_path: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class GraphEdge:
    source_id: str
    target_id: str
    relationship: GraphRelationshipType
    repository_id: str
    metadata: dict[str, str] = field(default_factory=dict)
