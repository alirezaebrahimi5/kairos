---
name: testing-fullstack-mcp
description: Testing strategy for FastAPI, FastMCP, Next.js/React, PostgreSQL/SQLite, Clean Architecture, DDD, and SOLID projects.
version: 1.0.0
---

# Testing Skill: Fullstack + MCP Quality

## Purpose

Use this skill whenever adding features, fixing bugs, refactoring, or changing architecture.

Testing must prove that:

- Domain rules are correct.
- Use cases coordinate behavior correctly.
- Repositories persist and retrieve data correctly.
- FastAPI endpoints expose the correct contract.
- FastMCP tools/resources expose safe, useful AI-facing capabilities.
- Frontend components work for users.
- Critical workflows work end to end.

## Test Pyramid

```text
             E2E: Playwright critical journeys
          ──────────────────────────────────────
        Contract: REST API + MCP tool/resource tests
      ────────────────────────────────────────────
    Integration: repositories, DB, auth, external adapters
  ──────────────────────────────────────────────────
 Unit: domain entities, value objects, use cases, utilities
```

Prefer many fast unit tests and fewer slow E2E tests.

## Test Types by Layer

| Layer | What to test | Tooling | Should use DB? |
| --- | --- | --- | --- |
| Domain | Entity behavior, value object validation, domain errors | pytest | No |
| Application | Use cases, authorization, port interactions | pytest + fakes | Usually no |
| Infrastructure | SQLAlchemy repositories, Unit of Work, migrations | pytest-asyncio | Yes |
| API | HTTP status, request/response schemas, error mapping | httpx AsyncClient | Yes or fake app deps |
| MCP | Tool input validation, outputs, errors, read-only behavior | pytest + FastMCP client/inspector-compatible checks | Yes or fake use cases |
| Frontend unit | Helpers, schemas, formatters | Vitest | No |
| Frontend component | Forms, tables, interaction, accessible output | Testing Library + MSW | No real backend |
| E2E | Login, create/list/update core resources | Playwright | Test environment |

## Naming Rules

Backend:

```text
tests/backend/unit/domain/tasks/test_task.py
tests/backend/unit/application/tasks/test_create_task.py
tests/backend/integration/tasks/test_sqlalchemy_task_repository.py
tests/backend/contract/api/test_tasks_api.py
tests/backend/contract/mcp/test_tasks_mcp.py
```

Frontend:

```text
src/frontend/features/tasks/__tests__/task-create-form.test.tsx
src/frontend/features/tasks/__tests__/schemas.test.ts
```

E2E:

```text
tests/e2e/tasks.spec.ts
```

## Backend Unit Tests

Domain tests should be pure and fast.

```python
# tests/backend/unit/domain/tasks/test_task.py
from uuid import uuid4

import pytest

from app.domain.tasks.entities import Task
from app.domain.tasks.errors import TaskAlreadyCompletedError


def test_complete_marks_task_completed() -> None:
    task = Task(id=uuid4(), title="Prepare demo")

    task.complete()

    assert task.is_completed is True
    assert task.completed_at is not None


def test_complete_rejects_completed_task() -> None:
    task = Task(id=uuid4(), title="Prepare demo")
    task.complete()

    with pytest.raises(TaskAlreadyCompletedError):
        task.complete()
```

Application tests should use fakes instead of real databases when possible.

```python
# tests/backend/unit/application/tasks/test_create_task.py
from app.application.tasks.create_task import CreateTask, CreateTaskCommand
from app.domain.tasks.entities import Task


class FakeTaskRepository:
    def __init__(self) -> None:
        self.items: list[Task] = []

    async def add(self, task: Task) -> None:
        self.items.append(task)

    async def get_by_id(self, task_id):
        return next((task for task in self.items if task.id == task_id), None)

    async def list_open(self, *, limit: int, offset: int):
        return [task for task in self.items if not task.is_completed][offset:offset + limit]


async def test_create_task_returns_created_task() -> None:
    repository = FakeTaskRepository()
    use_case = CreateTask(repository)

    dto = await use_case.execute(CreateTaskCommand(title="Prepare demo"))

    assert dto.title == "Prepare demo"
    assert dto.is_completed is False
    assert len(repository.items) == 1
```

## Backend Integration Tests

Use integration tests for real database behavior.

Rules:

- Use PostgreSQL in CI if production uses PostgreSQL.
- SQLite is acceptable for fast local smoke tests, but not as the only database test when production is PostgreSQL.
- Roll back or recreate database state per test.
- Test indexes and constraints that protect business rules.
- Test migrations on an empty database and on representative existing data.

Example fixture shape:

```python
# tests/backend/conftest.py
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        yield session

    await engine.dispose()
```

For real projects, create tables/migrations in the fixture or use a dedicated test database.

## API Contract Tests

API tests verify the public HTTP behavior.

```python
# tests/backend/contract/api/test_tasks_api.py
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_task_returns_201(api_client: AsyncClient) -> None:
    response = await api_client.post("/api/v1/tasks", json={"title": "Prepare demo"})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Prepare demo"
    assert body["is_completed"] is False


@pytest.mark.asyncio
async def test_create_task_rejects_empty_title(api_client: AsyncClient) -> None:
    response = await api_client.post("/api/v1/tasks", json={"title": ""})

    assert response.status_code == 422
```

