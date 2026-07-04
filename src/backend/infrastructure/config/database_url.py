"""Normalize Postgres connection strings for SQLAlchemy + psycopg."""

from __future__ import annotations


def normalize_database_url(url: str) -> str:
    """Convert Neon/postgres URLs to SQLAlchemy's psycopg driver form."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url
