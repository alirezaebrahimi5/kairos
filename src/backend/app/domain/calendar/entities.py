from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.calendar.errors import InvalidEventTimeError, InvalidEventTitleError

MAX_TITLE_LENGTH = 160


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


@dataclass
class CalendarEvent:
    id: UUID
    space_id: UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    description: str = ""
    location: str = ""
    color: str = "#1a73e8"
    all_day: bool = False
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def __post_init__(self) -> None:
        self.starts_at = _ensure_aware(self.starts_at)
        self.ends_at = _ensure_aware(self.ends_at)
        self._validate_title(self.title)
        self._validate_range(self.starts_at, self.ends_at)

    @staticmethod
    def _validate_title(title: str) -> None:
        if not title.strip():
            raise InvalidEventTitleError("Event title cannot be empty.")
        if len(title) > MAX_TITLE_LENGTH:
            raise InvalidEventTitleError(
                f"Event title must be at most {MAX_TITLE_LENGTH} characters.",
                details={"max_length": MAX_TITLE_LENGTH},
            )

    @staticmethod
    def _validate_range(starts_at: datetime, ends_at: datetime) -> None:
        if ends_at < starts_at:
            raise InvalidEventTimeError("Event end must be at or after start.")

    def reschedule(self, *, starts_at: datetime, ends_at: datetime) -> None:
        starts_at = _ensure_aware(starts_at)
        ends_at = _ensure_aware(ends_at)
        self._validate_range(starts_at, ends_at)
        self.starts_at = starts_at
        self.ends_at = ends_at
        self.updated_at = _utcnow()

    def edit(
        self,
        *,
        title: str | None = None,
        description: str | None = None,
        location: str | None = None,
        color: str | None = None,
        all_day: bool | None = None,
    ) -> None:
        if title is not None:
            self._validate_title(title)
            self.title = title.strip()
        if description is not None:
            self.description = description
        if location is not None:
            self.location = location
        if color is not None:
            self.color = color
        if all_day is not None:
            self.all_day = all_day
        self.updated_at = _utcnow()
