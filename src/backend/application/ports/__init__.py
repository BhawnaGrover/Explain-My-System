from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.value_objects.language import SourceLanguage


@dataclass(slots=True)
class CloneResult:
    path: Path
    commit_sha: str
    default_branch: str
    language_stats: dict[str, int]


class RepositoryClonerPort(ABC):
    @abstractmethod
    async def clone(self, url: str, destination: Path, branch: str | None = None) -> CloneResult:
        ...


class CodeParserPort(ABC):
    @abstractmethod
    def supports(self, language: SourceLanguage) -> bool:
        ...

    @abstractmethod
    def parse(self, file_path: str, source: str, language: SourceLanguage) -> ParsedFile:
        ...
