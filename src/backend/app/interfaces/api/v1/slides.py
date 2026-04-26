from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field

from app.application.slides.dto import SlideDeckDTO, SlideDTO
from app.application.slides.use_cases import (
    AddSlide,
    AddSlideCommand,
    CreateDeck,
    CreateDeckCommand,
    DeleteDeck,
    GetDeck,
    ListDecks,
    RemoveSlide,
    RemoveSlideCommand,
    UpdateDeck,
    UpdateDeckCommand,
    UpdateSlide,
    UpdateSlideCommand,
)
from app.interfaces.api.dependencies import (
    get_add_slide,
    get_create_deck,
    get_deck,
    get_delete_deck,
    get_list_decks,
    get_remove_slide,
    get_update_deck,
    get_update_slide,
)
from app.interfaces.api.etag import attach_etag

router = APIRouter(prefix="/decks", tags=["slides"])


class SlideResponse(BaseModel):
    id: UUID
    title: str
    body: str
    background: str
    order: int

    @classmethod
    def from_dto(cls, dto: SlideDTO) -> "SlideResponse":
        return cls(**dto.__dict__)


class DeckResponse(BaseModel):
    id: UUID
    space_id: UUID
    title: str
    slides: list[SlideResponse]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: SlideDeckDTO) -> "DeckResponse":
        return cls(
            id=dto.id,
            space_id=dto.space_id,
            title=dto.title,
            slides=[SlideResponse.from_dto(s) for s in dto.slides],
            created_at=dto.created_at,
            updated_at=dto.updated_at,
        )


class CreateDeckRequest(BaseModel):
    space_id: UUID
    title: str = Field(min_length=1, max_length=200)
    id: UUID | None = None


class UpdateDeckRequest(BaseModel):
    title: str | None = None


class AddSlideRequest(BaseModel):
    title: str = "New slide"
    body: str = ""
    background: str = "#ffffff"
    id: UUID | None = None


class UpdateSlideRequest(BaseModel):
    title: str | None = None
    body: str | None = None
    background: str | None = None


@router.get("", response_model=list[DeckResponse])
async def list_decks(
    space_id: UUID,
    uc: ListDecks = Depends(get_list_decks),
) -> list[DeckResponse]:
    return [DeckResponse.from_dto(d) for d in await uc.execute(space_id)]


@router.post("", response_model=DeckResponse, status_code=status.HTTP_201_CREATED)
async def create_deck(
    request: CreateDeckRequest,
    response: Response,
    uc: CreateDeck = Depends(get_create_deck),
) -> DeckResponse:
    dto = await uc.execute(CreateDeckCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)


@router.get("/{deck_id}", response_model=DeckResponse)
async def get_deck_by_id(
    deck_id: UUID,
    response: Response,
    uc: GetDeck = Depends(get_deck),
) -> DeckResponse:
    dto = await uc.execute(deck_id)
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)


@router.patch("/{deck_id}", response_model=DeckResponse)
async def update_deck(
    deck_id: UUID,
    request: UpdateDeckRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateDeck = Depends(get_update_deck),
) -> DeckResponse:
    dto = await uc.execute(
        UpdateDeckCommand(deck_id=deck_id, if_match=if_match, **request.model_dump())
    )
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)


@router.delete("/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deck(deck_id: UUID, uc: DeleteDeck = Depends(get_delete_deck)) -> None:
    await uc.execute(deck_id)


@router.post("/{deck_id}/slides", response_model=DeckResponse)
async def add_slide(
    deck_id: UUID,
    request: AddSlideRequest,
    response: Response,
    uc: AddSlide = Depends(get_add_slide),
) -> DeckResponse:
    dto = await uc.execute(AddSlideCommand(deck_id=deck_id, **request.model_dump()))
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)


@router.patch("/{deck_id}/slides/{slide_id}", response_model=DeckResponse)
async def update_slide(
    deck_id: UUID,
    slide_id: UUID,
    request: UpdateSlideRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateSlide = Depends(get_update_slide),
) -> DeckResponse:
    dto = await uc.execute(
        UpdateSlideCommand(
            deck_id=deck_id,
            slide_id=slide_id,
            if_match=if_match,
            **request.model_dump(exclude_none=True),
        )
    )
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)


@router.delete("/{deck_id}/slides/{slide_id}", response_model=DeckResponse)
async def remove_slide(
    deck_id: UUID,
    slide_id: UUID,
    response: Response,
    uc: RemoveSlide = Depends(get_remove_slide),
) -> DeckResponse:
    dto = await uc.execute(RemoveSlideCommand(deck_id=deck_id, slide_id=slide_id))
    attach_etag(response, dto.updated_at)
    return DeckResponse.from_dto(dto)
