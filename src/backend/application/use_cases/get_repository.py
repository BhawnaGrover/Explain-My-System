from __future__ import annotations

from backend.application.dto.repository import RepositoryResponse
from backend.application.use_cases.create_repository import CreateRepositoryUseCase
from backend.domain.repositories.ports import RepositoryRepositoryPort


class GetRepositoryUseCase:
    def __init__(self, repository_repo: RepositoryRepositoryPort) -> None:
        self._repository_repo = repository_repo

    async def execute(self, repository_id: str) -> RepositoryResponse:
        repository = await self._repository_repo.get_by_id(repository_id)
        if repository is None:
            raise LookupError(f"Repository {repository_id} not found.")
        return CreateRepositoryUseCase._to_response(repository)

    async def list_repositories(self, limit: int = 50, offset: int = 0) -> list[RepositoryResponse]:
        repos = await self._repository_repo.list_all(limit=limit, offset=offset)
        return [CreateRepositoryUseCase._to_response(r) for r in repos]
