from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.notes.entities import Note


class NoteRepository(Protocol):
    async def add(self, note: Note) -> None: ...
    async def get(self, note_id: UUID) -> Note | None: ...
    async def list_for_space(
        self,
        space_id: UUID,
        *,
        search: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Note], int]: ...
    async def update(self, note: Note) -> None: ...
    async def delete(self, note_id: UUID) -> None: ...
