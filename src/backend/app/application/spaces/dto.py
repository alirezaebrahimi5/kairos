from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.spaces.entities import Space


@dataclass(frozen=True)
class SpaceDTO:
    id: UUID
    name: str
    emoji: str
    color: str
    owner_id: UUID | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, space: Space) -> "SpaceDTO":
        return cls(
            id=space.id,
            name=space.name,
            emoji=space.emoji,
            color=space.color,
            owner_id=space.owner_id,
            created_at=space.created_at,
            updated_at=space.updated_at,
        )
