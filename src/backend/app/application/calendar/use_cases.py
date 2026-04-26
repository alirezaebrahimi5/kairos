from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.application.calendar.dto import EventDTO
from app.application.shared.pagination import Page, Paginated
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.use_cases import trash_event
from app.domain.calendar.entities import CalendarEvent
from app.domain.calendar.errors import EventNotFoundError
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


@dataclass(frozen=True)
class CreateEventCommand:
    space_id: UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    description: str = ""
    location: str = ""
    color: str = "#1a73e8"
    all_day: bool = False
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateEventCommand:
    event_id: UUID
    title: str | None = None
    description: str | None = None
    location: str | None = None
    color: str | None = None
    all_day: bool | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    if_match: str | None = None


class CreateEvent:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateEventCommand) -> EventDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            event_id = resolve_id(command.id)
            existing = await uow.events.get(event_id)
            if existing is not None:
                return EventDTO.from_entity(existing)
            event = CalendarEvent(
                id=event_id,
                space_id=command.space_id,
                title=command.title,
                description=command.description,
                location=command.location,
                starts_at=command.starts_at,
                ends_at=command.ends_at,
                color=command.color,
                all_day=command.all_day,
            )
            await uow.events.add(event)
            await uow.commit()
            return EventDTO.from_entity(event)


class UpdateEvent:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateEventCommand) -> EventDTO:
        async with self._uow_factory() as uow:
            event = await uow.events.get(command.event_id)
            if event is None:
                raise EventNotFoundError("Event was not found.")
            ensure_unmodified(command.if_match, event.updated_at)
            event.edit(
                title=command.title,
                description=command.description,
                location=command.location,
                color=command.color,
                all_day=command.all_day,
            )
            if command.starts_at is not None or command.ends_at is not None:
                event.reschedule(
                    starts_at=command.starts_at or event.starts_at,
                    ends_at=command.ends_at or event.ends_at,
                )
            await uow.events.update(event)
            await uow.commit()
            return EventDTO.from_entity(event)


class DeleteEvent:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, event_id: UUID) -> None:
        async with self._uow_factory() as uow:
            event = await uow.events.get(event_id)
            if event is None:
                raise EventNotFoundError("Event was not found.")
            await trash_event(uow, event.space_id, event)
            await uow.events.delete(event_id)
            await uow.commit()


class ListEvents:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        *,
        space_id: UUID,
        since: datetime | None = None,
        until: datetime | None = None,
        search: str | None = None,
        page: Page | None = None,
    ) -> Paginated[EventDTO]:
        page = page or Page(limit=100)
        async with self._uow_factory() as uow:
            events, total = await uow.events.list_for_space(
                space_id,
                since=since,
                until=until,
                search=search,
                limit=page.limit,
                offset=page.offset,
            )
            return Paginated(
                items=[EventDTO.from_entity(e) for e in events],
                total=total,
                page=page,
            )


class GetEvent:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, event_id: UUID) -> EventDTO:
        async with self._uow_factory() as uow:
            event = await uow.events.get(event_id)
            if event is None:
                raise EventNotFoundError("Event was not found.")
            return EventDTO.from_entity(event)
