---
name: backend-clean-fastapi-mcp
description: Backend development skill for FastAPI + FastMCP applications using DDD, Clean Architecture, SOLID, PostgreSQL/SQLite, SQLAlchemy, Alembic, and production-grade testing.
version: 1.0.0
---

# Backend Skill: FastAPI + Clean Architecture + FastMCP

## Purpose

Use this skill when building or changing backend code, database access, application use cases, REST APIs, or MCP server capabilities.

The backend must support two external clients over the same application core:

- **FastAPI** for REST/HTTP clients.
- **FastMCP** for AI assistants and agent workflows.

Both interfaces must call the same use cases. Do not create separate business logic for API and MCP.

## Backend Principles

### Dependency rule

```text
interfaces/api      ┐
interfaces/mcp      ├──> application ───> domain
infrastructure      ┘          ↑
                               │
                         abstract ports
```

- `domain/` has pure business code.
- `application/` coordinates use cases and defines ports.
- `infrastructure/` implements ports with SQLAlchemy, email, files, external APIs, etc.
- `interfaces/api/` exposes FastAPI routes.
- `interfaces/mcp/` exposes FastMCP tools, resources, and prompts.

### SOLID in this project

| Principle | Backend meaning |
| --- | --- |
| Single Responsibility | Routes parse HTTP only; tools parse MCP only; use cases run business workflows; repositories persist data. |
| Open/Closed | Add new adapters without changing domain rules. |
| Liskov Substitution | Repository implementations must satisfy repository protocols. |
| Interface Segregation | Prefer small ports like `TaskReader`, `TaskWriter`; avoid giant repository interfaces. |
| Dependency Inversion | Application depends on protocols, not SQLAlchemy or FastAPI. |

## Recommended Backend Structure

```text
src/backend/
  app/
    __init__.py
    main.py
    config.py
    logging.py

    domain/
      shared/
        entity.py
        errors.py
        value_object.py
      tasks/
        entities.py
        value_objects.py
        errors.py
        events.py

    application/
      shared/
        unit_of_work.py
        pagination.py
        result.py
      tasks/
        ports.py
        dto.py
        create_task.py
        list_tasks.py
        complete_task.py

    infrastructure/
      db/
        base.py
        session.py
        models.py
        migrations.py
      tasks/
        sqlalchemy_task_repository.py
      unit_of_work.py

    interfaces/
      api/
        router.py
        dependencies.py
        errors.py
        v1/
          tasks.py
          schemas.py
      mcp/
        server.py
        dependencies.py
        tools.py
        resources.py
        prompts.py
      seeding/
        context.py
        runner.py
        cli.py

  seeds/
    manifest.toml
    <seed_name>/
      data.json
      run.py

  alembic/
  tests/
  pyproject.toml
```

**Seeds:** ordered packages under `seeds/<name>/` with **`data.json`** + thin `run.py` (`load_seed_json`). Commands: `uv run seed run`, `uv run seed add "Label"`. See `src/backend/seeds/README.md`.

For small projects, combine files by feature, but keep the same dependency direction.

## Implementation Workflow

### 1. Define the domain first

Domain code contains business concepts and rules only.

Good domain code:

- Uses dataclasses or simple classes.
- Raises domain-specific exceptions.
- Has no framework imports.
- Is easy to unit test.

Example:

```python
# app/domain/tasks/entities.py
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from app.domain.tasks.errors import TaskAlreadyCompletedError


@dataclass
class Task:
    id: UUID
    title: str
    is_completed: bool = False
    completed_at: datetime | None = None

    def complete(self) -> None:
        if self.is_completed:
            raise TaskAlreadyCompletedError("Task is already completed.")

        self.is_completed = True
        self.completed_at = datetime.now(timezone.utc)
```

### 2. Create application use cases

Use cases coordinate domain objects and ports. They should not know whether the caller is HTTP, MCP, CLI, or a test.

```python
# app/application/tasks/ports.py
from typing import Protocol
from uuid import UUID

from app.domain.tasks.entities import Task


class TaskRepository(Protocol):
    async def add(self, task: Task) -> None: ...
    async def get_by_id(self, task_id: UUID) -> Task | None: ...
    async def list_open(self, *, limit: int, offset: int) -> list[Task]: ...
```

