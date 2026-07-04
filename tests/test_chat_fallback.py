import pytest

from backend.rag.chat_service import ChatService


class _FakeRetriever:
    async def retrieve(self, repository_id: str, question: str):
        return [{"text": "auth route in src/routes/auth.js", "source": "src/routes/auth.js", "kind": "file"}]


@pytest.mark.asyncio
async def test_chat_falls_back_when_llm_fails(monkeypatch) -> None:
    service = ChatService(
        _FakeRetriever(),
        llm_api_base="https://openrouter.ai/api/v1",
        llm_api_key="test-key",
        llm_model="test-model",
    )

    def _boom(*args, **kwargs):
        raise RuntimeError("402 Payment Required")

    monkeypatch.setattr("backend.rag.chat_service.httpx.post", _boom)
    answer = await service.ask("repo-id", "How does auth work?")
    assert not answer.used_llm
    assert "auth route" in answer.answer
    assert answer.citations
