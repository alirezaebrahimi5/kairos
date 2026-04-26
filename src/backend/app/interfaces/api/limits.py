"""Request body-size and per-IP rate-limit middleware.

These are the two smallest footguns a self-hosted HTTP service can close
without taking a dependency on Redis or an external rate-limit proxy:

* **``BodySizeLimitMiddleware``** refuses anything whose declared
  ``Content-Length`` exceeds ``max_request_bytes`` with 413 before the
  handler runs. Chunked uploads without a content-length are allowed
  through but capped by Starlette at ``CLIENT_MAX_SIZE`` on the server.
* **``RateLimitMiddleware``** maintains a token bucket per client IP
  (via ``X-Forwarded-For`` when present, else the remote address) and
  emits ``429 Too Many Requests`` with a ``Retry-After`` header on
  breach.  The bucket is in-process — fine for single-node self-hosting
  and honest about the fact that we're not yet a cluster.

Both default to conservative values that operators can turn off by
setting the relevant settings to ``0`` / ``None``.
"""

from __future__ import annotations

import logging
import time
from collections import OrderedDict

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

logger = logging.getLogger(__name__)

_DEFAULT_EXEMPT_PATHS: frozenset[str] = frozenset(
    {"/api/v1/health", "/api/v1/ready", "/metrics"}
)


def _client_key(request: Request) -> str:
    """Pick the best identifier for rate-limiting this caller.

    ``X-Forwarded-For`` wins when a reverse proxy is in front of us — we
    take the *first* (leftmost) address since that's the original
    client. Fallback is the socket peer, and finally ``"anonymous"`` so
    the middleware never raises.
    """
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    client = request.client
    if client and client.host:
        return client.host
    return "anonymous"


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject oversized requests up front.

    We trust ``Content-Length`` because we never process a body larger
    than it claims; a malicious client lying about the size and sending
    fewer bytes just gets a shorter body, not an exploit.
    """

    def __init__(self, app: ASGIApp, max_bytes: int, exempt_paths: frozenset[str] | None = None) -> None:
        super().__init__(app)
        self._max_bytes = int(max_bytes)
        self._exempt = exempt_paths or frozenset()

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if self._max_bytes <= 0 or request.url.path in self._exempt:
            return await call_next(request)

        length_header = request.headers.get("content-length")
        if length_header is None:
            return await call_next(request)
        try:
            length = int(length_header)
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={
                    "error": "INVALID_CONTENT_LENGTH",
                    "message": "Content-Length header is not an integer.",
                },
            )

        if length > self._max_bytes:
            logger.info(
                "limits.body.rejected",
                extra={
                    "path": request.url.path,
                    "declared_bytes": length,
                    "max_bytes": self._max_bytes,
                },
            )
            return JSONResponse(
                status_code=413,
                content={
                    "error": "REQUEST_TOO_LARGE",
                    "message": (
                        f"Request body is {length} bytes, which exceeds the "
                        f"server limit of {self._max_bytes} bytes."
                    ),
                    "max_bytes": self._max_bytes,
                },
            )

        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP fixed-window limiter.

    Deliberately the simplest thing that can possibly work:

    * ``requests_per_window`` hits per client key per ``window_seconds``.
    * When a client exhausts its allocation we reply 429 with a
      ``Retry-After`` header containing the seconds until the window
      rolls over.
    * An LRU keeps the bucket table bounded (default 10 000 entries) so
      a flood of unique IPs can't memory-balloon the process.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        requests_per_window: int,
        window_seconds: int,
        max_tracked_clients: int = 10_000,
        exempt_paths: frozenset[str] | None = None,
    ) -> None:
        super().__init__(app)
        self._limit = int(requests_per_window)
        self._window = int(window_seconds)
        self._max_clients = max_tracked_clients
        self._exempt = exempt_paths or _DEFAULT_EXEMPT_PATHS
        # {client_key: (window_start_epoch, count)}
        self._buckets: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def _record(self, key: str, now: float) -> tuple[int, float]:
        start, count = self._buckets.get(key, (now, 0))
        if now - start >= self._window:
            start = now
            count = 0
        count += 1
        self._buckets[key] = (start, count)
        self._buckets.move_to_end(key)
        while len(self._buckets) > self._max_clients:
            self._buckets.popitem(last=False)
        return count, start

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if self._limit <= 0 or request.url.path in self._exempt:
            return await call_next(request)

        key = _client_key(request)
        now = time.monotonic()
        count, window_start = self._record(key, now)

        if count > self._limit:
            retry_after = max(1, int(self._window - (now - window_start)))
            logger.info(
                "limits.rate.throttled",
                extra={
                    "client": key,
                    "path": request.url.path,
                    "count": count,
                    "limit": self._limit,
                    "retry_after": retry_after,
                },
            )
            return JSONResponse(
                status_code=429,
                content={
                    "error": "RATE_LIMITED",
                    "message": (
                        f"You hit the server rate limit ({self._limit} requests "
                        f"per {self._window}s). Try again shortly."
                    ),
                    "retry_after_seconds": retry_after,
                },
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self._limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self._limit - count))
        response.headers["X-RateLimit-Reset"] = str(max(0, int(self._window - (now - window_start))))
        return response
