"""Whole-install backup and restore.

Per-space ``/spaces/{id}/export`` already dumps a single space as JSON.
This module is the big-hammer counterpart: one zip that round-trips an
*entire* Kairos install — SQLite database + every byte in the object
store — so a self-hosted user has a real "download everything / restore
into a fresh machine" path.

**Restore semantics are deliberately destructive.** We replace the live
database with the one from the archive, then reload the async engine so
open sessions pick up the new file. The previous DB is renamed to
``kairos.db.pre-restore-<timestamp>`` so an operator can always roll
back by hand.

Authorisation: only the signed-in user. In ``AUTH_ENABLED=false`` mode
that's the single local user, which is fine for a self-hosted box. When
auth is on, the endpoints still require a valid session and additionally
assert the caller owns at least one space (a cheap "is this a real
admin" sanity check that stops a fresh registered user from nuking
another tenant's data).
"""

from __future__ import annotations

import io
import json
import logging
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select

from app.config import Settings, get_settings
from app.infrastructure.db.models import SpaceRow
from app.infrastructure.db.session import dispose_engine, get_engine
from app.infrastructure.db.startup import create_schema
from app.interfaces.api.security import AuthContext, require_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/backup", tags=["backup"])

_ARCHIVE_VERSION = 1
_DB_MEMBER = "kairos.db"
_STORAGE_PREFIX = "storage/"
_MANIFEST_MEMBER = "manifest.json"


class BackupManifest(BaseModel):
    """Shape of ``manifest.json`` inside every archive.

    Older archives will always be readable by newer code: we key the
    restore path off ``archive_version`` and reject anything ahead of us.
    """

    archive_version: int
    kairos_version: str
    created_at: datetime
    database_file: str
    storage_prefix: str
    notes: str = ""


def _resolve_sqlite_path(settings: Settings) -> Path:
    """Map ``sqlite+aiosqlite:///./kairos.db`` to a real filesystem path.

    Mirrors ``scripts/backup_db._resolve_sqlite_path`` on purpose — we
    keep the logic inline instead of importing the script because the
    script lives outside the ``app`` package and is purely a CLI helper.
    """
    parsed = urlparse(settings.database_url)
    if not parsed.scheme.startswith("sqlite"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "BACKUP_NOT_SUPPORTED",
                "message": (
                    "Whole-DB backup/restore only supports SQLite. For "
                    "Postgres/MySQL use the database's native tools "
                    "(pg_dump, etc.)."
                ),
            },
        )
    path = parsed.path or ""
    if path.startswith("/./"):
        return Path(path[1:]).resolve()
    if path.startswith("/") and not Path(path).is_absolute():
        path = path[1:]
    return Path(path).resolve()


async def _assert_can_manage_backups(ctx: AuthContext, settings: Settings) -> None:
    """Gate: anyone in single-user mode; any space owner in multi-user mode.

    The multi-user check is intentionally loose — this is a self-hosted
    workspace, not a SaaS — and a dedicated ``role`` column would be
    over-engineering for today's data model. When we grow a real RBAC
    story (``ROADMAP.md`` §Auth), replace this with an ``is_admin`` check.
    """
    if not settings.auth_enabled:
        return

    engine = get_engine()
    async with engine.connect() as conn:
        owned = await conn.execute(
            select(func.count()).select_from(SpaceRow).where(SpaceRow.owner_id == ctx.user_id)
        )
        if owned.scalar_one() == 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error": "BACKUP_FORBIDDEN",
                    "message": "Only workspace owners can run backup/restore.",
                },
            )


def _online_sqlite_snapshot(source: Path, destination: Path) -> None:
    """Copy ``source`` to ``destination`` using SQLite's online backup API.

    Safe to run while the main app is writing to the source DB — the
    backup API takes an internal lock and copies page-by-page.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(str(destination))
        try:
            with dst:
                src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def _build_archive(db_snapshot: Path, storage_root: Path | None, manifest: BackupManifest) -> bytes:
    """Bundle a snapshot + optional object-storage tree into a zip blob."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(_MANIFEST_MEMBER, manifest.model_dump_json(indent=2))
        zf.write(db_snapshot, arcname=_DB_MEMBER)

        if storage_root is not None and storage_root.exists():
            for path in storage_root.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(storage_root)
                    zf.write(path, arcname=f"{_STORAGE_PREFIX}{rel.as_posix()}")

    return buf.getvalue()


@router.get(
    "/export",
    summary="Download the full install as a zip",
    response_class=StreamingResponse,
)
async def export_backup(
    settings: Settings = Depends(get_settings),
    ctx: AuthContext = Depends(require_user),
) -> StreamingResponse:
    """Stream a zip containing the live DB + object store.

    The DB copy is taken via SQLite's online backup API so the API stays
    available for writes while the export runs; expect the response body
    to be roughly the size of ``kairos.db`` + the object-store contents.
    """
    await _assert_can_manage_backups(ctx, settings)

    source = _resolve_sqlite_path(settings)
    if not source.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "DB_NOT_FOUND", "message": f"{source}"},
        )

    from app.main import app as fastapi_app  # local import to avoid a boot-time cycle

    storage_root = Path(settings.storage_local_root).resolve()

    with tempfile.TemporaryDirectory(prefix="kairos-backup-") as tmp:
        snapshot = Path(tmp) / "kairos.db"
        _online_sqlite_snapshot(source, snapshot)

        manifest = BackupManifest(
            archive_version=_ARCHIVE_VERSION,
            kairos_version=getattr(fastapi_app, "version", "unknown"),
            created_at=datetime.now(UTC),
            database_file=_DB_MEMBER,
            storage_prefix=_STORAGE_PREFIX,
            notes=(
                "Restore this archive with POST /api/v1/backup/restore. "
                "The old database will be preserved with a .pre-restore-<ts> suffix."
            ),
        )

        blob = _build_archive(
            snapshot,
            storage_root if settings.storage_backend == "local" else None,
            manifest,
        )

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    filename = f"kairos-backup-{stamp}.zip"

    logger.info(
        "backup.export.ok",
        extra={"bytes": len(blob), "filename": filename, "user_id": str(ctx.user_id)},
    )

    return StreamingResponse(
        io.BytesIO(blob),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(blob)),
        },
    )


