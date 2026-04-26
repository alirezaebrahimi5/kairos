"""Cross-entity search use case.

Two code paths sit behind one public API:

* **FTS path** — delegate to a :class:`FullTextSearch` port (SQLite FTS5
  today) so ranking (``bm25``) and snippet generation happen in C.
  This scales to tens of thousands of entities per space.
* **Fallback path** — fan out ``LIKE`` queries over each repository.
  Used when FTS is unavailable (non-SQLite deployments, or a SQLite
  build without the FTS5 extension).

Both paths return the same :class:`SearchHit` shape so the interface
layer doesn't need to care which one executed.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.search.ports import FullTextSearch
from app.application.shared.pagination import Page
from app.application.shared.unit_of_work import UnitOfWorkFactory


@dataclass(frozen=True)
class SearchHit:
    kind: str  # "doc" | "note" | "event" | "mail" | "drive" | "sheet" | "deck"
    id: UUID
    space_id: UUID
    title: str
    snippet: str
    score: int


def _score_like(query: str, title: str, snippet: str) -> int:
    q = query.lower()
    t = title.lower()
    s = snippet.lower()
    score = 0
    if q in t:
        score += 10
    if t.startswith(q):
        score += 5
    if q in s:
        score += 3
    return score


def _make_snippet(text: str, query: str, window: int = 120) -> str:
    if not text:
        return ""
    q = query.lower()
    body = text.replace("\n", " ").strip()
    lower = body.lower()
    idx = lower.find(q)
    if idx == -1:
        return body[:window]
    start = max(0, idx - window // 3)
    end = min(len(body), idx + len(query) + window - window // 3)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(body) else ""
    return f"{prefix}{body[start:end].strip()}{suffix}"


def _rank_to_score(rank: float) -> int:
    """Map FTS5 bm25 rank (closer-to-zero = better, negative) to a
    positive integer score so :class:`SearchHit` stays stable across
    the two backends."""
    return int(round(max(0.0, 1000.0 - float(rank or 0.0))))


class GlobalSearch:
    """Query across docs / notes / events / mail / drive / sheets / decks."""

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        *,
        fulltext: FullTextSearch | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._fulltext = fulltext

    async def execute(
        self,
        *,
        space_id: UUID,
        query: str,
        limit: int = 50,
    ) -> list[SearchHit]:
        q = query.strip()
        if not q:
            return []

        if self._fulltext is not None:
            fts_hits = await self._fulltext.search(space_id=space_id, query=q, limit=limit)
            if fts_hits is not None:
                return [
                    SearchHit(
                        kind=h.kind,
                        id=h.id,
                        space_id=h.space_id,
                        title=h.title,
                        snippet=h.snippet,
                        score=_rank_to_score(h.rank),
                    )
                    for h in fts_hits
                ]

        return await self._execute_fallback(space_id=space_id, query=q, limit=limit)

    async def _execute_fallback(
        self, *, space_id: UUID, query: str, limit: int
    ) -> list[SearchHit]:
        q = query
        hits: list[SearchHit] = []
        page = Page.of(limit, 0)

        async with self._uow_factory() as uow:
            docs, _ = await uow.docs.list_for_space(space_id, search=q, limit=page.limit, offset=0)
            for d in docs:
                snippet = _make_snippet(d.content, q)
                hits.append(SearchHit("doc", d.id, d.space_id, d.title, snippet, _score_like(q, d.title, snippet)))

            notes, _ = await uow.notes.list_for_space(
                space_id, search=q, tag=None, limit=page.limit, offset=0
            )
            for n in notes:
                snippet = _make_snippet(n.body, q)
                tag_hit = any(q.lower() in t.lower() for t in n.tags)
                bonus = 6 if tag_hit else 0
                hits.append(
                    SearchHit("note", n.id, n.space_id, n.title, snippet, _score_like(q, n.title, snippet) + bonus)
                )

            events, _ = await uow.events.list_for_space(
                space_id, since=None, until=None, search=q, limit=page.limit, offset=0
            )
            for e in events:
                snippet = _make_snippet(e.description or e.location, q)
                hits.append(
                    SearchHit("event", e.id, e.space_id, e.title, snippet, _score_like(q, e.title, snippet))
                )

            mails, _ = await uow.mail.list_for_space(
                space_id, folder=None, starred=None, search=q, limit=page.limit, offset=0
            )
            for m in mails:
                snippet = _make_snippet(m.body, q)
                hits.append(
                    SearchHit("mail", m.id, m.space_id, m.subject or "(no subject)", snippet, _score_like(q, m.subject, snippet))
                )

            drive_items = await uow.drive.list_for_space(space_id)
            for item in drive_items:
                body = item.content or ""
                if q.lower() not in item.name.lower() and q.lower() not in body.lower():
                    continue
                snippet = _make_snippet(body, q)
                hits.append(
                    SearchHit("drive", item.id, item.space_id, item.name, snippet, _score_like(q, item.name, snippet))
                )

            sheets = await uow.sheets.list_for_space(space_id)
            for sh in sheets:
                if q.lower() not in sh.title.lower() and not any(
                    q.lower() in str(v).lower() for v in sh.cells.values()
                ):
                    continue
                joined = " ".join(str(v) for v in sh.cells.values())
                snippet = _make_snippet(joined, q)
                hits.append(
                    SearchHit("sheet", sh.id, sh.space_id, sh.title, snippet, _score_like(q, sh.title, snippet))
                )

            decks = await uow.decks.list_for_space(space_id)
            for deck in decks:
                joined = " ".join(f"{s.title} {s.body}" for s in deck.slides)
                if q.lower() not in deck.title.lower() and q.lower() not in joined.lower():
                    continue
                snippet = _make_snippet(joined, q)
                hits.append(
                    SearchHit("deck", deck.id, deck.space_id, deck.title, snippet, _score_like(q, deck.title, snippet))
                )

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:limit]
