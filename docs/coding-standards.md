# Coding Standards

## Purpose

These standards help junior developers write code that is easy to read, safe to change, and consistent across backend, MCP, frontend, and tests.

The standards are intentionally practical:

- Keep code simple.
- Keep boundaries clear.
- Write tests for behavior.
- Prefer explicit names.
- Avoid clever abstractions until the project needs them.

## Core Principles

| Principle | Rule |
| --- | --- |
| KISS | Use the simplest design that solves the current problem. |
| YAGNI | Do not build future features without a real requirement. |
| DRY | Remove duplication after the pattern appears, not before. |
| SOLID | Keep responsibilities small and dependencies pointed inward. |
| Clean Architecture | Frameworks are details; business rules do not depend on them. |
| DDD | Use business language in code names. |
| Boy Scout Rule | Leave touched code cleaner than you found it. |

## Dependency Rules

Never violate these rules:

- Domain code imports only Python standard library and domain modules.
- Application code imports domain and application modules only.
- Infrastructure code may import application ports and domain objects.
- API code may import application use cases and API schemas.
- MCP code may import application use cases and MCP schemas.
- Frontend code calls backend contracts, not the database.

Bad:

```python
# domain/tasks/entities.py
from sqlalchemy import Column  # not allowed in domain
```

Good:

```python
# domain/tasks/entities.py
from dataclasses import dataclass
```

## Naming Standards

### General

| Thing | Style | Example |
| --- | --- | --- |
| Python files | `snake_case.py` | `create_task.py` |
| Python classes | `PascalCase` | `CreateTask` |
| Python functions | `snake_case` | `create_task` |
| TypeScript files | `kebab-case.tsx` | `task-create-form.tsx` |
| React components | `PascalCase` | `TaskCreateForm` |
| Constants | `UPPER_SNAKE_CASE` | `MAX_TITLE_LENGTH` |
| Booleans | question-like names | `isCompleted`, `hasPermission`, `canEdit` |
| MCP tools | `<context>_<action>` | `task_create` |
| API routes | plural nouns | `/api/v1/tasks` |

### Use business language

Bad:

```text
DataManager
ThingService
process_item
```

Good:

```text
TaskRepository
CompleteTask
project_invite_member
```

## Function and Method Rules

- One function does one thing.
- Prefer 0-3 parameters. Use a command/query object for more.
- Use guard clauses instead of deep nesting.
- Avoid hidden side effects.
- Do not mutate inputs unless the method name clearly communicates it.
- Keep public functions typed.

Bad:

```python
def handle(data, db, send_email, flag, user):
    ...
```

Good:

```python
@dataclass(frozen=True)
class InviteMemberCommand:
    project_id: UUID
    email: str
    role: ProjectRole


async def execute(self, command: InviteMemberCommand) -> InviteMemberResult:
    ...
```

## Backend Standards

### Domain

- Use dataclasses or plain classes.
- Keep methods close to the data they protect.
- Raise domain errors for business-rule violations.
- Do not use Pydantic for domain entities unless there is a documented reason.
- Do not use ORM models as domain entities.

### Application

- Use cases are named with verbs: `CreateTask`, `CompleteTask`, `InviteMember`.
- Commands represent intent: `CreateTaskCommand`.
- Queries represent reads: `ListTasksQuery`.
- Ports are protocols/interfaces: `TaskRepository`, `EmailSender`.
- Authorization for business actions belongs here, not only in routers.

### Infrastructure

- Repositories map ORM rows to domain objects.
- Keep SQLAlchemy-specific code out of application/domain.
- Prefer explicit queries.
- Keep transactions short.
- Add indexes intentionally.

### FastAPI

- Routers are thin.
- Request/response schemas live near routes or in `schemas.py`.
- Do not return ORM rows.
- Use clear status codes.
- Use consistent error shape.
- Keep OpenAPI examples up to date for public routes.

### FastMCP

- Tools are thin adapters over use cases.
- Input models use Pydantic validation and field descriptions.
- Outputs are structured dictionaries or typed output models.
- Use small, stable tool names.
- Do not expose arbitrary database query tools to AI clients.
- Destructive tools require explicit confirmation input.

## Frontend Standards

### React and Next.js

- Server Components by default.
- Use Client Components only for interactivity.
- Keep `'use client'` as low as possible.
- Use feature folders for feature-specific code.
- Use shared UI components for repeated presentation patterns.
- Avoid giant components; extract when a section has its own state, test, or responsibility.

### TypeScript

