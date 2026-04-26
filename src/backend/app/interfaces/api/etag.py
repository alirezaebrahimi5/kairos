"""HTTP-layer sugar for ETag / If-Match handling.

Delegates the actual comparison to
:mod:`app.application.shared.preconditions` so use cases can enforce
the check inside their unit of work.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import Response

from app.application.shared.preconditions import ensure_unmodified, etag_for

__all__ = [
    "ETAG_HEADER",
    "IF_MATCH_HEADER",
    "etag_for",
    "ensure_unmodified",
    "attach_etag",
]

ETAG_HEADER = "ETag"
IF_MATCH_HEADER = "If-Match"


def attach_etag(response: Response, updated_at: datetime) -> None:
    """Write the ``ETag`` header on a response."""

    response.headers[ETAG_HEADER] = etag_for(updated_at)
