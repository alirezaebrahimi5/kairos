# Clean Fullstack MCP Template

## Runnable Slack MCP slice

This repo now includes a **small runnable boilerplate** under `src/` that mirrors the four Slack-facing MCP capabilities described in the [Slack MCP server overview](https://docs.slack.dev/ai/slack-mcp-server/) (search messages/files, search users, search channels, send message):

| Surface | Location |
| --- | --- |
| **OpenAPI / docs** | FastAPI — **Swagger UI** `/docs`, **ReDoc** `/redoc`, schema `/openapi.json`; index `/` lists links |
| **REST API** | `src/backend` — real Slack under `/api/v1/slack/*` |
| **Public mock API** | No auth — `/api/v1/public/mock/*` (Slack-shaped JSON for the Slack-like UI) |
| **MCP mock playground (REST)** | No auth — `POST /api/v1/mcp-playground/slack_*` — same JSON bodies as MCP tools in mock mode (browser-friendly; not the MCP protocol) |
| **MCP (Streamable HTTP)** | **Separate** Uvicorn app on port **8001** (`app.mcp_main:app`) — same four tools; set **`USE_SLACK_MOCK=true`** for canned responses without Slack |
| **Web UI** | `src/frontend` — Slack-style shell + **MCP mock UI** at `/mcp-playground` + live Slack tools |
| **Data seeds** | `src/backend/seeds/` — ordered seeds + `uv run seed` CLI (see `src/backend/seeds/README.md`) |

**Run locally**

1. Create a Slack app, enable **OAuth**, add **User Token Scopes** (see `src/backend/.env.example`), set redirect URL to `http://127.0.0.1:8000/api/v1/auth/slack/callback`.
2. Copy env files: root `.env.example` → `src/backend/.env` and `src/frontend/.env.local` (adjust URLs if needed).

**Fast run (backend + frontend, one terminal)**

From the **repository root** (requires [uv](https://docs.astral.sh/uv/) and Node/npm):

```bash
npm install
npm run setup
npm run dev
```

- **REST API:** `http://127.0.0.1:8000` (`app.main:app`)
- **MCP (Streamable HTTP):** `http://127.0.0.1:8001` (`app.mcp_main:app`) — not on the API port
- UI: `http://localhost:3000`

`npm run setup` installs Python deps (`src/backend`) and frontend deps (`src/frontend`). Run it again after dependency changes.

If **port 3000** is already in use, start the UI on another port (example): `cd src/frontend && PORT=3001 npm run dev`, and set `NEXT_PUBLIC_API_BASE_URL` / `CORS_ORIGINS` / `PUBLIC_FRONTEND_URL` accordingly.

**Run services separately**

3. REST API only: `cd src/backend && uv sync --extra dev && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`
4. MCP only: `cd src/backend && uv run uvicorn app.mcp_main:app --reload --host 127.0.0.1 --port 8001`
5. Frontend only: `cd src/frontend && npm install && npm run dev`
6. **Cursor MCP**: add an HTTP MCP server pointing at **`http://127.0.0.1:8001`** (Streamable HTTP; root of the MCP app). For **live** Slack, set `SLACK_USER_TOKEN` or send `Authorization: Bearer <token>`. For **mock MCP** (no token), set `USE_SLACK_MOCK=true` in `src/backend/.env` and restart **both** API and MCP processes.

**Mock mode note:** In-memory demo data lives **per Python process**. The Slack-like UI talks to the API on **8000**; MCP tools run on **8001**, so mock `slack_send_message` from MCP does **not** append to the same in-memory feed as `POST /api/v1/public/mock/messages` unless you later add shared storage.

**Mock workspace (no Slack account)**

- **UI** loads channels and messages from `GET /api/v1/public/mock/workspace` and related routes (see Swagger tag `public-demo`).
- **MCP mock:** `USE_SLACK_MOCK=true` — tools return the same JSON shapes using in-memory demo data (MCP process only; see note above).

**Seeds (fixtures / baseline data)**

- From `src/backend`: `uv run seed run` (all), `uv run seed run example` (one), `uv run seed add "My seed"` (scaffold `seeds/<slug>/data.json` + `run.py` + manifest). Prefer editing **`data.json`** for payload; keep `run.py` thin (see `src/backend/seeds/README.md`).
- From repo root: `npm run seed:run` or `npm run seed:add -- "My seed"` (see root `package.json`).

**Scaffold CLI & boilerplate pack (build features faster)**

- **Developer workflow:** [boilerplate/DEVELOPER_GUIDE.md](boilerplate/DEVELOPER_GUIDE.md) — REST + OpenAPI/Swagger + Next.js + MCP + tests.
- **Reference copies:** [boilerplate/README.md](boilerplate/README.md) — synced copies of `docs/` and `.ai/` skills; refresh with `npm run scaffold:sync`.
- **Generate stubs:** from repo root, `npm run scaffold -- api <slug>`, `frontend <slug>`, `mcp <slug>`, `doc <slug>`, or `feature <slug>` (runs all). From `src/backend`: `uv run scaffold --help`.

Architecture matches `docs/architecture.md`: use cases in `app/application/slack/`, Slack Web API in `app/infrastructure/slack/`, FastAPI + FastMCP in `app/interfaces/`.

---

This repository is also a **documentation and guidance template** for building junior-friendly full-stack applications with:

- FastAPI backend  
- FastMCP server (AI/tool interface)  
- Next.js/React frontend  
- PostgreSQL or SQLite  
- DDD, Clean Architecture, SOLID  
- Layered testing expectations  

It does not ship a runnable app by default. It ships **where to read first** and **how to extend** `src/` and `tests/` once you scaffold code.

---

## Repository map (what lives where)

| Path | Purpose |
| --- | --- |
| **`.ai/agent.md`** | Primary instructions: mission, stack defaults, architecture boundaries, operating mode. **Read this first** for any AI agent. |
| **`.ai/skills/backend.md`** | FastAPI, FastMCP, database, ports/adapters, backend conventions. |
| **`.ai/skills/frontend.md`** | Next.js/React, forms, API usage, frontend testing. |
| **`.ai/skills/testing.md`** | Test layers, quality gates, what to prove at each boundary. |
| **`docs/architecture.md`** | System overview, components, layering, diagrams—human-oriented deep dive. |
| **`docs/app-and-mcp-overview.md`** | Runnable slice: REST vs MCP ports, tools, mock-mode caveats. |
| **`docs/coding-standards.md`** | Naming, style, PR expectations, shared rules. |
| **`boilerplate/DEVELOPER_GUIDE.md`** | Scaffold CLI, feature workflow, Swagger, frontend, MCP. |
| **`boilerplate/README.md`** | What is in the boilerplate pack + `scaffold:sync`. |
| **`src/README.md`** | Recommended folder layout after you add a real backend/frontend. |
| **`tests/README.md`** | Recommended test folder layout. |

```text
.ai/
  agent.md              ← start here (agents)
  skills/
    backend.md
    frontend.md
    testing.md

docs/
  architecture.md
  coding-standards.md

src/
  README.md             ← layout guidance (empty until you scaffold)

tests/
  README.md             ← layout guidance (empty until you scaffold)
```

---

## For AI agents: step-by-step

Do these in order before writing or moving large amounts of code.

1. **Read `.ai/agent.md` in full**  
   It defines non-negotiables: dependency direction, where business logic lives, and how MCP/API/UI must call the same use cases.

2. **Skim `docs/architecture.md`**  
   Align mental model with diagrams and runtime components so file placement matches the documented layers.

3. **Open `docs/coding-standards.md`**  
   Match naming, boundaries, and review expectations to existing project rules.

4. **Pick the right skill for the task**  
   - Backend / API / MCP / DB / migrations → `.ai/skills/backend.md`  
   - UI / Next.js / client validation / frontend tests → `.ai/skills/frontend.md`  
   - Test strategy, coverage layers, gates → `.ai/skills/testing.md`  

5. **Check placement guides**  
   - Before creating packages: `src/README.md`  
   - Before adding test trees: `tests/README.md`  

6. **While implementing**  
   - Prefer a **small vertical slice** (domain → use case → one adapter path) over broad empty scaffolding.  
   - Keep **one** domain/application core; FastAPI, FastMCP, and the frontend are adapters only.  
   - After meaningful structural or stack changes, **update** `docs/architecture.md` and `docs/coding-standards.md` so they stay truthful.

---

## For developers: step-by-step

1. **Copy this template** into your repo root (or merge `.ai/`, `docs/`, and the `src/` / `tests/` README placeholders as you prefer).

2. **Read in this order**  
   1. `docs/architecture.md` — why the system is shaped this way  
   2. `docs/coding-standards.md` — how you are expected to write and review code  
   3. `.ai/agent.md` — same boundaries in agent-oriented form (useful for pairing with AI tools)  
   4. `.ai/skills/*.md` — as needed for the area you are working on  

3. **Scaffold application code** under `src/` following `src/README.md` (backend `domain` / `application` / `infrastructure` / `interfaces`, frontend `app` / `components` / `features`, and so on).

4. **Add tests** under `tests/` following `tests/README.md`, using `.ai/skills/testing.md` as the checklist for layers (unit, integration, contract, e2e).

5. **Wire three surfaces to the same core**  
   REST (FastAPI), UI (Next.js), and MCP (FastMCP) should all invoke application use cases—not duplicate business rules.

6. **Maintain documentation**  
   When architecture or team conventions change, update `docs/architecture.md` and `docs/coding-standards.md` so agents and humans stay aligned.

---

## One-sentence rule

**Business logic lives once in the domain/application core.** FastAPI, FastMCP, and the frontend are adapters around that core.

---

## Quick “first file to open”

| Role | Open first |
| --- | --- |
| AI agent | `.ai/agent.md` |
| Human developer | `docs/architecture.md` |

Then branch to skills or deeper docs based on the task.
