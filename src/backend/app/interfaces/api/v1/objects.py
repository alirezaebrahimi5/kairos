"""Objects + Records — Anytype-style typed documents (v1).

Endpoints follow the same patterns as the rest of the v1 surface:

* ``GET    /api/v1/objects/types?space_id=...``
* ``POST   /api/v1/objects/types``
* ``PATCH  /api/v1/objects/types/{type_id}``
* ``DELETE /api/v1/objects/types/{type_id}``
* ``GET    /api/v1/objects/types/{type_id}/records``
* ``POST   /api/v1/objects/types/{type_id}/records``
* ``PATCH  /api/v1/objects/records/{record_id}``
* ``DELETE /api/v1/objects/records/{record_id}``

Intentionally light. Queries, views, and inline relations are follow-on
work — see ``docs/objects.md`` for the design direction.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field

from app.application.objects.dto import ObjectRecordDTO, ObjectTypeDTO
from app.application.objects.use_cases import (
    CreateObjectRecord,
    CreateObjectRecordCommand,
    CreateObjectType,
    CreateObjectTypeCommand,
    DeleteObjectRecord,
    DeleteObjectType,
    GetObjectType,
    ListObjectRecords,
    ListObjectTypes,
    UpdateObjectRecord,
    UpdateObjectRecordCommand,
    UpdateObjectType,
    UpdateObjectTypeCommand,
)
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory
from app.interfaces.api.etag import attach_etag

router = APIRouter(prefix="/objects", tags=["objects"])


# ── Schemas ─────────────────────────────────────────────────────────


class FieldDefRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: str = Field(default="text")
    label: str = ""
    options: list[str] = Field(default_factory=list)
    relation_type_id: UUID | None = None
    required: bool = False


class ObjectTypeResponse(BaseModel):
    id: UUID
    space_id: UUID
    name: str
    emoji: str
    fields: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: ObjectTypeDTO) -> "ObjectTypeResponse":
        return cls(
            id=dto.id,
            space_id=dto.space_id,
            name=dto.name,
            emoji=dto.emoji,
            fields=[asdict(f) for f in dto.fields],
            created_at=dto.created_at,
            updated_at=dto.updated_at,
        )


class ObjectRecordResponse(BaseModel):
    id: UUID
    space_id: UUID
    type_id: UUID
    title: str
    properties: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: ObjectRecordDTO) -> "ObjectRecordResponse":
        return cls(
            id=dto.id,
            space_id=dto.space_id,
            type_id=dto.type_id,
            title=dto.title,
            properties=dict(dto.properties),
            created_at=dto.created_at,
            updated_at=dto.updated_at,
        )


class CreateTypeRequest(BaseModel):
    space_id: UUID
    name: str = Field(min_length=1, max_length=120)
    emoji: str = "🧩"
    fields: list[FieldDefRequest] = Field(default_factory=list)
    id: UUID | None = None


class UpdateTypeRequest(BaseModel):
    name: str | None = None
    emoji: str | None = None
    fields: list[FieldDefRequest] | None = None


class CreateRecordRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    properties: dict[str, Any] = Field(default_factory=dict)
    id: UUID | None = None


class UpdateRecordRequest(BaseModel):
    title: str | None = None
    properties: dict[str, Any] | None = None


# ── Dependencies ────────────────────────────────────────────────────


def _list_types() -> ListObjectTypes: return ListObjectTypes(sqlalchemy_uow_factory)
def _create_type() -> CreateObjectType: return CreateObjectType(sqlalchemy_uow_factory)
def _get_type() -> GetObjectType: return GetObjectType(sqlalchemy_uow_factory)
def _update_type() -> UpdateObjectType: return UpdateObjectType(sqlalchemy_uow_factory)
def _delete_type() -> DeleteObjectType: return DeleteObjectType(sqlalchemy_uow_factory)
def _list_records() -> ListObjectRecords: return ListObjectRecords(sqlalchemy_uow_factory)
def _create_record() -> CreateObjectRecord: return CreateObjectRecord(sqlalchemy_uow_factory)
def _update_record() -> UpdateObjectRecord: return UpdateObjectRecord(sqlalchemy_uow_factory)
def _delete_record() -> DeleteObjectRecord: return DeleteObjectRecord(sqlalchemy_uow_factory)


# ── Types ───────────────────────────────────────────────────────────


@router.get("/types", response_model=list[ObjectTypeResponse])
async def list_types(
    space_id: UUID,
    uc: ListObjectTypes = Depends(_list_types),
) -> list[ObjectTypeResponse]:
    types = await uc.execute(space_id)
    return [ObjectTypeResponse.from_dto(t) for t in types]


@router.post("/types", response_model=ObjectTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_type(
    body: CreateTypeRequest,
    response: Response,
    uc: CreateObjectType = Depends(_create_type),
) -> ObjectTypeResponse:
    dto = await uc.execute(
        CreateObjectTypeCommand(
            space_id=body.space_id,
            name=body.name,
            emoji=body.emoji,
            fields=[f.model_dump() for f in body.fields],
            id=body.id,
        )
    )
    attach_etag(response, dto.updated_at)
    return ObjectTypeResponse.from_dto(dto)


@router.get("/types/{type_id}", response_model=ObjectTypeResponse)
async def get_type(
    type_id: UUID,
    response: Response,
    uc: GetObjectType = Depends(_get_type),
) -> ObjectTypeResponse:
    dto = await uc.execute(type_id)
    attach_etag(response, dto.updated_at)
    return ObjectTypeResponse.from_dto(dto)


@router.patch("/types/{type_id}", response_model=ObjectTypeResponse)
async def update_type(
    type_id: UUID,
    body: UpdateTypeRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateObjectType = Depends(_update_type),
) -> ObjectTypeResponse:
    dto = await uc.execute(
        UpdateObjectTypeCommand(
            type_id=type_id,
            name=body.name,
            emoji=body.emoji,
            fields=(
                [f.model_dump() for f in body.fields] if body.fields is not None else None
            ),
            if_match=if_match,
        )
    )
    attach_etag(response, dto.updated_at)
    return ObjectTypeResponse.from_dto(dto)


@router.delete("/types/{type_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_type(
    type_id: UUID,
    uc: DeleteObjectType = Depends(_delete_type),
) -> None:
    await uc.execute(type_id)


# ── Records ─────────────────────────────────────────────────────────


@router.get("/types/{type_id}/records", response_model=list[ObjectRecordResponse])
async def list_records(
    type_id: UUID,
    limit: int = 200,
    offset: int = 0,
    uc: ListObjectRecords = Depends(_list_records),
) -> list[ObjectRecordResponse]:
    records = await uc.execute(type_id, limit=limit, offset=offset)
    return [ObjectRecordResponse.from_dto(r) for r in records]


@router.post(
    "/types/{type_id}/records",
    response_model=ObjectRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_record(
    type_id: UUID,
    body: CreateRecordRequest,
    response: Response,
    uc: CreateObjectRecord = Depends(_create_record),
) -> ObjectRecordResponse:
    dto = await uc.execute(
        CreateObjectRecordCommand(
            type_id=type_id,
            title=body.title,
            properties=body.properties,
            id=body.id,
        )
    )
    attach_etag(response, dto.updated_at)
    return ObjectRecordResponse.from_dto(dto)


@router.patch("/records/{record_id}", response_model=ObjectRecordResponse)
async def update_record(
    record_id: UUID,
    body: UpdateRecordRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateObjectRecord = Depends(_update_record),
) -> ObjectRecordResponse:
    dto = await uc.execute(
        UpdateObjectRecordCommand(
            record_id=record_id,
            title=body.title,
            properties=body.properties,
            if_match=if_match,
        )
    )
    attach_etag(response, dto.updated_at)
    return ObjectRecordResponse.from_dto(dto)


@router.delete("/records/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_record(
    record_id: UUID,
    uc: DeleteObjectRecord = Depends(_delete_record),
) -> None:
    await uc.execute(record_id)
