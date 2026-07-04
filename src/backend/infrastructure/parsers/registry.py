from __future__ import annotations

from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.value_objects.language import SourceLanguage
from backend.infrastructure.parsers.base_parser import BaseParser
from backend.infrastructure.parsers.javascript_parser import JavaScriptParser
from backend.infrastructure.parsers.python_parser import PythonParser
from backend.infrastructure.parsers.typescript_parser import TypeScriptParser


class ParserRegistry:
    """Resolves the correct parser for a given source language."""

    def __init__(self, parsers: list[BaseParser] | None = None) -> None:
        self._parsers: list[BaseParser] = parsers or [
            PythonParser(),
            JavaScriptParser(),
            TypeScriptParser(),
        ]

    def parse(self, file_path: str, source: str, language: SourceLanguage) -> ParsedFile:
        for parser in self._parsers:
            if parser.supports(language):
                return parser.parse(file_path, source)
        return ParsedFile(file=file_path, language=language, loc=sum(1 for l in source.splitlines() if l.strip()))
