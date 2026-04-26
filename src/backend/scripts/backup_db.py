"""Nightly SQLite snapshot helper.

Usage::

    # One-off snapshot to the default location (./backups/kairos-<ts>.db).
    uv run python -m scripts.backup_db

    # Custom output directory + keep the last 14 nightlies.
    uv run python -m scripts.backup_db --output /var/backups/kairos --keep 14

    # Dry-run — print what would happen but make no files.
    uv run python -m scripts.backup_db --dry-run

The snapshot uses SQLite's online backup API (via ``.backup()``) so it
works against a database that's being written to concurrently.  Each
run is atomic: we write to a ``*.db.tmp`` file, fsync it, then rename.

Wire this into cron/launchd/systemd on the host:

    # crontab -e  — every day at 03:15
    15 3 * * * cd /srv/kairos/src/backend && uv run python -m scripts.backup_db --output /srv/kairos/backups --keep 14 >> /var/log/kairos-backup.log 2>&1
"""

from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from app.config import get_settings

logger = logging.getLogger("kairos.backup")


def _resolve_sqlite_path(database_url: str) -> Path:
    """Map ``sqlite+aiosqlite:///relative/kairos.db`` to a filesystem path."""
    parsed = urlparse(database_url)
    if not parsed.scheme.startswith("sqlite"):
        raise SystemExit(
            f"Unsupported database dialect {parsed.scheme!r} — this script only backs up SQLite. "
            "For Postgres, use `pg_dump` on a schedule instead."
        )
    path = parsed.path or ""
    # aiosqlite keeps the leading '/' for absolute paths and doubles it
    # for relative (``sqlite:///./foo.db`` → ``/./foo.db``).  Strip the
    # leading slash only if what's left is a relative marker.
    if path.startswith("/./"):
        return Path(path[1:]).resolve()
    if path.startswith("/") and not Path(path).is_absolute():
        path = path[1:]
    return Path(path).resolve()


def _ensure_parent(target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)


def snapshot(source: Path, destination: Path) -> None:
    """Copy ``source`` to ``destination`` using the SQLite backup API."""
    _ensure_parent(destination)
    tmp = destination.with_suffix(destination.suffix + ".tmp")
    # Use a synchronous sqlite3 connection — this script isn't hot-path.
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(str(tmp))
        try:
            with dst:
                src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    # fsync so the rename-for-atomicity actually buys us anything.
    fd = os.open(str(tmp), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, destination)


def prune(directory: Path, keep: int) -> list[Path]:
    """Keep the most recent ``keep`` snapshots, delete the rest."""
    if keep <= 0:
        return []
    snapshots = sorted(
        (p for p in directory.glob("kairos-*.db") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    victims = snapshots[keep:]
    for victim in victims:
        try:
            victim.unlink()
        except OSError as exc:  # pragma: no cover
            logger.warning("backup.prune.failed path=%s err=%s", victim, exc)
    return victims


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Take a nightly SQLite snapshot of kairos.db")
    parser.add_argument(
        "--output",
        default="backups",
        help="Directory to write snapshots into (default: ./backups)",
    )
    parser.add_argument(
        "--keep",
        type=int,
        default=7,
        help="Retain this many most-recent snapshots (default: 7).  Use 0 to keep all.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would happen without writing any files.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    source = _resolve_sqlite_path(settings.database_url)
    if not source.exists():
        logger.error("backup.source_missing path=%s", source)
        return 1

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.output).resolve()
    destination = out_dir / f"kairos-{stamp}.db"

    if args.dry_run:
        logger.info("backup.dry_run source=%s destination=%s keep=%d", source, destination, args.keep)
        return 0

    snapshot(source, destination)
    size_kb = destination.stat().st_size / 1024
    logger.info("backup.ok path=%s size_kb=%.1f", destination, size_kb)

    pruned = prune(out_dir, args.keep)
    if pruned:
        logger.info("backup.pruned count=%d oldest=%s", len(pruned), pruned[-1].name)

    return 0


if __name__ == "__main__":
    sys.exit(main())
