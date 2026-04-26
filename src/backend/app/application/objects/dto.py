from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.objects.entities import FieldDef, FieldKind, ObjectRecord, ObjectType


@dataclass(frozen=True)
class FieldDefDTO:
    name: str
    kind: str
    label: str
    options: list[str]
    relation_type_id: UUID | None
    required: bool

    @classmethod
    def from_entity(cls, f: FieldDef) -> "FieldDefDTO":
        return cls(
            name=f.name,
            kind=f.kind.value,
            label=f.label,
            options=list(f.options),
            relation_type_id=f.relation_type_id,
            required=f.required,
        )

    @classmethod
    def to_entity(cls, raw: dict[str, Any]) -> FieldDef:
        relation_raw = raw.get("relation_type_id")
        relation_id = UUID(str(relation_raw)) if relation_raw else None
        return FieldDef(
            name=str(raw["name"]),
            kind=FieldKind(str(raw.get("kind") or "text")),
            label=str(raw.get("label") or ""),
            options=tuple(str(o) for o in raw.get("options") or ()),
            relation_type_id=relation_id,
            required=bool(raw.get("required") or False),
        )


@dataclass(frozen=True)
class ObjectTypeDTO:
    id: UUID
    space_id: UUID
    name: str
    emoji: str
    fields: list[FieldDefDTO]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, t: ObjectType) -> "ObjectTypeDTO":
        return cls(
            id=t.id,
            space_id=t.space_id,
            name=t.name,
            emoji=t.emoji,
            fields=[FieldDefDTO.from_entity(f) for f in t.fields],
            created_at=t.created_at,
            updated_at=t.updated_at,
        )


@dataclass(frozen=True)
class ObjectRecordDTO:
    id: UUID
    space_id: UUID
    type_id: UUID
    title: str
    properties: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, r: ObjectRecord) -> "ObjectRecordDTO":
        return cls(
            id=r.id,
            space_id=r.space_id,
            type_id=r.type_id,
            title=r.title,
            properties=dict(r.properties),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
