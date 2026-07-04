from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class AnalysisStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(slots=True)
class RepositoryAnalysis:
    id: str
    repository_id: str
    status: AnalysisStatus
    summary: str | None = None
    architecture_summary: str | None = None
    technology_stack: dict[str, list[str]] = field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None
