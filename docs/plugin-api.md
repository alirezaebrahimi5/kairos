# Plugin API (MCP-based)

Kairos does not ship a bespoke plugin runtime. Instead, the same
HTTP + MCP (Model Context Protocol) surface the built-in Chatbot
uses is the plugin API. If you can speak MCP, you can extend Kairos.

This document is the contract.

## Why MCP?

1. **One surface, two consumers.** The chat assistant, a future
   desktop shell, and any third-party extension all see the same
   tools. No second ABI to maintain.
2. **Language-agnostic.** MCP is transport-level: clients can be
   written in Python, TypeScript, Go, Rust, anything that can speak
   JSON-RPC over stdio or HTTP.
3. **Auditable by design.** Every tool call is a structured event;
   it drops into the existing structured logs and `/metrics`
   histograms for free.

## Transport

- **Streamable HTTP** at `$MCP_HTTP_URL` (defaults to
  `http://127.0.0.1:8001`). This is what the frontend assistant
  talks to.
- **stdio** for locally spawned plugins. Launch the Kairos MCP
  server with `python -m app.mcp.stdio` from the backend.

Both surfaces expose the same tool set — they are two bindings of
one implementation (`src/backend/app/mcp/*`).

## Tool catalogue

The `initialize` → `tools/list` JSON-RPC call returns the canonical
list. A non-exhaustive tour:

| Tool | Purpose |
| --- | --- |
| `list_spaces` | Enumerate the caller's spaces. |
| `create_doc`, `update_doc`, `search_docs` | CRUD + full-text search for Docs. |
| `create_note`, `list_notes` | Notes. |
| `create_event`, `list_events` | Calendar. |
| `send_mail` | Outbound mail via the configured SMTP provider. |
| `upload_drive_file`, `download_drive_file` | Drive blobs (uses the `ObjectStore` port). |
| `define_object_type`, `create_object_record` | Anytype-style typed records. |

Tool descriptors are the source of truth; clients should never
hard-code parameter names — parse the `tools/list` response.

## Writing a plugin

### Python example (stdio transport)

```python
import asyncio
from mcp import ClientSession, stdio_client

async def main():
    async with stdio_client(["python", "-m", "app.mcp.stdio"]) as (read, write):
        async with ClientSession(read, write) as sess:
            await sess.initialize()
            tools = await sess.list_tools()
            print([t.name for t in tools.tools])

            result = await sess.call_tool(
                "create_note",
                arguments={"space_id": "...", "title": "From plugin", "content": "hi"},
            )
            print(result)

asyncio.run(main())
```

### TypeScript example (HTTP transport)

```ts
import { McpClient } from "@modelcontextprotocol/sdk/client/streamable-http";

const client = new McpClient({ baseUrl: "http://127.0.0.1:8001/mcp" });
await client.initialize();
const { tools } = await client.listTools();
await client.callTool("create_doc", {
  space_id: "...",
  title: "From TS plugin",
  content: "# Hello",
});
```

## Authentication

When `AUTH_ENABLED=true`, the HTTP transport requires the same
session cookie the frontend uses. Easiest path for a plugin:

1. Issue a persistent API token in the Settings UI (see
   `docs/auth.md` — follow-on work; currently plugins should run on
   a trusted local socket).
2. Send it as `Authorization: Bearer <token>`.

stdio transport inherits the host process's trust boundary.

## Versioning + stability

Tool names follow `verb_noun` (e.g. `list_spaces`). The argument
schema for a tool is the `inputSchema` returned by `tools/list`;
that is the contract.

Breaking changes to tool signatures ship behind a renamed tool
(e.g. `create_doc_v2`) for at least one minor release before the
old one is removed.

## Why no hot-loaded in-process plugins?

Security, mostly. An in-process plugin API means every third party
gets your users' session cookie and your database handle. Pushing
plugins to a separate process behind MCP keeps the blast radius
small without costing functionality — tool calls are fast enough
that latency has never been the limiting factor.
