from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.trash.entities import TrashedItem


@dataclass(frozen=True)
class TrashedItemDTO:
    id: UUID
    space_id: UUID
    kind: str
    entity_id: UUID
    title: str
    deleted_at: datetime
    payload: dict[str, Any]

    @classmethod
    def from_entity(cls, item: TrashedItem) -> "TrashedItemDTO":
        return cls(
            id=item.id,
            space_id=item.space_id,
            kind=item.kind.value,
            entity_id=item.entity_id,
            title=item.title,
            deleted_at=item.deleted_at,
            payload=dict(item.payload),
        )
