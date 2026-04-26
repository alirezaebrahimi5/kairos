"""Database bootstrap.

Strategy
--------
* **Fresh database** (no tables): run ``alembic upgrade head`` so the
  schema is created *through* Alembic and the ``alembic_version`` table
  records the revision.
* **Existing pre-Alembic database** (tables exist, no ``alembic_version``):
  ``stamp head`` so we treat it as already migrated, then still call
  ``upgrade head`` (a no-op if nothing pending) to catch any follow-ups.
* **Alembic-tracked database**: ``upgrade head``.

This keeps ``npm run dev`` zero-config while giving production a real
migration story. No ``create_all`` fallback is used anymore — every
schema change goes through a revision in ``alembic/versions/``.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from app.config import get_settings

# Import models so their tables are registered with ``Base.metadata``
# (used by the Alembic env when it imports this package).
from app.infrastructure.db import models  # noqa: F401
from app.infrastructure.db.session import get_engine

logger = logging.getLogger(__name__)


def _alembic_root() -> Path:
    """Return the directory containing ``alembic.ini`` + ``alembic/``.

    In a normal source checkout this is ``src/backend``. When the
    backend is running inside a PyInstaller-frozen sidecar (the Tauri
    desktop shell) the ``alembic`` package + ``alembic.ini`` file are
    unpacked under ``sys._MEIPASS`` — see
    ``src/frontend/src-tauri/scripts/build-sidecar.sh``.
    """
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root)
    return Path(__file__).resolve().parents[3]


def _alembic_config() -> Config:
    root = _alembic_root()
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    return cfg


async def create_schema() -> None:
    """Bring the DB schema to head using Alembic.

    Called once on app startup. Safe to call repeatedly; ``upgrade head``
    on an up-to-date DB is a no-op and costs two SELECTs.
    """
    engine = get_engine()

    def _needs_stamp(sync_conn) -> bool:
        insp = inspect(sync_conn)
        tables = set(insp.get_table_names())
        return "alembic_version" not in tables and "spaces" in tables

    async with engine.begin() as conn:
        stamp_needed = await conn.run_sync(_needs_stamp)

    # Alembic runs sync — ``env.py`` spins its own event loop via
    # ``asyncio.run`` when it sees an async driver URL, which would
    # conflict with FastAPI's running loop. ``to_thread`` sidesteps that
    # by running the whole upgrade on a worker thread.
    def _run_migrations() -> None:
        cfg = _alembic_config()
        if stamp_needed:
            logger.info("db.migrate.stamp_existing_database")
            command.stamp(cfg, "head")
        command.upgrade(cfg, "head")

    await asyncio.to_thread(_run_migrations)

    # Ensure the FTS5 virtual table exists regardless of which path we
    # took — older databases may pre-date the table entirely.
    async with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            try:
                await conn.execute(
                    text(
                        "CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5("
                        "kind UNINDEXED, entity_id UNINDEXED, space_id UNINDEXED, "
                        "title, body, tags, "
                        "tokenize = 'porter unicode61 remove_diacritics 2'"
                        ")"
                    )
                )
            except Exception as exc:  # pragma: no cover
                logger.warning("db.fts5_unavailable", extra={"error": str(exc)})
