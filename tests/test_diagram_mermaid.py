from backend.diagrams.generator import MermaidDiagramGenerator
from backend.domain.entities.parsed_code import ParsedFile, ParsedImport
from backend.domain.value_objects.language import SourceLanguage


def test_service_interaction_classdef_before_class_assignments() -> None:
    files = [
        ParsedFile(
            file="src/routes/auth.js",
            language=SourceLanguage.JAVASCRIPT,
            imports=[ParsedImport(module="../models/user", line=1)],
        ),
        ParsedFile(
            file="src/models/user.js",
            language=SourceLanguage.JAVASCRIPT,
        ),
    ]
    diagram = MermaidDiagramGenerator().service_interaction(files)
    src = diagram.mermaid_source
    classdef_pos = src.index("classDef roleInterface")
    class_pos = src.index("class n_")
    assert classdef_pos < class_pos
