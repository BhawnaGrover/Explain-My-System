from backend.infrastructure.graph.neo4j_repository import _neo4j_uri


def test_neo4j_uri_unchanged_when_trust_disabled() -> None:
    uri = "neo4j+s://f199ce7b.databases.neo4j.io"
    assert _neo4j_uri(uri, False) == uri


def test_neo4j_uri_uses_ssc_when_trust_enabled() -> None:
    assert _neo4j_uri(
        "neo4j+s://f199ce7b.databases.neo4j.io",
        True,
    ) == "neo4j+ssc://f199ce7b.databases.neo4j.io"
