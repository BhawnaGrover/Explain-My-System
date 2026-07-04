from backend.infrastructure.config.database_url import normalize_database_url


def test_normalize_neon_postgres_url() -> None:
    assert (
        normalize_database_url("postgres://user:pass@ep-test.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://user:pass@ep-test.neon.tech/neondb?sslmode=require"
    )


def test_normalize_postgresql_url() -> None:
    assert (
        normalize_database_url("postgresql://user:pass@host/db")
        == "postgresql+psycopg://user:pass@host/db"
    )


def test_passthrough_sqlalchemy_url() -> None:
    url = "postgresql+psycopg://user:pass@host/db"
    assert normalize_database_url(url) == url


def test_passthrough_sqlite_url() -> None:
    url = "sqlite:///./data/explainmysystem_v2.db"
    assert normalize_database_url(url) == url
