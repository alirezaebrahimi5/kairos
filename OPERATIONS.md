# Operating Kairos

Short operator handbook — how to run Kairos, back it up, restore it, and
wire a second user into the installation. If you just want to hack on
the code, start with `DEVELOPER_GUIDE.md` instead.

---

## Backups

Kairos keeps everything in a single SQLite file at
`src/backend/kairos.db` (path configurable via `DATABASE_URL`). The data
is tiny — a healthy install is low megabytes — so the pragmatic policy
is "just snapshot the whole file, nightly, keep a week".

### Manual snapshot

```bash
cd src/backend
uv run python -m scripts.backup_db --output ./backups --keep 7
```

This uses SQLite's online backup API, so it is safe to run while the
app is serving traffic. The output file is a fully valid
`kairos-YYYYMMDDTHHMMSSZ.db` you can open directly with `sqlite3`.

Flags:

- `--output DIR` — where to write snapshots. Defaults to `./backups`.
- `--keep N` — retain the N most recent snapshots. `0` keeps all.
- `--dry-run` — log what would happen without touching disk.

### Scheduling (cron)

```cron
# Nightly at 03:15 local time. Adjust paths to match your deploy.
15 3 * * * cd /srv/kairos/src/backend && /usr/local/bin/uv run python -m scripts.backup_db --output /srv/kairos/backups --keep 14 >> /var/log/kairos-backup.log 2>&1
```

### Scheduling (launchd, macOS)

Drop a plist at `~/Library/LaunchAgents/dev.kairos.backup.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>dev.kairos.backup</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/sh</string>
    <string>-lc</string>
    <string>cd $HOME/kairos/src/backend &amp;&amp; uv run python -m scripts.backup_db --output $HOME/kairos/backups --keep 14</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>3</integer><key>Minute</key><integer>15</integer></dict>
  <key>StandardOutPath</key><string>/tmp/kairos-backup.log</string>
  <key>StandardErrorPath</key><string>/tmp/kairos-backup.log</string>
</dict></plist>
```

Then `launchctl load ~/Library/LaunchAgents/dev.kairos.backup.plist`.

### Restore

A restore is a file copy:

```bash
# Stop the backend first so nothing is writing.
cp /srv/kairos/backups/kairos-20260420T031500Z.db /srv/kairos/src/backend/kairos.db
```

On next boot the app runs its idempotent lightweight migrations over
whatever schema the snapshot had, so restoring an older snapshot into a
newer binary is safe. The reverse (newer snapshot into older binary)
is not — avoid it.

### Whole-install zip (HTTP)

`scripts.backup_db` snapshots only the SQLite file. When you want a
single archive containing *everything* — DB plus the object-store tree
that Drive writes bytes into — the API gives you one:

```bash
# Export: writes a .zip with manifest.json + kairos.db + storage/…
curl -s -b cookies.txt -OJ "$API/api/v1/backup/export"

# Restore (destructive — replaces the live DB).  The previous database
# is preserved as kairos.db.pre-restore-<timestamp> so you can roll back
# by hand.
curl -s -b cookies.txt -X POST \
  -F "file=@kairos-backup-20260424T201500Z.zip" \
  "$API/api/v1/backup/restore"
```

The restore endpoint runs Alembic `upgrade head` on the restored DB
before returning, so restoring an older archive into a newer binary is
safe. The archive is versioned (`archive_version` in `manifest.json`)
and the server refuses anything newer than it understands.

### Per-space export / import

For "I want to move one workspace to another install" (or to email a
colleague a snapshot of just their space), use the API instead of a
file copy:

```bash
# Export
curl -s -b cookies.txt "$API/api/v1/spaces/$SPACE_ID/export" > space.json

# Import into the destination
curl -s -b cookies.txt -H 'Content-Type: application/json' \
  -d @space.json \
  "$DEST_API/api/v1/spaces/$SPACE_ID/import"
```

Import is idempotent: entities whose ids already exist in the target
space are skipped, not overwritten. This lets you re-run the same
payload safely after a partial failure.

---

## Auth modes

`AUTH_ENABLED` is a feature flag so that an existing single-user
install keeps working:

| Setting | Behaviour |
|---|---|
| `AUTH_ENABLED=false` (default) | No login. All spaces visible to anyone who can reach the API. Suitable for a single operator on localhost. |
| `AUTH_ENABLED=true` | All entity endpoints require a session cookie. Spaces are scoped to their owner. Register at `POST /api/v1/auth/register`, log in at `POST /api/v1/auth/login`. |

To migrate an existing install into multi-user mode:

1. Set `AUTH_ENABLED=true` in the backend env.
2. Restart the backend. The idempotent migration creates the `users`
   and `auth_sessions` tables if they do not exist, and adds a nullable
   `owner_id` column to `spaces`.
3. The first user to `POST /api/v1/auth/register` takes ownership of
   existing un-owned spaces the next time they open them (legacy spaces
   have `owner_id=NULL`, which is visible to any authenticated user
   until explicitly claimed).

