from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID

from app.domain.drive.errors import DriveItemIsNotFileError, InvalidDriveNameError

MAX_NAME_LENGTH = 160


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DriveKind(str, Enum):
    FOLDER = "folder"
    FILE = "file"


@dataclass
class DriveItem:
    id: UUID
    space_id: UUID
    kind: DriveKind
    name: str
    parent_id: UUID | None = None
    content: str = ""
    mime_type: str = "text/plain"
    # Populated when the file's bytes live in an ``ObjectStore`` instead
    # of the inline ``content`` column. The two are mutually exclusive:
    # ``storage_key`` takes precedence whenever it is set.
    storage_key: str | None = None
    size_bytes: int = 0
    checksum_sha256: str | None = None
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def _validate_name(self, name: str) -> str:
        cleaned = name.strip()
        if not cleaned:
            raise InvalidDriveNameError("Drive item name cannot be empty.")
        if len(cleaned) > MAX_NAME_LENGTH:
            raise InvalidDriveNameError(
                f"Name must be at most {MAX_NAME_LENGTH} characters.",
                details={"max_length": MAX_NAME_LENGTH},
            )
        return cleaned

    def rename(self, name: str) -> None:
        self.name = self._validate_name(name)
        self.updated_at = _utcnow()

    def move(self, parent_id: UUID | None) -> None:
        self.parent_id = parent_id
        self.updated_at = _utcnow()

    def write(self, *, content: str, mime_type: str | None = None) -> None:
        if self.kind is not DriveKind.FILE:
            raise DriveItemIsNotFileError("Only files can have content written to them.")
        self.content = content
        self.storage_key = None
        self.size_bytes = len(content.encode("utf-8"))
        self.checksum_sha256 = None
        if mime_type is not None:
            self.mime_type = mime_type
        self.updated_at = _utcnow()

    def attach_object(
        self,
        *,
        storage_key: str,
        size_bytes: int,
        checksum_sha256: str,
        mime_type: str,
    ) -> None:
        """Point this file at a blob in the object store.

        Clears the legacy inline ``content`` so the two sources of truth
        can't disagree.
        """
        if self.kind is not DriveKind.FILE:
            raise DriveItemIsNotFileError("Only files can be backed by object storage.")
        self.storage_key = storage_key
        self.size_bytes = size_bytes
        self.checksum_sha256 = checksum_sha256
        self.mime_type = mime_type
        self.content = ""
        self.updated_at = _utcnow()

    @property
    def is_folder(self) -> bool:
        return self.kind is DriveKind.FOLDER

    @property
    def is_binary(self) -> bool:
        return self.storage_key is not None

    @property
    def size(self) -> int:
        if self.kind is not DriveKind.FILE:
            return 0
        if self.storage_key is not None:
            return self.size_bytes
        return len(self.content.encode("utf-8"))

    @classmethod
    def new_folder(cls, *, id: UUID, space_id: UUID, name: str, parent_id: UUID | None = None) -> "DriveItem":
        item = cls(id=id, space_id=space_id, kind=DriveKind.FOLDER, name="tmp", parent_id=parent_id)
        item.rename(name)
        return item

    @classmethod
    def new_file(
        cls,
        *,
        id: UUID,
        space_id: UUID,
        name: str,
        parent_id: UUID | None = None,
        content: str = "",
        mime_type: str = "text/plain",
    ) -> "DriveItem":
        item = cls(
            id=id,
            space_id=space_id,
            kind=DriveKind.FILE,
            name="tmp",
            parent_id=parent_id,
            content=content,
            mime_type=mime_type,
        )
        item.rename(name)
        return item
