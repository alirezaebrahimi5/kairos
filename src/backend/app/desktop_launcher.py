"""Entry point used when the backend is bundled inside the Tauri desktop app.

The Rust shell builds a *sidecar* binary out of this file with PyInstaller
and spawns it during ``tauri::Builder::setup``.  Before exec'ing the
sidecar, Rust sets a small set of environment variables that tell us
where on the user's machine to put the SQLite DB and the Drive object
store, plus which loopback port to listen on.  We then translate those
into the standard Kairos ``Settings`` env vars and hand control over to
``app.main:app`` running under uvicorn.

Recognised environment variables (all optional with sensible defaults):

* ``KAIROS_HOST``        — bind address (default ``127.0.0.1``).
* ``KAIROS_PORT``        — TCP port to listen on (default ``8765``).
* ``KAIROS_DB_PATH``     — absolute path of the SQLite file. Translated
                           into ``DATABASE_URL`` for ``Settings``.
* ``KAIROS_STORAGE_DIR`` — directory the local object store should use.
                           Translated into ``STORAGE_LOCAL_ROOT``.

Anything else from the ``Settings`` model is still honoured via its
native ``UPPER_CASE`` env name (e.g. ``OPENAI_API_KEY``).
"""

from __future__ import annotations

import multiprocessing
import os
from pathlib import Path


def _bootstrap_env() -> tuple[str, int]:
    host = os.environ.get("KAIROS_HOST", "127.0.0.1")
    port = int(os.environ.get("KAIROS_PORT", "8765"))

    db_path = os.environ.get("KAIROS_DB_PATH")
    if db_path:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        # ``Settings`` reads env case-insensitively, so this is the
        # canonical pydantic-settings name for ``database_url``.
        os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path}"

    storage_dir = os.environ.get("KAIROS_STORAGE_DIR")
    if storage_dir:
        Path(storage_dir).mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("STORAGE_LOCAL_ROOT", storage_dir)

    # A bundled single-user install defaults to no auth — the user can
    # flip this on by exporting ``AUTH_ENABLED=true`` in their shell or
    # via a future "preferences" UI.
    os.environ.setdefault("AUTH_ENABLED", "false")

    # Tauri 2 serves the WebView from the ``tauri://localhost`` (macOS,
    # Linux) and ``http://tauri.localhost`` (Windows) origins. Add both
    # so ``credentials: include`` round-trips correctly.
    os.environ.setdefault(
        "CORS_ORIGINS",
        "tauri://localhost,http://tauri.localhost,"
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    os.environ.setdefault("APP_ENV", "desktop")
    os.environ.setdefault("SEED_ON_STARTUP", "true")
    return host, port


def main() -> None:
    # Required for PyInstaller-frozen apps that fork worker processes
    # (uvicorn doesn't on a single-worker run, but the standard library
    # may still spawn helper processes).
    multiprocessing.freeze_support()

    host, port = _bootstrap_env()

    # Deferred import: PyInstaller picks up uvicorn's hidden imports
    # (loops, protocols, lifespan) when the import lives inside this
    # module rather than at top-level — keeps the sidecar binary lean.
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        log_level="info",
        access_log=False,
        # Single worker is plenty for a desktop install. Multiple
        # workers would each open their own sqlite handle.
        workers=1,
    )


if __name__ == "__main__":
    main()
