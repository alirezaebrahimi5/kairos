from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.notes.entities import Note


@dataclass(frozen=True)
class NoteDTO:
    id: UUID
    space_id: UUID
    title: str
    body: str
    tags: list[str]
    pinned: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, note: Note) -> "NoteDTO":
        return cls(
            id=note.id,
            space_id=note.space_id,
            title=note.title,
            body=note.body,
            tags=list(note.tags),
            pinned=note.pinned,
            created_at=note.created_at,
            updated_at=note.updated_at,
        )
