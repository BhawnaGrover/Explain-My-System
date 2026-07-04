from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from backend.agents.orchestrator import MultiAgentOrchestrator
from backend.application.dto.repository import AnalysisResponse
from backend.complexity.analyzer import ComplexityAnalyzer
from backend.diagrams.exporter import DiagramExporter
from backend.diagrams.generator import MermaidDiagramGenerator
from backend.docs.generator import DocumentationGenerator
from backend.domain.entities.analysis import AnalysisStatus, RepositoryAnalysis
from backend.domain.entities.repository import RepositoryStatus
from backend.domain.repositories.ports import (
    AnalysisRepositoryPort,
    GraphRepositoryPort,
    ParsedFileRepositoryPort,
    RepositoryRepositoryPort,
)
from backend.domain.value_objects.identifiers import new_analysis_id
from backend.domain.value_objects.language import SourceLanguage
from backend.flow.discovery import FlowDiscoveryEngine
from backend.infrastructure.persistence.sqlalchemy.artifact_repository import ArtifactRepository
from backend.infrastructure.parsers.registry import ParserRegistry
from backend.infrastructure.services.graph_builder import KnowledgeGraphBuilder
from backend.infrastructure.services.stack_detector import TechnologyStackDetector
from backend.rag.qdrant_service import QdrantRagService
from backend.security.analyzer import SecurityAnalyzer

logger = logging.getLogger(__name__)

SOURCE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx"}
IGNORED_DIRS = {
    ".git", ".github", ".idea", ".vscode", "__pycache__", ".venv", "venv",
    "node_modules", "dist", "build", ".next", "coverage", "vendor", "target",
}


