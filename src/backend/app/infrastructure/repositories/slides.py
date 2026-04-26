from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.slides.ports import SlideDeckRepository
from app.domain.slides.entities import Slide, SlideDeck
from app.infrastructure.db.models import DeckRow
from app.infrastructure.search import SearchIndex


class SqlAlchemySlideDeckRepository(SlideDeckRepository):
    KIND = "deck"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    def _index_body(self, deck: SlideDeck) -> str:
        return " ".join(f"{s.title} {s.body}".strip() for s in deck.slides if s.title or s.body)

    @staticmethod
    def _slide_from_dict(payload: dict[str, object]) -> Slide:
        return Slide(
            id=UUID(str(payload["id"])),
            title=str(payload.get("title", "")),
            body=str(payload.get("body", "")),
            background=str(payload.get("background", "#ffffff")),
            order=int(payload.get("order", 0) or 0),
        )

    @staticmethod
    def _slide_to_dict(slide: Slide) -> dict[str, object]:
        return {
            "id": str(slide.id),
            "title": slide.title,
            "body": slide.body,
            "background": slide.background,
            "order": slide.order,
        }

    @classmethod
    def _to_domain(cls, row: DeckRow) -> SlideDeck:
        return SlideDeck(
            id=row.id,
            space_id=row.space_id,
            title=row.title,
            slides=[cls._slide_from_dict(s) for s in (row.slides or [])],
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, deck: SlideDeck) -> None:
        self._session.add(
            DeckRow(
                id=deck.id,
                space_id=deck.space_id,
                title=deck.title,
                slides=[self._slide_to_dict(s) for s in deck.slides],
                created_at=deck.created_at,
                updated_at=deck.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=deck.id,
                space_id=deck.space_id,
                title=deck.title,
                body=self._index_body(deck),
            )

    async def get(self, deck_id: UUID) -> SlideDeck | None:
        row = await self._session.get(DeckRow, deck_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(self, space_id: UUID) -> list[SlideDeck]:
        rows = (
            await self._session.scalars(
                select(DeckRow).where(DeckRow.space_id == space_id).order_by(DeckRow.updated_at.desc())
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, deck: SlideDeck) -> None:
        row = await self._session.get(DeckRow, deck.id)
        if row is None:
            return
        row.title = deck.title
        row.slides = [self._slide_to_dict(s) for s in deck.slides]
        row.updated_at = deck.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=deck.id,
                space_id=deck.space_id,
                title=deck.title,
                body=self._index_body(deck),
            )

    async def delete(self, deck_id: UUID) -> None:
        row = await self._session.get(DeckRow, deck_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=deck_id)
