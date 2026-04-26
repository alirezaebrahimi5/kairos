"""Infrastructure-level full-text search support.

Wraps a SQLite FTS5 virtual table that mirrors every searchable entity
(docs, notes, events, mail, drive files, sheets, decks).  The
:class:`SearchIndex` helper is wired into each repository so writes stay
in lock-step with the index, and :mod:`app.application.search.use_cases`
falls back to ``LIKE`` when FTS is unavailable (non-SQLite deployments
or a stale schema).
"""

from app.infrastructure.search.index import SearchIndex, search_index_fts_available

__all__ = ["SearchIndex", "search_index_fts_available"]
