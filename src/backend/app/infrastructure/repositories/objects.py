from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.objects.dto import FieldDefDTO
from app.application.objects.ports import (
    ObjectRecordRepository,
    ObjectTypeRepository,
)
from app.domain.objects.entities import FieldDef, ObjectRecord, ObjectType
from app.infrastructure.db.models import ObjectRecordRow, ObjectTypeRow


def _serialize_fields(fields: list[FieldDef]) -> list[dict[str, Any]]:
    return [FieldDefDTO.from_entity(f).__dict__ for f in fields]


def _deserialize_fields(raws: list[dict[str, Any]]) -> list[FieldDef]:
    return [FieldDefDTO.to_entity(r) for r in raws]


class SqlAlchemyObjectTypeRepository(ObjectTypeRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: ObjectTypeRow) -> ObjectType:
        return ObjectType(
            id=row.id,
            space_id=row.space_id,
            name=row.name,
            emoji=row.emoji,
            fields=_deserialize_fields(row.fields or []),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, t: ObjectType) -> None:
        self._session.add(
            ObjectTypeRow(
                id=t.id,
                space_id=t.space_id,
                name=t.name,
                emoji=t.emoji,
                fields=_serialize_fields(t.fields),
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )

    async def get(self, type_id: UUID) -> ObjectType | None:
        row = await self._session.get(ObjectTypeRow, type_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(self, space_id: UUID) -> list[ObjectType]:
        rows = (
            await self._session.scalars(
                select(ObjectTypeRow)
                .where(ObjectTypeRow.space_id == space_id)
                .order_by(ObjectTypeRow.created_at)
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, t: ObjectType) -> None:
        row = await self._session.get(ObjectTypeRow, t.id)
        if row is None:
            return
        row.name = t.name
        row.emoji = t.emoji
        row.fields = _serialize_fields(t.fields)
        row.updated_at = t.updated_at

    async def delete(self, type_id: UUID) -> None:
        row = await self._session.get(ObjectTypeRow, type_id)
        if row is not None:
            await self._session.delete(row)


class SqlAlchemyObjectRecordRepository(ObjectRecordRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: ObjectRecordRow) -> ObjectRecord:
        return ObjectRecord(
            id=row.id,
            space_id=row.space_id,
            type_id=row.type_id,
            title=row.title,
            properties=dict(row.properties or {}),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, r: ObjectRecord) -> None:
        self._session.add(
            ObjectRecordRow(
                id=r.id,
                space_id=r.space_id,
                type_id=r.type_id,
                title=r.title,
                properties=dict(r.properties),
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
        )

    async def get(self, record_id: UUID) -> ObjectRecord | None:
        row = await self._session.get(ObjectRecordRow, record_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_type(
        self,
        type_id: UUID,
        *,
        limit: int = 200,
        offset: int = 0,
    ) -> list[ObjectRecord]:
        rows = (
            await self._session.scalars(
                select(ObjectRecordRow)
                .where(ObjectRecordRow.type_id == type_id)
                .order_by(ObjectRecordRow.updated_at.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, r: ObjectRecord) -> None:
        row = await self._session.get(ObjectRecordRow, r.id)
        if row is None:
            return
        row.title = r.title
        row.properties = dict(r.properties)
        row.updated_at = r.updated_at

    async def delete(self, record_id: UUID) -> None:
        row = await self._session.get(ObjectRecordRow, record_id)
        if row is not None:
            await self._session.delete(row)