---

## Observability

- Logs are JSON lines on stdout. Each log record carries `request_id`,
  plus `user_id` / `space_id` when available. Ship them to whatever
  aggregator you prefer; nothing Kairos-specific is required.
- Every response sets `X-Request-ID`. Echo this back in bug reports.
- Health check: `GET /api/v1/health`.

---

## Database migrations

Schema changes flow through Alembic (`src/backend/alembic/`). On boot the
app auto-upgrades to `head`:

- **Fresh DB:** `alembic upgrade head` creates every table and records
  the current revision.
- **Pre-Alembic DB** (tables exist, no `alembic_version` table): the
  app stamps it at `head` once, so no schema change is attempted;
  subsequent upgrades apply as normal.
- **Alembic-tracked DB:** plain `upgrade head`. No-op when current.

To create a new revision while developing:

```bash
cd src/backend
uv run alembic revision --autogenerate -m "short description"
# Hand-review the generated file, then:
uv run alembic upgrade head
```

Downgrade is supported per-revision but is not exercised on the boot
path — roll back by restoring a snapshot instead when things go wrong.

---

## API limits

Two cheap self-hosted safeguards run as middleware on every request:

| Setting | Default | What it does |
|---|---|---|
| `MAX_REQUEST_BYTES` | `26214400` (25 MiB) | Reject requests whose declared `Content-Length` exceeds this with `413 REQUEST_TOO_LARGE`. Set to `0` to disable. |
| `RATE_LIMIT_PER_MINUTE` | `600` | Per-client-IP fixed-window limiter. Hit the cap → `429 RATE_LIMITED` with a `Retry-After` header. Set to `0` to disable. |

Health (`/api/v1/health`, `/api/v1/ready`) and metrics (`/metrics`) are
always exempt from rate limits so probes stay reliable.  When the
backend sits behind a reverse proxy, the limiter reads the first
address in `X-Forwarded-For`; make sure your proxy strips untrusted
values or an attacker can spoof the header and evade the cap.

---

## Desktop shell

The `src/frontend/src-tauri/` crate wraps the Next.js frontend in a
Tauri 2 native window **and bundles the FastAPI backend as a sidecar**
so the end user gets a single double-click experience with no
separate backend process to manage.

```bash
# Dev — hot-reloads frontend, rebuilds Rust on code changes.
# Expects `uv run uvicorn app.main:app` in another terminal (dev
# mode does NOT launch the bundled sidecar).
npm run tauri:dev

# Production installers. Runs PyInstaller to freeze the backend into
# `src-tauri/binaries/kairos-api-<triple>`, then builds the Rust
# shell + static frontend into platform-native bundles
# (.dmg/.msi/.AppImage/…).
npm run tauri:build
```

Both commands delegate to `src/frontend/package.json`.

### How the all-in-one bundle works

At bundle time `tauri.conf.json > build.beforeBuildCommand` runs
`bash src-tauri/scripts/build-sidecar.sh && npm run build`.  The
sidecar script uses `uv` to provision a throw-away venv, installs the
backend with the `desktop` optional-dependency group (`pyinstaller`),
and freezes `app/desktop_launcher.py` into a single-file executable.
Tauri's `bundle.externalBin` then embeds that binary alongside the
Rust shell.

At runtime the Rust shell (`src/lib.rs`) spawns the sidecar with
OS-correct paths:

| Env var              | Value                                                           |
| -------------------- | --------------------------------------------------------------- |
| `KAIROS_HOST`        | `127.0.0.1`                                                     |
| `KAIROS_PORT`        | `8765`                                                          |
| `KAIROS_DB_PATH`     | `<app_data_dir>/kairos.db`                                      |
| `KAIROS_STORAGE_DIR` | `<app_data_dir>/storage`                                        |

`app_data_dir` resolves per-OS:

- macOS → `~/Library/Application Support/app.kairos.desktop/`
- Linux → `~/.local/share/app.kairos.desktop/`
- Windows → `%APPDATA%\app.kairos.desktop\`

Deleting that directory resets the install to factory defaults.
Alembic runs on every sidecar boot, so upgrading the app to a new
release with new schema revisions just works — no manual migration
step.

The frontend auto-detects Tauri (`window.__TAURI_INTERNALS__`) and
hits `127.0.0.1:8765`; the web build still hits the dev uvicorn on
`:8000`. Set `NEXT_PUBLIC_API_BASE_URL` at build time to point the
desktop build at a remote hosted backend instead.

Prereqs for `npm run tauri:build`: `rustc`, `uv`, a cross-platform C
toolchain (Xcode CLT on macOS, MSVC build tools on Windows, GCC on
Linux). The sidecar itself is unsigned out of the box — for macOS
distribution you'll want to codesign `Contents/MacOS/kairos-api`
before bundling; see `src/frontend/src-tauri/README.md` for details.

Icons live in `src-tauri/icons/`; regenerate them from a 1024×1024
source PNG with `npm --prefix src/frontend run tauri:icon`.
