from __future__ import annotations

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v2.router import router as v2_router
from backend.infrastructure.config.settings import get_platform_settings

try:
    from prometheus_client import generate_latest
    from starlette.responses import Response

    _HAS_PROMETHEUS = True
except ImportError:
    _HAS_PROMETHEUS = False

try:
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    limiter = Limiter(key_func=get_remote_address)
    _HAS_RATE_LIMIT = True
except ImportError:
    limiter = None
    _HAS_RATE_LIMIT = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_platform_settings()
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    yield


settings = get_platform_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)

if _HAS_RATE_LIMIT and limiter:
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(v2_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


if _HAS_PROMETHEUS:

    @app.get("/metrics")
    async def metrics():
        return Response(generate_latest(), media_type="text/plain")


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", uuid4().hex)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response
