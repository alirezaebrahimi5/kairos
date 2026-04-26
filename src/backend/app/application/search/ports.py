"""Ports for the search bounded context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class FullTextHit:
    kind: str
    id: UUID
    space_id: UUID
    title: str
    snippet: str
    rank: float


class FullTextSearch(Protocol):
    """Read-only port over a full-text index.

    Implementations live in the infrastructure layer (SQLite FTS5 today).
    Returning ``None`` means "no FTS available, fall back to LIKE".
    """

    async def search(
        self,
        *,
        space_id: UUID,
        query: str,
        limit: int,
    ) -> list[FullTextHit] | None: ...
