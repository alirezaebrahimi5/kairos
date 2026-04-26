"""Observability primitives shared by the REST and MCP entrypoints.

Keeps the existing pure-stdlib approach (no OpenTelemetry yet — see
``PLAN.md`` Phase 2) but lays down enough structure that swapping in an
OTel exporter later is a one-file change.
"""

from app.observability.logging import bind_request_context, configure_logging, request_context
from app.observability.middleware import RequestContextMiddleware

__all__ = [
    "RequestContextMiddleware",
    "bind_request_context",
    "configure_logging",
    "request_context",
]
