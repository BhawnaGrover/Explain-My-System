from __future__ import annotations

import json
import logging
from typing import Sequence

from backend.domain.entities.graph import GraphEdge, GraphNode
from backend.domain.repositories.ports import GraphRepositoryPort

logger = logging.getLogger(__name__)


def _neo4j_uri(uri: str, trust_all_certificates: bool) -> str:
    """Use +ssc scheme when strict certificate verification fails (e.g. Windows proxy)."""
    if not trust_all_certificates:
        return uri
    for strict, relaxed in (
        ("neo4j+s://", "neo4j+ssc://"),
        ("bolt+s://", "bolt+ssc://"),
        ("neo4j://", "neo4j+ssc://"),
        ("bolt://", "bolt+ssc://"),
    ):
        if uri.startswith(strict):
            return relaxed + uri.removeprefix(strict)
    return uri


class Neo4jGraphRepository(GraphRepositoryPort):
    """Persist and traverse the repository knowledge graph in Neo4j."""

    def __init__(self, uri: str, user: str, password: str, *, trust_all_certificates: bool = False) -> None:
        self._uri = _neo4j_uri(uri, trust_all_certificates)
        self._user = user
        self._password = password
        self._driver = None

    def _get_driver(self):
        if self._driver is None:
            from neo4j import GraphDatabase

            self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))
        return self._driver

    async def upsert_nodes(self, nodes: Sequence[GraphNode]) -> None:
        if not nodes:
            return
        driver = self._get_driver()
        with driver.session() as session:
            session.run(
                """
                UNWIND $nodes AS n
                MERGE (node:GraphNode {id: n.id})
                SET node.type = n.type, node.name = n.name,
                    node.repository_id = n.repository_id,
                    node.file_path = n.file_path, node.metadata = n.metadata_json
                """,
                nodes=[
                    {
                        "id": n.id,
                        "type": n.node_type.value,
                        "name": n.name,
                        "repository_id": n.repository_id,
                        "file_path": n.file_path,
                        "metadata_json": json.dumps(n.metadata),
                    }
                    for n in nodes
                ],
            )

    async def upsert_edges(self, edges: Sequence[GraphEdge]) -> None:
        if not edges:
            return
        driver = self._get_driver()
        with driver.session() as session:
            session.run(
                """
                UNWIND $edges AS e
                MATCH (src:GraphNode {id: e.source_id})
                MERGE (tgt:GraphNode {id: e.target_id})
                MERGE (src)-[r:REL {type: e.relationship}]->(tgt)
                SET r.repository_id = e.repository_id
                """,
                edges=[
                    {
                        "source_id": e.source_id,
                        "target_id": e.target_id,
                        "relationship": e.relationship.value,
                        "repository_id": e.repository_id,
                    }
                    for e in edges
                ],
            )

    async def find_dependents(self, repository_id: str, node_name: str) -> Sequence[GraphNode]:
        driver = self._get_driver()
        with driver.session() as session:
            result = session.run(
                """
                MATCH (n:GraphNode {repository_id: $repo_id})
                WHERE n.name CONTAINS $name
                MATCH (other)-[:REL]->(n)
                RETURN DISTINCT other AS node LIMIT 50
                """,
                repo_id=repository_id,
                name=node_name,
            )
            return [_record_to_node(r["node"]) for r in result]

    async def find_call_chain(
        self, repository_id: str, start: str, end: str | None = None
    ) -> Sequence[GraphNode]:
        driver = self._get_driver()
        with driver.session() as session:
            if end:
                query = """
                    MATCH path = shortestPath(
                        (a:GraphNode {repository_id: $repo_id})-[:REL*..10]-(b:GraphNode {repository_id: $repo_id})
                    )
                    WHERE a.name CONTAINS $start AND b.name CONTAINS $end
                    UNWIND nodes(path) AS node
                    RETURN DISTINCT node
                """
                params = {"repo_id": repository_id, "start": start, "end": end}
            else:
                query = """
                    MATCH (n:GraphNode {repository_id: $repo_id})
                    WHERE n.name CONTAINS $start
                    OPTIONAL MATCH path = (n)-[:REL*..5]->(m)
                    UNWIND nodes(path) AS node
                    RETURN DISTINCT node LIMIT 30
                """
                params = {"repo_id": repository_id, "start": start}
            result = session.run(query, **params)
            return [_record_to_node(r["node"]) for r in result if r.get("node")]

    def close(self) -> None:
        if self._driver:
            self._driver.close()


class InMemoryGraphRepository(GraphRepositoryPort):
    """Fallback graph store when Neo4j is unavailable (development / tests)."""

    def __init__(self) -> None:
        self._nodes: dict[str, GraphNode] = {}
        self._edges: list[GraphEdge] = []

    async def upsert_nodes(self, nodes: Sequence[GraphNode]) -> None:
        for node in nodes:
            self._nodes[node.id] = node

    async def upsert_edges(self, edges: Sequence[GraphEdge]) -> None:
        self._edges.extend(edges)

    async def find_dependents(self, repository_id: str, node_name: str) -> Sequence[GraphNode]:
        targets = {e.target_id for e in self._edges if e.repository_id == repository_id}
        return [
            self._nodes[nid]
            for nid in targets
            if nid in self._nodes and node_name in self._nodes[nid].name
        ]

    async def find_call_chain(
        self, repository_id: str, start: str, end: str | None = None
    ) -> Sequence[GraphNode]:
        return [
            n
            for n in self._nodes.values()
            if n.repository_id == repository_id and start in n.name
        ]


def _parse_metadata(value) -> dict[str, str]:
    if not value:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _record_to_node(record) -> GraphNode:
    from backend.domain.value_objects.graph_relationship import GraphNodeType

    return GraphNode(
        id=record["id"],
        node_type=GraphNodeType(record.get("type", "File")),
        name=record.get("name", ""),
        repository_id=record.get("repository_id", ""),
        file_path=record.get("file_path"),
        metadata=_parse_metadata(record.get("metadata")),
    )
