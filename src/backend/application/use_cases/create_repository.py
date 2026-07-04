from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from backend.application.dto.repository import RepositoryResponse
from backend.application.ports import RepositoryClonerPort
from backend.domain.entities.repository import Repository, RepositoryStatus
from backend.domain.repositories.ports import RepositoryRepositoryPort
from backend.domain.value_objects.identifiers import new_repository_id


_GITHUB_URL = re.compile(
    r"^https?://(?:www\.)?github\.com/(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$"
)


class CreateRepositoryUseCase:
    def __init__(
        self,
        repository_repo: RepositoryRepositoryPort,
        cloner: RepositoryClonerPort,
        storage_root: str,
    ) -> None:
        self._repository_repo = repository_repo
        self._cloner = cloner
        self._storage_root = storage_root

    async def execute(self, url: str, branch: str | None = None) -> RepositoryResponse:
        owner, name = self._parse_github_url(url)
        repo_id = new_repository_id()
        now = datetime.now(timezone.utc)

        repository = Repository(
            id=repo_id,
            owner=owner,
            name=name,
            url=url.rstrip("/"),
            default_branch=branch or "main",
            clone_path=None,
            is_private=False,
            status=RepositoryStatus.CLONING,
            created_at=now,
            updated_at=now,
        )
        await self._repository_repo.save(repository)

        try:
            from pathlib import Path

            dest = Path(self._storage_root) / "repos" / repo_id
            dest.mkdir(parents=True, exist_ok=True)
            clone = await self._cloner.clone(url, dest, branch)
            repository.clone_path = str(clone.path)
            repository.commit_sha = clone.commit_sha
            repository.default_branch = clone.default_branch
            repository.language_stats = clone.language_stats
            repository.status = RepositoryStatus.READY
        except Exception as exc:
            repository.status = RepositoryStatus.FAILED
            repository.error_message = str(exc)

        repository.updated_at = datetime.now(timezone.utc)
        saved = await self._repository_repo.save(repository)
        return self._to_response(saved)

    @staticmethod
    def _parse_github_url(url: str) -> tuple[str, str]:
        match = _GITHUB_URL.match(url.strip().rstrip("/"))
        if not match:
            parsed = urlparse(url)
            parts = [p for p in parsed.path.strip("/").split("/") if p]
            if len(parts) >= 2:
                return parts[0], parts[1].removesuffix(".git")
            raise ValueError(f"Unsupported repository URL: {url}")
        return match.group("owner"), match.group("name").removesuffix(".git")

    @staticmethod
    def _to_response(repo: Repository) -> RepositoryResponse:
        return RepositoryResponse(
            id=repo.id,
            owner=repo.owner,
            name=repo.name,
            url=repo.url,
            default_branch=repo.default_branch,
            status=repo.status.value,
            is_private=repo.is_private,
            language_stats=repo.language_stats,
            commit_sha=repo.commit_sha,
            error_message=repo.error_message,
            created_at=repo.created_at,
            updated_at=repo.updated_at,
        )
