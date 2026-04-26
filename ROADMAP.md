# Kairos Roadmap

This document tracks **deferred features** — things Kairos is not yet, but that a "complete" productivity suite would arguably need. Each item includes *why* it hasn't been built, and *what it would take* to land it. The goal is to be honest about scope and avoid half-built features rotting in the codebase.

The current release already delivers the core Google-Workspace + Obsidian/Anytype baseline: seven apps (Docs / Sheets / Slides / Mail / Drive / Calendar / Notes), Spaces, wiki-links, backlinks, graph view, daily notes, tasks, templates, slash commands, quick capture, global command palette, chatbot with MCP backend, and — new in this release — full frontend↔backend persistence on SQLite, global server-side search, space export, and a formula engine for Sheets.

---

## Status legend

- **Planned** — we know we want it and the shape is clear; just unbuilt.
- **Design pending** — we want it but the design needs a few decisions first.
- **Out of scope (for now)** — a reasonable product could have this; we've consciously skipped it for a scoped MVP.

---

## Persistence, identity & collaboration

### Auth + multi-user (Status: Design pending)

Today Kairos is single-user: the backend has no notion of "who" is making a request, there is no login screen, and every space is globally visible to every client that can hit the API.

Why deferred:

- Auth touches every endpoint, every use case and every repository (adds an `owner_id` / `workspace_id` filter everywhere), plus the frontend's store, the MCP tools and the chatbot's intent handlers.
- Getting the shape right requires choosing an auth model (single-user password, magic-link email, OAuth/OIDC, team workspaces with invites, or all of the above).

What it would take:

1. A new `auth` bounded context (`User`, `Session`, `ApiToken`) with domain invariants.
2. A `GET /api/v1/me` + `POST /api/v1/auth/*` surface in `interfaces/api/v1/auth.py`.
3. Middleware that attaches the current `User` to every request and a `require_user` dependency.
4. An `owner_id` column on `spaces` (+ every other aggregate root) and a filter in every repository.
5. A login page on the frontend, an auth-aware `publicApiJson` helper, and 401-aware hydration.

### Realtime sync / multi-device (Status: Planned)

Right now two clients looking at the same space won't see each other's writes until a manual refresh — hydration is one-shot on mount.

What it would take:

- A WebSocket or SSE endpoint (`/api/v1/events?space_id=…`) broadcasting per-entity change messages from the Unit of Work commit hook.
- A subscription channel in `lib/store.tsx` that reconciles `create`/`update`/`delete` events into the local cache.
- Last-write-wins is probably good enough for v1; CRDT-style merging is a huge commitment we shouldn't make yet.

### Offline queue / conflict policy (Status: Planned)

Today the store does optimistic writes with fire-and-forget API calls. A failed request is logged to the console and the local state is preserved, but there's no retry loop and no surfacing of "this write didn't land".

What it would take:

- A persistent outbox (IndexedDB or `localStorage`) of pending mutations with retry + backoff.
- A server ETag / `updated_at` check on `PATCH` so stale writes are rejected with `409 Conflict`.
- A UI affordance ("3 changes pending…") with a manual resolve path.

### True file storage for Drive (Status: Out of scope for now)

Drive persists item names + plaintext content, but uploads don't stream bytes to object storage. Big files, binary formats, or previewing a PDF do not work end-to-end.

What it would take:

- An `ObjectStore` port in `application/drive/ports.py` with a `LocalFilesystem` impl for dev + an S3/GCS impl for prod.
- A `POST /api/v1/drive/uploads` presigned-URL flow.
- A `mime_type`, `size_bytes`, `checksum` block on `DriveItem`.

---

## Search & indexing

### Full-text search with ranking (Status: Planned)

The current `/api/v1/search` endpoint does naive substring matching + a tiny scoring heuristic inside the application layer. It works fine for hundreds of entities per space; it will fall over at tens of thousands.

What it would take:

- SQLite FTS5 virtual tables per entity (or a single unified table keyed by `(space_id, kind, entity_id)`).
- A repository-level hook that keeps FTS rows in sync on every `add` / `update` / `delete`.
- Rewrite `GlobalSearch` to delegate to the FTS index, fall back to substring scan when FTS is unavailable.
- Snippet generation via `snippet()` / `highlight()` for proper match contexts.

### Semantic / embedding search (Status: Design pending)

Would let the chatbot answer "what did I write about X?" style questions.

What it would take:

- A small embedding store (sqlite-vss, pgvector, or Chroma) and an embed port in `application/search/ports.py`.
- A background worker that re-embeds entities on edit.
- A second search endpoint (`/api/v1/search/semantic`) and a merge strategy in the palette.

---

## Integrations

### Real email (Status: Out of scope for now)

The Mail app is a full-fidelity local mailbox with Inbox / Starred / Sent / Drafts / Trash and a compose panel, but there is no IMAP/SMTP / Gmail / Microsoft Graph connector — messages only ever live inside Kairos.

What it would take:

- An `EmailProvider` port with IMAP (receive) + SMTP (send) adapters.
- An `AccountConnection` entity (OAuth tokens, folder mapping, last sync cursor).
- A background sync worker that ingests folders into the existing `mail` bounded context.
- Rate limiting, exponential backoff, and at-least-once delivery semantics for outbound sends.

### Real calendar (CalDAV / Google / Microsoft) (Status: Out of scope for now)

Same story as Mail — events live inside Kairos only.

What it would take:

