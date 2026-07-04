from __future__ import annotations

from functools import lru_cache

from backend.agents.orchestrator import MultiAgentOrchestrator
from backend.application.use_cases.analyze_repository import AnalyzeRepositoryUseCase
from backend.application.use_cases.create_repository import CreateRepositoryUseCase
from backend.application.use_cases.get_repository import GetRepositoryUseCase
from backend.complexity.analyzer import ComplexityAnalyzer
from backend.diagrams.exporter import DiagramExporter
from backend.diagrams.generator import MermaidDiagramGenerator
from backend.docs.generator import DocumentationGenerator
from backend.flow.discovery import FlowDiscoveryEngine
from backend.infrastructure.auth.jwt_service import JwtService
from backend.infrastructure.config.settings import get_platform_settings
from backend.infrastructure.git.gitpython_cloner import GitPythonCloner
from backend.infrastructure.graph.neo4j_repository import (
    InMemoryGraphRepository,
    Neo4jGraphRepository,
)
from backend.infrastructure.llm.client import LLMClient
from backend.infrastructure.persistence.sqlalchemy.artifact_repository import ArtifactRepository
from backend.infrastructure.persistence.sqlalchemy.models import create_session_factory
from backend.infrastructure.persistence.sqlalchemy.repositories import (
    SQLAlchemyAnalysisRepository,
    SQLAlchemyParsedFileRepository,
    SQLAlchemyRepositoryRepository,
)
from backend.infrastructure.parsers.registry import ParserRegistry
from backend.infrastructure.services.graph_builder import KnowledgeGraphBuilder
from backend.infrastructure.services.stack_detector import TechnologyStackDetector
from backend.rag.chat_service import ChatService
from backend.rag.hybrid_retriever import HybridRetriever
from backend.rag.qdrant_service import QdrantRagService
from backend.security.analyzer import SecurityAnalyzer


class Container:
    def __init__(self) -> None:
        self.settings = get_platform_settings()
        self.settings.storage_root.mkdir(parents=True, exist_ok=True)
        self.session_factory = create_session_factory(self.settings.database_url)

        self.repository_repo = SQLAlchemyRepositoryRepository(self.session_factory)
        self.analysis_repo = SQLAlchemyAnalysisRepository(self.session_factory)
        self.parsed_file_repo = SQLAlchemyParsedFileRepository(self.session_factory)
        self.artifact_repo = ArtifactRepository(self.session_factory)

        if self.settings.neo4j_enabled:
            self.graph_repo = Neo4jGraphRepository(
                self.settings.neo4j_uri,
                self.settings.neo4j_user,
                self.settings.neo4j_password,
                trust_all_certificates=self.settings.neo4j_trust_all_certificates,
            )
        else:
            self.graph_repo = InMemoryGraphRepository()

        self.rag_service = QdrantRagService(
            self.settings.qdrant_url,
            self.settings.qdrant_enabled,
            self.settings.storage_root,
            self.settings.embedding_model,
            self.settings.qdrant_api_key,
        )
        self.llm_client = LLMClient(
            self.settings.llm_api_base_url,
            self.settings.llm_api_key,
            self.settings.llm_model,
        )
        self.hybrid_retriever = HybridRetriever(self.graph_repo, self.rag_service)
        self.chat_service = ChatService(
            self.hybrid_retriever,
            self.settings.llm_api_base_url,
            self.settings.llm_api_key,
            self.settings.llm_model,
        )
        self.jwt_service = JwtService(
            self.settings.jwt_secret,
            self.settings.jwt_algorithm,
            self.settings.jwt_expire_minutes,
        )

        self.create_repository = CreateRepositoryUseCase(
            self.repository_repo, GitPythonCloner(self.settings.github_token),
            str(self.settings.storage_root),
        )
        self.get_repository = GetRepositoryUseCase(self.repository_repo)
        self.analyze_repository = AnalyzeRepositoryUseCase(
            repository_repo=self.repository_repo,
            analysis_repo=self.analysis_repo,
            parsed_file_repo=self.parsed_file_repo,
            graph_repo=self.graph_repo,
            artifact_repo=self.artifact_repo,
            parser_registry=ParserRegistry(),
            graph_builder=KnowledgeGraphBuilder(),
            stack_detector=TechnologyStackDetector(),
            flow_engine=FlowDiscoveryEngine(),
            diagram_generator=MermaidDiagramGenerator(),
            diagram_exporter=DiagramExporter(),
            complexity_analyzer=ComplexityAnalyzer(),
            security_analyzer=SecurityAnalyzer(),
            doc_generator=DocumentationGenerator(llm=self.llm_client),
            rag_service=self.rag_service,
            agent_orchestrator=MultiAgentOrchestrator(),
            storage_root=self.settings.storage_root,
            max_files=self.settings.max_repo_files,
        )


@lru_cache(maxsize=1)
def get_container() -> Container:
    return Container()
