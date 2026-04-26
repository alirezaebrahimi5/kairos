from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.calendar.entities import CalendarEvent


@dataclass(frozen=True)
class EventDTO:
    id: UUID
    space_id: UUID
    title: str
    description: str
    location: str
    starts_at: datetime
    ends_at: datetime
    color: str
    all_day: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, event: CalendarEvent) -> "EventDTO":
        return cls(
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
