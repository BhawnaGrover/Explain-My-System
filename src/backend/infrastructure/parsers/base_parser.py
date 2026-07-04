from __future__ import annotations

from abc import ABC, abstractmethod

from backend.domain.entities.parsed_code import (
    ParsedFile,
)
from backend.domain.value_objects.language import SourceLanguage


class BaseParser(ABC):
    """Abstract parser returning a normalized ParsedFile structure."""

    language: SourceLanguage

    @abstractmethod
    def parse(self, file_path: str, source: str) -> ParsedFile:
        ...

    def supports(self, language: SourceLanguage) -> bool:
        return language == self.language

    def _empty(self, file_path: str) -> ParsedFile:
        return ParsedFile(file=file_path, language=self.language, loc=self._count_loc(source=""))

    @staticmethod
    def _count_loc(source: str) -> int:
        return sum(1 for line in source.splitlines() if line.strip())

    @staticmethod
    def _node_text(node: object, source: bytes) -> str:
        if node is None:
            return ""
        start = getattr(node, "start_byte", 0)
        end = getattr(node, "end_byte", 0)
        return source[start:end].decode("utf-8", errors="ignore")
