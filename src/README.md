# Blank fullstack sketch (`boilerplate/src`)

This folder is a **minimal, Slack-free** starter you can copy or work in directly:

- **REST (FastAPI)** — `backend/app/main.py` → `http://127.0.0.1:8000` (`/docs`, `/api/v1/health`)
- **MCP (FastMCP)** — `backend/app/mcp_main.py` → `http://127.0.0.1:8001` (tool: `ping`)
- **UI (Next.js)** — `frontend/` → `http://localhost:3000`

The full Slack MCP demo lives in the parent repo under **`src/`**, not here.

## Quick start

```bash
cd boilerplate/src
npm install
npm run setup
npm run dev
```

Env:

- `backend/.env.example` → `backend/.env`
- `frontend/.env.example` → `frontend/.env.local`

## Scaffold (API + page + doc + MCP snippet)

```bash
npm run scaffold -- feature my_feature --title "My feature"
```

Guidance: **`../DEVELOPER_GUIDE.md`**. Refresh reference docs into `../docs/` with `npm run scaffold:sync`.

## Layout

```text
boilerplate/src/
  package.json          # dev: api + mcp + web
  backend/
    app/main.py         # REST only
    app/mcp_main.py     # MCP only (separate process)
    scaffold/           # same CLI as parent repo (paths adapted)
  frontend/
    app/page.tsx        # calls GET /api/v1/health
```
