"""Alembic environment.

We drive ``sqlalchemy.url`` from ``app.config.get_settings()`` so the
migration runner always targets the same database the app itself uses —
no second source of truth for credentials/paths, and ``DATABASE_URL=...``
in the environment is enough for CI and for the runtime bootstrap below
in ``app.infrastructure.db.startup``.

Both sync (``alembic upgrade head``) and programmatic-async (called from
FastAPI startup) paths are supported.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine

from alembic import context
from app.config import get_settings

# Import models so ``Base.metadata`` is fully populated for autogeneration.
from app.infrastructure.db import models  # noqa: F401
from app.infrastructure.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _sync_url() -> str:
    """Return a driver URL Alembic can use from sync code paths.

    ``sqlite+aiosqlite`` is swapped for plain ``sqlite`` so migrations can
    run through the offline / sync runners; the async runtime path uses
    the full URL unchanged.
    """
    url = get_settings().database_url
    return url.replace("+aiosqlite", "").replace("+asyncpg", "+psycopg")


def run_migrations_offline() -> None:
    """Emit SQL for ``alembic upgrade --sql head`` without a live DB."""
    context.configure(
        url=_sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        # ``render_as_batch`` is required for SQLite to do real ALTERs;
        # it's a no-op on other dialects.
        render_as_batch=connection.dialect.name == "sqlite",
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    engine: AsyncEngine = create_async_engine(
        get_settings().database_url,
        poolclass=pool.NullPool,
        future=True,
    )
    async with engine.connect() as connection:
        await connection.run_sync(_do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    url = get_settings().database_url
    if "+aiosqlite" in url or "+asyncpg" in url:
        asyncio.run(_run_async_migrations())
        return

    config.set_main_option("sqlalchemy.url", _sync_url())
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _do_run_migrations(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
