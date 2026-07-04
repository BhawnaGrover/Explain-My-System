from __future__ import annotations

from typing import Sequence

from backend.domain.entities.analysis import AnalysisStatus, RepositoryAnalysis
from backend.domain.entities.parsed_code import (
    ParsedApiEndpoint,
    ParsedClass,
    ParsedDatabaseCall,
    ParsedFile,
    ParsedFunction,
    ParsedImport,
)
from backend.domain.entities.repository import Repository, RepositoryStatus
from backend.domain.repositories.ports import (
    AnalysisRepositoryPort,
    ParsedFileRepositoryPort,
    RepositoryRepositoryPort,
)
from backend.domain.value_objects.language import SourceLanguage
from backend.infrastructure.persistence.sqlalchemy.models import (
    RepositoryAnalysisModel,
    RepositoryFileModel,
    RepositoryModel,
)


class SQLAlchemyRepositoryRepository(RepositoryRepositoryPort):
    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    async def save(self, repository: Repository) -> Repository:
        with self._session_factory() as session:
            model = session.get(RepositoryModel, repository.id)
            if model is None:
                model = RepositoryModel(id=repository.id)
                session.add(model)
            model.owner = repository.owner
            model.name = repository.name
            model.url = repository.url
            model.default_branch = repository.default_branch
            model.clone_path = repository.clone_path
            model.is_private = repository.is_private
            model.status = repository.status.value
            model.language_stats = repository.language_stats
            model.commit_sha = repository.commit_sha
            model.error_message = repository.error_message
            session.commit()
            session.refresh(model)
            return _to_domain_repo(model)

    async def get_by_id(self, repository_id: str) -> Repository | None:
        with self._session_factory() as session:
            model = session.get(RepositoryModel, repository_id)
            return _to_domain_repo(model) if model else None

    async def list_all(self, limit: int = 50, offset: int = 0) -> Sequence[Repository]:
        with self._session_factory() as session:
            rows = (
                session.query(RepositoryModel)
                .order_by(RepositoryModel.created_at.desc())
                .offset(offset)
                .limit(limit)
                .all()
            )
            return [_to_domain_repo(r) for r in rows]


class SQLAlchemyAnalysisRepository(AnalysisRepositoryPort):
    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    async def save(self, analysis: RepositoryAnalysis) -> RepositoryAnalysis:
        with self._session_factory() as session:
            model = session.get(RepositoryAnalysisModel, analysis.id)
            if model is None:
                model = RepositoryAnalysisModel(id=analysis.id, repository_id=analysis.repository_id)
                session.add(model)
            model.status = analysis.status.value
            model.summary = analysis.summary
            model.architecture_summary = analysis.architecture_summary
            model.technology_stack = analysis.technology_stack
            model.error_message = analysis.error_message
            model.started_at = analysis.started_at
            model.completed_at = analysis.completed_at
            session.commit()
            session.refresh(model)
            return _to_domain_analysis(model)

    async def get_by_id(self, analysis_id: str) -> RepositoryAnalysis | None:
        with self._session_factory() as session:
            model = session.get(RepositoryAnalysisModel, analysis_id)
            return _to_domain_analysis(model) if model else None

    async def get_latest_for_repository(self, repository_id: str) -> RepositoryAnalysis | None:
        with self._session_factory() as session:
            model = (
                session.query(RepositoryAnalysisModel)
                .filter_by(repository_id=repository_id)
                .order_by(RepositoryAnalysisModel.created_at.desc())
                .first()
            )
            return _to_domain_analysis(model) if model else None


class SQLAlchemyParsedFileRepository(ParsedFileRepositoryPort):
    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    async def save_batch(self, repository_id: str, files: Sequence[ParsedFile]) -> None:
        with self._session_factory() as session:
            session.query(RepositoryFileModel).filter_by(repository_id=repository_id).delete()
            for pf in files:
                session.add(
                    RepositoryFileModel(
                        repository_id=repository_id,
                        file_path=pf.file,
                        language=pf.language.value,
                        parsed_data=pf.to_dict(),
                        loc=pf.loc,
                    )
                )
            session.commit()

    async def list_for_repository(self, repository_id: str) -> Sequence[ParsedFile]:
        with self._session_factory() as session:
            rows = session.query(RepositoryFileModel).filter_by(repository_id=repository_id).all()
            return [_to_parsed_file(r) for r in rows]


def _to_domain_repo(model: RepositoryModel) -> Repository:
    return Repository(
        id=model.id,
        owner=model.owner,
        name=model.name,
        url=model.url,
        default_branch=model.default_branch,
        clone_path=model.clone_path,
        is_private=model.is_private,
        status=RepositoryStatus(model.status),
        language_stats=model.language_stats or {},
        commit_sha=model.commit_sha,
        error_message=model.error_message,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_domain_analysis(model: RepositoryAnalysisModel) -> RepositoryAnalysis:
    return RepositoryAnalysis(
        id=model.id,
        repository_id=model.repository_id,
        status=AnalysisStatus(model.status),
        summary=model.summary,
        architecture_summary=model.architecture_summary,
        technology_stack=model.technology_stack or {},
        error_message=model.error_message,
        started_at=model.started_at,
        completed_at=model.completed_at,
        created_at=model.created_at,
    )


def _to_parsed_file(model: RepositoryFileModel) -> ParsedFile:
    data = model.parsed_data or {}
    return ParsedFile(
        file=data.get("file", model.file_path),
        language=SourceLanguage(data.get("language", model.language)),
        classes=[ParsedClass(**c) for c in data.get("classes", [])],
        functions=[ParsedFunction(**f) for f in data.get("functions", [])],
        imports=[ParsedImport(**i) for i in data.get("imports", [])],
        apis=[ParsedApiEndpoint(**a) for a in data.get("apis", [])],
        database_calls=[ParsedDatabaseCall(**d) for d in data.get("database_calls", [])],
        loc=data.get("loc", model.loc),
    )
