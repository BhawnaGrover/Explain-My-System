"""Repository-specific RAG backed by Qdrant."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class QdrantRequiredError(RuntimeError):
    """Raised when Qdrant is disabled or vector indexing/retrieval fails."""


class QdrantRagService:
    """Repository-specific RAG with Qdrant (no local keyword fallback)."""

    def __init__(
        self,
        qdrant_url: str,
        enabled: bool,
        storage_root: Path,
        embedding_model: str,
        api_key: str | None = None,
    ) -> None:
        self._url = qdrant_url
        self._api_key = api_key
        self._enabled = enabled
        self._storage_root = storage_root
        self._embedding_model = embedding_model
        self._client = None

    def _collection(self, repository_id: str) -> str:
        return f"repo_{repository_id.replace('-', '')[:32]}"

    def _index_dir(self, repository_id: str) -> Path:
        return self._storage_root / "repos" / repository_id / "rag"

    def _require_enabled(self) -> None:
        if not self._enabled:
            raise QdrantRequiredError(
                "Qdrant is required but disabled. Set QDRANT_ENABLED=true and configure QDRANT_URL."
            )

    def _ensure_client(self):
        from qdrant_client import QdrantClient

        if self._client is None:
            kwargs: dict[str, Any] = {"url": self._url, "check_compatibility": False}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            self._client = QdrantClient(**kwargs)
        return self._client

    def build_index(
        self,
        repository_id: str,
        parsed_files: list[Any],
        documents: list[Any],
        flows: list[Any],
        architecture_summary: str,
    ) -> dict[str, Any]:
        chunks = self._build_chunks(parsed_files, documents, flows, architecture_summary)
        directory = self._index_dir(repository_id)
        directory.mkdir(parents=True, exist_ok=True)

        if not chunks:
            meta = {"chunk_count": 0, "backend": "none"}
            (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
            return meta

        self._require_enabled()
        return self._build_qdrant(repository_id, chunks, directory)

    def retrieve(self, repository_id: str, question: str, top_k: int = 5) -> list[dict]:
        self._require_enabled()
        return self._retrieve_qdrant(repository_id, question, top_k)

    def has_index(self, repository_id: str) -> bool:
        meta_path = self._index_dir(repository_id) / "meta.json"
        if not meta_path.exists():
            return False
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        backend = meta.get("backend")
        if backend == "none":
            return True
        if backend == "qdrant":
            return meta.get("chunk_count", 0) > 0
        return False

    def _build_qdrant(self, repository_id: str, chunks: list[dict], directory: Path) -> dict:
        from qdrant_client.models import Distance, PointStruct, VectorParams

        client = self._ensure_client()
        collection = self._collection(repository_id)
        vectors = self._embed([c["text"] for c in chunks])
        dim = len(vectors[0])

        collections = [c.name for c in client.get_collections().collections]
        if collection not in collections:
            client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

        points = [
            PointStruct(
                id=i,
                vector=vectors[i],
                payload={"text": c["text"], "kind": c["kind"], "source": c.get("source", "")},
            )
            for i, c in enumerate(chunks)
        ]
        client.upsert(collection_name=collection, points=points)

        meta = {"chunk_count": len(chunks), "backend": "qdrant", "embedding_dim": dim}
        (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return meta

    def _retrieve_qdrant(self, repository_id: str, question: str, top_k: int) -> list[dict]:
        client = self._ensure_client()
        vector = self._embed([question])[0]
        response = client.query_points(
            collection_name=self._collection(repository_id),
            query=vector,
            limit=top_k,
        )
        return [
            {
                "text": point.payload["text"],
                "kind": point.payload.get("kind"),
                "score": point.score,
            }
            for point in response.points
            if point.payload
        ]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(self._embedding_model)
        return model.encode(texts).tolist()

    @staticmethod
    def _build_chunks(parsed_files, documents, flows, architecture_summary) -> list[dict]:
        chunks: list[dict] = []
        if architecture_summary:
            chunks.append({"text": architecture_summary, "kind": "architecture", "source": "summary"})
        for doc in documents:
            chunks.append({"text": doc.content_markdown[:2000], "kind": doc.doc_type, "source": doc.title})
        for flow in flows:
            chunks.append({
                "text": f"{flow.name}: {flow.explanation} Path: {' -> '.join(flow.path)}",
                "kind": "flow",
                "source": flow.name,
            })
        for pf in parsed_files[:30]:
            text = f"File {pf.file}: {len(pf.classes)} classes, {len(pf.functions)} functions"
            if pf.apis:
                text += f", APIs: {', '.join(a.path for a in pf.apis[:5])}"
            chunks.append({"text": text, "kind": "file", "source": pf.file})
        return chunks
