# Feature: __TITLE__

Scaffolded `__SLUG__` — fill in before shipping.

## API

- Base path: `/api/v1/__URL_SEGMENT__/`
- Router: `src/backend/app/interfaces/api/v1/__SLUG__.py`
- OpenAPI: `http://127.0.0.1:8000/docs` — tag **`__TAG__`**

## Frontend

- Route: `http://localhost:3000/__FRONT_ROUTE__`

## MCP (optional)

- Snippet: `boilerplate/generated/__SLUG__/__MCP_SNIP__`
- Dedicated MCP server: `http://127.0.0.1:8001`

## Checklist

- [ ] Replace scaffold handlers with use cases + DTOs
- [ ] Add tests under `src/backend/tests/`
- [ ] Add auth / validation as needed
- [ ] Run `uv run ruff format . && uv run ruff check .`
