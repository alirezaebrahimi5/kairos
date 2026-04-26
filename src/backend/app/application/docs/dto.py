from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.docs.entities import Doc


@dataclass(frozen=True)
class DocDTO:
    id: UUID
    space_id: UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, doc: Doc) -> "DocDTO":
        return cls(
            id=doc.id,
            space_id=doc.space_id,
            title=doc.title,
            content=doc.content,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )
