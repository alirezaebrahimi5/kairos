"""Pure helpers for optimistic-concurrency preconditions.

Lives in the application layer so use cases can enforce
``If-Match`` semantics transactionally (inside the unit of work) while
staying blissfully unaware of HTTP.  The interface layer in
:mod:`app.interfaces.api.etag` wraps these for FastAPI ergonomics.
"""

from __future__ import annotations

from datetime import datetime

from app.domain.shared.errors import StaleWriteError

__all__ = ["etag_for", "ensure_unmodified"]


def etag_for(updated_at: datetime) -> str:
    """Opaque, weak ETag derived from an entity's ``updated_at``.

    Integer microseconds make this stable across JSON round-trips and
    timezone conversions.  Naïve datetimes are assumed UTC.
    """

    micros = int(round(updated_at.timestamp() * 1_000_000))
    return f'W/"u{micros}"'


def ensure_unmodified(if_match: str | None, current: datetime) -> None:
    """Raise :class:`StaleWriteError` when ``If-Match`` disagrees with ``current``.

    ``None`` and ``"*"`` are treated as "no precondition".  The header
    may carry a comma-separated list; any match is accepted.
    """

    if not if_match:
        return
    header = if_match.strip()
    if header in {"", "*"}:
        return
    expected = etag_for(current)
    candidates = {c.strip() for c in header.split(",") if c.strip()}
    if expected in candidates:
        return
    raise StaleWriteError(
        "The resource was modified since it was last fetched.",
        details={"expected_etag": expected},
    )
