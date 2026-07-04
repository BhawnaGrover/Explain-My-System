from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.infrastructure.config.database_url import normalize_database_url


class PlatformSettings(BaseSettings):
    app_name: str = "ExplainMySystem"
    environment: str = "development"
    database_url: str = "sqlite:///./data/explainmysystem_v2.db"
    storage_root: Path = Path("./data")
    github_token: str | None = None

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "explainmysystem"
    neo4j_enabled: bool = False
    neo4j_trust_all_certificates: bool = False

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_enabled: bool = True

    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    llm_api_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    max_repo_files: int = 500
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_platform_settings() -> PlatformSettings:
    return PlatformSettings()
