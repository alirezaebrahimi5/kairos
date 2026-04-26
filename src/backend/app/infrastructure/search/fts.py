"""SQLite FTS5 implementation of :class:`FullTextSearch`.

Opens its own short-lived session so it stays cheap to call during a
read-only search request.  Writes keep the virtual table up to date via
:class:`app.infrastructure.search.index.SearchIndex`.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.application.search.ports import FullTextHit, FullTextSearch
from app.infrastructure.db.session import get_session_factory
from app.infrastructure.search.index import search_index_fts_available

logger = logging.getLogger(__name__)

_ALLOWED_KINDS = {"doc", "note", "event", "mail", "drive", "sheet", "deck"}


def _fts_query(raw: str) -> str:
    """Turn a free-text string into an FTS5 MATCH expression.

    Splits on whitespace, strips FTS5-reserved characters, and wraps each
    token with a trailing ``*`` so prefix matches work ("meet" → "meet*"
    finds "meeting").  Tokens that contain punctuation are quoted so
    inputs like ``foo@bar.com`` don't trip the parser.
    """
    tokens: list[str] = []
    for piece in raw.split():
        cleaned = piece.strip().replace('"', "").replace("(", "").replace(")", "")
        cleaned = cleaned.replace(":", "").replace("*", "")
        if not cleaned:
            continue
        if any(not ch.isalnum() for ch in cleaned):
            tokens.append(f'"{cleaned}"*')
        else:
            tokens.append(f"{cleaned}*")
    return " ".join(tokens)


class SqliteFullTextSearch(FullTextSearch):
    async def search(
        self,
        *,
        space_id: UUID,
        query: str,
        limit: int,
    ) -> list[FullTextHit] | None:
        match = _fts_query(query)
        if not match:
            return []
        factory = get_session_factory()
        async with factory() as session:
            bind = session.bind
            if bind is None or not search_index_fts_available(bind.dialect.name):
                return None
            sql = text(
                """
                SELECT
                    kind,
                    entity_id,
                    space_id,
                    title,
                    snippet(search_index, 4, '', '', '…', 16) AS snip,
                    bm25(search_index) AS rank
                FROM search_index
                WHERE search_index MATCH :match
                  AND space_id = :space_id
                ORDER BY rank
                LIMIT :limit
                """
            )
            try:
                rows = (
                    await session.execute(
                        sql,
                        {
                            "match": match,
                            "space_id": str(space_id),
                            "limit": int(limit),
                        },
                    )
                ).all()
            except SQLAlchemyError as exc:
                logger.warning("fts.query_failed", extra={"error": str(exc)})
                return None

        out: list[FullTextHit] = []
        for row in rows:
            kind, entity_id, sp_id, title, snip, rank = row
            if kind not in _ALLOWED_KINDS:
                continue
            out.append(
                FullTextHit(
                    kind=str(kind),
                    id=UUID(str(entity_id)),
                    space_id=UUID(str(sp_id)),
                    title=str(title or ""),
                    snippet=str(snip or ""),
                    rank=float(rank or 0.0),
                )
            )
        return out
