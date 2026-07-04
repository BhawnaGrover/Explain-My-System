from __future__ import annotations

import logging
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ChatAnswer:
    answer: str
    citations: list[dict] = field(default_factory=list)
    used_llm: bool = False
    retrieval: str = "hybrid"


class ChatService:
    """Repository chat assistant with hybrid graph + vector retrieval."""

    def __init__(self, retriever, llm_api_base: str | None, llm_api_key: str | None, llm_model: str | None) -> None:
        self._retriever = retriever
        self._llm_base = llm_api_base
        self._llm_key = llm_api_key
        self._llm_model = llm_model

    async def ask(self, repository_id: str, question: str) -> ChatAnswer:
        hits = await self._retriever.retrieve(repository_id, question)
        citations = [{"source": h.get("source", ""), "snippet": h["text"][:300]} for h in hits[:5]]

        used_llm = False
        if self._llm_base and self._llm_key and self._llm_model:
            try:
                answer = self._llm_answer(question, hits)
                used_llm = True
            except Exception as exc:
                logger.warning("LLM chat failed, using retrieval fallback: %s", exc)
                answer = self._template_answer(question, hits, llm_error=str(exc))
        else:
            answer = self._template_answer(question, hits)

        return ChatAnswer(answer=answer, citations=citations, used_llm=used_llm)

    def _llm_answer(self, question: str, hits: list[dict]) -> str:
        context = "\n\n".join(h["text"] for h in hits) or "No retrieved context."
        resp = httpx.post(
            f"{self._llm_base.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self._llm_key}"},
            json={
                "model": self._llm_model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a software architect answering questions about a GitHub repository. "
                            "Use only the provided context. Cite file paths when relevant."
                        ),
                    },
                    {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
                ],
                "max_tokens": 800,
            },
            timeout=45.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    @staticmethod
    def _template_answer(question: str, hits: list[dict], llm_error: str | None = None) -> str:
        if not hits:
            msg = "I couldn't find relevant information in this repository's knowledge base."
            if llm_error:
                msg += f"\n\n*(LLM unavailable: {llm_error})*"
            return msg

        lines = [f"**Question:** {question}\n"]
        if llm_error:
            lines.append(f"*(Answering from retrieved context — LLM unavailable: {llm_error})*\n")
        lines.append("**Relevant findings from the codebase:**\n")
        for h in hits[:8]:
            kind = h.get("kind", "info")
            source = h.get("source", "")
            prefix = f"[{kind}] `{source}` — " if source else f"[{kind}] "
            lines.append(f"- {prefix}{h['text'][:500]}")
        return "\n".join(lines)
