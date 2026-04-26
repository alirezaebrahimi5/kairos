# Kairos desktop (Tauri 2)

The desktop shell wraps the existing Next.js frontend in a native
WebView — WKWebView on macOS, WebView2 on Windows, WebKitGTK on Linux
— and bundles the FastAPI backend inside the same `.app` so the user
gets a true single-binary experience.

```
Kairos.app/
└── Contents/
    └── MacOS/
        ├── kairos       ← Rust shell (~10 MB)
        └── kairos-api   ← PyInstaller-frozen FastAPI (~33 MB)
```

On boot, `kairos` spawns `kairos-api` as a *sidecar* subprocess (bound
to `127.0.0.1:8765`) and kills it when the main window closes.

## Run it in dev

```sh
# From the repo root:
npm run tauri:dev
```

In dev mode the Rust shell points at `http://localhost:3000` (the
Next.js dev server) and **does not** start the bundled sidecar — you
still want `uv run uvicorn app.main:app` in another terminal so hot
reloads on the backend work the way you expect.

## Build installers

```sh
npm run tauri:build
```

`tauri.conf.json > build.beforeBuildCommand` does two things in order:

1. `bash src-tauri/scripts/build-sidecar.sh` — runs PyInstaller against
   `app/desktop_launcher.py` in a dedicated `.venv-sidecar` and drops
   the resulting binary at
   `src-tauri/binaries/kairos-api-<target-triple>`. Tauri picks that up
   via `bundle.externalBin`.
2. `npm run build` — Next.js static export into `../out/` (which
   `bundle.frontendDist` embeds into the shell).

Then Tauri links the Rust shell + embedded HTML + sidecar into a
single platform bundle:

- macOS → `.app` + `.dmg`
- Windows → `.msi` + `.exe` (NSIS)
- Linux → `.deb` + `.AppImage`

Cross-compile by exporting `TARGET_TRIPLE` before running the script;
the output filename is what Tauri greps for at bundle time.

### Prerequisites for the sidecar build

- **Rust** (already required by Tauri).
- **`uv`** on `PATH` — used to provision the Python env.
- **Python 3.12** — fetched automatically by `uv venv --python 3.12`.
- No manual `pip install` steps; everything is in
  `src/backend/pyproject.toml` under `[project.optional-dependencies]
  desktop`.

## Data locations

The Rust shell tells the sidecar to use the OS-standard app-data
directory via env vars set in `src/lib.rs`:

| OS      | SQLite DB                                                            | Drive storage |
| ------- | -------------------------------------------------------------------- | ------------- |
| macOS   | `~/Library/Application Support/app.kairos.desktop/kairos.db`         | `…/storage/`  |
| Linux   | `~/.local/share/app.kairos.desktop/kairos.db`                        | `…/storage/`  |
| Windows | `%APPDATA%\app.kairos.desktop\kairos.db`                             | `…/storage/`  |

Delete that directory to reset the install to factory defaults.

## Icons

Drop a single 1024×1024 PNG into `src-tauri/icons/icon.png` and run
`npm run tauri:icon` — Tauri produces every platform-specific size
(`.icns`, `.ico`, 32/128/512 PNGs). Those derivative files are
gitignored; a CI recipe should regenerate them from the source PNG.

## Frontend integration

Components that want desktop-only behaviour call
[`lib/desktop.ts`](../lib/desktop.ts):

- `isDesktop()` — cheap Tauri check (safe in SSR).
- `getDesktopAppInfo()` — Rust-side name/version via `invoke()`.
- `saveBlobToDisk()` — unified Save-As. Native dialog under Tauri,
  the standard anchor-download trick in the browser.

API base URL resolution lives in [`lib/api.ts`](../lib/api.ts):
the web build hits `127.0.0.1:8000` (dev uvicorn), the desktop build
auto-detects Tauri and hits `127.0.0.1:8765` (the sidecar).
`NEXT_PUBLIC_API_BASE_URL` overrides both, so the same desktop bundle
can be pointed at a remote hosted backend if you want.

## Troubleshooting

**"Load failed" / "Couldn't save …" toasts in the built app.** The
sidecar didn't come up. Look at `~/Library/Logs/Kairos/` (macOS) or
launch the app from a terminal with
`/Applications/Kairos.app/Contents/MacOS/kairos` — the sidecar's
stdout/stderr relays there prefixed with `[kairos-api]`.

**Port 8765 is occupied.** Change `KAIROS_API_PORT` in both
`src/lib.rs` and `DESKTOP_API_PORT` in `lib/api.ts`, rebuild. A
free-port lookup would be a ~30-line diff in `start_sidecar`.

**The sidecar is unsigned on macOS.** `tauri build` re-signs the
shell but PyInstaller's output is ad-hoc signed. For distribution
you'll need to codesign `Contents/MacOS/kairos-api` with your
Developer ID before running `tauri build`, or extend the build script
to do it inline.
