# Production‑readiness plan

This document tracks the work required to move Kairos from "great single‑user
demo" to "software I can deploy for more than one person". It is organized by
**phase** — Phase 1 lands the unglamorous platform floor that every other
feature assumes, Phase 2 closes the most visible UX gaps, and Phase 3 tackles
the bigger product bets.

The `ROADMAP.md` in the repo root remains the long list of *everything*.
This file is the narrower list of what ships and in what order.

---

## Phase 1 — Platform floor (this work)

These six items are highly leveraged, mostly contained, and do not require
product decisions. Everything downstream assumes them.

### 1. Structured logging + request IDs

- JSON logger (one line per event) with `logger.info("event.name", key=value)`‑style
  extras so logs are grep‑able and ready for later OpenTelemetry export.
- Middleware that accepts an incoming `X-Request-ID` or generates one, binds
  it to the current request's logger, and echoes it back on the response.
- Bind `user_id` (when known) and `space_id` (when present as a query / body
  field) as extra fields for every request log.

Files:

- `src/backend/app/observability/logging.py` — config + JSON formatter
- `src/backend/app/observability/middleware.py` — `X-Request-ID` handling
- `src/backend/app/main.py` — wire the config + middleware into the app
- `src/backend/app/mcp_main.py` — share the same logging config

### 2. Auth + multi‑user

**Backward‑compatible by design.** A new `AUTH_ENABLED` setting (default
`false`) keeps the existing single‑user, no‑login flow working for anyone who
already `npm run dev`'s the repo. When `AUTH_ENABLED=true`, the API requires
a session cookie on every non‑public route and every space is scoped to its
owner.

- New `auth` bounded context: `User`, `Session`, password hashing
  (`passlib[bcrypt]`), session token generation (`secrets.token_urlsafe`).
- New `users` and `auth_sessions` tables; `spaces.owner_id` column (nullable
  for migration; backfilled to the "local" user on first boot).
- Endpoints:
  - `POST /api/v1/auth/register`
  - `POST /api/v1/auth/login`
  - `POST /api/v1/auth/logout`
  - `GET  /api/v1/me`
- Dependency `require_user` used by every route that mutates or lists data.
  `list_spaces` filters by `owner_id`. Entity endpoints check that the
  loaded entity's `space.owner_id` matches the caller.
- Frontend: `/login`, `/register` pages; `apiJson` helper that sends
  `credentials: "include"` and treats `401` as a redirect to `/login`; the
  store bails out of hydration when not authenticated.

Files:

- `src/backend/app/domain/auth/{entities,errors}.py`
- `src/backend/app/application/auth/{ports,use_cases,dto,passwords}.py`
- `src/backend/app/infrastructure/repositories/auth.py`
- `src/backend/app/interfaces/api/v1/auth.py`
- `src/backend/app/interfaces/api/security.py` (the `require_user` dep)
- `src/backend/app/infrastructure/db/models.py` (UserRow, SessionRow, SpaceRow.owner_id)
- `src/frontend/lib/api.ts` (`apiJson` with credentials)
- `src/frontend/lib/auth.tsx` (current‑user hook)
- `src/frontend/app/login/page.tsx`, `src/frontend/app/register/page.tsx`

### 3. ETag / If‑Match / 409 conflict handling

Every row already stores `updated_at`. That is a free, monotonic ETag.

- Every `GET /{id}` and every mutating endpoint response sets
  `ETag: "<updated_at isoformat>"`.
- Every `PATCH /{id}` reads `If-Match` from the request. If present and the
  stored entity's current `updated_at` does not match, raise a new
  `StaleWriteError(ConflictError)` → `409 CONFLICT_STALE_WRITE` with the
  current `updated_at` in `details` so the client can offer a "refresh and
  retry" flow.
- Frontend: `backend.ts` threads `If-Match` through every update; a 409
  surfaces a toast *and* re‑hydrates the affected entity so the user sees
  the server state and can re‑apply their edit.

Files:

- `src/backend/app/domain/shared/errors.py` (new `StaleWriteError`)
- `src/backend/app/interfaces/api/etag.py` (helpers: `etag_for`, `check_if_match`)
- Every `src/backend/app/interfaces/api/v1/*.py` PATCH endpoint
- `src/frontend/lib/backend.ts` (pass `If-Match`, re‑hydrate on 409)
- `src/frontend/lib/store.tsx` (track last‑seen `updatedAt` per entity)

### 4. SQLite FTS5 search

