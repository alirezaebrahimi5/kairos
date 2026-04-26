---
name: frontend-next-react-clean
description: Frontend development skill for junior-friendly React and Next.js applications integrated with FastAPI and MCP-backed products.
version: 1.0.0
---

# Frontend Skill: Next.js + React + TypeScript

## Purpose

Use this skill when building user-facing pages, components, forms, client API integrations, frontend tests, or frontend architecture.

The frontend should be simple for junior developers to reason about:

- Clear feature folders.
- Type-safe data contracts.
- Accessible components.
- Minimal client JavaScript.
- Good error and loading states.
- No duplicated backend business rules.

## Default Frontend Stack

| Area | Default |
| --- | --- |
| Framework | Next.js App Router |
| UI runtime | React |
| Language | TypeScript strict mode |
| Styling | Tailwind CSS |
| Forms | React Hook Form + Zod |
| Server data | Server Components for route data; TanStack Query for interactive client-side data |
| API mocking | MSW |
| Unit/component tests | Vitest + Testing Library |
| E2E tests | Playwright |
| Package manager | pnpm |

Use plain React + Vite only for smaller apps that do not need routing, SSR, or Next.js features.

## Frontend Architecture Rule

The frontend is an adapter over backend capabilities. It must not own backend business rules.

```text
Next.js route/page
  ↓
feature component
  ↓
frontend service/client
  ↓
FastAPI API contract
  ↓
backend application use case
```

Do not call the database from the frontend. Do not bypass backend authorization.

## Recommended Structure

```text
src/frontend/
  app/
    layout.tsx
    page.tsx
    error.tsx
    loading.tsx
    not-found.tsx
    tasks/
      page.tsx
      loading.tsx
      error.tsx

  components/
    ui/
      button.tsx
      input.tsx
      field-error.tsx
    layout/
      app-shell.tsx

  features/
    tasks/
      components/
        task-list.tsx
        task-create-form.tsx
      api/
        task-api.ts
      schemas.ts
      types.ts
      hooks.ts
      __tests__/

  lib/
    api/
      http-client.ts
      errors.ts
    env.ts
    routes.ts

  styles/
    globals.css
```

## Server vs Client Components

### Use Server Components for

- Reading initial route data.
- Auth checks that happen on the server.
- Rendering mostly static or data-heavy content.
- Keeping secrets and server-only logic away from the browser.

```tsx
// app/tasks/page.tsx
import { listTasks } from '@/features/tasks/api/task-api'
import { TaskList } from '@/features/tasks/components/task-list'

export default async function TasksPage() {
  const tasks = await listTasks()

  return (
    <main className="space-y-6 p-6">
      <h1 className="text-2xl font-semibold">Tasks</h1>
      <TaskList tasks={tasks} />
    </main>
  )
}
```

### Use Client Components for

- Event handlers.
- Local component state.
- Browser APIs.
- Focus management.
- Interactive forms.
- Optimistic updates.

```tsx
// features/tasks/components/task-create-form.tsx
'use client'

import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'

import { createTaskSchema, type CreateTaskInput } from '../schemas'

export function TaskCreateForm({ onSubmit }: { onSubmit: (input: CreateTaskInput) => Promise<void> }) {
  const form = useForm<CreateTaskInput>({
    resolver: zodResolver(createTaskSchema),
    defaultValues: { title: '' },
  })

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
      <label className="block space-y-2">
        <span className="font-medium">Title</span>
        <input
          className="min-h-10 w-full rounded-md border px-3 py-2"
          {...form.register('title')}
        />
      </label>

      {form.formState.errors.title ? (
        <p role="alert" className="text-sm">
          {form.formState.errors.title.message}
        </p>
      ) : null}

      <button type="submit" className="min-h-10 rounded-md border px-4 py-2">
        Create task
      </button>
    </form>
  )
}
```

Rule: push `'use client'` as low in the tree as possible.

## API Client Rules

Keep API calls in feature-level `api/` modules or shared `lib/api` modules.

```ts
// features/tasks/api/task-api.ts
import { apiFetch } from '@/lib/api/http-client'
import { taskSchema, type Task } from '../schemas'

export async function listTasks(): Promise<Task[]> {
  const data = await apiFetch('/api/v1/tasks')
  return taskSchema.array().parse(data)
}
```

```ts
// lib/api/http-client.ts
import { ApiError } from './errors'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000'

export async function apiFetch(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'content-type': 'application/json',
      ...init?.headers,
    },
  })

  if (!response.ok) {
    throw await ApiError.fromResponse(response)
  }

  if (response.status === 204) {
    return null
  }

  return response.json()
}
```

API client rules:

- Validate unknown API responses with generated types or Zod schemas.
- Centralize error parsing.
- Keep endpoints in one place per feature.
- Do not scatter `fetch()` calls through random components.
- Do not expose private server environment variables through `NEXT_PUBLIC_`.

