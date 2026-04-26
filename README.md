# Kairos — your all-in-one workspace

Kairos is a Google-Workspace-style productivity suite that brings **Docs, Sheets, Slides, Mail, Drive, Calendar and Notes** together under one roof — laid out in the familiar app-grid pattern people already know from Google Workspace, but layered on top of an **Obsidian / Anytype-class knowledge graph**: wiki-links, backlinks, daily notes, tasks, templates, slash commands, a graph view, and a global command palette.

Every tool lives inside switchable **Spaces** (e.g. _Personal_, _Work_, _Studies_). Each space keeps its own documents, files, events, notes and mail so your life and work never bleed into each other.

It runs three ways:

| Install path        | Best for                                              | One command                              |
| ------------------- | ----------------------------------------------------- | ---------------------------------------- |
| **Desktop app**     | End users — single double-click, no setup             | `npm run tauri:build`, then open `Kairos.app` |
| **Local dev**       | Hacking on the code — three live-reload services      | `npm run install:all && npm run dev`     |
| **Self-hosted**     | One-or-few-user box on the network                    | `npm run build && npm start` behind a reverse proxy |

The desktop bundle is **a single binary** — the Rust shell embeds the static frontend and spawns the FastAPI backend as a sidecar subprocess on `127.0.0.1:8765`. No separate "start the server" step.

---

## What's inside

### The seven core apps

| App     | What it's for                                                                      |
| ------- | ---------------------------------------------------------------------------------- |
| Docs    | Long-form writing with live Markdown preview + split view, slash commands, wiki-links |
| Sheets  | Spreadsheets with an editable, expandable grid + a real formula engine             |
| Slides  | Presentations with thumbnails, per-slide backgrounds                               |
| Mail    | Inbox / Starred / Sent / Drafts / Trash + compose panel; optional IMAP/SMTP sync   |
| Drive   | Folders, text files, uploads with drag+drop; optional S3-compatible object store   |
| Calendar | Month view, day detail pane, event create / edit / delete; optional CalDAV sync   |
| Notes   | Quick notes with tags, Markdown preview, wiki-links, backlinks                     |

### The knowledge layer (Obsidian / Anytype-class)

| Surface           | What it does                                                                                                                |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------- |
| **Wiki links**    | `[[Title]]` and `[[Title\|alias]]` across Notes and Docs. Unresolved links render dashed and clickable — one click creates the missing note. |
| **Backlinks**     | "Linked from" panel under every doc and note with contextual snippets.                                                      |
| **Graph view**    | `/graph` — canvas-based force-directed layout of the entire wiki-link network. Drag, click for node sidebar, double-click to open. |
| **Daily notes**   | `/daily` — one note per day, prev/next nav, date picker. Auto-created from your active Daily template; link with `[[2026-04-24]]`. |
| **Tasks inbox**   | `/tasks` — every `- [ ]` across notes and docs in one place. Filter by status / source / tag; toggling writes back to the source line. Inline `#tag`, `@today`, `@2026-05-01` metadata. |
| **Tags index**    | `/tags` — faceted navigation across every `#hashtag` and explicit tag in the active space.                                  |
| **Templates**     | `/templates` — built-in set (Meeting / Weekly review / Project brief / Book notes / Idea / Gratitude / Journal…) plus your own; `{{date}}` / `{{time}}` / `{{cursor}}` placeholders; picker opens automatically on "New". |
| **Objects**       | `/objects` — Anytype-style typed objects with custom relations.                                                              |
| **Slash commands** | Type `/` in any editor (Docs / Notes / Daily) for headings, lists, tasks, tables, quotes, wiki-links, tags, dates, code blocks, and any of your templates. |
| **Quick capture** | `⇧⌘N` (or the floating ⚡ button) — modal capture from anywhere, no navigation. First line = title; `#tag` anywhere populates tags. |
| **Search**        | `/api/v1/search` is backed by **SQLite FTS5** — porter-stemmed, accent-folded full-text across docs, notes, events, mail, drive, sheets and decks. Falls back to substring scan when FTS5 is unavailable. Results merged into the `⌘K` palette under "Server results". |
| **Trash**         | `/trash` — recover deleted items.                                                                                            |