class AnalyzeRepositoryUseCase:
    """Full analysis pipeline: parse → graph → flows → diagrams → docs → RAG → agents."""

    def __init__(
        self,
        repository_repo: RepositoryRepositoryPort,
        analysis_repo: AnalysisRepositoryPort,
        parsed_file_repo: ParsedFileRepositoryPort,
        graph_repo: GraphRepositoryPort,
        artifact_repo: ArtifactRepository,
        parser_registry: ParserRegistry,
        graph_builder: KnowledgeGraphBuilder,
        stack_detector: TechnologyStackDetector,
        flow_engine: FlowDiscoveryEngine,
        diagram_generator: MermaidDiagramGenerator,
        diagram_exporter: DiagramExporter,
        complexity_analyzer: ComplexityAnalyzer,
        security_analyzer: SecurityAnalyzer,
        doc_generator: DocumentationGenerator,
        rag_service: QdrantRagService,
        agent_orchestrator: MultiAgentOrchestrator,
        storage_root: Path,
        max_files: int = 500,
    ) -> None:
        self._repository_repo = repository_repo
        self._analysis_repo = analysis_repo
        self._parsed_file_repo = parsed_file_repo
        self._graph_repo = graph_repo
        self._artifact_repo = artifact_repo
        self._parser_registry = parser_registry
        self._graph_builder = graph_builder
        self._stack_detector = stack_detector
        self._flow_engine = flow_engine
        self._diagram_generator = diagram_generator
        self._diagram_exporter = diagram_exporter
        self._complexity_analyzer = complexity_analyzer
        self._security_analyzer = security_analyzer
        self._doc_generator = doc_generator
        self._rag_service = rag_service
        self._agents = agent_orchestrator
        self._storage_root = storage_root
        self._max_files = max_files

    async def execute(self, repository_id: str) -> AnalysisResponse:
        repository = await self._repository_repo.get_by_id(repository_id)
        if repository is None:
            raise LookupError(f"Repository {repository_id} not found.")
        if not repository.clone_path:
            raise ValueError("Repository has not been cloned yet.")

        analysis = RepositoryAnalysis(
            id=new_analysis_id(),
            repository_id=repository_id,
            status=AnalysisStatus.PROCESSING,
            started_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
        )
        await self._analysis_repo.save(analysis)
        repository.status = RepositoryStatus.ANALYZING
        await self._repository_repo.save(repository)

        try:
            root = Path(repository.clone_path)
            parsed_files, source_map = await asyncio.to_thread(self._parse_repository, root)

            await self._parsed_file_repo.save_batch(repository_id, parsed_files)
            nodes, edges = self._graph_builder.build(repository_id, parsed_files)
            await self._graph_repo.upsert_nodes(nodes)
            await self._graph_repo.upsert_edges(edges)

            stack = self._stack_detector.detect(parsed_files)
            flows = self._flow_engine.discover(parsed_files)
            diagrams = self._diagram_generator.generate_all(
                f"{repository.owner}/{repository.name}", parsed_files, flows, stack
            )
            complexity = self._complexity_analyzer.analyze(parsed_files, source_map)
            security = self._security_analyzer.analyze(parsed_files, source_map)

            architecture_summary = self._architecture_summary(repository, parsed_files, stack, flows)
            documents = self._doc_generator.generate_all(
                f"{repository.owner}/{repository.name}",
                parsed_files, flows, stack, architecture_summary, complexity, security,
                source_map=source_map,
            )

            svg_paths: dict[str, str] = {}
            diagram_dir = self._storage_root / "repos" / repository_id / "diagrams"
            for diagram in diagrams:
                svg = self._diagram_exporter.export_svg(
                    diagram.mermaid_source, diagram_dir / f"{diagram.diagram_type}.svg"
                )
                if svg:
                    svg_paths[diagram.diagram_type] = str(svg)

            rag_meta = self._rag_service.build_index(
                repository_id, parsed_files, documents, flows, architecture_summary
            )

            agent_context = {
                "technology_stack": stack,
                "architecture_summary": architecture_summary,
                "flows": [{"name": f.name, "explanation": f.explanation, "path": f.path} for f in flows],
                "documents": documents,
                "security": {
                    "score": security.score,
                    "risk_level": security.risk_level,
                    "findings": [
                        {"severity": f.severity, "description": f.description}
                        for f in security.findings
                    ],
                },
                "complexity": {
                    "risk_level": complexity.risk_level,
                    "metrics": complexity.metrics,
                },
                "parsed_files": parsed_files,
                "rag_meta": rag_meta,
            }
            agent_report = self._agents.run(agent_context)

            self._artifact_repo.save_flows(repository_id, flows)
            self._artifact_repo.save_diagrams(repository_id, diagrams, svg_paths)
            self._artifact_repo.save_documents(repository_id, documents)
            self._artifact_repo.save_metrics(repository_id, analysis.id, complexity)
            self._artifact_repo.save_security(repository_id, analysis.id, security)

            report_path = self._storage_root / "repos" / repository_id / "agent_report.json"
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps({
                "agents": agent_report.get("agents", []),
                "coordinator": agent_report.get("coordinator"),
                "architecture_report": agent_report.get("architecture_report"),
                "flow_report": agent_report.get("flow_report"),
                "documentation_report": agent_report.get("documentation_report"),
                "security_report": agent_report.get("security_report"),
                "complexity_report": agent_report.get("complexity_report"),
            }, default=str), encoding="utf-8")

            analysis.technology_stack = stack
            analysis.architecture_summary = architecture_summary
            analysis.summary = (
                f"Analyzed {len(parsed_files)} files, discovered {len(flows)} flows, "
                f"generated {len(diagrams)} diagrams and {len(documents)} docs. "
                f"Complexity: {complexity.risk_level}, Security: {security.score}/100."
            )
            analysis.status = AnalysisStatus.COMPLETED
            analysis.completed_at = datetime.now(timezone.utc)
            repository.status = RepositoryStatus.COMPLETED
            repository.updated_at = datetime.now(timezone.utc)
            await self._repository_repo.save(repository)

        except Exception as exc:
            logger.exception("Analysis failed for %s", repository_id)
            analysis.status = AnalysisStatus.FAILED
            analysis.error_message = str(exc)
            analysis.completed_at = datetime.now(timezone.utc)
            repository.status = RepositoryStatus.FAILED
            repository.error_message = str(exc)
            await self._repository_repo.save(repository)

        saved = await self._analysis_repo.save(analysis)
        return AnalysisResponse(
            id=saved.id,
            repository_id=saved.repository_id,
            status=saved.status.value,
            summary=saved.summary,
            architecture_summary=saved.architecture_summary,
            technology_stack=saved.technology_stack,
            error_message=saved.error_message,
            started_at=saved.started_at,
            completed_at=saved.completed_at,
        )

    def _parse_repository(self, root: Path) -> tuple[list, dict[str, str]]:
        parsed = []
        source_map: dict[str, str] = {}
        for path in self._iter_source_files(root):
            rel = path.relative_to(root).as_posix()
            language = SourceLanguage.from_extension(path.suffix)
            if language == SourceLanguage.UNKNOWN:
                continue
            try:
                source = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            source_map[rel] = source
            parsed.append(self._parser_registry.parse(rel, source, language))
            if len(parsed) >= self._max_files:
                break
        return parsed, source_map

    def _iter_source_files(self, root: Path):
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in SOURCE_EXTENSIONS:
                continue
            if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
                continue
            yield path

    @staticmethod
    def _architecture_summary(repository, parsed_files, stack, flows) -> str:
        api_count = sum(len(f.apis) for f in parsed_files)
        routes = [f.file for f in parsed_files if "route" in f.file.lower()]
        models = [f.file for f in parsed_files if "model" in f.file.lower() or "schema" in f.file.lower()]
        return (
            f"{repository.full_name} is a "
            f"{', '.join(stack.get('backend', [])) or 'multi-tier'} backend "
            f"with {len(parsed_files)} source files, {api_count} API endpoints, "
            f"{len(routes)} route modules, and {len(models)} model/schema files. "
            f"Databases: {', '.join(stack.get('databases', [])) or 'none detected'}. "
            f"Discovered {len(flows)} application flow(s)."
        )
