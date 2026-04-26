"""Structured JSON logging.

Every log record becomes one JSON line with a stable set of fields:
``ts``, ``level``, ``logger``, ``message``, ``request_id``, ``user_id``,
``space_id`` and any keyword-style extras the caller attached.

Why JSON?
---------
Local dev still gets the same one-line-per-event shape, but the output is
trivially ingestible by any log pipeline (Loki, Datadog, CloudWatch…) the
moment a deployment target is chosen. No "we need to rewrite logging
before we ship" moment later.

Why a ``ContextVar``?
---------------------
FastAPI is async. Classic thread-local storage does not survive
``await`` suspension points. ``contextvars`` does, and it is what the
ASGI middleware below sets/resets around every request.
"""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Iterator


_request_ctx: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
    "kairos_request_ctx",
    default={},
)


def request_context() -> dict[str, Any]:
    """Return a shallow copy of the current request's contextual fields."""
    return dict(_request_ctx.get())


@contextmanager
def bind_request_context(**fields: Any) -> Iterator[None]:
    """Bind additional fields for the duration of the ``with`` block."""
    current = dict(_request_ctx.get())
    current.update({k: v for k, v in fields.items() if v is not None})
    token = _request_ctx.set(current)
    try:
        yield
    finally:
        _request_ctx.reset(token)


_BASE_KEYS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
    }
)


class JsonFormatter(logging.Formatter):
    """Format every record as a single JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Pull in any caller-provided extras (``logger.info("...", extra={...})``).
        for key, value in record.__dict__.items():
            if key in _BASE_KEYS or key.startswith("_"):
                continue
            if key in payload:
                continue
            payload[key] = _jsonable(value)

        for key, value in _request_ctx.get().items():
            payload.setdefault(key, _jsonable(value))

        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = record.stack_info

        return json.dumps(payload, default=_jsonable, ensure_ascii=False)


def _jsonable(value: Any) -> Any:
    """Best-effort coerce to something ``json.dumps`` can handle."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    try:
        return str(value)
    except Exception:
        return "<unserialisable>"


_CONFIGURED = False


def configure_logging(level: str | int = "INFO") -> None:
    """Install the JSON formatter on the root logger (idempotent)."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Tame the noisy defaults without losing error signal.
    for noisy in ("uvicorn.access", "uvicorn.error"):
        logging.getLogger(noisy).handlers = [handler]
        logging.getLogger(noisy).propagate = False

    _CONFIGURED = True
