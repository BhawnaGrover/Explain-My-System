from backend.complexity.analyzer import ComplexityAnalyzer
from backend.diagrams.generator import MermaidDiagramGenerator
from backend.docs.generator import DocumentationGenerator
from backend.domain.entities.parsed_code import ParsedApiEndpoint, ParsedClass, ParsedFile, ParsedFunction, ParsedImport
from backend.domain.value_objects.language import SourceLanguage
from backend.flow.discovery import FlowDiscoveryEngine
from backend.security.analyzer import SecurityAnalyzer


def test_flow_discovery_finds_api_flows() -> None:
    files = [
        ParsedFile(
            file="src/api/routes.py",
            language=SourceLanguage.PYTHON,
            apis=[ParsedApiEndpoint(path="/login", method="POST", handler="login")],
            functions=[ParsedFunction(name="login", start_line=1, end_line=5, calls=["authenticate"])],
            imports=[ParsedImport(module="src.services.auth")],
        ),
        ParsedFile(
            file="src/services/auth.py",
            language=SourceLanguage.PYTHON,
            functions=[ParsedFunction(name="authenticate", start_line=1, end_line=10)],
        ),
    ]
    flows = FlowDiscoveryEngine().discover(files)
    assert len(flows) >= 1


def test_diagram_generator_produces_four_diagrams() -> None:
    files = [ParsedFile(file="app.py", language=SourceLanguage.PYTHON, imports=[ParsedImport(module="fastapi")])]
    diagrams = MermaidDiagramGenerator().generate_all("test-repo", files, [], {"backend": ["FastAPI"]})
    assert len(diagrams) == 4
    assert all(d.mermaid_source.startswith("graph") for d in diagrams)


def test_security_analyzer_detects_secrets() -> None:
    pf = ParsedFile(file="config.py", language=SourceLanguage.PYTHON)
    source = {'api_key = "sk_live_abcdefghijklmnop"'}
    report = SecurityAnalyzer().analyze([pf], {"config.py": 'api_key = "sk_live_abcdefghijklmnop"'})
    assert report.score < 100
    assert len(report.findings) >= 1


def test_complexity_analyzer_returns_risk() -> None:
    files = [
        ParsedFile(
            file="big.py", language=SourceLanguage.PYTHON, loc=500,
            classes=[ParsedClass(name="God", start_line=1, end_line=100, methods=[f"m{i}" for i in range(25)])],
        )
    ]
    report = ComplexityAnalyzer().analyze(files)
    assert report.risk_level in {"Low", "Medium", "High"}
    assert report.god_classes


def test_documentation_generator() -> None:
    from backend.complexity.analyzer import ComplexityReport
    from backend.security.analyzer import SecurityReport

    files = [ParsedFile(file="app.py", language=SourceLanguage.PYTHON)]
    cx = ComplexityReport(risk_level="Low", avg_complexity=1, max_complexity=2)
    sec = SecurityReport(score=90, risk_level="Low")
    docs = DocumentationGenerator().generate_all("org/repo", files, [], {}, "summary", cx, sec)
    assert len(docs) == 7
    assert any(d.doc_type == "executive_summary" for d in docs)
