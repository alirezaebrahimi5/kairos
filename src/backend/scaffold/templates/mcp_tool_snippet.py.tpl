# --- Paste inside your MCP builder (e.g. ``build_mcp()`` / ``build_slack_mcp()``) before ``return mcp`` ---
# Tool: __TOOL_NAME__ — see boilerplate/DEVELOPER_GUIDE.md

    class __CLASS_PREFIX__Input(BaseModel):
        message: str = Field(default="hello", description="Example input.")

    @mcp.tool(name="__TOOL_NAME__")
    async def __FN_NAME__(input: __CLASS_PREFIX__Input) -> dict[str, Any]:
        """__DESCRIPTION__"""
        return {{"ok": True, "echo": input.message, "scaffold": True}}