### Top bar + global UX

- **Space switcher** — pick / create / edit / delete spaces (emoji + colour).
- **Command palette** (`⌘K`) — fuzzy-search docs, notes, events, mail, drive, tasks, templates, tags; jump to any app; toggle theme; switch space; create new items. Operators: `tag:work`, `kind:note`, `in:Personal`, `#idea`, `>` for actions-only.
- **App launcher** (waffle) — jump between apps from anywhere.
- **Theme toggle** — instant dark / light, remembered.
- **Home** — landing page with the app grid + "Upcoming events" + "Recent docs".

### AI assistant (chatbot, MCP-aware)

A floating widget in the lower-right corner. It:

1. Pings `GET /api/v1/health` for a live connection indicator.
2. Posts each message to `POST /api/v1/chat`.
3. The backend's **rule-based intent router** (`application/chat/intents.py`) parses natural language into a typed `Intent` and dispatches to the right use case (`note_create`, `event_create` with date/time extraction, `mail_draft`, `space_summary`, …).
4. The frontend mirrors each returned action into the local store so the UI updates instantly without a refetch.

The same use cases are also exposed as **MCP tools** at `http://127.0.0.1:8001` (`space_create`, `doc_list`, `event_update`, `mail_send`, `chat`, …) plus resources (`kairos://spaces`, `kairos://app-index`) and prompt templates (`kairos_daily_briefing`, `kairos_capture_idea`, `kairos_prepare_meeting`) so external AI clients can drive Kairos over streamable HTTP.

### Operator features

| Surface               | What it does                                                                                                       |
| --------------------- | ------------------------------------------------------------------------------------------------------------------ |
| **Auth**              | Optional. `AUTH_ENABLED=true` turns on session cookies, registration, and `owner_id` scoping on every entity. Default mode is single-user with no login. |
| **Backups (HTTP)**    | `GET /api/v1/backup/export` → `.zip` of DB + Drive object store + `manifest.json`. `POST /api/v1/backup/restore` swaps the live DB atomically (preserves the prior file as `kairos.db.pre-restore-<ts>`). |
| **Backups (CLI)**     | `uv run python -m scripts.backup_db --output ./backups --keep 7` — uses SQLite's online backup API, safe while serving traffic. |
| **Per-space export**  | `GET /api/v1/spaces/{id}/export` → JSON; `POST /api/v1/spaces/{id}/import` is idempotent (skips existing IDs).     |
| **Migrations**        | Alembic auto-runs `upgrade head` on boot. Pre-Alembic DBs are stamped once. New revision: `uv run alembic revision --autogenerate -m "…"`. |
| **API limits**        | Per-IP fixed-window rate limit (`RATE_LIMIT_PER_MINUTE=600`) + body-size cap (`MAX_REQUEST_BYTES=25 MiB`). Health and metrics are exempt. |
| **Optimistic concurrency** | Every mutating endpoint returns / requires `ETag` / `If-Match`. Stale writes get `409 STALE_WRITE`; the frontend store retries after refetching. |
| **Observability**     | JSON-line logs with `request_id` / `user_id` / `space_id` context. Every response carries `X-Request-ID`. Optional Prometheus `/metrics` (gateable behind `METRICS_TOKEN`). |
| **Provider integrations** | SMTP (outbound mail), IMAP (inbound sync), CalDAV (calendar sync), S3-compatible object store (Drive). All optional; localhost-only out of the box. |

For deep operator topics — backup scheduling, multi-user migration, restore procedure — see [`OPERATIONS.md`](OPERATIONS.md).

---

## Run it

### Desktop app (recommended for end users)

Builds a single `.app` / `.dmg` / `.msi` / `.AppImage` containing both the Rust shell and a PyInstaller-frozen FastAPI sidecar. After install it's a true double-click app — no terminal, no separate backend.

```bash
npm run install:all
npm run tauri:build
# macOS — install:
cp -R src/frontend/src-tauri/target/release/bundle/macos/Kairos.app /Applications/
```