API tests should cover:

- Success response.
- Validation error.
- Not found.
- Conflict/business rule.
- Unauthorized/forbidden when auth exists.
- Pagination and filtering.

## MCP Contract Tests

Every MCP tool/resource expected to be used by an AI agent must have a contract test.

MCP tests should verify:

- Tool appears with the expected name.
- Input validation rejects bad data.
- Output shape is stable and small.
- Read-only tools do not mutate state.
- Destructive tools require explicit confirmation when applicable.
- Errors are safe and actionable.

Example pattern:

```python
# tests/backend/contract/mcp/test_tasks_mcp.py
import pytest

from app.interfaces.mcp.tools import task_create, CreateTaskInput


@pytest.mark.asyncio
async def test_task_create_returns_structured_output() -> None:
    result = await task_create(CreateTaskInput(title="Prepare demo"))

    assert set(result) == {"id", "title", "is_completed"}
    assert result["title"] == "Prepare demo"
    assert result["is_completed"] is False
```

When the project uses a FastMCP test client, prefer testing through the client instead of calling the function directly. Direct calls are still useful for fast unit-level coverage.

## Frontend Unit and Component Tests

Use Testing Library like a user:

- Query by role, label, text, or placeholder only when appropriate.
- Avoid implementation details such as internal state names.
- Mock APIs with MSW, not random `fetch` monkey-patches in every test.
- Test validation messages and disabled/loading states.

Example schema test:

```ts
import { describe, expect, it } from 'vitest'
import { createTaskSchema } from '../schemas'

describe('createTaskSchema', () => {
  it('rejects empty title', () => {
    const result = createTaskSchema.safeParse({ title: '' })
    expect(result.success).toBe(false)
  })
})
```

Example component test:

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { TaskCreateForm } from '../components/task-create-form'

describe('TaskCreateForm', () => {
  it('shows validation error for empty title', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()

    render(<TaskCreateForm onSubmit={onSubmit} />)

    await user.click(screen.getByRole('button', { name: /create task/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/title/i)
    expect(onSubmit).not.toHaveBeenCalled()
  })
})
```

## E2E Tests

E2E tests are expensive. Cover only critical user journeys:

- Authentication if present.
- Main create/list/update/delete workflow.
- Main error recovery flow.
- One permission-sensitive workflow if roles exist.

Example:

```ts
// tests/e2e/tasks.spec.ts
import { expect, test } from '@playwright/test'

test('user creates a task and sees it in the list', async ({ page }) => {
  await page.goto('/tasks')
  await page.getByLabel(/title/i).fill('Prepare demo')
  await page.getByRole('button', { name: /create task/i }).click()

  await expect(page.getByText('Prepare demo')).toBeVisible()
})
```

E2E rules:

- Use stable selectors: roles first, then `data-testid` for hard cases.
- Reset test data between tests.
- Do not test every validation rule in E2E; use component/API tests for that.
- Keep E2E tests deterministic.

## Coverage Targets

| Area | Target |
| --- | --- |
| Domain/application | 90%+ meaningful branch coverage |
| Infrastructure | Cover critical repositories and migrations |
| API/MCP contracts | 100% of exposed endpoints/tools have at least one success and one failure test |
| Frontend components | 80%+ for feature components |
| E2E | 3-5 critical workflows, not broad coverage |

Coverage is a signal, not the goal. A test that proves a business rule matters more than a line-count target.

## Test Data Rules

- Builders/factories are allowed when repeated setup appears three or more times.
- Keep fixtures readable.
- Use realistic values.
- Avoid global mutable test data.
- Do not rely on test execution order.

## External Services

- Unit tests use fakes.
- Integration tests use local containers or sandbox services.
- API clients use timeouts and retries in production code.
- Tests must not call paid or production external services.

## Continuous Integration Checklist

Minimum CI jobs:

```bash
# Backend
cd src/backend
uv run ruff format --check .
uv run ruff check .
uv run mypy app seeds tests
uv run pytest --cov=app --cov-report=term-missing

# Frontend
cd src/frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test -- --run
pnpm build

# E2E
pnpm playwright test
```

## Bug Fix Testing Rule

Every bug fix must include a regression test that fails before the fix and passes after the fix.

Regression test location:

- Domain bug → domain unit test.
- Use-case bug → application unit test.
- SQL bug → repository integration test.
- API contract bug → API contract test.
- MCP bug → MCP contract test.
- UI bug → component or E2E test depending on scope.

## Testing Definition of Done

- [ ] Test names describe behavior, not implementation.
- [ ] New business rules have domain/application tests.
- [ ] API and MCP surfaces have contract tests.
- [ ] Frontend behavior has component tests.
- [ ] Critical path has E2E coverage.
- [ ] Tests are deterministic and isolated.
- [ ] CI commands are documented and pass locally.
- [ ] No test depends on production services or secrets.
