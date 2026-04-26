"""Read-only MCP resources that expose Kairos context to AI agents.

Resources are cheap reads — they should never mutate state and should
return a compact payload (tool calls are the right place for pagination
and search).
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from app.interfaces.mcp import dependencies as deps
from app.interfaces.mcp.tools import _dto  # type: ignore[attr-defined]


def register_resources(mcp: FastMCP) -> None:
    @mcp.resource("kairos://spaces", description="List of every Kairos space with id/name/colour.")
    async def all_spaces() -> dict[str, Any]:
        spaces = await deps.build_list_spaces().execute()
        return {"items": [_dto(s) for s in spaces]}

    @mcp.resource(
        "kairos://app-index",
        description="Static map of Kairos apps, recommended tool prefixes, and destructive actions.",
    )
    async def app_index() -> dict[str, Any]:
        return {
            "apps": [
                {"name": "Spaces", "tool_prefix": "space_", "destructive": ["space_delete"]},
                {"name": "Docs", "tool_prefix": "doc_", "destructive": ["doc_delete"]},
                {"name": "Notes", "tool_prefix": "note_", "destructive": ["note_delete"]},
                {"name": "Calendar", "tool_prefix": "event_", "destructive": ["event_delete"]},
                {"name": "Drive", "tool_prefix": "drive_", "destructive": ["drive_delete"]},
                {"name": "Mail", "tool_prefix": "mail_", "destructive": ["mail_delete"]},
                {"name": "Sheets", "tool_prefix": "sheet_", "destructive": ["sheet_delete"]},
                {"name": "Slides", "tool_prefix": "deck_", "destructive": ["deck_delete", "slide_remove"]},
            ],
            "chat_tool": "chat",
        }
