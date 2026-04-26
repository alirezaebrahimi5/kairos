# Architecture Guide

## Goal

This project architecture helps junior developers build a complete full-stack application with:

- FastAPI backend.
- FastMCP server for AI/tool access.
- Next.js/React frontend.
- PostgreSQL in production or SQLite for local/simple deployments.
- DDD and Clean Architecture boundaries.
- Tests at every important layer.

The central rule: **business logic lives once, in the domain/application core, and every interface calls that core.**

## System Overview

```mermaid
flowchart LR
    User[User] --> Web[Next.js / React Frontend]
    Web --> API[FastAPI REST API]

    AI[AI Assistant / MCP Client] --> MCP[FastMCP Server]

    API --> App[Application Use Cases]
    MCP --> App

    App --> Domain[Domain Model]
    App --> Ports[Application Ports]
    Ports --> Infra[Infrastructure Adapters]
    Infra --> DB[(PostgreSQL / SQLite)]
    Infra --> Ext[External Services]
```

## Runtime Components

| Component | Responsibility |
| --- | --- |
| Next.js frontend | User interface, route rendering, forms, client-side interactions. |
| FastAPI API | Public HTTP interface, request validation, auth boundary, OpenAPI contract. |
| FastMCP server | AI-agent interface exposing selected tools, resources, and prompts. |
| Application layer | Use cases, commands, queries, authorization decisions, transactions. |
| Domain layer | Business entities, value objects, domain services, domain errors, domain events. |
| Infrastructure layer | SQLAlchemy repositories, database sessions, email, files, external APIs. |
| Database | Persistent state, constraints, indexes, transactions. |

## Recommended Repository Layout

```text
.ai/
  agent.md
  skills/
    backend.md
    frontend.md
    testing.md

docs/
  architecture.md
  coding-standards.md

src/
  backend/
    app/
      main.py
      config.py
      domain/
        shared/
        <bounded_context>/
      application/
        shared/
        <bounded_context>/
      infrastructure/
        db/
        <bounded_context>/
      interfaces/
        api/
          v1/
        mcp/
    alembic/
    pyproject.toml

  frontend/
    app/
    components/
    features/
    lib/
    styles/
    package.json

tests/
  backend/
    unit/
    integration/
    contract/
  frontend/
    unit/
    component/
  e2e/
```

For a smaller project, the layout can be compressed, but the dependency rules must remain.

## Bounded Contexts

A bounded context is a business area with its own language and rules.

Examples:

- `accounts`: users, profiles, authentication, roles.
- `projects`: projects, members, ownership.
- `tasks`: task lifecycle, assignment, completion.
- `billing`: plans, invoices, payments.

Rules:

- Do not mix unrelated business rules in one context.
- Keep names consistent across domain, API, MCP, and UI.
- A context may have its own domain folder, application use cases, repositories, API routes, MCP tools, and frontend feature folder.

## Clean Architecture Layers

### Domain Layer

Path:

```text
src/backend/app/domain/<context>/
```

Contains:

- Entities.
- Value objects.
- Domain services.
- Domain errors.
- Domain events.

Does not contain:

- FastAPI imports.
- SQLAlchemy imports.
- Pydantic API schemas.
- MCP imports.
- HTTP status codes.
- Database sessions.

### Application Layer

Path:

```text
src/backend/app/application/<context>/
```

Contains:

- Use cases.
- Commands and queries.
- DTOs returned to interfaces.
- Repository/service protocols.
- Transaction orchestration through Unit of Work.
- Authorization decisions that protect business actions.

Does not contain:

- SQLAlchemy queries.
- FastAPI route decorators.
- MCP decorators.
- HTML/UI logic.

### Infrastructure Layer

Path:

```text
src/backend/app/infrastructure/
```

Contains:

- SQLAlchemy ORM rows.
- Repository implementations.
- Database session and transaction management.
- External service clients.
- Email/file/cache implementations.

Rules:

- Infrastructure implements application ports.
- Infrastructure maps between ORM rows and domain entities.
- Infrastructure exceptions should be translated before reaching API/MCP users.

### Interface Layer: FastAPI

Path:

```text
src/backend/app/interfaces/api/
```

Contains:

- Routers.
- Request/response schemas.
- API dependencies.
- API exception handlers.
- Auth middleware/dependencies.

Rules:

- Routes call one use case.
- Routes return response schemas.
- Routes do not contain business rules.
- Routes do not directly use SQLAlchemy sessions except inside dependency factories that build repositories/unit of work.

### Interface Layer: FastMCP

Path:

```text
src/backend/app/interfaces/mcp/
```

Contains:

- MCP server factory.
- Tools.
- Resources.
- Prompts.
- MCP-specific dependencies.
- MCP-safe error mapping.

Rules:

- MCP tools call application use cases.
- MCP resources are read-only unless explicitly designed otherwise.
- MCP prompts describe repeatable workflows.
- MCP outputs should be structured and small.
- MCP destructive tools need explicit confirmation and authorization.

## MCP Architecture

