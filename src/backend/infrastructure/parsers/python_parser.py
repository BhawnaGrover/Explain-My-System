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
    import tree_sitter_python as tspython
    from tree_sitter import Language, Parser, Node

    _PY_LANGUAGE = Language(tspython.language())
    _HAS_TREE_SITTER = True
except ImportError:
    _HAS_TREE_SITTER = False

_FASTAPI_ROUTE = re.compile(
    r'@(?:\w+\.)?(?:get|post|put|patch|delete|head|options|route)\(\s*["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_SQL_PATTERNS = [
    (re.compile(r"\.execute\s*\(", re.I), "execute"),
    (re.compile(r"\.query\s*\(", re.I), "query"),
    (re.compile(r"session\.(add|commit|delete)", re.I), "orm"),
]


class PythonParser(BaseParser):
    language = SourceLanguage.PYTHON

    def __init__(self) -> None:
        self._parser = Parser(_PY_LANGUAGE) if _HAS_TREE_SITTER else None

    def parse(self, file_path: str, source: str) -> ParsedFile:
        if not self._parser:
            return self._fallback_parse(file_path, source)

        tree = self._parser.parse(source.encode("utf-8"))
        root = tree.root_node
        source_bytes = source.encode("utf-8")

        imports: list[ParsedImport] = []
        classes: list[ParsedClass] = []
        functions: list[ParsedFunction] = []
        apis: list[ParsedApiEndpoint] = []
        db_calls: list[ParsedDatabaseCall] = []

        self._walk(root, source_bytes, imports, classes, functions)

        for match in _FASTAPI_ROUTE.finditer(source):
            apis.append(
                ParsedApiEndpoint(
                    path=match.group(1),
                    method="HTTP",
                    handler="",
                    line=source[: match.start()].count("\n") + 1,
                    framework="FastAPI",
                )
            )

        for pattern, operation in _SQL_PATTERNS:
            for match in pattern.finditer(source):
                db_calls.append(
                    ParsedDatabaseCall(
                        engine="sqlalchemy",
                        operation=operation,
                        table_or_collection=None,
                        line=source[: match.start()].count("\n") + 1,
                    )
                )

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
        imports: list[ParsedImport],
        classes: list[ParsedClass],
        functions: list[ParsedFunction],
        parent_class: str | None = None,
    ) -> None:
        if node.type == "import_statement":
            text = self._node_text(node, source)
            imports.append(
                ParsedImport(
                    module=text.replace("import ", "").strip(),
                    line=node.start_point[0] + 1,
                )
            )
        elif node.type == "import_from_statement":
            text = self._node_text(node, source)
            module = text.split("import")[0].replace("from", "").strip()
            names_part = text.split("import")[-1].strip() if "import" in text else ""
            names = [n.strip() for n in names_part.replace("(", "").replace(")", "").split(",") if n.strip()]
            imports.append(
                ParsedImport(
                    module=module,
                    names=names,
                    line=node.start_point[0] + 1,
                    is_relative=module.startswith("."),
                )
            )
        elif node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            name = self._node_text(name_node, source) if name_node else "Unknown"
            bases: list[str] = []
            arg_list = node.child_by_field_name("superclasses")
            if arg_list:
                for child in arg_list.children:
                    if child.type not in {",", "(", ")"}:
                        bases.append(self._node_text(child, source))
            methods = [
                self._node_text(c.child_by_field_name("name"), source)
                for c in node.children
                if c.type == "function_definition" and c.child_by_field_name("name")
            ]
            classes.append(
                ParsedClass(
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    base_classes=bases,
                    methods=methods,
                )
            )
            for child in node.children:
                self._walk(child, source, imports, classes, functions, parent_class=name)
            return
        elif node.type in {"function_definition", "async_function_definition"}:
            name_node = node.child_by_field_name("name")
            name = self._node_text(name_node, source) if name_node else "anonymous"
            params = node.child_by_field_name("parameters")
            signature = f"{name}{self._node_text(params, source) if params else '()'}"
            calls = self._extract_calls(node, source)
            functions.append(
                ParsedFunction(
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    signature=signature,
                    is_async=node.type == "async_function_definition",
                    is_method=parent_class is not None,
                    parent_class=parent_class,
                    calls=calls,
                )
            )

        for child in node.children:
            self._walk(child, source, imports, classes, functions, parent_class)

    def _extract_calls(self, node: Node, source: bytes) -> list[str]:
        calls: list[str] = []
        stack = [node]
        while stack:
            current = stack.pop()
            if current.type == "call":
                fn = current.child_by_field_name("function")
                if fn:
                    calls.append(self._node_text(fn, source))
            stack.extend(current.children)
        return calls

    def _fallback_parse(self, file_path: str, source: str) -> ParsedFile:
        """AST-based fallback when tree-sitter is unavailable."""
        import ast

        imports: list[ParsedImport] = []
        classes: list[ParsedClass] = []
        functions: list[ParsedFunction] = []
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return ParsedFile(file=file_path, language=self.language, loc=self._count_loc(source))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(ParsedImport(module=alias.name, line=node.lineno))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = [a.name for a in node.names]
                imports.append(
                    ParsedImport(
                        module=f"{'.' * node.level}{module}",
                        names=names,
                        line=node.lineno,
                        is_relative=node.level > 0,
                    )
                )
            elif isinstance(node, ast.ClassDef):
                classes.append(
                    ParsedClass(
                        name=node.name,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        base_classes=[ast.unparse(b) for b in node.bases],
                        methods=[n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))],
                    )
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(
                    ParsedFunction(
                        name=node.name,
                        start_line=node.lineno,
                        end_line=getattr(node, "end_lineno", node.lineno),
                        signature=f"{node.name}(...)",
                        is_async=isinstance(node, ast.AsyncFunctionDef),
                    )
                )

        return ParsedFile(
            file=file_path,
            language=self.language,
            classes=classes,
            functions=functions,
            imports=imports,
            loc=self._count_loc(source),
        )