## Schema and Type Rules

Frontend schemas improve user experience but backend validation remains authoritative.

```ts
// features/tasks/schemas.ts
import { z } from 'zod'

export const taskSchema = z.object({
  id: z.string().uuid(),
  title: z.string().min(1).max(160),
  is_completed: z.boolean(),
})

export type Task = z.infer<typeof taskSchema>

export const createTaskSchema = z.object({
  title: z.string().trim().min(1, 'Title is required.').max(160),
})

export type CreateTaskInput = z.infer<typeof createTaskSchema>
```

Rules:

- Prefer generated OpenAPI types when the project has code generation configured.
- Use Zod at runtime boundaries: API responses, forms, URL search params.
- Do not use `any`. Use `unknown` and parse.
- Keep domain names consistent with backend language.

## State Management

Choose the smallest state tool that works.

| State type | Recommended approach |
| --- | --- |
| Route data rendered on page load | Server Component data fetching |
| Interactive server data | TanStack Query |
| Form state | React Hook Form |
| URL filters/search | URL search params |
| Small local UI state | `useState` |
| Shared UI state | Zustand only when props/URL are not enough |

Avoid global state for server data unless there is a clear reason.

## Forms

Forms must include:

- Label for every field.
- Validation message tied to the field.
- Loading/submitting state.
- Backend error display.
- Keyboard-friendly controls.
- Success and failure behavior.

Form submission options:

- Use Server Actions only when the action belongs naturally to the Next.js server boundary.
- Use API calls when the backend FastAPI contract should remain the single public interface.
- For this project, prefer FastAPI-backed API calls unless the architecture document says otherwise.

## Accessibility Requirements

Every UI change must respect these rules:

- Use semantic HTML first.
- Buttons are buttons, links are links.
- Interactive targets should be at least 24x24 CSS pixels.
- Visible focus styles must not be removed.
- Do not rely only on color for meaning.
- Use `aria-*` only when semantic HTML is not enough.
- All images need useful `alt` text or empty `alt=""` if decorative.
- Dialogs, menus, and popovers must be keyboard accessible.
- Error messages should use `role="alert"` when they appear dynamically.

## Performance Rules

Start simple, measure, then optimize.

Critical defaults:

- Keep Client Components small.
- Avoid loading heavy libraries in the first route bundle.
- Use dynamic imports for expensive non-critical components.
- Fetch independent data in parallel.
- Use pagination for large lists.
- Set explicit image dimensions to prevent layout shift.
- Use `loading.tsx` and Suspense boundaries for slower route sections.

Example parallel fetch:

```tsx
export default async function DashboardPage() {
  const [tasks, profile] = await Promise.all([
    listTasks(),
    getProfile(),
  ])

  return <Dashboard tasks={tasks} profile={profile} />
}
```

## Error and Loading States

Each route with data should have:

- `loading.tsx` for pending state.
- `error.tsx` for unexpected route errors.
- Empty state component for no data.
- Inline error state for failed user action.

Bad UX: spinner forever.

Good UX: explain what happened and provide a retry or next action.

## Integration with MCP

The frontend usually does not call MCP directly. MCP is for AI clients.

However, the frontend should help users understand AI-enabled workflows when relevant:

- Show which data is exposed to MCP if the product includes an AI assistant.
- Add settings for enabling/disabling MCP access where product requirements need it.
- Represent MCP-created changes the same way as API-created changes because both go through application use cases.

## Frontend Testing Requirements

Use tests that match the risk:

| UI piece | Test |
| --- | --- |
| Pure formatting/helper | Vitest unit test |
| Component behavior | Testing Library component test |
| API integration behavior | MSW-backed test |
| Critical user journey | Playwright E2E |

Component test example:

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { TaskCreateForm } from '../task-create-form'

describe('TaskCreateForm', () => {
  it('submits a valid title', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn().mockResolvedValue(undefined)

    render(<TaskCreateForm onSubmit={onSubmit} />)

    await user.type(screen.getByLabelText(/title/i), 'Prepare demo')
    await user.click(screen.getByRole('button', { name: /create task/i }))

    expect(onSubmit).toHaveBeenCalledWith({ title: 'Prepare demo' }, expect.anything())
  })
})
```

## Frontend Definition of Done

- [ ] Page/component follows feature folder structure.
- [ ] TypeScript passes with strict mode.
- [ ] Loading, empty, error, and success states exist.
- [ ] Accessible names and keyboard behavior work.
- [ ] API responses are validated or generated from contract types.
- [ ] Component tests cover important behavior.
- [ ] Critical workflow has or updates a Playwright test.
- [ ] No unnecessary `'use client'` at high route levels.
- [ ] No hardcoded API URLs outside config.
