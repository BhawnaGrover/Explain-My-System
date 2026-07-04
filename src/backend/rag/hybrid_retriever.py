from __future__ import annotations

from backend.domain.repositories.ports import GraphRepositoryPort
from backend.rag.qdrant_service import QdrantRagService


class HybridRetriever:
    """Combine knowledge graph traversal with vector retrieval."""

    def __init__(self, graph_repo: GraphRepositoryPort, rag: QdrantRagService) -> None:
        self._graph = graph_repo
        self._rag = rag

    async def retrieve(
        self, repository_id: str, question: str, top_k: int = 5
    ) -> list[dict]:
        vector_hits = self._rag.retrieve(repository_id, question, top_k)

        graph_hits: list[dict] = []
        for term in question.split():
            if len(term) < 4:
                continue
            nodes = await self._graph.find_dependents(repository_id, term)
            for node in nodes[:3]:
                graph_hits.append({
                    "text": f"Graph node {node.node_type.value}: {node.name} in {node.file_path or 'unknown'}",
                    "kind": "graph",
                    "source": node.name,
                    "score": 0.5,
                })

        combined = graph_hits + vector_hits
        seen: set[str] = set()
        deduped: list[dict] = []
        for hit in combined:
            key = hit["text"][:100]
            if key not in seen:
                seen.add(key)
                deduped.append(hit)
        return deduped[:top_k]
