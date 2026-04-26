from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.calendar.entities import CalendarEvent


class EventRepository(Protocol):
    async def add(self, event: CalendarEvent) -> None: ...
    async def get(self, event_id: UUID) -> CalendarEvent | None: ...
    async def list_for_space(
        self,
        space_id: UUID,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[CalendarEvent], int]: ...
    async def update(self, event: CalendarEvent) -> None: ...
    async def delete(self, event_id: UUID) -> None: ...