```python
# app/application/tasks/create_task.py
from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.tasks.ports import TaskRepository
from app.domain.tasks.entities import Task


@dataclass(frozen=True)
class CreateTaskCommand:
    title: str


@dataclass(frozen=True)
class TaskDTO:
    id: UUID
    title: str
    is_completed: bool


class CreateTask:
    def __init__(self, tasks: TaskRepository) -> None:
        self._tasks = tasks

    async def execute(self, command: CreateTaskCommand) -> TaskDTO:
        task = Task(id=uuid4(), title=command.title.strip())
        await self._tasks.add(task)
        return TaskDTO(id=task.id, title=task.title, is_completed=task.is_completed)
```

### 3. Implement infrastructure adapters

Infrastructure translates between domain objects and external systems.

Rules:

- SQLAlchemy models stay in `infrastructure/db`.
- Repositories map ORM rows to domain objects.
- Do not return ORM rows outside infrastructure.
- Use explicit transaction boundaries through a Unit of Work for multi-step workflows.

```python
# app/infrastructure/tasks/sqlalchemy_task_repository.py
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.tasks.ports import TaskRepository
from app.domain.tasks.entities import Task
from app.infrastructure.db.models import TaskRow


class SqlAlchemyTaskRepository(TaskRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, task: Task) -> None:
        self._session.add(
            TaskRow(
                id=task.id,
                title=task.title,
                is_completed=task.is_completed,
                completed_at=task.completed_at,
            )
        )

    async def get_by_id(self, task_id: UUID) -> Task | None:
        row = await self._session.get(TaskRow, task_id)
        if row is None:
            return None
        return self._to_domain(row)

    async def list_open(self, *, limit: int, offset: int) -> list[Task]:
        statement = (
            select(TaskRow)
            .where(TaskRow.is_completed.is_(False))
            .order_by(TaskRow.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.scalars(statement)).all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: TaskRow) -> Task:
        return Task(
            id=row.id,
            title=row.title,
            is_completed=row.is_completed,
            completed_at=row.completed_at,
        )
```

### 4. Expose REST API through FastAPI

FastAPI schemas are transport DTOs. They are not domain entities.

```python
# app/interfaces/api/v1/tasks.py
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.application.tasks.create_task import CreateTask, CreateTaskCommand, TaskDTO
from app.interfaces.api.dependencies import get_create_task

router = APIRouter(prefix="/tasks", tags=["tasks"])


class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class TaskResponse(BaseModel):
    id: str
    title: str
    is_completed: bool

    @classmethod
    def from_dto(cls, dto: TaskDTO) -> "TaskResponse":
        return cls(id=str(dto.id), title=dto.title, is_completed=dto.is_completed)


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    request: CreateTaskRequest,
    use_case: CreateTask = Depends(get_create_task),
) -> TaskResponse:
    dto = await use_case.execute(CreateTaskCommand(title=request.title))
    return TaskResponse.from_dto(dto)
```

API rules:

- Use `APIRouter` per bounded context.
- Use `response_model` for public responses.
- Use dependency injection for use cases and auth.
- Map domain/application exceptions to consistent HTTP errors.
- Never expose stack traces or internal exception details.

### 5. Expose MCP through FastMCP

MCP tools are interface adapters. They call use cases like routes do.

```python
# app/interfaces/mcp/tools.py
from pydantic import BaseModel, Field
from fastmcp import FastMCP

from app.application.tasks.create_task import CreateTaskCommand
from app.interfaces.mcp.dependencies import build_create_task

mcp = FastMCP("Task App MCP")


class CreateTaskInput(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=160,
        description="Short task title. Example: 'Prepare sprint demo'.",
    )


@mcp.tool
async def task_create(input: CreateTaskInput) -> dict[str, object]:
    """Create a task and return its ID, title, and completion state."""
    use_case = build_create_task()
    dto = await use_case.execute(CreateTaskCommand(title=input.title))
    return {
        "id": str(dto.id),
        "title": dto.title,
        "is_completed": dto.is_completed,
    }
```

MCP tool rules:

