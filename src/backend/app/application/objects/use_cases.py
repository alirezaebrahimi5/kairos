from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.application.objects.dto import FieldDefDTO, ObjectRecordDTO, ObjectTypeDTO
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.domain.objects.entities import FieldDef, ObjectRecord, ObjectType
from app.domain.objects.errors import (
    ObjectRecordNotFoundError,
    ObjectTypeNotFoundError,
)
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


def _parse_fields(raws: list[dict[str, Any]]) -> list[FieldDef]:
    return [FieldDefDTO.to_entity(r) for r in raws]


# ── Types ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CreateObjectTypeCommand:
    space_id: UUID
    name: str
    emoji: str = "🧩"
    fields: list[dict[str, Any]] = field(default_factory=list)
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateObjectTypeCommand:
    type_id: UUID
    name: str | None = None
    emoji: str | None = None
    fields: list[dict[str, Any]] | None = None
    if_match: str | None = None


class CreateObjectType:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, cmd: CreateObjectTypeCommand) -> ObjectTypeDTO:
        async with self._uow() as uow:
            if await uow.spaces.get(cmd.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            type_id = resolve_id(cmd.id)
            entity = ObjectType(
                id=type_id,
                space_id=cmd.space_id,
                name=cmd.name.strip()[:120] or "Untitled type",
                emoji=cmd.emoji or "🧩",
            )
            entity.set_fields(_parse_fields(cmd.fields))
            await uow.object_types.add(entity)
            await uow.commit()
            return ObjectTypeDTO.from_entity(entity)


class ListObjectTypes:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, space_id: UUID) -> list[ObjectTypeDTO]:
        async with self._uow() as uow:
            types = await uow.object_types.list_for_space(space_id)
            return [ObjectTypeDTO.from_entity(t) for t in types]


class GetObjectType:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, type_id: UUID) -> ObjectTypeDTO:
        async with self._uow() as uow:
            t = await uow.object_types.get(type_id)
            if t is None:
                raise ObjectTypeNotFoundError("Object type was not found.")
            return ObjectTypeDTO.from_entity(t)


class UpdateObjectType:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, cmd: UpdateObjectTypeCommand) -> ObjectTypeDTO:
        async with self._uow() as uow:
            t = await uow.object_types.get(cmd.type_id)
            if t is None:
                raise ObjectTypeNotFoundError("Object type was not found.")
            ensure_unmodified(cmd.if_match, t.updated_at)
            if cmd.name is not None:
                t.rename(cmd.name)
            if cmd.emoji is not None:
                t.emoji = cmd.emoji
            if cmd.fields is not None:
                t.set_fields(_parse_fields(cmd.fields))
            await uow.object_types.update(t)
            await uow.commit()
            return ObjectTypeDTO.from_entity(t)


class DeleteObjectType:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, type_id: UUID) -> None:
        async with self._uow() as uow:
            if await uow.object_types.get(type_id) is None:
                raise ObjectTypeNotFoundError("Object type was not found.")
            await uow.object_types.delete(type_id)
            await uow.commit()


# ── Records ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CreateObjectRecordCommand:
    type_id: UUID
    title: str
    properties: dict[str, Any] = field(default_factory=dict)
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateObjectRecordCommand:
    record_id: UUID
    title: str | None = None
    properties: dict[str, Any] | None = None
    if_match: str | None = None


class CreateObjectRecord:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, cmd: CreateObjectRecordCommand) -> ObjectRecordDTO:
        async with self._uow() as uow:
            type_ = await uow.object_types.get(cmd.type_id)
            if type_ is None:
                raise ObjectTypeNotFoundError("Object type was not found.")
            record_id = resolve_id(cmd.id)
            entity = ObjectRecord(
                id=record_id,
                space_id=type_.space_id,
                type_id=type_.id,
                title=cmd.title.strip()[:200] or "Untitled",
            )
            # Validate payload against the schema before persisting.
            entity.update(properties=cmd.properties or {}, schema=type_.fields)
            await uow.object_records.add(entity)
            await uow.commit()
            return ObjectRecordDTO.from_entity(entity)


class ListObjectRecords:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(
        self,
        type_id: UUID,
        *,
        limit: int = 200,
        offset: int = 0,
    ) -> list[ObjectRecordDTO]:
        async with self._uow() as uow:
            records = await uow.object_records.list_for_type(
                type_id, limit=limit, offset=offset
            )
            return [ObjectRecordDTO.from_entity(r) for r in records]


class UpdateObjectRecord:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, cmd: UpdateObjectRecordCommand) -> ObjectRecordDTO:
        async with self._uow() as uow:
            record = await uow.object_records.get(cmd.record_id)
            if record is None:
                raise ObjectRecordNotFoundError("Object record was not found.")
            type_ = await uow.object_types.get(record.type_id)
            ensure_unmodified(cmd.if_match, record.updated_at)
            record.update(
                title=cmd.title,
                properties=cmd.properties,
                schema=type_.fields if type_ else None,
            )
            await uow.object_records.update(record)
            await uow.commit()
            return ObjectRecordDTO.from_entity(record)


class DeleteObjectRecord:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, record_id: UUID) -> None:
        async with self._uow() as uow:
            if await uow.object_records.get(record_id) is None:
                raise ObjectRecordNotFoundError("Object record was not found.")
            await uow.object_records.delete(record_id)
            await uow.commit()
