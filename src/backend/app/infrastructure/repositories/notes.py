from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.notes.ports import NoteRepository
from app.domain.notes.entities import Note
from app.infrastructure.db.models import NoteRow
from app.infrastructure.search import SearchIndex


class SqlAlchemyNoteRepository(NoteRepository):
    KIND = "note"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    @staticmethod
    def _to_domain(row: NoteRow) -> Note:
        return Note(
            id=row.id,
            space_id=row.space_id,
            title=row.title,
            body=row.body,
            tags=list(row.tags or []),
            pinned=row.pinned,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, note: Note) -> None:
        self._session.add(
            NoteRow(
                id=note.id,
                space_id=note.space_id,
                title=note.title,
                body=note.body,
                tags=list(note.tags),
                pinned=note.pinned,
                created_at=note.created_at,
                updated_at=note.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=note.id,
                space_id=note.space_id,
                title=note.title,
                body=note.body,
                tags=note.tags,
            )

    async def get(self, note_id: UUID) -> Note | None:
        row = await self._session.get(NoteRow, note_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(
        self,
        space_id: UUID,
        *,
        search: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Note], int]:
        base_stmt = select(NoteRow).where(NoteRow.space_id == space_id)
        if search:
            pattern = f"%{search.lower()}%"
            base_stmt = base_stmt.where(
                or_(func.lower(NoteRow.title).like(pattern), func.lower(NoteRow.body).like(pattern))
            )
        total_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = await self._session.scalar(total_stmt) or 0
        rows = (
            await self._session.scalars(
                base_stmt.order_by(NoteRow.pinned.desc(), NoteRow.updated_at.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        notes = [self._to_domain(r) for r in rows]
        if tag:
            tag_lower = tag.lower()
            notes = [n for n in notes if tag_lower in n.tags]
        return notes, int(total)

    async def update(self, note: Note) -> None:
        row = await self._session.get(NoteRow, note.id)
        if row is None:
            return
        row.title = note.title
        row.body = note.body
        row.tags = list(note.tags)
        row.pinned = note.pinned
        row.updated_at = note.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=note.id,
                space_id=note.space_id,
                title=note.title,
                body=note.body,
                tags=note.tags,
            )

    async def delete(self, note_id: UUID) -> None:
        row = await self._session.get(NoteRow, note_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=note_id)
