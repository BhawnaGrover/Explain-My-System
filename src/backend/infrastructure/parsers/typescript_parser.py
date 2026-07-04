from __future__ import annotations

from backend.domain.value_objects.language import SourceLanguage
from backend.infrastructure.parsers.javascript_parser import JavaScriptParser


class TypeScriptParser(JavaScriptParser):
    """TypeScript shares JS grammar via tree-sitter-typescript; reuse JS parser for Phase 1."""

    language = SourceLanguage.TYPESCRIPT

    def parse(self, file_path: str, source: str):
        result = super().parse(file_path, source)
        result.language = SourceLanguage.TYPESCRIPT
        return result
