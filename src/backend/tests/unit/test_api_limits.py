"""Body-size + rate-limit middleware tests.

These hit the cheapest possible endpoint (``GET /api/v1/health``) so the
tests stay focused on middleware behaviour, not the downstream app.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def tight_limits_client(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> Iterator[TestClient]:
    """Boot an app with aggressive limits that trip on the 4th request."""
    db_path = tmp_path / "limits.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("SEED_ON_STARTUP", "false")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    monkeypatch.setenv("MAX_REQUEST_BYTES", "256")
    monkeypatch.setenv("METRICS_ENABLED", "false")

    from app import config as config_module
    from app.infrastructure.db import session as session_module

    config_module.get_settings.cache_clear()
    session_module._engine = None  # type: ignore[attr-defined]
    session_module._session_factory = None  # type: ignore[attr-defined]

    from app import main as main_module

    main_module = importlib.reload(main_module)
    with TestClient(main_module.app) as c:
        yield c

    config_module.get_settings.cache_clear()
    session_module._engine = None  # type: ignore[attr-defined]
    session_module._session_factory = None  # type: ignore[attr-defined]


def test_rate_limit_trips_on_fourth_request(tight_limits_client: TestClient) -> None:
    # Health is explicitly exempt, so hit something that isn't exempt.
    for _ in range(3):
        r = tight_limits_client.get("/api/v1/me")
        assert r.status_code == 200, r.text

    blocked = tight_limits_client.get("/api/v1/me")
    assert blocked.status_code == 429, blocked.text
    body = blocked.json()
    assert body["error"] == "RATE_LIMITED"
    assert "Retry-After" in blocked.headers


def test_rate_limit_exposes_headers_on_successful_response(
    tight_limits_client: TestClient,
) -> None:
    r = tight_limits_client.get("/api/v1/me")
    assert r.status_code == 200
    assert r.headers["X-RateLimit-Limit"] == "3"
    assert int(r.headers["X-RateLimit-Remaining"]) >= 0


def test_body_size_limit_rejects_oversized_post(
    tight_limits_client: TestClient,
) -> None:
    big_body = {"email": "x" * 400 + "@example.com", "password": "pw", "name": "n"}
    res = tight_limits_client.post("/api/v1/auth/register", json=big_body)
    assert res.status_code == 413, res.text
    body = res.json()
    assert body["error"] == "REQUEST_TOO_LARGE"
    assert body["max_bytes"] == 256


def test_health_endpoint_is_exempt_from_rate_limit(
    tight_limits_client: TestClient,
) -> None:
    # Hammering health should never 429 — probes need to stay reliable.
    for _ in range(20):
        r = tight_limits_client.get("/api/v1/health")
        assert r.status_code == 200
