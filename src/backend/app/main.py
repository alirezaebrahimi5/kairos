"""FastAPI entry point for the Kairos REST API.

Run::

    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.infrastructure.auth_bootstrap import bootstrap_admin_user
from app.infrastructure.bootstrap import seed_initial_data
from app.infrastructure.db.session import dispose_engine
from app.infrastructure.db.startup import create_schema
from app.infrastructure.search.rebuild import ensure_fts_populated
from app.interfaces.api.errors import register_exception_handlers
from app.interfaces.api.limits import BodySizeLimitMiddleware, RateLimitMiddleware
from app.interfaces.api.metrics import metrics_router, MetricsMiddleware
from app.interfaces.api.router import api_router
from app.observability import RequestContextMiddleware, configure_logging


configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    await create_schema()
    if settings.seed_on_startup:
        try:
            await seed_initial_data()
        except Exception:  # noqa: BLE001 — we never want seeding to break the app
            logger.exception("Seeding failed")
    if settings.auth_enabled:
        try:
            await bootstrap_admin_user(
                email=settings.kairos_admin_email,
                password=settings.kairos_admin_password,
                display_name=settings.kairos_admin_name,
            )
        except Exception:  # noqa: BLE001 — boot must proceed even if bootstrap hiccups
            logger.exception("Admin bootstrap failed")
    try:
        await ensure_fts_populated()
    except Exception:  # noqa: BLE001 — search index problems must never kill boot
        logger.exception("FTS backfill failed")
    try:
        yield
    finally:
        await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Kairos API",
        version="0.2.0",
        description=(
            "REST interface for the Kairos productivity suite. Built on a DDD / "
            "Clean Architecture core shared with the MCP server."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["ETag", "X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    if settings.metrics_enabled:
        app.add_middleware(MetricsMiddleware)
    if settings.rate_limit_per_minute > 0:
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_window=settings.rate_limit_per_minute,
            window_seconds=60,
        )
    if settings.max_request_bytes > 0:
        app.add_middleware(
            BodySizeLimitMiddleware,
            max_bytes=settings.max_request_bytes,
        )
    register_exception_handlers(app)

    @app.get("/", summary="API index", tags=["health"])
    async def root_index() -> JSONResponse:
        return JSONResponse(
            {
                "service": "kairos-api",
                "version": app.version,
                "docs": {"swagger": "/docs", "redoc": "/redoc", "openapi_json": "/openapi.json"},
                "api": "/api/v1",
                "mcp_streamable_http": settings.mcp_http_url,
            }
        )

    app.include_router(api_router)
    if settings.metrics_enabled:
        app.include_router(metrics_router)
    return app


app = create_app()
