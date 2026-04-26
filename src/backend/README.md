# Blank backend (boilerplate sample)

Minimal **FastAPI** REST app (`app.main:app`, port **8000**) and **FastMCP** server (`app.mcp_main:app`, port **8001**). No Slack, no OAuth, no seeds.

- OpenAPI: `http://127.0.0.1:8000/docs`
- MCP (Streamable HTTP): `http://127.0.0.1:8001` — default tool: `ping`

```bash
uv sync --extra dev
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
uv run uvicorn app.mcp_main:app --reload --host 127.0.0.1 --port 8001
```

Scaffold new routes/pages/snippets:

```bash
uv run scaffold --help
```
