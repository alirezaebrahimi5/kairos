from __future__ import annotations

from dataclasses import dataclass
from typing import AsyncIterator, Protocol
from uuid import UUID

from app.domain.drive.entities import DriveItem


class DriveRepository(Protocol):
    async def add(self, item: DriveItem) -> None: ...
    async def get(self, item_id: UUID) -> DriveItem | None: ...
    async def list_children(
        self,
        space_id: UUID,
        parent_id: UUID | None,
    ) -> list[DriveItem]: ...
    async def list_for_space(self, space_id: UUID) -> list[DriveItem]: ...
    async def update(self, item: DriveItem) -> None: ...
    async def delete_tree(self, item_id: UUID) -> None: ...


@dataclass(frozen=True)
class StoredObject:
    """Opaque handle for a blob persisted by an ``ObjectStore``.

    ``storage_key`` is what the repository writes to the DB; everything
    else is metadata we surface on the wire so the frontend can render a
    file list without re-downloading every blob.
    """

    storage_key: str
    size_bytes: int
    checksum_sha256: str
    mime_type: str


class ObjectStore(Protocol):
    """Port for persisting Drive file bytes outside the relational DB.

    Adapters:

    * ``LocalFilesystemObjectStore`` — writes to a configurable root on
      the host filesystem; default for dev and single-node self-hosting.
    * ``S3ObjectStore`` — streams to any S3-compatible endpoint (AWS,
      MinIO, R2, Wasabi) using ``boto3``.

    Both implementations are addressable by ``(space_id, item_id)`` so
    deletes are idempotent and a cold-storage migration is a direct
    ``copy`` loop.
    """

    async def put(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        data: bytes,
        mime_type: str,
        filename: str,
    ) -> StoredObject: ...

    async def stream(self, storage_key: str) -> AsyncIterator[bytes]: ...

    async def get_bytes(self, storage_key: str) -> bytes: ...

    async def delete(self, storage_key: str) -> None: ...

    async def presign_upload_url(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        filename: str,
        mime_type: str,
        expires_in_seconds: int = 900,
    ) -> str | None:
        """Return a direct-upload URL when the backend supports it.

        ``None`` means the client must POST bytes through the API's own
        upload endpoint instead — which is what the ``LocalFilesystem``
        adapter does, because there's nothing to presign.
        """
