"""ASGI middleware that threads a request id through every log line.

Accepts an incoming ``X-Request-ID`` when the caller provides one (useful
for distributed traces stitched by an upstream proxy), and generates a
fresh UUID4 otherwise. Echoes the header back on the response so clients
can surface it in bug reports.
"""

from __future__ import annotations

import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.observability.logging import bind_request_context


logger = logging.getLogger("kairos.request")

_REQUEST_ID_HEADER = "X-Request-ID"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Bind `request_id` (and a tiny access log) for every request."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        incoming = request.headers.get(_REQUEST_ID_HEADER)
        request_id = incoming or str(uuid4())
        started = time.perf_counter()

        with bind_request_context(request_id=request_id):
            try:
                response = await call_next(request)
            except Exception:  # noqa: BLE001 — logged and re-raised
                duration_ms = int((time.perf_counter() - started) * 1000)
                logger.exception(
                    "request.failed",
                    extra={
                        "method": request.method,
                        "path": request.url.path,
                        "duration_ms": duration_ms,
                    },
                )
                raise

            duration_ms = int((time.perf_counter() - started) * 1000)
            response.headers[_REQUEST_ID_HEADER] = request_id
            logger.info(
                "request.completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            return response
