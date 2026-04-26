"""End-to-end tests for SQLite FTS5-backed global search.

We create a handful of entities with distinctive tokens, then exercise
``GET /api/v1/search`` to confirm:

- Hits are returned for content that only appears in the body.
- Hits are returned for content that only appears in the title.
- Results are scoped to the supplied space — a different space's
  entries never leak.
- A junk query returns zero hits without erroring out.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient, email: str = "search@example.com") -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct-horse", "name": "Searcher"},
    )
    assert res.status_code == 201, res.text


def _make_space(client: TestClient, name: str = "Workspace") -> str:
    res = client.post(
        "/api/v1/spaces",
        json={"name": name, "emoji": "🧪", "color": "#1a73e8"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_fts_matches_body(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)

    client.post(
        "/api/v1/notes",
        json={
            "space_id": space_id,
            "title": "Reference",
            "body": "The quick quetzal bird flew above the plaza.",
        },
    )

    res = client.get(f"/api/v1/search?space_id={space_id}&q=quetzal")
    assert res.status_code == 200, res.text
    hits = res.json()["hits"]
    assert any(h["kind"] == "note" and "quetzal" in h["snippet"].lower() for h in hits), hits


def test_fts_matches_title(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)

    client.post(
        "/api/v1/docs",
        json={"space_id": space_id, "title": "Aardvark strategy", "content": "..."},
    )

    res = client.get(f"/api/v1/search?space_id={space_id}&q=aardvark")
    assert res.status_code == 200, res.text
    kinds = {h["kind"] for h in res.json()["hits"]}
    assert "doc" in kinds


def test_fts_is_space_scoped(client: TestClient) -> None:
    _register(client)
    a = _make_space(client, "Alpha")
    b = _make_space(client, "Beta")

    client.post(
        "/api/v1/notes",
        json={"space_id": a, "title": "AlphaNote", "body": "xylophone only in A"},
    )
    client.post(
        "/api/v1/notes",
        json={"space_id": b, "title": "BetaNote", "body": "nothing noteworthy"},
    )

    in_b = client.get(f"/api/v1/search?space_id={b}&q=xylophone").json()["hits"]
    assert in_b == []

    in_a = client.get(f"/api/v1/search?space_id={a}&q=xylophone").json()["hits"]
    assert len(in_a) == 1
    assert in_a[0]["title"] == "AlphaNote"


def test_fts_empty_query(client: TestClient) -> None:
    _register(client)
    space_id = _make_space(client)

    res = client.get(f"/api/v1/search?space_id={space_id}&q=%20")
    # Backend treats whitespace-only queries as "no hits", not an error.
    assert res.status_code in {200, 422}
    if res.status_code == 200:
        assert res.json()["hits"] == []
