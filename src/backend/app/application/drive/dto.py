from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.drive.entities import DriveItem


@dataclass(frozen=True)
class DriveItemDTO:
    id: UUID
    space_id: UUID
    parent_id: UUID | None
    kind: str
    name: str
    mime_type: str
    size: int
    created_at: datetime
    updated_at: datetime
    content: str | None = None
    storage_backed: bool = False
    checksum_sha256: str | None = None

    @classmethod
    def from_entity(cls, item: DriveItem, *, include_content: bool = False) -> "DriveItemDTO":
        return cls(
            id=item.id,
            space_id=item.space_id,
            parent_id=item.parent_id,
            kind=item.kind.value,
            name=item.name,
            mime_type=item.mime_type,
            size=item.size,
            created_at=item.created_at,
            updated_at=item.updated_at,
            # Never surface inline content for binary-backed files —
            # callers must hit the download endpoint for that.
            content=(
                item.content
                if include_content and not item.is_folder and not item.is_binary
                else None
            ),
            storage_backed=item.is_binary,
            checksum_sha256=item.checksum_sha256,
        )
