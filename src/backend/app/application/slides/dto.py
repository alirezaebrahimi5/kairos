from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.slides.entities import Slide, SlideDeck


@dataclass(frozen=True)
class SlideDTO:
    id: UUID
    title: str
    body: str
    background: str
    order: int

    @classmethod
    def from_entity(cls, slide: Slide) -> "SlideDTO":
        return cls(
            id=slide.id,
            title=slide.title,
            body=slide.body,
            background=slide.background,
            order=slide.order,
        )


@dataclass(frozen=True)
class SlideDeckDTO:
    id: UUID
    space_id: UUID
    title: str
    slides: list[SlideDTO]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, deck: SlideDeck) -> "SlideDeckDTO":
        return cls(
            id=deck.id,
            space_id=deck.space_id,
            title=deck.title,
            slides=[SlideDTO.from_entity(s) for s in deck.slides],
            created_at=deck.created_at,
            updated_at=deck.updated_at,
        )
