from __future__ import annotations

import re

from backend.domain.entities.parsed_code import (
    ParsedApiEndpoint,
    ParsedClass,
    ParsedDatabaseCall,
    ParsedFile,
    ParsedFunction,
    ParsedImport,
)
from backend.domain.value_objects.language import SourceLanguage
from backend.infrastructure.parsers.base_parser import BaseParser

try:
    import tree_sitter_javascript as tsjavascript
    from tree_sitter import Language, Parser, Node

    _JS_LANGUAGE = Language(tsjavascript.language())
    _HAS_TREE_SITTER = True
except ImportError:
    _HAS_TREE_SITTER = False

_IMPORT_RE = re.compile(
    r"(?:import\s+.+?\s+from\s+|require\s*\()\s*['\"]([^'\"]+)['\"]"
)
_ROUTE_RE = re.compile(
    r"(?:router|app)\.(get|post|put|patch|delete|all)\(\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
_MONGO_PATTERNS = [
    (re.compile(r"mongoose\.(connect|model|Schema)", re.I), "mongoose", "connect/model"),
    (re.compile(r"MongoClient\.connect", re.I), "mongodb", "connect"),
    (re.compile(r"\.find(?:One|ById)?\s*\(", re.I), "mongodb", "query"),
    (re.compile(r"\.(save|create|insertOne|updateOne|deleteOne|findOneAndUpdate)\s*\(", re.I), "mongodb", "write/read"),
]


class JavaScriptParser(BaseParser):
    language = SourceLanguage.JAVASCRIPT

    def __init__(self) -> None:
        self._parser = Parser(_JS_LANGUAGE) if _HAS_TREE_SITTER else None

    def parse(self, file_path: str, source: str) -> ParsedFile:
        seen_apis: set[tuple[str, str]] = set()
        apis: list[ParsedApiEndpoint] = []
        for match in _ROUTE_RE.finditer(source):
            key = (match.group(1).upper(), match.group(2))
            if key in seen_apis:
                continue
            seen_apis.add(key)
            apis.append(
                ParsedApiEndpoint(
                    path=match.group(2),
                    method=match.group(1).upper(),
                    handler="",
                    line=source[: match.start()].count("\n") + 1,
                    framework="Express",
                )
            )

        imports = [
            ParsedImport(module=match.group(1), line=source[: match.start()].count("\n") + 1)
            for match in _IMPORT_RE.finditer(source)
        ]

        db_calls: list[ParsedDatabaseCall] = []
        for pattern, engine, operation in _MONGO_PATTERNS:
            for match in pattern.finditer(source):
                db_calls.append(
                    ParsedDatabaseCall(
                        engine=engine,
                        operation=operation,
                        table_or_collection=None,
                        line=source[: match.start()].count("\n") + 1,
                    )
                )

        classes: list[ParsedClass] = []
        functions: list[ParsedFunction] = []

        if self._parser:
            tree = self._parser.parse(source.encode("utf-8"))
            self._walk(tree.root_node, source.encode("utf-8"), classes, functions)

        return ParsedFile(
            file=file_path,
            language=self.language,
            classes=classes,
            functions=functions,
            imports=imports,
            apis=apis,
            database_calls=db_calls,
            loc=self._count_loc(source),
        )

    def _walk(
        self,
        node: Node,
        source: bytes,
        classes: list[ParsedClass],
        functions: list[ParsedFunction],
    ) -> None:
        if node.type == "class_declaration":
            name_node = node.child_by_field_name("name")
            name = self._node_text(name_node, source) if name_node else "Unknown"
            methods = [
                self._node_text(c.child_by_field_name("name"), source)
                for c in node.children
                if c.type == "method_definition" and c.child_by_field_name("name")
            ]
            classes.append(
                ParsedClass(
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    methods=methods,
                )
            )
        elif node.type in {"function_declaration", "method_definition"}:
            name_node = node.child_by_field_name("name")
            if name_node:
                name = self._node_text(name_node, source)
                functions.append(
                    ParsedFunction(
                        name=name,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        is_async="async" in self._node_text(node, source)[:30],
                    )
                )
        for child in node.children:
            self._walk(child, source, classes, functions)
