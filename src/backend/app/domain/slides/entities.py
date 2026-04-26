from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.slides.errors import InvalidDeckTitleError, SlideNotFoundError


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Slide:
    id: UUID
    title: str = "New slide"
    body: str = ""
    background: str = "#ffffff"
    order: int = 0


@dataclass
class SlideDeck:
    id: UUID
    space_id: UUID
    title: str
    slides: list[Slide] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def _touch(self) -> None:
        self.updated_at = _utcnow()

    def rename(self, title: str) -> None:
        normalized = title.strip()
        if not normalized:
            raise InvalidDeckTitleError("Deck title cannot be empty.")
        self.title = normalized
        self._touch()

    def _reindex(self) -> None:
        self.slides.sort(key=lambda s: s.order)
        for index, slide in enumerate(self.slides):
            slide.order = index

    def add_slide(self, slide: Slide) -> None:
        slide.order = len(self.slides)
        self.slides.append(slide)
        self._touch()

    def update_slide(
        self,
        slide_id: UUID,
        *,
        title: str | None = None,
        body: str | None = None,
        background: str | None = None,
    ) -> Slide:
        for slide in self.slides:
            if slide.id == slide_id:
                if title is not None:
                    slide.title = title
                if body is not None:
                    slide.body = body
                if background is not None:
                    slide.background = background
                self._touch()
                return slide
        raise SlideNotFoundError("Slide was not found in this deck.")

    def remove_slide(self, slide_id: UUID) -> None:
        for index, slide in enumerate(self.slides):
            if slide.id == slide_id:
                del self.slides[index]
                self._reindex()
                self._touch()
                return
        raise SlideNotFoundError("Slide was not found in this deck.")

    def reorder(self, ordered_ids: list[UUID]) -> None:
        index_map = {sid: i for i, sid in enumerate(ordered_ids)}
        for slide in self.slides:
            slide.order = index_map.get(slide.id, slide.order)
        self._reindex()
        self._touch()

    @classmethod
    def create(cls, *, id: UUID, space_id: UUID, title: str) -> "SlideDeck":
        deck = cls(id=id, space_id=space_id, title="Untitled deck")
        deck.rename(title)
        return deck
