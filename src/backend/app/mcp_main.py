"""ASGI entry point for the Kairos MCP (Streamable HTTP) server.

Run::

    uvicorn app.mcp_main:app --reload --host 127.0.0.1 --port 8001

Point your MCP client at ``http://127.0.0.1:8001``.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.routing import Mount

from app.config import get_settings
from app.infrastructure.bootstrap import seed_initial_data
from app.infrastructure.db.session import dispose_engine
from app.infrastructure.db.startup import create_schema
from app.interfaces.mcp.server import build_mcp
from app.observability import configure_logging

configure_logging()
logger = logging.getLogger(__name__)

_mcp = build_mcp()
_mcp_asgi = _mcp.http_app(path="/", transport="streamable-http")


@asynccontextmanager
async def _lifespan(_app: Starlette) -> AsyncIterator[None]:
    settings = get_settings()
    await create_schema()
    if settings.seed_on_startup:
        try:
            await seed_initial_data()
        except Exception:  # noqa: BLE001
            logger.exception("MCP seeding failed")
    async with _mcp_asgi.lifespan(_mcp_asgi):
        try:
            yield
        finally:
            await dispose_engine()


app = Starlette(routes=[Mount("/", app=_mcp_asgi)], lifespan=_lifespan)