Prereqs: Node ≥ 18, [`uv`](https://docs.astral.sh/uv/) (Python ≥ 3.12), Rust toolchain, platform C toolchain (Xcode CLT / MSVC / GCC).

The built bundle is ~44 MB on macOS (12 MB Rust shell + 33 MB Python sidecar). Data lives at:

| OS      | Path                                                  |
| ------- | ----------------------------------------------------- |
| macOS   | `~/Library/Application Support/app.kairos.desktop/`   |
| Linux   | `~/.local/share/app.kairos.desktop/`                  |
| Windows | `%APPDATA%\app.kairos.desktop\`                       |

Delete that directory to reset to factory defaults. See [`src/frontend/src-tauri/README.md`](src/frontend/src-tauri/README.md) for the full desktop architecture.

### Local dev (three live-reload services)

```bash
npm run install:all   # installs concurrently, frontend deps, backend uv-sync
npm run dev           # starts API + MCP + Web in parallel
```

| Prefix  | Service                                | URL                       |
| ------- | -------------------------------------- | ------------------------- |
| `[api]` | FastAPI REST + Swagger (auto-reload)   | <http://127.0.0.1:8000>   |
| `[mcp]` | FastMCP streamable-HTTP (auto-reload)  | <http://127.0.0.1:8001>   |
| `[web]` | Next.js (Turbopack)                    | <http://localhost:3000>   |

`Ctrl+C` once stops everything. The SQLite database at `src/backend/kairos.db` seeds itself with Personal + Work spaces on first boot.

Sanity checks:

```bash
curl http://127.0.0.1:8000/api/v1/health    # → {"status":"ok"}
curl http://127.0.0.1:8000/api/v1/spaces    # → seeded Personal + Work
open http://127.0.0.1:8000/docs             # Swagger UI
```

Run a single service:

```bash
npm run dev:api   # only the FastAPI backend
npm run dev:mcp   # only the FastMCP server
npm run dev:web   # only the Next.js frontend
```

### Self-hosted production

```bash
npm run build     # Next.js production build
npm start         # api + mcp + web in production mode
```

Put it behind a reverse proxy (nginx / Caddy), set `AUTH_ENABLED=true`, set `MAX_REQUEST_BYTES` and `RATE_LIMIT_PER_MINUTE` to taste, schedule [`scripts.backup_db`](OPERATIONS.md#manual-snapshot) nightly, and you're done.

### End-to-end smoke test

```bash
npm run test:e2e:install   # one-time: installs Playwright browsers
npm run test:e2e           # boots full stack, creates a note, reloads, asserts persistence
```

---

## Persistence

Every space — including docs, sheets, slides, mail, drive items, calendar events, notes, objects — is stored in a single SQLite database (`src/backend/kairos.db` in dev; `<app_data_dir>/kairos.db` in the desktop app). Schema migrations are managed by Alembic and run automatically on boot.

Drive byte content goes through an **`ObjectStore` port** with two implementations: a local-filesystem store (default, writes under `STORAGE_LOCAL_ROOT`) and an S3-compatible store (set `STORAGE_BACKEND=s3` and the `S3_*` settings).

The frontend holds an in-memory mirror of the active space's data and a tiny `localStorage` cache (theme + templates only, key `kairos.state.v2`). Every write is **optimistic + ETagged**:

1. UI updates immediately with a client-generated UUID.
2. Background `POST/PATCH/DELETE` round-trips with `If-Match` from the cached ETag.
3. On `409 STALE_WRITE` the store refetches the offending entity and surfaces a toast.
4. If the backend is offline on boot, the UI falls back to the last hydrated snapshot and logs a warning — no data is lost.

---

## Architecture

Kairos is split into a **Clean-Architecture backend** shared by REST, MCP and the desktop sidecar, and a **React/Next.js frontend** that uses it.

```
┌─────────────────────────── Frontend (Next.js, static export) ─────────────┐
│  App Router pages (Docs / Sheets / Slides / Mail / Drive / Calendar …)    │
│  StoreProvider (React Context, hydrated from backend, optimistic + ETag)  │
│  Chatbot + every page ──► lib/api.ts  ──►  /api/v1/*                      │
└───────────────────────────────────┬───────────────────────────────────────┘
                                    │ HTTP (JSON, ETag/If-Match, cookie session)
┌───────────────────────────────────▼───────────────────────────────────────┐
│  Interfaces layer                                                          │
│   • interfaces/api/v1/*  — FastAPI routers (auth, backup, search, chat,    │
│     spaces, docs, notes, sheets, slides, mail, drive, calendar, trash,     │
│     objects, accounts)                                                     │
│   • interfaces/api/{limits,metrics,errors}.py — middleware                 │
│   • interfaces/mcp/*     — FastMCP tools / resources / prompts             │
├────────────────────────────────────────────────────────────────────────────┤
│  Application layer  (use cases, ports, DTOs, UoW)                          │
│   • application/<context>/use_cases.py                                     │
│   • application/chat/     — intent router + Chat use case                  │
│   • application/drive/ports.py — ObjectStore protocol                      │
├────────────────────────────────────────────────────────────────────────────┤
│  Domain layer       (entities, value objects, domain errors — pure)        │
│   • domain/spaces, docs, notes, calendar, drive, mail, sheets, slides,     │
│     auth, accounts, objects, trash, shared                                 │
├────────────────────────────────────────────────────────────────────────────┤
│  Infrastructure     (SQLAlchemy ORM + Alembic, repositories, providers)    │
│   • SqlAlchemyUnitOfWork wires all repositories on a single AsyncSession   │
│   • storage/{local,s3}.py — ObjectStore implementations                    │
│   • mail/{smtp,imap}.py, calendar/caldav.py — provider adapters            │
│   • search/fts.py — SQLite FTS5 indexer                                    │
└────────────────────────────────────────────────────────────────────────────┘
```

Dependency rule: **domain ← application ← infrastructure / interfaces**. The domain imports nothing from the outer rings. Use cases depend only on repository _ports_ (protocols), never on SQLAlchemy. The REST API, the MCP server and the chatbot all execute the exact same business logic.

For the deeper architecture story (how to add a new bounded context, where ports live, how the Unit of Work commits) see [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md).

### Frontend layout

```
src/frontend/
├─ app/                       ← Next.js App Router (static-exported)
│  ├─ layout.tsx              ← Root layout + <Providers>
│  ├─ page.tsx                ← Home (app grid + upcoming / recent)
│  ├─ login/, register/       ← Auth pages (only used when AUTH_ENABLED=true)
│  ├─ docs/, sheets/, slides/ ← List + edit?id=<uuid> pages (query-param routing
│  │                            for static-export compatibility with Tauri)
│  ├─ mail/, drive/, calendar/, notes/, daily/, graph/, tags/, tasks/,
│  │  templates/, trash/, objects/
│  └─ globals.css             ← CSS variables for light / dark themes
├─ components/
│  ├─ Providers.tsx           ← <StoreProvider> + auth provider + chatbot
│  ├─ TopBar.tsx              ← Space switcher, theme toggle, waffle launcher
│  ├─ CommandPalette.tsx      ← Global ⌘K palette
│  ├─ SlashEditor.tsx         ← Textarea-replacement with / menu
│  ├─ TemplatePicker.tsx, QuickCapture.tsx, Markdown.tsx, Backlinks.tsx
│  └─ Chatbot.tsx
├─ lib/
│  ├─ api.ts                  ← Tauri-aware fetch helper, ETag cache, 401/409 handling
│  ├─ store.tsx               ← React Context store + localStorage migration
│  ├─ desktop.ts              ← Tauri detection + native Save-As
│  ├─ links.ts, useLinkIndex.ts, tasks.ts, templates.ts
│  └─ types.ts, apps.tsx
├─ src-tauri/                 ← Tauri 2 desktop shell (Rust)
└─ tests/e2e/                 ← Playwright smoke tests
```

### Backend layout

```
src/backend/app/
├─ main.py                   ← FastAPI factory: CORS, lifespan, middleware stack
├─ mcp_main.py               ← FastMCP streamable-HTTP entrypoint
├─ desktop_launcher.py       ← Entry point for the PyInstaller-frozen sidecar
├─ config.py                 ← Pydantic Settings (env-driven)
├─ domain/                   ← Pure entities, value objects, domain errors
├─ application/              ← Use cases, DTOs, repository ports, UoW protocol
├─ infrastructure/
│  ├─ db/                    ← SQLAlchemy base, session, ORM models, Alembic startup
│  ├─ repositories/          ← SqlAlchemy<Context>Repository implementations
│  ├─ storage/               ← Local + S3 ObjectStore impls
│  ├─ mail/, calendar/       ← SMTP / IMAP / CalDAV provider adapters
│  ├─ search/                ← FTS5 indexer + rebuild
│  ├─ unit_of_work.py
│  └─ bootstrap.py           ← Seeds default Personal + Work spaces
├─ interfaces/
│  ├─ api/                   ← FastAPI routers, schemas, middleware (limits/metrics/errors)
│  └─ mcp/                   ← FastMCP tools, resources, prompts
└─ alembic/                  ← Migration scripts
```

---

## Configuration

All backend settings read from env (and `src/backend/.env` in dev). Most have sensible defaults — only `AUTH_ENABLED`, `KAIROS_ADMIN_*`, `STORAGE_BACKEND`, and the provider configs typically need touching.

### Core

| Variable              | Default                              | Notes                                             |
| --------------------- | ------------------------------------ | ------------------------------------------------- |
| `APP_ENV`             | `local`                              |                                                   |
| `CORS_ORIGINS`        | `http://localhost:3000`              | Comma-separated; desktop adds `tauri://localhost` automatically |
| `DATABASE_URL`        | `sqlite+aiosqlite:///./kairos.db`    | Postgres URL also supported                       |
| `DATABASE_ECHO`       | `false`                              | SQLAlchemy SQL logging                            |
| `SEED_ON_STARTUP`     | `true`                               | Creates Personal + Work on empty DB               |
| `MCP_HTTP_URL`        | `http://127.0.0.1:8001`              | Advertised to the frontend                        |

### Auth

| Variable                | Default       | Notes                                                              |
| ----------------------- | ------------- | ------------------------------------------------------------------ |
| `AUTH_ENABLED`          | `false`       | When `true`, every non-public endpoint requires a session cookie.  |
| `AUTH_COOKIE_NAME`      | `kairos_session` |                                                                 |
| `AUTH_COOKIE_SECURE`    | `false`       | Flip to `true` over HTTPS.                                         |
| `AUTH_COOKIE_SAMESITE`  | `lax`         |                                                                    |
| `AUTH_SESSION_TTL_DAYS` | `30`          |                                                                    |
| `KAIROS_ADMIN_EMAIL`    | _(unset)_     | When set together with `KAIROS_ADMIN_PASSWORD`, the admin user is bootstrapped on first boot. |
| `KAIROS_ADMIN_PASSWORD` | _(unset)_     |                                                                    |
| `ALLOW_REGISTRATION`    | `true`        | Set to `false` to lock down `POST /api/v1/auth/register`.          |

### Object storage (Drive)

| Variable                | Default      | Notes                                                            |
| ----------------------- | ------------ | ---------------------------------------------------------------- |
| `STORAGE_BACKEND`       | `local`      | `local` or `s3`.                                                 |
| `STORAGE_LOCAL_ROOT`    | `./storage`  | Directory the local backend writes under.                        |
| `S3_BUCKET`             | _(unset)_    | Required when `STORAGE_BACKEND=s3`. Works with MinIO / R2 / Wasabi via `S3_ENDPOINT_URL`. |
| `S3_REGION`             | _(unset)_    |                                                                  |
| `S3_ENDPOINT_URL`       | _(unset)_    | For non-AWS endpoints.                                           |
| `S3_ACCESS_KEY_ID`      | _(unset)_    |                                                                  |
| `S3_SECRET_ACCESS_KEY`  | _(unset)_    |                                                                  |
| `S3_PREFIX`             | `drive/`     |                                                                  |

### Mail / Calendar providers (all optional)

| Variable             | Default     | Notes                                                              |
| -------------------- | ----------- | ------------------------------------------------------------------ |
| `SMTP_HOST` … `SMTP_FROM_ADDRESS` | _(unset)_ | Set all four to enable outbound mail.                  |
| `IMAP_ENABLED`       | `false`     | Master switch — also set the `IMAP_*` connection settings.         |
| `CALDAV_ENABLED`     | `false`     | Same — set together with `CALDAV_BASE_URL`/`USERNAME`/`PASSWORD`.  |

### API limits + observability

| Variable                | Default     | Notes                                                          |
| ----------------------- | ----------- | -------------------------------------------------------------- |
| `MAX_REQUEST_BYTES`     | `26214400`  | 25 MiB. Set to `0` to disable.                                 |
| `RATE_LIMIT_PER_MINUTE` | `600`       | Per-client-IP fixed window. Set to `0` to disable.             |
| `METRICS_ENABLED`       | `true`      | Exposes Prometheus `/metrics`.                                 |
| `METRICS_TOKEN`         | _(unset)_   | When set, `/metrics` requires `Authorization: Bearer <token>`. |

### AI

| Variable           | Default        | Notes                                                  |
| ------------------ | -------------- | ------------------------------------------------------ |
| `OPENAI_API_KEY`   | _(unset)_      | Currently unused by the rule-based intent router; reserved for the LLM-backed router (see ROADMAP). |
| `OPENAI_MODEL`     | `gpt-4o-mini`  |                                                        |

### Frontend

| Variable                       | Default                     | Notes                                                  |
| ------------------------------ | --------------------------- | ------------------------------------------------------ |
| `NEXT_PUBLIC_API_BASE_URL`     | `http://127.0.0.1:8000`     | Auto-overridden to `http://127.0.0.1:8765` when running inside Tauri. |
| `NEXT_PUBLIC_MCP_HTTP_URL`     | `http://127.0.0.1:8001`     |                                                        |

---

## Keyboard shortcuts

| Shortcut                  | Action                                                  |
| ------------------------- | ------------------------------------------------------- |
| `⌘K` / `Ctrl+K`           | Open the global command palette                         |
| `⇧⌘N` / `Shift+Ctrl+N`    | Open Quick Capture from anywhere                        |
| `/` (in editor)           | Open the slash command menu in Docs / Notes / Daily    |
| `⌘↵` (in Quick Capture)   | Save the capture                                        |
| `⇧⌘↵` (in Quick Capture)  | Save and open the note                                  |
| `Esc`                     | Close any open palette / modal                          |

---

## Theming

Themes are controlled by a `data-theme="light|dark"` attribute on `<html>`:

- `app/globals.css` defines a full palette of CSS variables for each theme (background, surface, text, border, accents, shadows).
- `StoreProvider` writes the chosen theme to `document.documentElement.dataset.theme` and persists it.
- Toggling from the top bar is instant and applies everywhere.

To add a new semantic color, extend the `[data-theme="light"]` and `[data-theme="dark"]` blocks in `globals.css`.

---

## API surface (cheat sheet)

All endpoints live under `/api/v1`. Authentication is by HttpOnly session cookie when `AUTH_ENABLED=true`. Mutating endpoints participate in optimistic concurrency via `ETag` / `If-Match`.

| Group              | Endpoints                                                                                          |
| ------------------ | -------------------------------------------------------------------------------------------------- |
| **Auth**           | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /me`                          |
| **Spaces**         | `GET/POST /spaces`, `GET/PATCH/DELETE /spaces/{id}`, `GET /spaces/{id}/export`, `POST /spaces/{id}/import` |
| **Docs / Notes / Sheets / Slides** | Full CRUD, plus `PATCH` with `If-Match`                                            |
| **Mail**           | Folder list, message CRUD, compose, send (when SMTP configured)                                    |
| **Drive**          | Folder + file CRUD, upload streaming, signed-URL fetch                                             |
| **Calendar**       | Event CRUD; CalDAV pull when configured                                                            |
| **Search**         | `GET /search?q=…` — fans out across every entity, FTS5-backed                                      |
| **Chat**           | `POST /chat` — natural-language intent router                                                      |
| **Backup**         | `GET /backup/export`, `POST /backup/restore`                                                        |
| **Trash**          | List soft-deleted, restore, purge                                                                  |
| **Objects**        | Anytype-style typed object CRUD                                                                    |
| **Accounts**       | Mail account connection management                                                                 |
| **Health**         | `GET /health`, `GET /ready` — always exempt from rate limit                                        |
| **Metrics**        | `GET /metrics` (root) — Prometheus exposition format                                               |

Full schemas live at <http://127.0.0.1:8000/docs> when the dev server is up.

---

## Adding a new app

1. Create a route under `app/<slug>/page.tsx` (and `<slug>/edit/page.tsx` for detail views — Kairos uses query-param routing for static-export compatibility, e.g. `/docs/edit?id=<uuid>`).
2. Add a collection to `lib/types.ts` and extend `SpaceData` + `emptySpaceData()`.
3. Add `upsert<Thing>` / `delete<Thing>` helpers in `lib/store.tsx`.
4. Register the app in `lib/apps.tsx` with a name, color, href and SVG icon — it will automatically appear in both the home grid and the waffle launcher.
5. On the backend, drop in `domain/<slug>/entities.py`, `application/<slug>/{ports,use_cases,dto}.py`, `infrastructure/repositories/<slug>.py` and `interfaces/api/v1/<slug>.py`. Wire the repo into `SqlAlchemyUnitOfWork`, mount the router in `interfaces/api/v1/__init__.py`, generate an Alembic revision, and you're done.

---

## Documentation map

| File                                                              | What it covers                                                                  |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| [`README.md`](README.md) (this file)                              | Product overview, install paths, configuration, API surface                     |
| [`OPERATIONS.md`](OPERATIONS.md)                                  | Backups, restore, multi-user migration, rate limits, observability, desktop-shell internals |
| [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md)                        | Clean-architecture deep-dive: layers, ports, UoW, how to add a bounded context  |
| [`ROADMAP.md`](ROADMAP.md)                                        | Deferred features with rationale + what landing each would take                 |
| [`PLAN.md`](PLAN.md)                                              | Working notes for the active milestone                                          |
| [`src/frontend/src-tauri/README.md`](src/frontend/src-tauri/README.md) | Desktop architecture (Rust shell + PyInstaller sidecar)                     |

---

## What's next

See [`ROADMAP.md`](ROADMAP.md) for the full list of deferred features. Highlights still on the runway:

- **Realtime sync** across multiple clients on the same space (WebSocket / SSE).
- **Block-based Docs editor** (Tiptap / ProseMirror) for inline embeds, drag-to-reorder blocks, transclusion.
- **LLM-backed chat** — the rule-based intent router is fast and free but plateaus at single-intent commands; an LLM with tool-calling unlocks multi-step plans and clarifying questions.
- **Mobile** — responsive PWA first, then a Tauri Mobile build.
- **Anytype-style relations + Dataview-style queries** — the `objects/` bounded context is the seed.

Highlights from the current release:

- **Whole-install backup & restore** over HTTP, atomic DB swap, Alembic-aware.
- **Database migrations** via Alembic on every boot — no schema drift.
- **API hardening** — per-IP rate limiting, body-size cap, ETag-based optimistic concurrency, Prometheus metrics.
- **Optional auth** — registration, login, sessions, owner-scoped spaces.
- **FTS5 full-text search** under `/api/v1/search`, merged into the `⌘K` palette.
- **Object store abstraction** for Drive — local filesystem default, S3-compatible backend opt-in.
- **Mail / Calendar provider integrations** — SMTP, IMAP, CalDAV adapters.
- **Tauri 2 desktop app** that bundles the FastAPI backend as a sidecar, so the end user gets a single binary with no setup.
- **Playwright smoke test** that boots the full stack, creates a note, reloads, and asserts persistence.

---

## About the underlying template

The repository this app is built on started as a clean FastAPI + FastMCP + Next.js boilerplate. See [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md) and the files under `docs/` for background on the template.
