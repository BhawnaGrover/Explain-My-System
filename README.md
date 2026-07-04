# Explain My System

Explain My System is a production-oriented Python API that reverse-engineers GitHub repositories into:

- a dependency-aware architecture map
- Mermaid diagrams and flow summaries
- complexity hotspot reports
- security findings
- generated documentation
- grounded Q&A over the analyzed repository (Qdrant + Neo4j hybrid retrieval)
- multi-agent analysis artifacts
- a Streamlit web frontend

## Project layout

```text
src/backend/
  api/v2/           FastAPI routes
  application/      Use cases
  domain/           Entities and ports
  infrastructure/   Parsers, Git, SQLAlchemy, Neo4j, Qdrant, DI
  rag/              Vector search and chat
  main.py           FastAPI app entrypoint
tests/              Unit tests
frontend/           Streamlit UI
```

## Local development

1. Create a virtual environment and install dependencies.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

2. Copy `.env.example` to `.env` and set any secrets you need.

3. **Database (Neon Postgres, recommended for deployment)**

```powershell
npx neonctl@latest init
```

This walks you through Neon login and writes `DATABASE_URL` to `.env`. Neon URLs like `postgres://...` are converted automatically to `postgresql+psycopg://...` for SQLAlchemy.

Then apply migrations:

```powershell
alembic upgrade head
```

For local-only development, skip Neon and keep the default SQLite `DATABASE_URL` in `.env`.

4. Run the API.

```powershell
uvicorn backend.main:app --app-dir src --reload
```

5. Create and analyze a repository.

```powershell
curl -X POST http://127.0.0.1:8000/api/v2/repositories ^
  -H "Content-Type: application/json" ^
  -d "{\"url\":\"https://github.com/tiangolo/fastapi\"}"
```

## Web frontend (Streamlit)

```powershell
pip install -e ".[frontend]"
uvicorn backend.main:app --app-dir src --reload
streamlit run frontend/streamlit_app.py
```

Enter a GitHub URL, click **Analyze**, then browse tabs for overview, architecture, flows, diagrams, complexity, security, documentation, graph, chat, and agents.

## API surface

- `GET /health`
- `GET /api/v2/health`
- `POST /api/v2/repositories` — register and clone a repo
- `POST /api/v2/repositories/{id}/analyze` — run full analysis
- `GET /api/v2/repositories/{id}` — repository + latest analysis
- `GET /api/v2/repositories/{id}/flows|diagrams|metrics|security|documentation|agents|files`
- `POST /api/v2/repositories/{id}/chat` — grounded Q&A

See `docs/ARCHITECTURE.md` for the full platform design.

## Production notes

- Default storage uses local disk plus SQLite for easy startup.
- For production, use **Neon** for Postgres and configure **Qdrant** and **Neo4j Aura** for retrieval and graph features.
- Mount `STORAGE_ROOT` on persistent storage for cloned repositories and artifacts.
