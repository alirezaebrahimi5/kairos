from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field

from app.application.sheets.dto import SheetDTO
from app.application.sheets.use_cases import (
    CreateSheet,
    CreateSheetCommand,
    DeleteSheet,
    GetSheet,
    ListSheets,
    UpdateSheet,
    UpdateSheetCommand,
)
from app.interfaces.api.dependencies import (
    get_create_sheet,
    get_delete_sheet,
    get_list_sheets,
    get_sheet,
    get_update_sheet,
)
from app.interfaces.api.etag import attach_etag

router = APIRouter(prefix="/sheets", tags=["sheets"])


class SheetResponse(BaseModel):
    id: UUID
    space_id: UUID
    title: str
    rows: int
    cols: int
    cells: dict[str, str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: SheetDTO) -> "SheetResponse":
        return cls(**dto.__dict__)


class CreateSheetRequest(BaseModel):
    space_id: UUID
    title: str = Field(min_length=1, max_length=200)
    rows: int = Field(default=12, ge=1, le=1000)
    cols: int = Field(default=6, ge=1, le=100)
    id: UUID | None = None


class UpdateSheetRequest(BaseModel):
    title: str | None = None
    rows: int | None = Field(default=None, ge=1, le=1000)
    cols: int | None = Field(default=None, ge=1, le=100)
    cells: dict[str, str] | None = None


@router.get("", response_model=list[SheetResponse])
async def list_sheets(
    space_id: UUID,
    uc: ListSheets = Depends(get_list_sheets),
) -> list[SheetResponse]:
    return [SheetResponse.from_dto(s) for s in await uc.execute(space_id)]


@router.post("", response_model=SheetResponse, status_code=status.HTTP_201_CREATED)
async def create_sheet(
    request: CreateSheetRequest,
    response: Response,
    uc: CreateSheet = Depends(get_create_sheet),
) -> SheetResponse:
    dto = await uc.execute(CreateSheetCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return SheetResponse.from_dto(dto)


@router.get("/{sheet_id}", response_model=SheetResponse)
async def get_sheet_by_id(
    sheet_id: UUID,
    response: Response,
    uc: GetSheet = Depends(get_sheet),
) -> SheetResponse:
    dto = await uc.execute(sheet_id)
    attach_etag(response, dto.updated_at)
    return SheetResponse.from_dto(dto)


@router.patch("/{sheet_id}", response_model=SheetResponse)
async def update_sheet(
    sheet_id: UUID,
    request: UpdateSheetRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateSheet = Depends(get_update_sheet),
) -> SheetResponse:
    payload = request.model_dump(exclude_none=True)
    dto = await uc.execute(
        UpdateSheetCommand(sheet_id=sheet_id, if_match=if_match, **payload)
    )
    attach_etag(response, dto.updated_at)
    return SheetResponse.from_dto(dto)


@router.delete("/{sheet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sheet(sheet_id: UUID, uc: DeleteSheet = Depends(get_delete_sheet)) -> None:
    await uc.execute(sheet_id)
