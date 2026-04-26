"""Idempotent full-text index backfill.

Called once on startup.  If the FTS5 index is empty but the entity
tables are not, we walk every searchable repository and populate
``search_index`` so that the very first query after an upgrade still
gets fast results.  After that, each repository keeps its rows in sync
via :class:`SearchIndex` on every add/update/delete.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.infrastructure.db.session import get_session_factory
from app.infrastructure.search.index import SearchIndex, search_index_fts_available
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory

logger = logging.getLogger(__name__)


async def ensure_fts_populated() -> None:
    """If ``search_index`` is empty, populate it from the live tables.

    Safe to call on every boot — it's a no-op once the index has rows.
    We don't try to detect "index is stale" here; write hooks keep it
    current.  Operators who need to force a rebuild can truncate the
    table (``DELETE FROM search_index``) and reboot.
    """
    factory = get_session_factory()
    async with factory() as session:
        bind = session.bind
        if bind is None or not search_index_fts_available(bind.dialect.name):
            return
        try:
            result = await session.execute(text("SELECT COUNT(*) FROM search_index"))
            existing = int(result.scalar() or 0)
        except SQLAlchemyError as exc:
            logger.warning("fts.backfill.count_failed", extra={"error": str(exc)})
            return

    if existing > 0:
        return

    logger.info("fts.backfill.start")
    inserted = 0
    async with sqlalchemy_uow_factory() as uow:
        index = SearchIndex(uow.spaces._session)  # type: ignore[attr-defined]
        spaces = await uow.spaces.list_all()
        for space in spaces:
            inserted += await _backfill_space(uow, index, space.id)
        await uow.commit()
    logger.info("fts.backfill.done", extra={"rows": inserted})


async def _backfill_space(uow, index: SearchIndex, space_id: UUID) -> int:  # type: ignore[no-untyped-def]
    count = 0

    docs, _ = await uow.docs.list_for_space(space_id, search=None, limit=10_000, offset=0)
    for d in docs:
        await index.upsert(kind="doc", entity_id=d.id, space_id=d.space_id, title=d.title, body=d.content)
        count += 1

    notes, _ = await uow.notes.list_for_space(
        space_id, search=None, tag=None, limit=10_000, offset=0
    )
    for n in notes:
        await index.upsert(
            kind="note", entity_id=n.id, space_id=n.space_id, title=n.title, body=n.body, tags=n.tags
        )
        count += 1

    events, _ = await uow.events.list_for_space(
        space_id, since=None, until=None, search=None, limit=10_000, offset=0
    )
    for e in events:
        body = " ".join(p for p in (e.description or "", e.location or "") if p)
        await index.upsert(kind="event", entity_id=e.id, space_id=e.space_id, title=e.title, body=body)
        count += 1

    mails, _ = await uow.mail.list_for_space(
        space_id, folder=None, starred=None, search=None, limit=10_000, offset=0
    )
    for m in mails:
        body = " ".join(p for p in (m.body, m.sender, m.recipient) if p)
        await index.upsert(
            kind="mail",
            entity_id=m.id,
            space_id=m.space_id,
            title=m.subject or "(no subject)",
            body=body,
        )
        count += 1

    drive_items = await uow.drive.list_for_space(space_id)
    for item in drive_items:
        await index.upsert(
            kind="drive",
            entity_id=item.id,
            space_id=item.space_id,
            title=item.name,
            body=item.content or "",
        )
        count += 1

    sheets = await uow.sheets.list_for_space(space_id)
    for sh in sheets:
        body = " ".join(str(v) for v in sh.cells.values() if v)
        await index.upsert(kind="sheet", entity_id=sh.id, space_id=sh.space_id, title=sh.title, body=body)
        count += 1

    decks = await uow.decks.list_for_space(space_id)
    for deck in decks:
        body = " ".join(f"{s.title} {s.body}".strip() for s in deck.slides if s.title or s.body)
        await index.upsert(kind="deck", entity_id=deck.id, space_id=deck.space_id, title=deck.title, body=body)
        count += 1

    return count