class RestoreResult(BaseModel):
    ok: bool
    archive_version: int
    restored_at: datetime
    previous_db_renamed_to: str | None
    storage_files_restored: int


def _validate_archive(zf: zipfile.ZipFile) -> BackupManifest:
    if _MANIFEST_MEMBER not in zf.namelist():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "BACKUP_INVALID", "message": "manifest.json missing"},
        )
    if _DB_MEMBER not in zf.namelist():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "BACKUP_INVALID", "message": f"{_DB_MEMBER} missing"},
        )

    try:
        manifest_dict: dict[str, Any] = json.loads(zf.read(_MANIFEST_MEMBER).decode("utf-8"))
        manifest = BackupManifest.model_validate(manifest_dict)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "BACKUP_INVALID",
                "message": f"manifest.json is malformed: {exc}",
            },
        ) from exc

    if manifest.archive_version > _ARCHIVE_VERSION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "BACKUP_VERSION_UNSUPPORTED",
                "message": (
                    f"Archive is v{manifest.archive_version}, this server only "
                    f"understands v{_ARCHIVE_VERSION}."
                ),
            },
        )

    # Traversal guard on every member in the zip.
    for name in zf.namelist():
        normalised = Path(name)
        if normalised.is_absolute() or ".." in normalised.parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "BACKUP_INVALID",
                    "message": f"Refusing to extract unsafe path {name!r}",
                },
            )

    return manifest


@router.post("/restore", response_model=RestoreResult)
async def restore_backup(
    file: UploadFile,
    settings: Settings = Depends(get_settings),
    ctx: AuthContext = Depends(require_user),
) -> RestoreResult:
    """Accept a zip produced by ``/export`` and replace the current install.

    Sequence:

    1. Validate the archive (manifest, version, no traversal).
    2. Dispose the async engine so no open handle blocks the file swap.
    3. Rename the current ``kairos.db`` → ``kairos.db.pre-restore-<ts>``.
    4. Extract the archive's DB to the live path.
    5. Extract the archive's ``storage/`` tree into ``storage_local_root``.
    6. Run Alembic ``upgrade head`` on the restored DB so the schema
       matches this build (the archive may pre-date a later revision).
    """
    await _assert_can_manage_backups(ctx, settings)

    raw = await file.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "BACKUP_EMPTY", "message": "Upload is empty."},
        )

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "BACKUP_INVALID", "message": f"Not a zip archive: {exc}"},
        ) from exc

    manifest = _validate_archive(zf)

    live_db = _resolve_sqlite_path(settings)
    live_db.parent.mkdir(parents=True, exist_ok=True)
    storage_root = Path(settings.storage_local_root).resolve()

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    previous_path: Path | None = None

    await dispose_engine()

    with tempfile.TemporaryDirectory(prefix="kairos-restore-") as tmp_dir:
        staged_db = Path(tmp_dir) / "kairos.db"
        with zf.open(_DB_MEMBER) as src, staged_db.open("wb") as dst:
            shutil.copyfileobj(src, dst)

        # Sanity-check: does the staged file actually open as SQLite?
        try:
            probe = sqlite3.connect(str(staged_db))
            probe.execute("SELECT name FROM sqlite_master LIMIT 1")
            probe.close()
        except sqlite3.DatabaseError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "BACKUP_INVALID",
                    "message": f"Archive database is not a valid SQLite file: {exc}",
                },
            ) from exc

        if live_db.exists():
            previous_path = live_db.with_name(f"{live_db.name}.pre-restore-{stamp}")
            live_db.replace(previous_path)

        shutil.copy2(staged_db, live_db)

        storage_files = 0
        for name in zf.namelist():
            if not name.startswith(_STORAGE_PREFIX) or name.endswith("/"):
                continue
            target = (storage_root / name[len(_STORAGE_PREFIX):]).resolve()
            if storage_root not in target.parents and target != storage_root:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": "BACKUP_INVALID",
                        "message": f"Refusing to extract outside storage root: {name!r}",
                    },
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(name) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            storage_files += 1

    # Run migrations against the restored DB so schema is current even
    # when the archive pre-dates a newer revision.
    await create_schema()

    logger.info(
        "backup.restore.ok",
        extra={
            "user_id": str(ctx.user_id),
            "previous_db": str(previous_path) if previous_path else None,
            "storage_files": storage_files,
        },
    )

    return RestoreResult(
        ok=True,
        archive_version=manifest.archive_version,
        restored_at=datetime.now(UTC),
        previous_db_renamed_to=str(previous_path) if previous_path else None,
        storage_files_restored=storage_files,
    )