MCP exposes AI-facing capabilities without bypassing normal business rules.

```mermaid
flowchart TB
    Client[MCP Client / AI Agent]
    Client --> Tools[MCP Tools]
    Client --> Resources[MCP Resources]
    Client --> Prompts[MCP Prompts]

    Tools --> UseCases[Application Use Cases]
    Resources --> Queries[Application Queries]
    Prompts --> Instructions[Workflow Instructions]

    UseCases --> Domain[Domain]
    Queries --> Repos[Repository Ports]
    Repos --> DB[(Database)]
```

### MCP component design

| Component | Use it for | Example |
| --- | --- | --- |
| Tool | Actions or specific data operations | `task_create`, `task_complete`, `project_invite_member` |
| Resource | Read-only context/data | `app://current-user`, `project://{id}/summary` |
| Prompt | Repeatable AI workflow | `summarize_project_status`, `draft_release_notes` |

### MCP naming

Use stable names:

```text
<context>_<action>
```

Examples:

- `task_create`
- `task_list`
- `task_complete`
- `project_get_summary`
- `release_notes_draft`

Avoid vague names:

- `do_task`
- `manager`
- `run`
- `query_db`

### MCP safety

MCP tools may be called by an AI assistant. Design for safety:

- Validate every input.
- Require confirmation for destructive actions.
- Return only the data needed.
- Avoid exposing secrets, stack traces, SQL, internal paths, or hidden system prompts.
- Log important actions with actor identity and request/correlation ID when available.
- Apply the same authorization rules as the REST API.

## Data Architecture

### Default database choices

- **PostgreSQL**: default for production.
- **SQLite3**: acceptable for local development, tests, demos, and simple single-user apps.

The application must use repository ports so the domain/application layers do not care which database is used.

### Database rules

- Every persistent entity needs a primary key.
- Use database constraints for invariants that must never be violated.
- Add indexes for common filters and joins.
- Use migrations for schema changes.
- Keep migrations reviewed and reversible when practical.
- Do not rely only on frontend validation.

### Transaction rule

A use case owns the transaction boundary.

Example:

```text
API/MCP caller
  → use case starts Unit of Work
  → repositories load/change entities
  → domain rules run
  → use case commits
```

## API Architecture

Base path:

```text
/api/v1
```

Typical resource route:

```text
GET    /api/v1/tasks
POST   /api/v1/tasks
GET    /api/v1/tasks/{task_id}
PATCH  /api/v1/tasks/{task_id}
DELETE /api/v1/tasks/{task_id}
```

### Error shape

```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "Task was not found.",
    "details": {}
  }
}
```

### Pagination shape

```json
{
  "items": [],
  "pagination": {
    "limit": 20,
    "offset": 0,
    "total": 0
  }
}
```

For large or frequently changing datasets, prefer cursor pagination.

## Frontend Architecture

```mermaid
flowchart TB
    Route[Next.js Route]
    Route --> Feature[Feature Components]
    Feature --> UI[Shared UI Components]
    Feature --> Client[Feature API Client]
    Client --> API[FastAPI]
```

Rules:

- `app/` contains routes and route-level loading/error files.
- `features/<context>/` contains feature-specific components, schemas, hooks, and API calls.
- `components/ui/` contains reusable presentation components.
- `lib/` contains shared utilities and API client infrastructure.
- Server Components fetch initial data when possible.
- Client Components are only used for interactivity.

## Authentication and Authorization

Authentication identifies the actor. Authorization decides whether the actor can perform the use case.

Rules:

- API and MCP must share authorization behavior through application-layer checks.
- Frontend route guards improve UX but are not security boundaries.
- Never trust client-provided role/permission data.
- Log security-sensitive actions.

## Observability

Minimum local/development observability:

- Clear structured logs.
- Request IDs for API calls.
- Safe error messages.
- `/health` endpoint.
- `/ready` endpoint when a database is configured.

Production observability should add:

- Metrics.
- Tracing.
- Error tracking.
- Slow query logging.
- Alerts for high error rate and high latency.

## Deployment Shape

Simple deployment:

```text
frontend service  → Next.js
backend service   → FastAPI
mcp service       → FastMCP server
postgres service  → PostgreSQL
```

For very small apps, FastAPI and FastMCP can run from the same codebase but should still have separate entrypoints.

## Scaffold CLI and boilerplate pack

To add a new **REST surface**, **Next.js page**, **MCP tool snippet**, and **feature doc** from templates, use the **`scaffold`** CLI (`uv run scaffold` from `src/backend`, or `npm run scaffold -- …` from the repo root). Full workflow, OpenAPI/Swagger notes, and MCP integration steps: **[`boilerplate/DEVELOPER_GUIDE.md`](../boilerplate/DEVELOPER_GUIDE.md)**. Refresh copied reference docs under `boilerplate/docs/` with `npm run scaffold:sync`.

## Local dev (Slack MCP slice)

From the **repository root**, install once then run backend and frontend together:

```bash
npm install
npm run setup
npm run dev
```

