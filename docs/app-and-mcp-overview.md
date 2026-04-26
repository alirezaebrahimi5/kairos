# Application and MCP overview

This document summarizes **what the runnable slice under `src/` does**, **what you can use it for today**, and **how the MCP server behaves**. For layering and folder layout, see [architecture.md](./architecture.md). For Slack’s own MCP product context, see [Slack MCP server overview](https://docs.slack.dev/ai/slack-mcp-server/).

---

## What this application is

The repo ships a **small, end-to-end boilerplate**: a FastAPI backend, a FastMCP server, and a Next.js frontend, all wired around a **narrow “Slack workspace” slice**—the same four capabilities Slack documents for MCP-style assistants:

1. Search messages and/or files  
2. Search users  
3. Search channels  
4. Send a message  

Business logic for live Slack lives in **application use cases** (`src/backend/app/application/slack/`), with Slack Web API access behind a gateway in **infrastructure** (`src/backend/app/infrastructure/slack/`). The **REST API** and **MCP tools** both call those use cases when not in mock mode, so behavior stays aligned across surfaces.

The **frontend** (`src/frontend`) provides:

- A **Slack-like shell** that talks to an **unauthenticated public mock API** (`/api/v1/public/mock/*`) so you can demo channels and a timeline without Slack tokens.  
- **OAuth** flows and authenticated calls for **live** Slack where implemented.  
- An **MCP mock playground** at `/mcp-playground` that POSTs to `/api/v1/mcp-playground/slack_*` and shows JSON—same payloads as MCP tools in mock mode, without an MCP client.

The backend also includes a **seeds** CLI (`src/backend/seeds/`) for ordered fixture-style data loads.

**Process split:** The **REST API** (`app.main:app`, default port **8000**) and the **MCP Streamable HTTP server** (`app.mcp_main:app`, default port **8001**) are **separate Uvicorn processes**. They share the same codebase and `.env`, but **in-memory mock state is not shared** between them (see README “Mock mode note”).

---

## What it is ready for

| Use case | Readiness |
| --- | --- |
| **Local development and learning** | Run `npm run dev` (starts API, MCP, and Next.js); OpenAPI at `http://127.0.0.1:8000/docs`. |
| **AI assistants via MCP** | Point the client at **`http://127.0.0.1:8001`** (Streamable HTTP, root of the MCP app; e.g. Cursor). Four tools match the Slack-oriented slice above. |
| **Demo without Slack** | Set `USE_SLACK_MOCK=true` on **both** processes: MCP tools and the REST playground return **canned JSON** from in-memory demo data; no user token required. |
| **Live Slack from the server** | Clear mock flag; set `SLACK_USER_TOKEN` **or** pass `Authorization: Bearer <user_token>` on MCP requests. REST slack routes use your app’s auth/session patterns as implemented. |
| **Browser testing of mock MCP shapes** | Use `/mcp-playground` or the `mcp-playground` OpenAPI tag—**not** the MCP wire protocol, but the **same JSON bodies** as mock MCP tools on the **API** process. |
| **Extending the product** | Template structure (DDD-style layers, tests under `src/backend/tests/`) is meant for you to add domains, tools, and persistence—not a finished SaaS. |

**Not implied:** full multi-tenant auth, billing, or Slack app certification. Treat this as a **starting point** you harden for production.

---

## What the MCP server does

The MCP layer is built with **FastMCP** (`src/backend/app/interfaces/mcp/slack_mcp.py`). It is served by a **dedicated Starlette ASGI app** in `src/backend/app/mcp_main.py` (default **`uvicorn app.mcp_main:app --port 8001`**), using **Streamable HTTP** at the **root** of that app so clients open the base URL (e.g. `http://127.0.0.1:8001`).

**Server identity**

- **Name:** `slack-workspace-mcp`  
- **Instructions** (exposed to clients): Summarize the four tools and state whether **mock mode** is on (`USE_SLACK_MOCK`) or a real **Slack user token** is required (with typical scopes: search, users read, channels/conversations read, chat write).

**Tools (exact names)**

| Tool name | Purpose |
| --- | --- |
| `slack_search_messages_and_files` | Search workspace messages and/or files (`query`, `scope`, `count`). |
| `slack_search_users` | List or filter members (`query` optional). |
| `slack_search_channels` | List or filter channels the token can see (`query` optional). |
| `slack_send_message` | Post to a channel (`channel`, `text`). |

**Mock vs live**

- **`USE_SLACK_MOCK=true`:** Each tool returns **mock JSON** from `app.infrastructure.slack.public_mock`—no Slack network calls, no token. Sending a message appends only to the **MCP process** in-memory store (not the API process used by the Slack-like UI).  
- **`USE_SLACK_MOCK=false`:** Each tool resolves a **Slack user OAuth token** in order: `Authorization: Bearer …` on the incoming HTTP request, else `SLACK_USER_TOKEN` from the environment. It then runs the corresponding **use case** and returns structured results, or `ok: false` with error details on Slack API failures.

So in one sentence: **your MCP server is a separate HTTP Streamable MCP endpoint that exposes four Slack-workspace tools**, backed either by **real Slack Web APIs** (with a user token) or by **deterministic mock data** for demos and tests.

---

## Quick reference URLs

| Surface | Where |
| --- | --- |
| API index | `GET http://127.0.0.1:8000/` |
| OpenAPI UI | `http://127.0.0.1:8000/docs` |
| MCP (Streamable HTTP) | `http://127.0.0.1:8001` (dedicated app; see `MCP_HTTP_URL`) |
| Public mock REST | `http://127.0.0.1:8000/api/v1/public/mock/...` |
| MCP-shaped mock over REST | `POST http://127.0.0.1:8000/api/v1/mcp-playground/slack_*` |
| Next.js MCP mock UI | `http://localhost:3000/mcp-playground` |

---

## Related docs

- [architecture.md](./architecture.md) — components, boundaries, recommended layout.  
- Repository root [README.md](../README.md) — install, run, env variables, Cursor setup.
