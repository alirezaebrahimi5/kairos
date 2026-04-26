"""End-to-end tests for the auth endpoints + space ownership scoping.

These are the guardrails around the multi-user story:

- Register sets a session cookie and we can fetch ``/me``.
- Without a cookie, entity endpoints return ``401``.
- Spaces created by user A are not visible to user B.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient, email: str, password: str = "correct-horse") -> dict[str, object]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "name": email.split("@")[0]},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_register_sets_cookie_and_me_roundtrip(client: TestClient) -> None:
    user = _register(client, "alice@example.com")
    assert user["email"] == "alice@example.com"

    me = client.get("/api/v1/me")
    assert me.status_code == 200
    body = me.json()
    assert body["auth_enabled"] is True
    assert body["user"]["email"] == "alice@example.com"


def test_logout_clears_session(client: TestClient) -> None:
    _register(client, "bob@example.com")
    assert client.get("/api/v1/me").json()["user"] is not None

    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 204

    me = client.get("/api/v1/me")
    # /me itself is anonymous-tolerant: after logout we should see user=None,
    # not a 401.
    assert me.status_code == 200
    assert me.json()["user"] is None


def test_unauthenticated_entity_access_is_401(client: TestClient) -> None:
    # No cookie, no session.
    res = client.get("/api/v1/notes?space_id=00000000-0000-4000-8000-000000000001")
    assert res.status_code == 401


def test_spaces_are_scoped_to_owner(client: TestClient) -> None:
    _register(client, "owner@example.com")
    create = client.post(
        "/api/v1/spaces",
        json={"name": "Work", "emoji": "💼", "color": "#1a73e8"},
    )
    assert create.status_code == 201, create.text
    space_id = create.json()["id"]

    client.post("/api/v1/auth/logout")
    _register(client, "intruder@example.com")

    spaces = client.get("/api/v1/spaces").json()
    # A second user shouldn't see the first user's space.
    assert all(s["id"] != space_id for s in spaces)
