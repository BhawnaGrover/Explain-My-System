from __future__ import annotations

from enum import Enum


class SourceLanguage(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    GO = "go"
    CSHARP = "csharp"
    KOTLIN = "kotlin"
    UNKNOWN = "unknown"

    @classmethod
    def from_extension(cls, extension: str) -> SourceLanguage:
        mapping = {
            ".py": cls.PYTHON,
            ".js": cls.JAVASCRIPT,
            ".jsx": cls.JAVASCRIPT,
            ".ts": cls.TYPESCRIPT,
            ".tsx": cls.TYPESCRIPT,
            ".java": cls.JAVA,
            ".go": cls.GO,
            ".cs": cls.CSHARP,
            ".kt": cls.KOTLIN,
        }
        return mapping.get(extension.lower(), cls.UNKNOWN)
