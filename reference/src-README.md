# Source Folder

The **Slack MCP boilerplate** lives here: `backend/` (FastAPI + FastMCP + OpenAPI `/docs`) and `frontend/` (Slack-style mock UI + live tools). Public mock JSON: `backend/app/interfaces/api/v1/public_mock.py`.

**Fast run from repo root:** `npm install && npm run setup && npm run dev` (starts REST API on **8000**, MCP on **8001**, Next.js on **3000**). See the root `README.md` for Slack env setup and separate commands.

**Scaffold new API + UI + MCP snippets:** [boilerplate/DEVELOPER_GUIDE.md](../boilerplate/DEVELOPER_GUIDE.md) — `npm run scaffold -- feature my_feature` from the repo root (or `uv run scaffold` from `src/backend`).

Recommended structure after scaffolding the app:

```text
src/
  backend/
    app/
      domain/
      application/
      infrastructure/
      interfaces/
        api/
        mcp/
      seeding/       # runner + CLI entry for seeds
    seeds/           # ordered seed packages: data.json + run.py (manifest.toml)
    alembic/
    pyproject.toml

  frontend/
    app/
    components/
    features/
    lib/
    package.json
```

Start with one vertical slice instead of generating a large unused codebase.
