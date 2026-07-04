from __future__ import annotations

from typing import NewType
from uuid import UUID, uuid4

RepositoryId = NewType("RepositoryId", str)
AnalysisId = NewType("AnalysisId", str)
UserId = NewType("UserId", str)


def new_repository_id() -> RepositoryId:
    return RepositoryId(str(uuid4()))


def new_analysis_id() -> AnalysisId:
    return AnalysisId(str(uuid4()))


def new_user_id() -> UserId:
    return UserId(str(uuid4()))


def parse_uuid(value: str) -> UUID:
    return UUID(value)
