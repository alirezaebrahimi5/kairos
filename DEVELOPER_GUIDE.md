# Developer guide — ship faster with API, UI, and MCP

This guide explains how to use the **boilerplate pack** (`boilerplate/`) and the **`scaffold`** CLI to add features quickly while keeping **one application core** (use cases) and multiple adapters (REST, MCP, UI).

Canonical architecture details: `docs/architecture.md` (also copied under `boilerplate/docs/`).

---

## 1. Mental model

```text
Next.js (src/frontend)  ──HTTP──►  FastAPI REST (app.main, :8000)
                                         │
                                         ▼
                                  application/  (use cases)
                                         ▲
MCP client (Cursor)     ──HTTP──►  FastMCP (app.mcp_main, :8001)
```

- **REST** and **MCP** must call the **same** use cases under `app/application/` — do not duplicate business rules in routers or MCP tools.
- **MCP** runs in a **separate process** from the REST API. In-memory mock state is **not** shared between ports unless you add persistence later.

---

## 2. First-time setup

1. Copy env files from root `.env.example` → `src/backend/.env` and `src/frontend/.env.local`.
2. `npm install && npm run setup && npm run dev` — starts API (**8000**), MCP (**8001**), and Next (**3000**).
3. Read **`boilerplate/reference/agent.md`** (AI agent rules) and skim **`boilerplate/docs/architecture.md`**.

If you want a **blank self-contained sample** (no Slack) you can copy into a new repo, use `boilerplate/src/`:

- Read: `boilerplate/src/README.md`
- Run from there: `npm install && npm run setup && npm run dev`

The runnable **Slack MCP slice** remains under the repo root `src/` (not under `boilerplate/src/`).

---

## 3. Scaffold CLI (`uv run scaffold`)

Run from **`src/backend`** (or `npm run scaffold -- …` from the repo root).

| Command | What it creates |
| --- | --- |
| **`scaffold api <slug>`** | `app/interfaces/api/v1/<slug>.py` with a `GET /` handler; patches `app/interfaces/api/router.py` unless `--no-router`. |
| **`scaffold frontend <slug>`** | `src/frontend/app/<slug>/page.tsx` — client page calling `GET /api/v1/<slug>/` (path uses `--kebab-path` if set). |
| **`scaffold mcp <slug>`** | `boilerplate/generated/<slug>/mcp_<slug>_snippet.py` — **paste** into `build_slack_mcp()` before `return mcp`. |
| **`scaffold doc <slug>`** | `docs/feature-<slug>.md` checklist linking API, UI, MCP. |
| **`scaffold feature <slug>`** | Runs **api**, **frontend**, **doc**, and **mcp** in one go. |
| **`scaffold sync-reference`** | Refreshes **`boilerplate/docs/`** and **`boilerplate/reference/`** from `docs/`, `.ai/`, and key READMEs. |
| **`scaffold help-full`** | Prints paths to this guide and `boilerplate/README.md`. |

### Slugs

- Lowercase, digits, underscores; must start with a letter (`billing`, `org_settings`).
- **`--kebab-path`**: URL segment uses hyphens (`org_settings` → `org-settings`) while the Python module stays `org_settings.py`.

### OpenAPI / Swagger

After `scaffold api`, open **`http://127.0.0.1:8000/docs`**. Your routes appear under the **tag** you passed (`--tag`, default = slug).

To add a rich tag description in the Swagger sidebar, extend **`openapi_tags`** in `src/backend/app/main.py` (copy the pattern used for `mcp-playground`, `public-demo`, etc.).

---

## 4. Recommended workflow for a new feature

1. **Domain / application** — Add entities, commands, or queries under `app/domain/` and `app/application/<context>/`.
2. **REST** — `scaffold api <slug>` then replace the stub handler with use-case calls (see `app/interfaces/api/v1/slack.py`).
3. **Tests** — `src/backend/tests/unit/` mirroring the use case and a thin route test if valuable.
4. **Frontend** — `scaffold frontend <slug>`; switch to **`apiJson`** when the route requires auth cookies.
5. **MCP** — `scaffold mcp <tool_name>`; merge snippet into `app/interfaces/mcp/slack_mcp.py`, wire mock/live branches like existing tools.
6. **Docs** — `scaffold doc <slug>` or edit `docs/feature-<slug>.md`; keep the checklist in sync.

Run formatters before commit:

```bash
cd src/backend && uv run ruff format . && uv run ruff check . && uv run pytest
cd src/frontend && npm run lint   # if configured
```

---

## 5. MCP specifics

- **URL for clients:** `http://127.0.0.1:8001` (Streamable HTTP root of `app.mcp_main:app`).
- **Env:** `USE_SLACK_MOCK`, `SLACK_USER_TOKEN`, and `Authorization: Bearer` behave like the existing Slack tools (see `docs/app-and-mcp-overview.md`).
- **New tools:** Prefer adding `@mcp.tool` definitions inside `build_slack_mcp()` so instructions and transport stay centralized. Larger projects can split into `app/interfaces/mcp/` modules and import registrars.

---

## 6. Where things live (quick map)

| Concern | Location |
| --- | --- |
| REST routers | `src/backend/app/interfaces/api/v1/` |
| Router table | `src/backend/app/interfaces/api/router.py` |
| Use cases | `src/backend/app/application/` |
| Slack / HTTP infra | `src/backend/app/infrastructure/slack/` |
| MCP tools | `src/backend/app/interfaces/mcp/slack_mcp.py` |
| MCP ASGI entry | `src/backend/app/mcp_main.py` |
| Next.js routes | `src/frontend/app/<route>/page.tsx` |
| API client helpers | `src/frontend/lib/api.ts` |
| Human docs | `docs/` + `boilerplate/docs/` (copies) |

---

## 7. Keeping boilerplate docs fresh

Whenever you change **`docs/*.md`** or **`.ai/*`**, run:

```bash
npm run scaffold:sync
```

so **`boilerplate/docs/`** and **`boilerplate/reference/`** stay aligned for new teammates and offline reading.

---

## 8. Related links

- [app-and-mcp-overview.md](./docs/app-and-mcp-overview.md) — ports, MCP vs REST.
- [architecture.md](./docs/architecture.md) — layering and diagrams.
- [coding-standards.md](./docs/coding-standards.md) — style and PR expectations.
- Root [README.md](../README.md) — install, `npm run dev`, Cursor MCP URL.
