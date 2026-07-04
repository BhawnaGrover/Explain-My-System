from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

from backend.application.ports import CloneResult, RepositoryClonerPort


class GitPythonCloner(RepositoryClonerPort):
    """Clone repositories using GitPython with token auth support."""

    def __init__(self, github_token: str | None = None) -> None:
        self._github_token = github_token

    async def clone(self, url: str, destination: Path, branch: str | None = None) -> CloneResult:
        return await asyncio.to_thread(self._clone_sync, url, destination, branch)

    def _clone_sync(self, url: str, destination: Path, branch: str | None) -> CloneResult:
        from git import Repo

        auth_url = url
        if self._github_token and url.startswith("https://github.com"):
            auth_url = url.replace("https://", f"https://{self._github_token}@")

        repo = Repo.clone_from(
            auth_url,
            str(destination),
            branch=branch,
            depth=1,
            env={"GIT_TERMINAL_PROMPT": "0"},
        )
        commit_sha = repo.head.commit.hexsha
        default_branch = branch or repo.active_branch.name
        language_stats = self._compute_language_stats(destination)
        return CloneResult(
            path=destination,
            commit_sha=commit_sha,
            default_branch=default_branch,
            language_stats=language_stats,
        )

    @staticmethod
    def _compute_language_stats(root: Path) -> dict[str, int]:
        ext_map = {
            ".py": "Python",
            ".js": "JavaScript",
            ".jsx": "JavaScript",
            ".ts": "TypeScript",
            ".tsx": "TypeScript",
            ".java": "Java",
            ".go": "Go",
            ".cs": "C#",
            ".kt": "Kotlin",
        }
        counts: Counter[str] = Counter()
        for path in root.rglob("*"):
            if path.is_file() and path.suffix in ext_map:
                counts[ext_map[path.suffix]] += 1
        return dict(counts)
