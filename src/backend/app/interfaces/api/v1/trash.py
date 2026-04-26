"""Trash endpoints — list, restore, permanently purge, empty trash.

Every ``DELETE`` across the Kairos API now soft-deletes (moves to
trash) instead of hard-deleting. This router is how the UI surfaces
the trash: users can inspect what's in it, restore entries, or purge
things for good.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.application.trash.dto import TrashedItemDTO
from app.application.trash.use_cases import (
    EmptyTrash,
    EmptyTrashCommand,
    ListTrash,
    ListTrashQuery,
    PurgeTrashItem,
    RestoreTrashItem,
)
from app.interfaces.api.dependencies import (
    get_empty_trash,
    get_list_trash,
    get_purge_trash_item,
    get_restore_trash_item,
)

router = APIRouter(prefix="/trash", tags=["trash"])


class TrashedItemResponse(BaseModel):
    id: UUID
    space_id: UUID
    kind: str
    entity_id: UUID
    title: str
    deleted_at: datetime
    payload: dict[str, Any]

    @classmethod
    def from_dto(cls, dto: TrashedItemDTO) -> "TrashedItemResponse":
        return cls(
            id=dto.id,
            space_id=dto.space_id,
            kind=dto.kind,
            entity_id=dto.entity_id,
            title=dto.title,
            deleted_at=dto.deleted_at,
            payload=dict(dto.payload),
        )


class EmptyTrashResponse(BaseModel):
    purged: int


@router.get("", response_model=list[TrashedItemResponse])
async def list_trash(
    space_id: UUID = Query(...),
    uc: ListTrash = Depends(get_list_trash),
) -> list[TrashedItemResponse]:
    items = await uc.execute(ListTrashQuery(space_id=space_id))
    return [TrashedItemResponse.from_dto(i) for i in items]


@router.post("/{trash_id}/restore", response_model=TrashedItemResponse)
async def restore_trash_item(
    trash_id: UUID,
    uc: RestoreTrashItem = Depends(get_restore_trash_item),
) -> TrashedItemResponse:
    dto = await uc.execute(trash_id)
    return TrashedItemResponse.from_dto(dto)


@router.delete("/{trash_id}", status_code=status.HTTP_204_NO_CONTENT)
async def purge_trash_item(
    trash_id: UUID,
    uc: PurgeTrashItem = Depends(get_purge_trash_item),
) -> None:
    await uc.execute(trash_id)


@router.delete("", response_model=EmptyTrashResponse)
async def empty_trash(
    space_id: UUID = Query(...),
    uc: EmptyTrash = Depends(get_empty_trash),
) -> EmptyTrashResponse:
    purged = await uc.execute(EmptyTrashCommand(space_id=space_id))
    return EmptyTrashResponse(purged=purged)
