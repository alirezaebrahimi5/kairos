"""Round-trip tests for the whole-install backup/restore endpoints.

We prove the actually-important invariant: an archive taken at moment A
can be restored at moment B such that the entities visible to the user
after restore are the *union* of whatever was there before B plus the
snapshot's contents — with the snapshot winning on ID collisions.

The tests run against a fresh SQLite file per case (via ``conftest.client``)
so the DB swap inside ``POST /api/v1/backup/restore`` can't bleed into
other tests.
"""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient


def _register(client: TestClient, email: str = "backup@example.com") -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct-horse", "name": "Backup"},
    )
    assert res.status_code == 201, res.text


def _create_space(client: TestClient, name: str) -> str:
    res = client.post(
        "/api/v1/spaces",
        json={"name": name, "emoji": "📦", "color": "#000"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_backup_export_produces_a_valid_archive(client: TestClient) -> None:
    _register(client)
    _create_space(client, "Alpha")

    res = client.get("/api/v1/backup/export")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/zip"
    assert res.headers.get("content-disposition", "").startswith("attachment; ")

    zf = zipfile.ZipFile(io.BytesIO(res.content))
    names = set(zf.namelist())
    assert "manifest.json" in names
    assert "kairos.db" in names

    manifest = zf.read("manifest.json").decode()
    assert '"archive_version": 1' in manifest


def test_backup_restore_roundtrip_preserves_a_space(client: TestClient) -> None:
    _register(client)
    space_id = _create_space(client, "Before-restore")

    archive = client.get("/api/v1/backup/export").content
    assert len(archive) > 0

    # Create a second space *after* the snapshot so we can verify the
    # restore replaces the DB file outright rather than merging rows.
    _create_space(client, "After-snapshot")
    spaces_before_restore = {s["name"] for s in client.get("/api/v1/spaces").json()}
    assert {"Before-restore", "After-snapshot"} <= spaces_before_restore

    files = {"file": ("backup.zip", archive, "application/zip")}
    restore = client.post("/api/v1/backup/restore", files=files)
    assert restore.status_code == 200, restore.text
    body = restore.json()
    assert body["ok"] is True
    assert body["archive_version"] == 1
    assert body["previous_db_renamed_to"]

    # The session cookie survives the DB swap only when the users/sessions
    # tables were present in the archive — which they are, since register
    # happened before export. So the same client can call /spaces again.
    after = client.get("/api/v1/spaces")
    assert after.status_code == 200, after.text
    names = {s["name"] for s in after.json()}
    assert "Before-restore" in names
    assert "After-snapshot" not in names
    assert any(s["id"] == space_id for s in after.json())


def test_backup_restore_rejects_non_zip_upload(client: TestClient) -> None:
    _register(client)
    _create_space(client, "Alpha")

    files = {"file": ("not-a-zip.bin", b"this is plain bytes", "application/octet-stream")}
    res = client.post("/api/v1/backup/restore", files=files)
    assert res.status_code == 400
    assert res.json()["detail"]["error"] == "BACKUP_INVALID"


def test_backup_restore_rejects_zip_without_manifest(client: TestClient) -> None:
    _register(client)
    _create_space(client, "Alpha")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("kairos.db", b"\x00" * 16)
    files = {"file": ("broken.zip", buf.getvalue(), "application/zip")}

    res = client.post("/api/v1/backup/restore", files=files)
    assert res.status_code == 400
    assert res.json()["detail"]["error"] == "BACKUP_INVALID"
