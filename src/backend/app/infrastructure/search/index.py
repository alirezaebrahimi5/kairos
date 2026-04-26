"""Small write-through wrapper for the FTS5 ``search_index`` virtual table.

The table has the shape::

    CREATE VIRTUAL TABLE search_index USING fts5(
        kind UNINDEXED,
        entity_id UNINDEXED,
        space_id UNINDEXED,
        title,
        body,
        tags,
        tokenize = 'porter unicode61 remove_diacritics 2'
    );

Using a single table (instead of one per entity) lets us run one
``MATCH`` query with an optional ``kind`` filter for the ranked global
search, and keeps the maintenance story tiny: every repository calls
``upsert`` after INSERT/UPDATE and ``delete`` after DELETE.

When we eventually move to Postgres, swap this for a ``tsvector`` column
or pg_trgm — the :class:`SearchIndex` surface doesn't leak SQLite.
"""

from __future__ import annotations

import logging
from typing import Iterable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


def search_index_fts_available(dialect_name: str) -> bool:
    """FTS5 is SQLite-only today.  Other dialects get the ``LIKE`` fallback."""
    return dialect_name == "sqlite"


def _join_tags(tags: Iterable[str] | None) -> str:
    if not tags:
        return ""
    return " ".join(t.strip() for t in tags if t and t.strip())


class SearchIndex:
    """Per-session helper — hand one to each repository.

    Every method is a best-effort no-op on failure.  We'd rather serve
    a stale index than break a user's save because of a search-tier
    problem.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def _enabled(self) -> bool:
        bind = self._session.bind
        if bind is None:
            return False
        return search_index_fts_available(bind.dialect.name)

    async def upsert(
        self,
        *,
        kind: str,
        entity_id: UUID,
        space_id: UUID,
        title: str,
        body: str = "",
        tags: Iterable[str] | None = None,
    ) -> None:
        if not self._enabled:
            return
        try:
            await self._session.execute(
                text("DELETE FROM search_index WHERE kind = :kind AND entity_id = :entity_id"),
                {"kind": kind, "entity_id": str(entity_id)},
            )
            await self._session.execute(
                text(
                    "INSERT INTO search_index (kind, entity_id, space_id, title, body, tags) "
                    "VALUES (:kind, :entity_id, :space_id, :title, :body, :tags)"
                ),
                {
                    "kind": kind,
                    "entity_id": str(entity_id),
                    "space_id": str(space_id),
                    "title": title or "",
                    "body": body or "",
                    "tags": _join_tags(tags),
                },
            )
        except SQLAlchemyError as exc:  # pragma: no cover - defensive
            logger.warning("search_index.upsert_failed", extra={"error": str(exc), "kind": kind})

    async def delete(self, *, kind: str, entity_id: UUID) -> None:
        if not self._enabled:
            return
        try:
            await self._session.execute(
                text("DELETE FROM search_index WHERE kind = :kind AND entity_id = :entity_id"),
                {"kind": kind, "entity_id": str(entity_id)},
            )
        except SQLAlchemyError as exc:  # pragma: no cover - defensive
            logger.warning("search_index.delete_failed", extra={"error": str(exc), "kind": kind})

    async def delete_many(self, *, kind: str, entity_ids: Iterable[UUID]) -> None:
        if not self._enabled:
            return
        ids = [str(x) for x in entity_ids]
        if not ids:
            return
        try:
            await self._session.execute(
                text(
                    "DELETE FROM search_index WHERE kind = :kind AND entity_id IN ("
                    + ",".join(f":id_{i}" for i in range(len(ids)))
                    + ")"
                ),
                {"kind": kind, **{f"id_{i}": v for i, v in enumerate(ids)}},
            )
        except SQLAlchemyError as exc:  # pragma: no cover - defensive
            logger.warning("search_index.delete_many_failed", extra={"error": str(exc)})
