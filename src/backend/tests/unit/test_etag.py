"""End-to-end tests for the ETag / If-Match contract on PATCH endpoints.

Notes are the simplest typed entity that supports PATCH, so we pick
them as the representative endpoint.  Coverage:

- GET of a created resource sets an ``ETag`` header.
- PATCH without If-Match still succeeds (backwards-compat with older
  clients that never learned to echo the tag).
- PATCH with a matching If-Match succeeds and mints a fresh ETag.
- PATCH with a stale If-Match returns ``409`` with the structured
  error envelope the frontend switches on.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "tagger@example.com", "password": "correct-horse", "name": "Tagger"},
    )
    assert res.status_code == 201, res.text


def _make_space(client: TestClient) -> str:
    res = client.post(
        "/api/v1/spaces",
        json={"name": "Workspace", "emoji": "🧪", "color": "#1a73e8"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _make_note(client: TestClient, space_id: str) -> dict[str, object]:
    res = client.post(
        "/api/v1/notes",
        json={"space_id": space_id, "title": "Hello", "body": "World"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_etag_happy_path(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)
    note = _make_note(client, space_id)
    note_id = note["id"]

    got = client.get(f"/api/v1/notes/{note_id}")
    assert got.status_code == 200
    etag = got.headers.get("ETag")
    assert etag is not None and etag.startswith('W/"u'), etag

    patched = client.patch(
        f"/api/v1/notes/{note_id}",
        headers={"If-Match": etag},
        json={"title": "Hi"},
    )
    assert patched.status_code == 200, patched.text
    new_etag = patched.headers.get("ETag")
    assert new_etag is not None
    assert new_etag != etag, "PATCH should bump the ETag"


def test_patch_without_if_match_still_allowed(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)
    note = _make_note(client, space_id)

    # Older clients that never send If-Match must keep working.
    res = client.patch(
        f"/api/v1/notes/{note['id']}",
        json={"title": "Renamed"},
    )
    assert res.status_code == 200, res.text


def test_stale_if_match_returns_409(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)
    note = _make_note(client, space_id)
    note_id = note["id"]

    first = client.get(f"/api/v1/notes/{note_id}")
    stale = first.headers["ETag"]

    # Someone else (or another tab) saves first.
    ahead = client.patch(
        f"/api/v1/notes/{note_id}",
        json={"title": "Winning write"},
    )
    assert ahead.status_code == 200

    conflict = client.patch(
        f"/api/v1/notes/{note_id}",
        headers={"If-Match": stale},
        json={"title": "Losing write"},
    )
    assert conflict.status_code == 409, conflict.text
    body = conflict.json()
    assert body["error"]["code"] == "STALE_WRITE"
    assert "expected_etag" in body["error"]["details"]
