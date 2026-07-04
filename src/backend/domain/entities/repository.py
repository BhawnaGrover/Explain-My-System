from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class RepositoryStatus(str, Enum):
    PENDING = "pending"
    CLONING = "cloning"
    READY = "ready"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(slots=True)
class Repository:
    id: str
    owner: str
    name: str
    url: str
    default_branch: str
    clone_path: str | None
    is_private: bool
    status: RepositoryStatus
    language_stats: dict[str, int] = field(default_factory=dict)
    commit_sha: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"
