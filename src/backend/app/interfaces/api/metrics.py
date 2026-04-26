"""Prometheus-style ``/metrics`` endpoint.

Pure stdlib implementation — no ``prometheus_client`` dependency. The
output follows the Prometheus 0.0.4 text exposition format which
``prometheus``, ``VictoriaMetrics``, ``Grafana Agent``, OpenTelemetry
collectors and the majority of third-party dashboards can all scrape.

What we export:

* ``kairos_requests_total{method,path,status}`` — counter.
* ``kairos_request_duration_seconds`` — histogram (count, sum, +Inf bucket).
* ``kairos_errors_total{status}`` — counter for 5xx responses.
* ``kairos_users_total`` / ``kairos_spaces_total`` — cheap gauges sampled
  from the DB on each scrape.

Scrape protection: when ``METRICS_TOKEN`` is set, callers must send it
via ``Authorization: Bearer <token>`` (or the ``?token=`` query fallback
for tools that can't attach headers). When unset (dev default), the
endpoint is public on localhost.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Iterable

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.config import Settings, get_settings
from app.infrastructure.db.models import SpaceRow, UserRow
from app.infrastructure.db.session import get_engine


_LABEL_SANITIZE = str.maketrans({'"': r'\"', "\\": r"\\", "\n": r"\n"})
_HIST_BUCKETS_SECONDS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def _escape_label(value: str) -> str:
    return value.translate(_LABEL_SANITIZE)


class _MetricsRegistry:
    """In-process metrics store.

    Keeping this as a plain Python object lets us ship metrics without
    taking a dependency on ``prometheus_client`` (which brings its own
    globals, labels API and process collectors we don't need yet).

    Thread-safe via a single lock because the access pattern is always
    "record one sample, render the whole thing on scrape" — contention
    is negligible.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, int], int] = defaultdict(int)
        self._errors: dict[int, int] = defaultdict(int)
        self._hist_counts: dict[tuple[str, str], list[int]] = defaultdict(
            lambda: [0 for _ in range(len(_HIST_BUCKETS_SECONDS) + 1)]
        )
        self._hist_sums: dict[tuple[str, str], float] = defaultdict(float)
        self._hist_total: dict[tuple[str, str], int] = defaultdict(int)

    def observe(self, method: str, path: str, status_code: int, duration_s: float) -> None:
        bucket_idx = len(_HIST_BUCKETS_SECONDS)
        for i, upper in enumerate(_HIST_BUCKETS_SECONDS):
            if duration_s <= upper:
                bucket_idx = i
                break
        with self._lock:
            self._requests[(method, path, status_code)] += 1
            if status_code >= 500:
                self._errors[status_code] += 1
            counts = self._hist_counts[(method, path)]
            for j in range(bucket_idx, len(counts)):
                counts[j] += 1
            self._hist_sums[(method, path)] += duration_s
            self._hist_total[(method, path)] += 1

    def render(self, extra_gauges: Iterable[tuple[str, str, float]]) -> str:
        lines: list[str] = []
        lines.append("# HELP kairos_requests_total Total HTTP requests processed.")
        lines.append("# TYPE kairos_requests_total counter")
        with self._lock:
            for (method, path, code), count in sorted(self._requests.items()):
                lines.append(
                    f'kairos_requests_total{{method="{_escape_label(method)}",'
                    f'path="{_escape_label(path)}",status="{code}"}} {count}'
                )

            lines.append("# HELP kairos_errors_total HTTP 5xx responses.")
            lines.append("# TYPE kairos_errors_total counter")
            for code, count in sorted(self._errors.items()):
                lines.append(f'kairos_errors_total{{status="{code}"}} {count}')

            lines.append("# HELP kairos_request_duration_seconds HTTP request latency.")
            lines.append("# TYPE kairos_request_duration_seconds histogram")
            for (method, path), counts in sorted(self._hist_counts.items()):
                labels = (
                    f'method="{_escape_label(method)}",path="{_escape_label(path)}"'
                )
                for i, upper in enumerate(_HIST_BUCKETS_SECONDS):
                    lines.append(
                        f'kairos_request_duration_seconds_bucket{{{labels},le="{upper}"}} {counts[i]}'
                    )
                lines.append(
                    f'kairos_request_duration_seconds_bucket{{{labels},le="+Inf"}} {counts[-1]}'
                )
                lines.append(
                    f"kairos_request_duration_seconds_sum{{{labels}}} "
                    f"{self._hist_sums[(method, path)]:.6f}"
                )
                lines.append(
                    f"kairos_request_duration_seconds_count{{{labels}}} "
                    f"{self._hist_total[(method, path)]}"
                )

        for help_text, type_line, value in extra_gauges:
            lines.append(help_text)
            lines.append(type_line)
            lines.append(value)

        return "\n".join(lines) + "\n"


_registry = _MetricsRegistry()


class MetricsMiddleware(BaseHTTPMiddleware):
    """Record a histogram sample per request.

    ``path`` is the *route template* (``/api/v1/notes/{note_id}``) rather
    than the raw URL — otherwise high-cardinality IDs would blow up the
    metric index.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        duration_s = time.perf_counter() - start

        route = request.scope.get("route")
        path = getattr(route, "path", None) or request.url.path
        _registry.observe(
            method=request.method,
            path=path,
            status_code=response.status_code,
            duration_s=duration_s,
        )
        return response


metrics_router = APIRouter(tags=["metrics"])


async def _check_metrics_token(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.metrics_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    token = settings.metrics_token
    if token is None:
        return
    supplied = request.query_params.get("token")
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        supplied = supplied or header.split(" ", 1)[1].strip()
    if supplied != token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid metrics token")


async def _cheap_db_gauges() -> list[tuple[str, str, float]]:
    """Sample a couple of cheap ``COUNT(*)`` gauges for every scrape.

    These are not hot paths — Prometheus scrapes once every 15s or so —
    and avoid the operational burden of keeping a write counter in sync
    with deletes.
    """
    engine = get_engine()
    async with engine.connect() as conn:
        users = (await conn.execute(select(func.count()).select_from(UserRow))).scalar_one()
        spaces = (await conn.execute(select(func.count()).select_from(SpaceRow))).scalar_one()
    return [
        (
            "# HELP kairos_users_total Total registered user accounts.",
            "# TYPE kairos_users_total gauge",
            f"kairos_users_total {int(users)}",
        ),
        (
            "# HELP kairos_spaces_total Total spaces across all users.",
            "# TYPE kairos_spaces_total gauge",
            f"kairos_spaces_total {int(spaces)}",
        ),
    ]


@metrics_router.get("/metrics", include_in_schema=False)
async def metrics(_: None = Depends(_check_metrics_token)) -> PlainTextResponse:
    try:
        gauges = await _cheap_db_gauges()
    except Exception:  # noqa: BLE001 — never let metrics break the server
        gauges = []
    body = _registry.render(gauges)
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4; charset=utf-8")