- Name tools with `<domain>_<action>`: `task_create`, `task_list`, `task_complete`.
- Keep descriptions short and action-oriented.
- Use Pydantic input models with field descriptions and examples.
- Return structured JSON that is easy for an LLM client to parse.
- Paginate list tools.
- Mark destructive tools clearly in the description and require confirmation input.
- Never expose raw database errors, SQL, stack traces, secrets, or internal file paths.

MCP resource rules:

- Use resources for stable read-only context: app configuration, current user profile, project summary, schema metadata.
- Keep resources small. Add pagination or filtering for large datasets.
- Do not use resources for mutations.

MCP prompt rules:

- Use prompts for repeatable workflows such as “summarize project status”, “draft release notes”, or “review failed tests”.
- Prompts should reference available tools/resources by name so agents know what to call.

### 6. Wire servers separately

Keep FastAPI and MCP startup separate, but let them share application factories.

```python
# app/main.py
from fastapi import FastAPI

from app.interfaces.api.router import api_router


def create_app() -> FastAPI:
    app = FastAPI(title="Clean Fullstack MCP API", version="0.1.0")
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
```

```python
# app/interfaces/mcp/server.py
from app.interfaces.mcp.tools import mcp


if __name__ == "__main__":
    mcp.run()
```

## Database Guidance

### PostgreSQL vs SQLite

| Use PostgreSQL when | Use SQLite when |
| --- | --- |
| Production deployment | Local dev, demos, tests, small single-user apps |
| Multiple concurrent writers | Simple prototype |
| Need JSONB, full-text, indexes, extensions | Minimal setup matters more |
| Need robust migrations and backups | Disposable local database |

Rules:

- Hide database differences behind repository ports.
- Keep migrations database-aware. SQLite cannot support every PostgreSQL operation the same way.
- Use PostgreSQL in CI if production is PostgreSQL.
- Use SQLite only when the feature does not depend on PostgreSQL-specific behavior.

### SQLAlchemy async rules

- Use `AsyncSession` for request-scoped work.
- Do not share sessions across concurrent requests.
- Avoid lazy-loading surprises in async code; load relationships explicitly.
- Keep transactions short.
- Add indexes for frequent filters and joins.
- Review generated SQL for complex queries.

### Alembic rules

- Every schema change gets a migration.
- Migration names explain the business change.
- Migrations must be reversible unless documented otherwise.
- Seed data for tests belongs in fixtures, not production migrations.

## Configuration

Use Pydantic Settings or a small typed config module.

Required environment variables should be documented in `.env.example`:

```text
APP_ENV=local
DATABASE_URL=sqlite+aiosqlite:///./local.db
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000
```

Do not hardcode secrets. Do not commit `.env`.

## Error Handling

Use a consistent error shape:

```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "Task was not found.",
    "details": {}
  }
}
```

Error categories:

| Category | HTTP | MCP behavior |
| --- | --- | --- |
| Validation error | 422 | Return actionable validation message |
| Not found | 404 | Return safe not-found error |
| Conflict/business rule | 409 | Return business-rule explanation |
| Unauthorized | 401 | Return auth-required message |
| Forbidden | 403 | Return permission-denied message |
| Unexpected | 500 | Log details, return generic message |

## Security Checklist

- Validate every input at the boundary.
- Use parameterized ORM queries.
- Hash passwords with a modern password hashing library if auth is implemented.
- Use HTTPS in production.
- Configure CORS narrowly.
- Add rate limiting for public APIs and exposed MCP transports.
- Never log passwords, tokens, API keys, or full authorization headers.
- Check authorization in use cases, not only in routes.
- Protect destructive MCP tools with confirmation fields and authorization.

## Observability Checklist

Add these early:

- `/health` for liveness.
- `/ready` for database readiness when deployed.
- Structured JSON logs in production.
- Request ID/correlation ID.
- Error logging with stack traces only server-side.
- Metrics/tracing when deployed beyond local development.

## Backend Definition of Done

Before handing off backend work:

- [ ] Domain and use-case tests pass.
- [ ] API tests pass for every route changed.
- [ ] MCP tests pass for every tool/resource changed.
- [ ] Database migration exists and runs cleanly.
- [ ] `ruff format`, `ruff check`, and type check pass.
- [ ] OpenAPI docs show correct request/response examples.
- [ ] Error cases are tested, not just happy paths.
- [ ] No business logic was placed in routes, MCP tools, or repositories.
