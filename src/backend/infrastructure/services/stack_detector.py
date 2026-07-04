from __future__ import annotations

from backend.domain.entities.parsed_code import ParsedFile


class TechnologyStackDetector:
    """Detect frontend, backend, database, and cloud technologies from parsed files."""

    _FRONTEND = {
        "react": "React",
        "next": "Next.js",
        "vue": "Vue",
        "@angular": "Angular",
        "svelte": "Svelte",
    }
    _BACKEND = {
        "fastapi": "FastAPI",
        "flask": "Flask",
        "django": "Django",
        "express": "Express",
        "nestjs": "NestJS",
        "@nestjs": "NestJS",
    }
    _DATABASES = {
        "sqlalchemy": "SQLAlchemy",
        "psycopg": "PostgreSQL",
        "asyncpg": "PostgreSQL",
        "pymongo": "MongoDB",
        "mongoose": "MongoDB",
        "redis": "Redis",
        "prisma": "Prisma",
    }
    _CLOUD = {
        "boto3": "AWS",
        "botocore": "AWS",
        "azure": "Azure",
        "google.cloud": "GCP",
    }

    def detect(self, parsed_files: list[ParsedFile]) -> dict[str, list[str]]:
        text_blob = self._build_blob(parsed_files)
        return {
            "frontend": self._match(text_blob, self._FRONTEND),
            "backend": self._match(text_blob, self._BACKEND),
            "databases": self._match(text_blob, self._DATABASES),
            "cloud": self._match(text_blob, self._CLOUD),
        }

    @staticmethod
    def _build_blob(parsed_files: list[ParsedFile]) -> str:
        parts: list[str] = []
        for pf in parsed_files:
            parts.extend(i.module for i in pf.imports)
            parts.extend(a.framework or "" for a in pf.apis)
            parts.extend(d.engine or "" for d in pf.database_calls)
        return " ".join(parts).lower()

    @staticmethod
    def _match(blob: str, patterns: dict[str, str]) -> list[str]:
        found: list[str] = []
        seen: set[str] = set()
        for key, label in patterns.items():
            if key in blob and label not in seen:
                found.append(label)
                seen.add(label)
        return found
