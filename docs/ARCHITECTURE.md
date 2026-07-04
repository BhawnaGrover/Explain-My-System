# ExplainMySystem Platform Architecture

## Overview

ExplainMySystem is a production-grade AI code intelligence platform built with **clean architecture**, **domain-driven design**, and **SOLID principles**.

```
src/
  backend/              Production platform (clean architecture)
    domain/             Entities, value objects, repository ports
    application/        Use cases, DTOs, application ports
    infrastructure/     Parsers, Git, SQLAlchemy, Neo4j, Qdrant, DI
    api/v2/             FastAPI routes
    main.py             Application entrypoint
```

## Layers

### Domain Layer
Pure business logic with no external dependencies.
- **Entities**: `Repository`, `RepositoryAnalysis`, `ParsedFile`, `GraphNode`, `GraphEdge`
- **Value Objects**: `SourceLanguage`, `GraphRelationshipType`, identifiers
- **Ports**: Abstract repository interfaces for persistence and graph storage

### Application Layer
Orchestrates use cases; depends only on domain and ports.
- `CreateRepositoryUseCase` — clone GitHub repo via GitPython
- `AnalyzeRepositoryUseCase` — parse source, build graph, detect stack
- `GetRepositoryUseCase` — retrieve repository metadata

### Infrastructure Layer
Concrete implementations of ports.
- **Parsers**: Tree-sitter based `BaseParser` → `PythonParser`, `JavaScriptParser`, `TypeScriptParser`
- **Git**: `GitPythonCloner` with token auth
- **Persistence**: SQLAlchemy models + repositories (PostgreSQL / SQLite)
- **Graph**: Neo4j (production) or in-memory (development)
- **DI**: `Container` wires all dependencies

## API v2 Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v2/repositories` | Clone and register a GitHub repository |
| GET | `/api/v2/repositories` | List repositories |
| GET | `/api/v2/repositories/{id}` | Get repository details |
| POST | `/api/v2/repositories/{id}/analyze` | Run multi-language analysis |
| GET | `/api/v2/repositories/{id}/analysis` | Get latest analysis |
| GET | `/api/v2/repositories/{id}/files` | List parsed source files |
| GET | `/api/v2/health` | Health check |

## Database Schema

PostgreSQL tables (also works with SQLite for local dev):
- `users`, `repositories`, `repository_analysis`, `repository_files`
- `repository_docs`, `repository_diagrams`, `repository_flows`
- `repository_metrics`, `repository_security_reports`
- `chat_sessions`, `chat_messages`

## Deployment

```bash
cd deployment
docker compose up -d
```

Services: PostgreSQL, Neo4j, Qdrant, Redis, API.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for phased delivery plan.
