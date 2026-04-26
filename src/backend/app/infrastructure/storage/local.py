"""Object store backed by the local filesystem.

Layout::

    <root>/<space_id>/<item_id>/<filename>

We keep the original filename on disk so ``ls`` and ``rsync`` stay
human-readable. Traversal is guarded — all paths are resolved against
the configured root and anything outside that root is refused.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from pathlib import Path
from typing import AsyncIterator
from uuid import UUID

from app.application.drive.ports import ObjectStore, StoredObject

logger = logging.getLogger(__name__)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_READ_CHUNK = 1024 * 64


def _safe_filename(name: str) -> str:
    cleaned = _SAFE_NAME_RE.sub("_", name.strip()) or "file"
    return cleaned[:200]


class LocalFilesystemObjectStore(ObjectStore):
    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, storage_key: str) -> Path:
        candidate = (self._root / storage_key).resolve()
        # Traversal guard — ``resolve`` collapses ``..`` so if the result
        # escapes the root, reject the request.
        if self._root not in candidate.parents and candidate != self._root:
            raise ValueError(f"Rejected out-of-root storage key: {storage_key!r}")
        return candidate

    async def put(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        data: bytes,
        mime_type: str,
        filename: str,
    ) -> StoredObject:
        safe = _safe_filename(filename)
        storage_key = f"{space_id}/{item_id}/{safe}"
        path = self._path_for(storage_key)

        def _write() -> str:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        checksum = await asyncio.to_thread(_write)
        return StoredObject(
            storage_key=storage_key,
            size_bytes=len(data),
            checksum_sha256=checksum,
            mime_type=mime_type,
        )

    async def stream(self, storage_key: str) -> AsyncIterator[bytes]:
        path = self._path_for(storage_key)
        if not path.exists():
            raise FileNotFoundError(storage_key)

        async def _iter() -> AsyncIterator[bytes]:
            loop = asyncio.get_running_loop()
            with path.open("rb") as f:
                while True:
                    chunk = await loop.run_in_executor(None, f.read, _READ_CHUNK)
                    if not chunk:
                        return
                    yield chunk

        return _iter()

    async def get_bytes(self, storage_key: str) -> bytes:
        path = self._path_for(storage_key)
        return await asyncio.to_thread(path.read_bytes)

    async def delete(self, storage_key: str) -> None:
        path = self._path_for(storage_key)

        def _rm() -> None:
            try:
                if path.exists():
                    path.unlink()
                # Clean empty parents so stray ids don't litter the dir.
                for parent in (path.parent, path.parent.parent):
                    if parent == self._root:
                        break
                    try:
                        parent.rmdir()
                    except OSError:
                        break
            except OSError:
                logger.warning("storage.local.delete.failed", extra={"key": storage_key})

        await asyncio.to_thread(_rm)

    async def presign_upload_url(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        filename: str,
        mime_type: str,
        expires_in_seconds: int = 900,
    ) -> str | None:
        # Local adapter can't presign — callers must use the API's
        # ``POST /api/v1/drive/{id}/upload`` endpoint.
        return None
