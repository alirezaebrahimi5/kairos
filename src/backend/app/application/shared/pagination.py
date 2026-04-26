from __future__ import annotations

from dataclasses import dataclass

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


@dataclass(frozen=True)
class Page:
    limit: int = DEFAULT_LIMIT
    offset: int = 0

    @classmethod
    def of(cls, limit: int | None = None, offset: int | None = None) -> "Page":
        resolved_limit = min(max(1, limit or DEFAULT_LIMIT), MAX_LIMIT)
        resolved_offset = max(0, offset or 0)
        return cls(limit=resolved_limit, offset=resolved_offset)


@dataclass(frozen=True)
class Paginated[T]:
    items: list[T]
    total: int
    page: Page
