"""Shared pytest fixtures.

Each test gets a fresh SQLite file under ``tmp_path`` and a fully-booted
FastAPI ``TestClient``.  We isolate with environment variables rather
than monkey-patching because ``Settings`` is cached and is read from
many places during startup (logging, lifespan, auth, search).
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def fresh_app(monkeypatch: pytest.MonkeyPatch, tmp_path) -> Iterator[object]:
    """Boot a pristine FastAPI app backed by a per-test SQLite file."""

    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("SEED_ON_STARTUP", "false")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    # Blow away the cached Settings + any engines/modules that held a
    # reference to the old DATABASE_URL.
    from app import config as config_module
    from app.infrastructure.db import session as session_module

    config_module.get_settings.cache_clear()
    session_module._engine = None  # type: ignore[attr-defined]
    session_module._session_factory = None  # type: ignore[attr-defined]

    from app import main as main_module

    main_module = importlib.reload(main_module)
    yield main_module.app

    config_module.get_settings.cache_clear()
    session_module._engine = None  # type: ignore[attr-defined]
    session_module._session_factory = None  # type: ignore[attr-defined]


@pytest.fixture
def client(fresh_app) -> Iterator[TestClient]:
    with TestClient(fresh_app) as c:
        yield c
