"""FastMCP server factory for Kairos.

Registers every tool, resource and prompt in one place so the same
``FastMCP`` instance can be mounted from the Streamable HTTP
entrypoint (``app/mcp_main.py``) or used in tests.
"""

from __future__ import annotations

from fastmcp import FastMCP

from app.interfaces.mcp.prompts import register_prompts
from app.interfaces.mcp.resources import register_resources
from app.interfaces.mcp.tools import register_tools


def build_mcp() -> FastMCP:
    mcp = FastMCP(
        name="kairos-mcp",
        instructions=(
            "Kairos is a Google-Workspace-style suite (docs, sheets, slides, mail, drive, "
            "calendar, notes). Use tools prefixed with the bounded-context name "
            "(space_, doc_, note_, event_, drive_, mail_, sheet_, deck_) to read or "
            "mutate user data. Always respect the active space_id when provided."
        ),
    )
    register_tools(mcp)
    register_resources(mcp)
    register_prompts(mcp)
    return mcp
