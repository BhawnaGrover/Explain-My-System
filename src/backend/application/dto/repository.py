from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class CreateRepositoryRequest(BaseModel):
    url: HttpUrl
    branch: str | None = None


class RepositoryResponse(BaseModel):
    id: str
    owner: str
    name: str
    url: str
    default_branch: str
    status: str
    is_private: bool
    language_stats: dict[str, int] = Field(default_factory=dict)
    commit_sha: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AnalysisResponse(BaseModel):
    id: str
    repository_id: str
    status: str
    summary: str | None = None
    architecture_summary: str | None = None
    technology_stack: dict[str, list[str]] = Field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ParsedFileResponse(BaseModel):
    file: str
    language: str
    classes: list[dict] = Field(default_factory=list)
    functions: list[dict] = Field(default_factory=list)
    imports: list[dict] = Field(default_factory=list)
    apis: list[dict] = Field(default_factory=list)
    database_calls: list[dict] = Field(default_factory=list)
    loc: int = 0
