#!/usr/bin/env bash
#
# Build the Kairos FastAPI backend into a single-file executable and
# drop it at ``src-tauri/binaries/kairos-api-<host-target-triple>`` so
# Tauri's ``bundle.externalBin`` mechanism picks it up at bundle time
# and ships it inside ``Kairos.app`` (or the equivalent on
# Linux/Windows).
#
# How Tauri picks the right binary at bundle time: it appends the host
# Rust target triple (``aarch64-apple-darwin``, ``x86_64-pc-windows-msvc``,
# etc.) plus ``.exe`` on Windows.  We follow the same convention here so
# you can cross-compile by exporting ``TARGET_TRIPLE`` before running
# this script.
#
# Idempotent: re-running rebuilds in place without scrubbing the venv,
# so iteration is cheap.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TAURI_DIR="$(cd "$HERE/.." && pwd)"
BACKEND_DIR="$(cd "$TAURI_DIR/../../backend" && pwd)"
BIN_DIR="$TAURI_DIR/binaries"
mkdir -p "$BIN_DIR"

TARGET_TRIPLE="${TARGET_TRIPLE:-$(rustc -vV | sed -n 's|host: ||p')}"
EXT=""
case "$TARGET_TRIPLE" in
  *windows*) EXT=".exe" ;;
esac
OUT="$BIN_DIR/kairos-api-$TARGET_TRIPLE$EXT"

echo "▶ Building Kairos API sidecar"
echo "    target : $TARGET_TRIPLE"
echo "    output : $OUT"

cd "$BACKEND_DIR"

# Use a dedicated venv so we don't pollute the user's main `uv sync`
# environment with PyInstaller and its build artefacts.
VENV="$BACKEND_DIR/.venv-sidecar"
if [ ! -d "$VENV" ]; then
  echo "▶ Creating sidecar venv at $VENV"
  uv venv "$VENV" --python 3.12
fi

# shellcheck disable=SC1091
source "$VENV/bin/activate"

# Install backend in editable mode + PyInstaller. Re-runs are fast
# because uv's cache hits.
uv pip install --quiet -e ".[desktop]"

# Wipe stale build artefacts before we freeze. PyInstaller is finicky
# about leftover ``build/`` directories.
rm -rf build dist

# Hidden-import list covers the modules that PyInstaller's static
# analyser misses because they're loaded by string at runtime: aiosqlite
# is the SQLAlchemy dialect driver, passlib's bcrypt handler is loaded
# by name, uvicorn picks an event-loop / protocol / lifespan
# implementation at boot.
pyinstaller \
  --noconfirm \
  --clean \
  --onefile \
  --name kairos-api \
  --hidden-import aiosqlite \
  --hidden-import passlib.handlers.bcrypt \
  --hidden-import bcrypt \
  --hidden-import uvicorn.logging \
  --hidden-import uvicorn.loops.auto \
  --hidden-import uvicorn.loops.asyncio \
  --hidden-import uvicorn.protocols \
  --hidden-import uvicorn.protocols.http \
  --hidden-import uvicorn.protocols.http.auto \
  --hidden-import uvicorn.protocols.http.h11_impl \
  --hidden-import uvicorn.protocols.websockets \
  --hidden-import uvicorn.protocols.websockets.auto \
  --hidden-import uvicorn.lifespan \
  --hidden-import uvicorn.lifespan.on \
  --collect-submodules app \
  --collect-submodules alembic \
  --collect-submodules sqlalchemy \
  --collect-data alembic \
  --add-data "alembic:alembic" \
  --add-data "alembic.ini:." \
  app/desktop_launcher.py

mv "$BACKEND_DIR/dist/kairos-api$EXT" "$OUT"
chmod +x "$OUT"

deactivate

SIZE="$(du -h "$OUT" | cut -f1)"
echo "✔ Built sidecar: $OUT ($SIZE)"