- `CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(...)` on
  startup; one unified table keyed by `(kind, entity_id, space_id, title, body, owner_id)`.
- Every repository `add`/`update`/`delete` invokes a small `SearchIndex`
  port to keep FTS in sync; the concrete `SqliteSearchIndex` writes into the
  FTS table, a `NullSearchIndex` is used when the database is not SQLite so
  the existing substring scan still works.
- `GlobalSearch` first asks the index; when the index is null or returns
  zero rows it falls back to the current per‑repo substring scan (keeps
  tests deterministic and Postgres‑compatible).
- Snippet generation uses FTS5's `snippet(...)` function for proper match
  highlighting in the palette.

Files:

- `src/backend/app/application/search/ports.py` (new `SearchIndex` port)
- `src/backend/app/infrastructure/search/sqlite_fts.py`
- `src/backend/app/infrastructure/search/null.py`
- `src/backend/app/infrastructure/db/startup.py` (create the virtual table)
- Each `src/backend/app/infrastructure/repositories/*.py` (hook into `add`/`update`/`delete`)
- `src/backend/app/application/search/use_cases.py` (use the port, keep fallback)

### 5. Backups

- `scripts/backup_db.py` — copies `kairos.db` to
  `backups/kairos-YYYY-MM-DD-HHMM.db` using `sqlite3 .backup` (safe on a
  live DB). Keeps the N most recent.
- `npm run backup` wrapper calls it. Docs show how to schedule it from cron
  / launchd / Task Scheduler.
- Import is **already** implemented (`POST /api/v1/spaces/{id}/import`); we
  add a README pointer.

### 6. Playwright smoke test + backend tests for the new code

- `src/frontend/tests/smoke.spec.ts`: boots the app, creates a note, reloads,
  sees it. Run via `npm run test:e2e`.
- `src/backend/tests/unit/test_auth.py`, `test_etag.py`, `test_search_fts.py`.

---

## Phase 2 — UX gaps that block daily trust

These items are visible to users and already impacting "does this feel like a
product". They are meaningful but well‑scoped.

### 7. Realtime sync

- `/api/v1/events` SSE stream scoped to `(user_id, space_id)`.
- Unit of Work commit hook publishes a compact `ChangeEvent` (kind, op,
  entity_id, updated_at) per affected row.
- Frontend `lib/sync.ts` subscribes on space switch, reconciles into the
  existing store cache, and falls back to a 15s poll when SSE is blocked.

Estimated effort: **2 days**.

### 8. Drive object storage

- New `ObjectStore` port in `application/drive/ports.py`.
- `LocalObjectStore` writes under `src/backend/storage/drive/<space_id>/<item_id>`.
- `S3ObjectStore` (optional) for production.
- `POST /api/v1/drive/uploads/presign` returns a direct‑upload URL; for local
  storage the URL is a short‑lived signed path under `/api/v1/drive/uploads/{token}`.
- Drive ORM gains `size_bytes`, `checksum`, `storage_key`.

Estimated effort: **2 days**.

### 9. LLM intent router

- `LlmClient` port + `OpenAiLlmClient`, `OllamaLlmClient`.
- Reuse the existing MCP tool schemas: every use case is already exposed as
  an MCP tool, so tool‑calling on the LLM side maps 1:1.
- `application/chat/use_cases.py` tries the rule‑based router first; if it
  returns `intent="unknown"` and an LLM client is configured, delegate.
- `LLM_RATE_LIMIT_PER_MIN`, `LLM_MAX_TOKENS` env vars.

Estimated effort: **2 days**.

---

## Phase 3 — Product decisions needed

These are big enough to merit a separate design pass. I've listed the
architectural shape so the call is easier, not the finished code.

### 10. Block‑based Docs editor

- Decision needed: Tiptap (batteries‑included, MIT) vs Lexical (Meta, more
  bespoke) vs stay Markdown but add embeds.
- Migrating stored content to a `{blocks: […]}` tree is a schema break for
  Docs and needs a one‑time migration + parallel write window.

### 11. IMAP / CalDAV connectors

- Rename Mail / Calendar to "Mailbox" / "Schedule" *now* and keep the local
  mailboxes regardless of connector status.
- `EmailProvider` + `CalendarProvider` ports; ingestion worker with
  last‑sync cursor.
- `dateutil.rrule` for recurrence.

---

## Explicitly deferred

Kept on `ROADMAP.md`, not in this plan yet: semantic search, Anytype‑style
relations, Slides canvas editor, desktop/mobile shells, webhooks,
internationalisation, plugin/extension API, inline AI actions.
