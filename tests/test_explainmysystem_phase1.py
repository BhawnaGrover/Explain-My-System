from __future__ import annotations

import pytest

from backend.application.use_cases.create_repository import CreateRepositoryUseCase
from backend.domain.entities.parsed_code import ParsedFile
from backend.domain.value_objects.language import SourceLanguage
from backend.infrastructure.parsers.python_parser import PythonParser
from backend.infrastructure.parsers.registry import ParserRegistry
from backend.infrastructure.services.graph_builder import KnowledgeGraphBuilder
from backend.infrastructure.services.stack_detector import TechnologyStackDetector


SAMPLE_PYTHON = '''
import fastapi
from sqlalchemy.orm import Session

class UserService:
    def get_user(self, user_id: int):
        return self._repo.find(user_id)

@app.get("/users/{user_id}")
def read_user(user_id: int):
    service = UserService()
    return service.get_user(user_id)
'''


def test_python_parser_extracts_classes_and_apis() -> None:
    parser = PythonParser()
    result = parser.parse("app/routes.py", SAMPLE_PYTHON)
    assert result.language == SourceLanguage.PYTHON
    assert any(c.name == "UserService" for c in result.classes)
    assert any(f.name == "read_user" for f in result.functions)
    assert any(a.path == "/users/{user_id}" for a in result.apis)
    assert any("fastapi" in i.module for i in result.imports)


def test_parser_registry_routes_by_language() -> None:
    registry = ParserRegistry()
    py = registry.parse("a.py", "def foo(): pass", SourceLanguage.PYTHON)
    assert py.language == SourceLanguage.PYTHON
    js = registry.parse("a.js", "function foo() {}", SourceLanguage.JAVASCRIPT)
    assert js.language == SourceLanguage.JAVASCRIPT


def test_stack_detector_finds_fastapi_and_sqlalchemy() -> None:
    parsed = [
        ParsedFile(
            file="app.py",
            language=SourceLanguage.PYTHON,
            imports=[__import__("backend.domain.entities.parsed_code", fromlist=["ParsedImport"]).ParsedImport(module="fastapi", names=[])],
        )
    ]
    # simpler approach
    from backend.domain.entities.parsed_code import ParsedImport

    parsed = [
        ParsedFile(
            file="app.py",
            language=SourceLanguage.PYTHON,
            imports=[ParsedImport(module="fastapi"), ParsedImport(module="sqlalchemy.orm")],
        )
    ]
    stack = TechnologyStackDetector().detect(parsed)
    assert "FastAPI" in stack["backend"]
    assert "SQLAlchemy" in stack["databases"]


def test_graph_builder_creates_nodes_and_edges() -> None:
    from backend.domain.entities.parsed_code import ParsedClass, ParsedFunction, ParsedImport

    parsed = [
        ParsedFile(
            file="service.py",
            language=SourceLanguage.PYTHON,
            imports=[ParsedImport(module="requests")],
            classes=[ParsedClass(name="AuthService", start_line=1, end_line=10, methods=["login"])],
            functions=[ParsedFunction(name="login", start_line=5, end_line=8, calls=["validate_token"])],
        )
    ]
    nodes, edges = KnowledgeGraphBuilder().build("repo-1", parsed)
    assert len(nodes) >= 4
    assert any(n.node_type.value == "Class" for n in nodes)
    assert any(e.relationship.value == "IMPORTS" for e in edges)


def test_javascript_parser_extracts_imports() -> None:
    from backend.infrastructure.parsers.javascript_parser import JavaScriptParser

    parser = JavaScriptParser()
    result = parser.parse("app.js", "import express from 'express'; const x = require('./routes');")
    assert len(result.imports) == 2
    assert result.imports[0].module == "express"


def test_parse_github_url() -> None:
    owner, name = CreateRepositoryUseCase._parse_github_url("https://github.com/tiangolo/fastapi")
    assert owner == "tiangolo"
    assert name == "fastapi"

    with pytest.raises(ValueError):
        CreateRepositoryUseCase._parse_github_url("not-a-url")
