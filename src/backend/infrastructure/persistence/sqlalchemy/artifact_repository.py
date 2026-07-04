from __future__ import annotations

from uuid import uuid4

from backend.infrastructure.persistence.sqlalchemy.models import (
    RepositoryAnalysisModel,
    RepositoryDiagramModel,
    RepositoryDocModel,
    RepositoryFlowModel,
    RepositoryMetricsModel,
    RepositorySecurityReportModel,
)


class ArtifactRepository:
    """Persist analysis artifacts to SQLAlchemy models."""

    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    def save_flows(self, repository_id: str, flows) -> None:
        with self._session_factory() as session:
            session.query(RepositoryFlowModel).filter_by(repository_id=repository_id).delete()
            for flow in flows:
                session.add(RepositoryFlowModel(
                    id=str(uuid4()),
                    repository_id=repository_id,
                    flow_name=flow.name,
                    summary=flow.summary,
                    path=flow.path,
                    explanation=flow.explanation,
                ))
            session.commit()

    def save_diagrams(self, repository_id: str, diagrams, svg_paths: dict[str, str] | None = None) -> None:
        svg_paths = svg_paths or {}
        with self._session_factory() as session:
            session.query(RepositoryDiagramModel).filter_by(repository_id=repository_id).delete()
            for diagram in diagrams:
                session.add(RepositoryDiagramModel(
                    id=str(uuid4()),
                    repository_id=repository_id,
                    diagram_type=diagram.diagram_type,
                    mermaid_source=diagram.mermaid_source,
                    svg_path=svg_paths.get(diagram.diagram_type),
                ))
            session.commit()

    def save_documents(self, repository_id: str, documents) -> None:
        with self._session_factory() as session:
            session.query(RepositoryDocModel).filter_by(repository_id=repository_id).delete()
            for doc in documents:
                session.add(RepositoryDocModel(
                    id=doc.id,
                    repository_id=repository_id,
                    doc_type=doc.doc_type,
                    title=doc.title,
                    content_markdown=doc.content_markdown,
                ))
            session.commit()

    def save_metrics(self, repository_id: str, analysis_id: str, complexity) -> None:
        with self._session_factory() as session:
            session.add(RepositoryMetricsModel(
                id=str(uuid4()),
                repository_id=repository_id,
                analysis_id=analysis_id,
                metrics={
                    "avg_complexity": complexity.avg_complexity,
                    "max_complexity": complexity.max_complexity,
                    "god_classes": complexity.god_classes,
                    "hotspots": complexity.hotspots,
                    **complexity.metrics,
                },
                risk_level=complexity.risk_level,
            ))
            session.commit()

    def save_security(self, repository_id: str, analysis_id: str, security) -> None:
        with self._session_factory() as session:
            session.add(RepositorySecurityReportModel(
                id=str(uuid4()),
                repository_id=repository_id,
                analysis_id=analysis_id,
                score=security.score,
                findings=[{
                    "severity": f.severity,
                    "category": f.category,
                    "file": f.file,
                    "line": f.line,
                    "description": f.description,
                } for f in security.findings],
                recommendations=security.recommendations,
            ))
            session.commit()

    def get_flows(self, repository_id: str) -> list:
        with self._session_factory() as session:
            return session.query(RepositoryFlowModel).filter_by(repository_id=repository_id).all()

    def get_diagrams(self, repository_id: str) -> list:
        with self._session_factory() as session:
            return session.query(RepositoryDiagramModel).filter_by(repository_id=repository_id).all()

    def get_documents(self, repository_id: str) -> list:
        with self._session_factory() as session:
            return session.query(RepositoryDocModel).filter_by(repository_id=repository_id).all()

    def get_metrics(self, repository_id: str):
        with self._session_factory() as session:
            return (
                session.query(RepositoryMetricsModel)
                .filter_by(repository_id=repository_id)
                .order_by(RepositoryMetricsModel.created_at.desc())
                .first()
            )

    def get_security(self, repository_id: str):
        with self._session_factory() as session:
            return (
                session.query(RepositorySecurityReportModel)
                .filter_by(repository_id=repository_id)
                .order_by(RepositorySecurityReportModel.created_at.desc())
                .first()
            )

    def get_analysis(self, repository_id: str):
        with self._session_factory() as session:
            return (
                session.query(RepositoryAnalysisModel)
                .filter_by(repository_id=repository_id)
                .order_by(RepositoryAnalysisModel.created_at.desc())
                .first()
            )
