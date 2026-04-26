from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field

from app.application.calendar.dto import EventDTO
from app.application.calendar.use_cases import (
    CreateEvent,
    CreateEventCommand,
    DeleteEvent,
    GetEvent,
    ListEvents,
    UpdateEvent,
    UpdateEventCommand,
)
from app.application.shared.pagination import Page
from app.interfaces.api.dependencies import (
    get_create_event,
    get_delete_event,
    get_event,
    get_list_events,
    get_update_event,
)
from app.interfaces.api.etag import attach_etag
from app.interfaces.api.v1.schemas import PaginatedResponse, PaginationMeta

router = APIRouter(prefix="/events", tags=["calendar"])


class EventResponse(BaseModel):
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
    def from_dto(cls, dto: EventDTO) -> "EventResponse":
        return cls(**dto.__dict__)


class CreateEventRequest(BaseModel):
    space_id: UUID
    title: str = Field(min_length=1, max_length=160)
    starts_at: datetime
    ends_at: datetime
    description: str = ""
    location: str = ""
    color: str = "#1a73e8"
    all_day: bool = False
    id: UUID | None = None


class UpdateEventRequest(BaseModel):
    title: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    description: str | None = None
    location: str | None = None
    color: str | None = None
    all_day: bool | None = None


@router.get("", response_model=PaginatedResponse[EventResponse])
async def list_events(
    space_id: UUID,
    since: datetime | None = None,
    until: datetime | None = None,
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    uc: ListEvents = Depends(get_list_events),
) -> PaginatedResponse[EventResponse]:
    page = await uc.execute(
        space_id=space_id,
        since=since,
        until=until,
        search=search,
        page=Page.of(limit, offset),
    )
    return PaginatedResponse[EventResponse](
        items=[EventResponse.from_dto(e) for e in page.items],
        pagination=PaginationMeta(limit=page.page.limit, offset=page.page.offset, total=page.total),
    )


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    request: CreateEventRequest,
    response: Response,
    uc: CreateEvent = Depends(get_create_event),
) -> EventResponse:
    dto = await uc.execute(CreateEventCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return EventResponse.from_dto(dto)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event_by_id(
    event_id: UUID,
    response: Response,
    uc: GetEvent = Depends(get_event),
) -> EventResponse:
    dto = await uc.execute(event_id)
    attach_etag(response, dto.updated_at)
    return EventResponse.from_dto(dto)


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: UUID,
    request: UpdateEventRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateEvent = Depends(get_update_event),
) -> EventResponse:
    dto = await uc.execute(
        UpdateEventCommand(
            event_id=event_id,
            if_match=if_match,
            **request.model_dump(exclude_none=True),
        )
    )
    attach_etag(response, dto.updated_at)
    return EventResponse.from_dto(dto)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(event_id: UUID, uc: DeleteEvent = Depends(get_delete_event)) -> None:
    await uc.execute(event_id)
