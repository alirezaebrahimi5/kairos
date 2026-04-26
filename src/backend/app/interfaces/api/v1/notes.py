from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field

from app.application.notes.dto import NoteDTO
from app.application.notes.use_cases import (
    CreateNote,
    CreateNoteCommand,
    DeleteNote,
    GetNote,
    ListNotes,
    UpdateNote,
    UpdateNoteCommand,
)
from app.application.shared.pagination import Page
from app.interfaces.api.dependencies import (
    get_create_note,
    get_delete_note,
    get_list_notes,
    get_note,
    get_update_note,
)
from app.interfaces.api.etag import attach_etag
from app.interfaces.api.v1.schemas import PaginatedResponse, PaginationMeta

router = APIRouter(prefix="/notes", tags=["notes"])


class NoteResponse(BaseModel):
    id: UUID
    space_id: UUID
    title: str
    body: str
    tags: list[str]
    pinned: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: NoteDTO) -> "NoteResponse":
        return cls(**dto.__dict__)


class CreateNoteRequest(BaseModel):
    space_id: UUID
    title: str = Field(min_length=1, max_length=160)
    body: str = ""
    tags: list[str] = Field(default_factory=list)
    id: UUID | None = None


class UpdateNoteRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    body: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None


@router.get("", response_model=PaginatedResponse[NoteResponse])
async def list_notes(
    space_id: UUID,
    search: str | None = None,
    tag: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    uc: ListNotes = Depends(get_list_notes),
) -> PaginatedResponse[NoteResponse]:
    page = await uc.execute(space_id=space_id, search=search, tag=tag, page=Page.of(limit, offset))
    return PaginatedResponse[NoteResponse](
        items=[NoteResponse.from_dto(n) for n in page.items],
        pagination=PaginationMeta(limit=page.page.limit, offset=page.page.offset, total=page.total),
    )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    request: CreateNoteRequest,
    response: Response,
    uc: CreateNote = Depends(get_create_note),
) -> NoteResponse:
    dto = await uc.execute(CreateNoteCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return NoteResponse.from_dto(dto)


@router.get("/{note_id}", response_model=NoteResponse)
async def get_note_by_id(
    note_id: UUID,
    response: Response,
    uc: GetNote = Depends(get_note),
) -> NoteResponse:
    dto = await uc.execute(note_id)
    attach_etag(response, dto.updated_at)
    return NoteResponse.from_dto(dto)


@router.patch("/{note_id}", response_model=NoteResponse)
async def update_note(
    note_id: UUID,
    request: UpdateNoteRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateNote = Depends(get_update_note),
) -> NoteResponse:
    dto = await uc.execute(
        UpdateNoteCommand(
            note_id=note_id,
            if_match=if_match,
            **request.model_dump(exclude_none=True),
        )
    )
    attach_etag(response, dto.updated_at)
    return NoteResponse.from_dto(dto)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(note_id: UUID, uc: DeleteNote = Depends(get_delete_note)) -> None:
    await uc.execute(note_id)
