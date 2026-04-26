from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.calendar.ports import EventRepository
from app.domain.calendar.entities import CalendarEvent
from app.infrastructure.db.models import EventRow
from app.infrastructure.search import SearchIndex


class SqlAlchemyEventRepository(EventRepository):
    KIND = "event"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    def _index_body(self, event: CalendarEvent) -> str:
        parts = [event.description or "", event.location or ""]
        return " ".join(p for p in parts if p)

    @staticmethod
    def _to_domain(row: EventRow) -> CalendarEvent:
        return CalendarEvent(
            id=row.id,
            space_id=row.space_id,
            title=row.title,
            description=row.description,
            location=row.location,
            starts_at=row.starts_at,
            ends_at=row.ends_at,
            color=row.color,
            all_day=row.all_day,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, event: CalendarEvent) -> None:
        self._session.add(
            EventRow(
                id=event.id,
                space_id=event.space_id,
                title=event.title,
                description=event.description,
                location=event.location,
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                color=event.color,
                all_day=event.all_day,
                created_at=event.created_at,
                updated_at=event.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=event.id,
                space_id=event.space_id,
                title=event.title,
                body=self._index_body(event),
            )

    async def get(self, event_id: UUID) -> CalendarEvent | None:
        row = await self._session.get(EventRow, event_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(
        self,
        space_id: UUID,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[CalendarEvent], int]:
        stmt = select(EventRow).where(EventRow.space_id == space_id)
        if since is not None:
            stmt = stmt.where(EventRow.ends_at >= since)
        if until is not None:
            stmt = stmt.where(EventRow.starts_at <= until)
        if search:
            pattern = f"%{search.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(EventRow.title).like(pattern),
                    func.lower(EventRow.description).like(pattern),
                    func.lower(EventRow.location).like(pattern),
                )
            )
        total = await self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = (
            await self._session.scalars(
                stmt.order_by(EventRow.starts_at).limit(limit).offset(offset)
            )
        ).all()
        return [self._to_domain(r) for r in rows], int(total)

    async def update(self, event: CalendarEvent) -> None:
        row = await self._session.get(EventRow, event.id)
        if row is None:
            return
        row.title = event.title
        row.description = event.description
        row.location = event.location
        row.starts_at = event.starts_at
        row.ends_at = event.ends_at
        row.color = event.color
        row.all_day = event.all_day
        row.updated_at = event.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=event.id,
                space_id=event.space_id,
                title=event.title,
                body=self._index_body(event),
            )

    async def delete(self, event_id: UUID) -> None:
        row = await self._session.get(EventRow, event_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=event_id)
