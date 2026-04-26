# Backend (FastAPI + FastMCP + seeds)

## Run REST API

```bash
uv sync --extra dev
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Run MCP (Streamable HTTP, separate port)

```bash
uv run uvicorn app.mcp_main:app --reload --host 127.0.0.1 --port 8001
```

**Docs:** [Swagger `/docs`](http://127.0.0.1:8000/docs), [ReDoc `/redoc`](http://127.0.0.1:8000/redoc), [`/openapi.json`](http://127.0.0.1:8000/openapi.json), index [`/`](http://127.0.0.1:8000/) (includes `mcp_streamable_http` for Cursor).

**Mock:** `USE_SLACK_MOCK=true` → MCP tools (8001) use canned data; restart **both** processes after changing env. **Public demo:** `/api/v1/public/mock/workspace` (no auth) for the Slack-like UI on the API port.

## Seeds

Data/fixture scripts live in **`seeds/`** next to `app/`. Order is defined in **`seeds/manifest.toml`**.

| Command | Description |
| --- | --- |
| `uv run seed run` | Run all seeds in order |
| `uv run seed run <name>` | Run one package under `seeds/<name>/` |
| `uv run seed run-one <name>` | Same as above |
| `uv run seed add "Label"` | Create `seeds/<slug>/` + `run.py` and append to manifest |

From the **repository root** you can use `npm run seed`, `npm run seed:run`, or `npm run seed:add -- "My seed"`.

The bundled **`example`** seed reads **`seeds/example/data.json`** (e.g. `slack.auth_test`) and calls Slack `auth.test` when the token is set. Edit the JSON to change behavior without growing `run.py`. Details: `seeds/README.md`.
