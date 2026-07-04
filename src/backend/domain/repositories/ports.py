"""Repository ports (interfaces) for the domain layer."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from backend.domain.entities.analysis import RepositoryAnalysis
from backend.domain.entities.graph import GraphEdge, GraphNode
from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.entities.repository import Repository


class RepositoryRepositoryPort(ABC):
    @abstractmethod
    async def save(self, repository: Repository) -> Repository:
        ...

    @abstractmethod
    async def get_by_id(self, repository_id: str) -> Repository | None:
        ...

    @abstractmethod
    async def list_all(self, limit: int = 50, offset: int = 0) -> Sequence[Repository]:
        ...


class AnalysisRepositoryPort(ABC):
    @abstractmethod
    async def save(self, analysis: RepositoryAnalysis) -> RepositoryAnalysis:
        ...

    @abstractmethod
    async def get_by_id(self, analysis_id: str) -> RepositoryAnalysis | None:
        ...

    @abstractmethod
    async def get_latest_for_repository(self, repository_id: str) -> RepositoryAnalysis | None:
        ...


class ParsedFileRepositoryPort(ABC):
    @abstractmethod
    async def save_batch(self, repository_id: str, files: Sequence[ParsedFile]) -> None:
        ...

    @abstractmethod
    async def list_for_repository(self, repository_id: str) -> Sequence[ParsedFile]:
        ...


class GraphRepositoryPort(ABC):
    @abstractmethod
    async def upsert_nodes(self, nodes: Sequence[GraphNode]) -> None:
        ...

    @abstractmethod
    async def upsert_edges(self, edges: Sequence[GraphEdge]) -> None:
        ...

    @abstractmethod
    async def find_dependents(self, repository_id: str, node_name: str) -> Sequence[GraphNode]:
        ...

    @abstractmethod
    async def find_call_chain(
        self, repository_id: str, start: str, end: str | None = None
    ) -> Sequence[GraphNode]:
        ...