- A `CalendarProvider` port + CalDAV / Google / Graph adapters.
- Two-way sync with cursor-based change tracking.
- RRULE expansion is surprisingly subtle — probably worth pulling `dateutil.rrule` in at that point.

### Webhooks / inbound automations (Status: Planned)

A `POST /api/v1/webhooks/{token}` endpoint that accepts arbitrary JSON and maps it to a use case (`note_create`, `event_create`, etc.) would unlock Zapier / iOS Shortcuts / Alfred integrations with almost no extra code.

---

## Editors & blocks

### Block-based Docs editor (Status: Planned)

Docs today is a textarea with live Markdown preview, slash commands and wiki-links. This is lean and fast, but it means no inline embeds, no drag-to-reorder blocks, no block references, no transclusion.

What it would take:

- Pick a tree engine (Tiptap / ProseMirror, Lexical, or roll our own).
- A new block model in `domain/docs/entities.py` (ordered list of typed blocks with IDs).
- Migrate existing text content into a `[{type: 'paragraph', text: ...}]` tree on first load.
- New REST surface for block-level edits so we don't ship multi-kilobyte doc bodies on every keystroke.

### Sheets: charts, conditional formatting, cell formats (Status: Planned)

The new formula engine covers arithmetic, ranges, boolean logic and the common stats functions, but there's no way to format numbers as currency, no conditional formatting rules, no charts.

### Slides: real layouts, transitions, per-block editing (Status: Planned)

The Slides app is a thumbnail list with per-slide text + background color. Real presentation features (shape tools, text alignment, transitions, export-to-PDF) need a proper canvas editor.

### Anytype-style objects + relations (Status: Design pending)

A new bounded context (`types`, `fields`, `relations`) would let a user define a `Book` type with a `rating: number` field, or turn any collection of notes into a relational database. Big, but it's what would push Kairos from "many apps" to "one coherent knowledge graph".

What it would take:

- `types` and `relations` domain entities + schema-editor UI.
- A Dataview-style query language (`from #book where rating > 4`) driven by a parser in `lib/query.ts`.
- Kanban / gallery / table / calendar views on top of the same query.

---

## Platform

### Desktop + mobile clients (Status: Desktop shipped, mobile planned)

A Tauri 2 desktop shell now lives under `src/frontend/src-tauri/` with a real Rust entry point, default capabilities (shell + dialog plugins), and `npm run tauri:dev` / `npm run tauri:build` scripts at the repo root. The frontend detects the shell via `lib/desktop.ts` and uses the native Save-As dialog for backup downloads.

What's still out of scope:

- Backend-as-sidecar bundling — the shell is currently a thin client that talks to whatever `NEXT_PUBLIC_API_BASE_URL` points at. A sidecar story (bundle `uvicorn app.main:app` as `externalBin`) is roughly a day of Rust.
- Mobile layouts are still opportunistic; a PWA manifest + responsive tweaks are the first step, a Tauri Mobile build the next.

### CLI (`scaffold` → `kai`) (Status: Design pending)

The repo already ships a `scaffold` CLI for generating backend code. A user-facing `kai` CLI for capturing notes / listing tasks / creating events from a terminal would be a natural extension of the MCP surface.

### Plugin / extension API (Status: Out of scope for now)

A v1 could simply be: users register a remote MCP server with Kairos, and its tools appear as actions in the command palette and as intents the chatbot can route to.

---

## AI

### LLM-backed intent router (Status: Planned)

The chatbot today uses a hand-rolled rule-based intent router (`application/chat/intents.py`). It's fast, deterministic and free, but it plateaus: it can't chain multiple actions in one turn, can't ask a clarifying question, and can't do anything it wasn't explicitly taught.

What it would take:

- A `LlmClient` port with provider adapters (OpenAI, Anthropic, local Ollama).
- Tool-calling wiring that maps every existing use case to a JSON tool schema (the MCP server already has this; reuse it).
- A session store for the chatbot so multi-turn conversations remember context.
- A rate-limit / cost guard, because LLM budgets are real money.

### Inline AI actions (Status: Planned)

Things like "summarise this doc", "rewrite this paragraph more concisely", "turn this meeting note into action items" — invoked from the slash menu or a doc-level AI button. These are thin wrappers on top of the LLM port above, but they need careful UX to avoid clobbering user text.

---

## Quality bars

### Test coverage (Status: Ongoing)

The backend has pytest coverage on use cases + repositories. The frontend now has a Playwright smoke test (`src/frontend/tests/e2e/smoke.spec.ts`) that boots the full stack, creates a note, reloads, and asserts the note persists — run with `npm run test:e2e` from the repo root. Deeper Playwright coverage (templates, command palette, drive upload) is still unwritten; even a second or third smoke test would be cheap.

### Observability (Status: Planned)

There's no structured logging, no request tracing, no metrics export. A `logging` config + OpenTelemetry middleware on FastAPI + a `/metrics` endpoint would be enough for a single-user deployment.

### Internationalisation (Status: Out of scope for now)

All user-facing strings are English-only and hardcoded. A real product would want `next-intl` or similar and a translation pipeline.

---

## Why we stopped here

A "complete" productivity suite in the commercial sense is a multi-year effort. The point of the current release is to make Kairos a *coherent* single-user product: you can take notes, plan days, track tasks, write documents, crunch numbers, draft emails, and have an AI assistant do most of it for you — and it all persists. The items above are the honest list of things that would make it ready to deploy for more than one person.