- Strict mode required.
- Avoid `any`; use `unknown` and parse/validate.
- Export types intentionally.
- Prefer discriminated unions for UI states.

Example:

```ts
type LoadState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string }
```

### Styling

- Use Tailwind utility classes for layout and common styling.
- Keep class names readable.
- Extract reusable UI components when repeated.
- Do not use inline styles unless the value is truly dynamic.

### Accessibility

- Labels are required for form controls.
- Buttons must have accessible names.
- Focus styles must remain visible.
- Error messages must be announced or easy to find.
- Keyboard navigation must work for interactive UI.

## Error Handling Standards

### Backend error shape

```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "Task was not found.",
    "details": {}
  }
}
```

Rules:

- Error codes are stable and uppercase.
- Messages are safe to show to users and AI clients.
- Details are optional and should not leak secrets.
- Logs may contain stack traces; responses must not.

### Frontend error handling

- Show field errors near fields.
- Show form-level errors for submission failures.
- Show route-level recovery for unexpected errors.
- Never show raw stack traces to users.

## Security Standards

- No secrets in source code.
- No `.env` committed.
- Use `.env.example` for required keys.
- Validate all external input.
- Use backend authorization for every protected action.
- Use parameterized ORM queries.
- Keep CORS narrow.
- Sanitize or encode user-generated content in UI.
- Do not log tokens, passwords, cookies, or API keys.
- MCP tools must follow the same auth rules as REST endpoints.

## Testing Standards

- Test behavior, not implementation details.
- Every bug fix gets a regression test.
- Domain tests need no database.
- Use cases should be testable with fakes.
- Repository tests use a real database or realistic test database.
- API tests verify public contract.
- MCP tests verify tool/resource contract.
- Frontend tests use user-facing queries.
- E2E tests cover critical workflows only.

## Comments and Documentation

Good comments explain why, not what.

Bad:

```python
# Increment count by 1
count += 1
```

Good:

```python
# Business rule: an invite expires after 7 days to limit stale access.
expires_at = now + timedelta(days=7)
```

Document:

- Non-obvious business rules.
- Important trade-offs.
- Public APIs.
- Setup commands.
- Architecture decisions.

Do not document obvious syntax.

## Review Checklist

Before merging, confirm:

### Architecture

- [ ] Dependencies point inward.
- [ ] Business rules are not in routes, MCP tools, or UI.
- [ ] New abstractions are justified by real duplication or complexity.

### Backend

- [ ] Inputs are validated.
- [ ] Errors use the standard shape.
- [ ] Repositories return domain objects or DTOs, not ORM rows.
- [ ] Migration exists for schema changes.
- [ ] API/MCP authorization is enforced through use cases.

### Frontend

- [ ] Component is accessible.
- [ ] Loading/error/empty states exist.
- [ ] API responses are validated or generated from contract types.
- [ ] Client components are necessary and minimal.

### Tests

- [ ] Business behavior has tests.
- [ ] API/MCP contracts have tests.
- [ ] Frontend behavior has tests.
- [ ] Bug fixes include regression tests.

### Seeds (backend)

- [ ] Each seed lives in `seeds/<slug>/` with `data.json` (payload) and `run.py` with `async def run(ctx: SeedContext) -> None` that uses `load_seed_json` when data belongs in JSON.
- [ ] The slug is registered in `seeds/manifest.toml` in dependency order.
- [ ] The seed is idempotent or clearly documented if it is not.
- [ ] The seed calls application use cases or repositories instead of inlining business rules.

### Quality

- [ ] Lint passes.
- [ ] Type checks pass.
- [ ] Tests pass.
- [ ] No secrets or debug-only code committed.

## Anti-Patterns

Avoid these:

- Business logic in FastAPI route functions.
- Business logic in FastMCP tools.
- ORM models used as API responses.
- React components that fetch, transform, validate, and render everything in one file.
- Global state for data that belongs in the URL or server cache.
- `utils.py` or `helpers.ts` dumping grounds.
- Premature generic repositories.
- Catching `Exception` and ignoring it.
- Returning raw exception messages to users.
- Creating MCP tools like `run_sql` or `execute_shell` for normal app users.

## Required Commands

Backend:

```bash
cd src/backend
uv run ruff format .
uv run ruff check .
uv run mypy app seeds tests
uv run pytest
uv run seed run
```

Public **OpenAPI** docs are served at `/docs` and `/redoc` while the server runs; keep route `summary`/`description` fields accurate so generated docs stay trustworthy.

Frontend:

```bash
cd src/frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

E2E:

```bash
pnpm playwright test
```
