import pytest

from backend.rag.qdrant_service import QdrantRagService, QdrantRequiredError


def test_build_index_requires_qdrant_when_enabled_false(tmp_path) -> None:
    service = QdrantRagService(
        qdrant_url="http://localhost:6333",
        enabled=False,
        storage_root=tmp_path,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    )

    with pytest.raises(QdrantRequiredError):
        service.build_index("repo-1", [], [], [], "summary")


def test_retrieve_requires_qdrant_when_enabled_false(tmp_path) -> None:
    service = QdrantRagService(
        qdrant_url="http://localhost:6333",
        enabled=False,
        storage_root=tmp_path,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    )

    with pytest.raises(QdrantRequiredError):
        service.retrieve("repo-1", "how does auth work?")


def test_retrieve_uses_query_points(tmp_path, monkeypatch) -> None:
    captured: dict = {}

    class FakePoint:
        def __init__(self) -> None:
            self.score = 0.9
            self.payload = {"text": "auth flow", "kind": "flow"}

    class FakeResponse:
        points = [FakePoint()]

    class FakeClient:
        def query_points(self, **kwargs):
            captured.update(kwargs)
            return FakeResponse()

    service = QdrantRagService(
        qdrant_url="http://localhost:6333",
        enabled=True,
        storage_root=tmp_path,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    )
    service._client = FakeClient()
    monkeypatch.setattr(service, "_embed", lambda texts: [[0.1, 0.2, 0.3]])

    hits = service.retrieve("repo-1", "how does auth work?", top_k=3)

    assert captured["collection_name"] == "repo_repo1"
    assert captured["query"] == [0.1, 0.2, 0.3]
    assert captured["limit"] == 3
    assert hits == [{"text": "auth flow", "kind": "flow", "score": 0.9}]


def test_has_index_rejects_legacy_in_memory_backend(tmp_path) -> None:
    repo_id = "repo-legacy"
    rag_dir = tmp_path / "repos" / repo_id / "rag"
    rag_dir.mkdir(parents=True)
    (rag_dir / "meta.json").write_text(
        '{"chunk_count": 3, "backend": "in_memory", "embedder": "keyword"}',
        encoding="utf-8",
    )

    service = QdrantRagService(
        qdrant_url="http://localhost:6333",
        enabled=True,
        storage_root=tmp_path,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    )

    assert service.has_index(repo_id) is False