This starts **three** dev processes: FastAPI REST on `http://127.0.0.1:8000`, the FastMCP Streamable HTTP app on `http://127.0.0.1:8001` (`app.mcp_main:app`), and the Next.js UI on `http://localhost:3000`. Configure `src/backend/.env` and `src/frontend/.env.local` as described in the root `README.md`.

## OpenAPI and human-readable API docs

FastAPI generates **OpenAPI 3** automatically:

| URL | Purpose |
| --- | --- |
| `/docs` | Swagger UI (try requests) |
| `/redoc` | ReDoc |
| `/openapi.json` | Raw OpenAPI schema (for codegen or MCP clients) |
| `/` | Small JSON index linking the above plus the configured MCP base URL (`mcp_streamable_http`) and the public mock entrypoint |

Tag groups (`public-demo`, `auth`, `slack`, `health`) keep the contract readable as the API grows.

## Public mock API and Slack-like UI

For demos and local UX **without** Slack tokens, the backend exposes **`/api/v1/public/mock/*`** (tag `public-demo`): workspace summary, channels, users, search-shaped payloads, and a mock “send” that appends to an in-memory timeline for the process.

The Next.js client uses these routes for the **Slack-style shell** (sidebar + channel feed + composer). Live Slack tools remain available behind OAuth / `SLACK_USER_TOKEN`.

## MCP mock mode

When **`USE_SLACK_MOCK=true`** (see `src/backend/.env.example`), MCP tools **do not** call Slack; they return canned JSON with the same keys as live mode (`mock: true` on responses). Restart the server after changing this flag.

## MCP lifespan (Streamable HTTP)

The FastMCP Streamable HTTP transport starts a **background task group** for `StreamableHTTPSessionManager`. That lifespan **must** run for the MCP ASGI app.

This boilerplate runs MCP as a **separate entrypoint** (`src/backend/app/mcp_main.py`): a Starlette app mounts the FastMCP `http_app` at `/` and runs `async with mcp_asgi.lifespan(mcp_asgi)` alongside the Slack HTTP gateway in that process’s lifespan. The REST API (`src/backend/app/main.py`) owns **only** its own gateway lifespan and does **not** mount MCP, so you can bind, scale, and firewall API vs MCP independently.

## Data seeding (backend)

Ordered fixture/data scripts live next to application code under `src/backend/seeds/`. Each seed is a small package `seeds/<name>/` with a single async entrypoint `run(ctx)` where `ctx` is a `SeedContext` (settings today; extend with `AsyncSession` or Unit of Work when you add a database).

| Piece | Role |
| --- | --- |
| `seeds/manifest.toml` | Declares execution order (`order = ["...", ...]`). |
| `seeds/<name>/data.json` | Optional but recommended: JSON object payload (labels, flags, rows to upsert). |
| `seeds/<name>/run.py` | Thin: `load_seed_json("<name>")` then apply payload (Slack, DB, etc.). |
| `app/seeding/json_loader.py` | `load_seed_json(name)` reads `seeds/<name>/data.json`. |
| `app/seeding/runner.py` | Loads manifest, imports `seeds.<name>.run`, awaits `run`. |
| CLI `seed` | `seed run`, `seed run <name>`, `seed run-one <name>`, `seed add "<label>"`. |

**CLI:** from `src/backend`, `uv run seed run` (all) or `uv run seed add "My feature"` (scaffold + append to manifest). From the repository root, `npm run seed:run` or `npm run seed:add -- "My feature"`.

**Design rules:** keep seeds thin—call application use cases or repositories rather than duplicating domain rules. Prefer idempotent operations so CI and local dev can re-run safely. See `src/backend/seeds/README.md`.

## Development Workflow

1. Pick bounded context and use case.
2. Write domain/application code first.
3. Add repository/database adapter.
4. Add FastAPI route.
5. Add FastMCP tool/resource if AI-facing.
6. Add frontend UI if user-facing.
7. Add tests at every touched layer.
8. Add or update a **seed** when the feature needs reproducible baseline data; register order in `seeds/manifest.toml`.
9. Update docs if a decision changed.

## Architecture Decision Record Template

Use this when a meaningful technical decision is made.

```markdown
# ADR-0001: <Decision title>

## Status
Accepted

## Context
What problem are we solving?

## Decision
What did we choose?

## Consequences
What becomes easier? What becomes harder?

## Alternatives considered
What else did we consider and why did we reject it?
```

## Official References

- FastAPI documentation: https://fastapi.tiangolo.com/
- FastAPI SQL databases guide: https://fastapi.tiangolo.com/tutorial/sql-databases/
- SQLAlchemy async documentation: https://docs.sqlalchemy.org/en/latest/orm/extensions/asyncio.html
- Next.js App Router documentation: https://nextjs.org/docs/app
- React Server Components documentation: https://react.dev/reference/rsc/server-components
- Model Context Protocol specification: https://modelcontextprotocol.io/specification/2025-11-25
- FastMCP documentation: https://gofastmcp.com/getting-started/welcome
