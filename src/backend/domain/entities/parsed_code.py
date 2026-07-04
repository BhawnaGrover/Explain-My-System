from __future__ import annotations

from dataclasses import dataclass, field

from backend.domain.value_objects.language import SourceLanguage


@dataclass(slots=True)
class ParsedImport:
    module: str
    names: list[str] = field(default_factory=list)
    line: int = 0
    is_relative: bool = False


@dataclass(slots=True)
class ParsedFunction:
    name: str
    start_line: int
    end_line: int
    signature: str = ""
    is_async: bool = False
    is_method: bool = False
    parent_class: str | None = None
    docstring: str | None = None
    calls: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParsedClass:
    name: str
    start_line: int
    end_line: int
    base_classes: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)
    docstring: str | None = None


@dataclass(slots=True)
class ParsedApiEndpoint:
    path: str
    method: str
    handler: str
    line: int = 0
    framework: str | None = None


@dataclass(slots=True)
class ParsedDatabaseCall:
    engine: str | None
    operation: str
    table_or_collection: str | None
    line: int = 0
    context: str = ""


@dataclass(slots=True)
class ParsedFile:
    """Normalized parser output for a single source file."""

    file: str
    language: SourceLanguage
    classes: list[ParsedClass] = field(default_factory=list)
    functions: list[ParsedFunction] = field(default_factory=list)
    imports: list[ParsedImport] = field(default_factory=list)
    apis: list[ParsedApiEndpoint] = field(default_factory=list)
    database_calls: list[ParsedDatabaseCall] = field(default_factory=list)
    loc: int = 0

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "language": self.language.value,
            "classes": [
                {
                    "name": c.name,
                    "start_line": c.start_line,
                    "end_line": c.end_line,
                    "base_classes": c.base_classes,
                    "methods": c.methods,
                }
                for c in self.classes
            ],
            "functions": [
                {
                    "name": f.name,
                    "start_line": f.start_line,
                    "end_line": f.end_line,
                    "signature": f.signature,
                    "is_async": f.is_async,
                    "is_method": f.is_method,
                    "parent_class": f.parent_class,
                    "calls": f.calls,
                }
                for f in self.functions
            ],
            "imports": [
                {
                    "module": i.module,
                    "names": i.names,
                    "line": i.line,
                    "is_relative": i.is_relative,
                }
                for i in self.imports
            ],
            "apis": [
                {
                    "path": a.path,
                    "method": a.method,
                    "handler": a.handler,
                    "line": a.line,
                    "framework": a.framework,
                }
                for a in self.apis
            ],
            "database_calls": [
                {
                    "engine": d.engine,
                    "operation": d.operation,
                    "table_or_collection": d.table_or_collection,
                    "line": d.line,
                    "context": d.context,
                }
                for d in self.database_calls
            ],
            "loc": self.loc,
        }
