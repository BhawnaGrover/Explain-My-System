from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.application.dto.repository import (
    AnalysisResponse,
    CreateRepositoryRequest,
    ParsedFileResponse,
    RepositoryResponse,
)
from backend.infrastructure.di.container import get_container

router = APIRouter(prefix="/api/v2", tags=["ExplainMySystem"])


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    used_llm: bool = False
    retrieval: str = "hybrid"
    session_id: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.get("/health")
async def health_v2() -> dict:
    return {"status": "ok", "version": "v2", "platform": "ExplainMySystem"}


@router.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest) -> TokenResponse:
    container = get_container()
    if not payload.email or not payload.password:
        raise HTTPException(status_code=400, detail="Invalid credentials")
    token = container.jwt_service.create_token(user_id=str(uuid4()), role="developer")
    return TokenResponse(access_token=token)


@router.post("/repositories", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
async def create_repository(payload: CreateRepositoryRequest) -> RepositoryResponse:
    container = get_container()
    try:
        return await container.create_repository.execute(str(payload.url), payload.branch)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/repositories", response_model=list[RepositoryResponse])
async def list_repositories(limit: int = 50, offset: int = 0) -> list[RepositoryResponse]:
    return await get_container().get_repository.list_repositories(limit, offset)


@router.get("/repositories/{repository_id}", response_model=RepositoryResponse)
async def get_repository(repository_id: str) -> RepositoryResponse:
    try:
        return await get_container().get_repository.execute(repository_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/repositories/{repository_id}/analyze", response_model=AnalysisResponse, status_code=202)
async def analyze_repository(repository_id: str) -> AnalysisResponse:
    try:
        return await get_container().analyze_repository.execute(repository_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/repositories/{repository_id}/analysis", response_model=AnalysisResponse)
async def get_analysis(repository_id: str) -> AnalysisResponse:
    container = get_container()
    analysis = await container.analysis_repo.get_latest_for_repository(repository_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="No analysis found.")
    return AnalysisResponse(
        id=analysis.id, repository_id=analysis.repository_id, status=analysis.status.value,
        summary=analysis.summary, architecture_summary=analysis.architecture_summary,
        technology_stack=analysis.technology_stack, error_message=analysis.error_message,
        started_at=analysis.started_at, completed_at=analysis.completed_at,
    )


@router.get("/repositories/{repository_id}/documentation")
async def get_documentation(repository_id: str) -> list[dict]:
    docs = get_container().artifact_repo.get_documents(repository_id)
    return [{"id": d.id, "doc_type": d.doc_type, "title": d.title, "content": d.content_markdown} for d in docs]


@router.get("/repositories/{repository_id}/diagrams")
async def get_diagrams(repository_id: str) -> list[dict]:
    diagrams = get_container().artifact_repo.get_diagrams(repository_id)
    return [{
        "id": d.id, "diagram_type": d.diagram_type,
        "mermaid_source": d.mermaid_source, "svg_path": d.svg_path,
    } for d in diagrams]


@router.get("/repositories/{repository_id}/flows")
async def get_flows(repository_id: str) -> list[dict]:
    flows = get_container().artifact_repo.get_flows(repository_id)
    return [{
        "id": f.id, "name": f.flow_name, "summary": f.summary,
        "path": f.path, "explanation": f.explanation,
    } for f in flows]


@router.get("/repositories/{repository_id}/metrics")
async def get_metrics(repository_id: str) -> dict:
    m = get_container().artifact_repo.get_metrics(repository_id)
    if not m:
        raise HTTPException(status_code=404, detail="No metrics found.")
    return {"risk_level": m.risk_level, "metrics": m.metrics}


@router.get("/repositories/{repository_id}/security")
async def get_security(repository_id: str) -> dict:
    s = get_container().artifact_repo.get_security(repository_id)
    if not s:
        raise HTTPException(status_code=404, detail="No security report found.")
    return {"score": s.score, "findings": s.findings, "recommendations": s.recommendations}


@router.get("/repositories/{repository_id}/files", response_model=list[ParsedFileResponse])
async def list_files(repository_id: str) -> list[ParsedFileResponse]:
    files = await get_container().parsed_file_repo.list_for_repository(repository_id)
    return [ParsedFileResponse(
        file=f.file, language=f.language.value,
        classes=[{"name": c.name} for c in f.classes],
        functions=[{"name": fn.name} for fn in f.functions],
        imports=[{"module": i.module} for i in f.imports],
        apis=[{"path": a.path, "method": a.method} for a in f.apis],
        database_calls=[{"engine": d.engine} for d in f.database_calls],
        loc=f.loc,
    ) for f in files]


@router.get("/repositories/{repository_id}/agents")
async def get_agents(repository_id: str) -> dict:
    path = get_container().settings.storage_root / "repos" / repository_id / "agent_report.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="No agent report found.")
    import json
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/repositories/{repository_id}/chat", response_model=ChatResponse)
async def chat(repository_id: str, payload: ChatRequest) -> ChatResponse:
    container = get_container()
    repo = await container.repository_repo.get_by_id(repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    if not container.rag_service.has_index(repository_id):
        raise HTTPException(status_code=409, detail="Run analysis first to build knowledge base.")
    answer = await container.chat_service.ask(repository_id, payload.question)
    return ChatResponse(
        answer=answer.answer, citations=answer.citations,
        used_llm=answer.used_llm, retrieval=answer.retrieval,
        session_id=payload.session_id or str(uuid4()),
    )


@router.post("/chat", response_model=ChatResponse)
async def chat_global(payload: ChatRequest, repository_id: str) -> ChatResponse:
    return await chat(repository_id, payload)
