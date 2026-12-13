"""MCP server (ADR-008): the assistant's five tools for any MCP client (Claude, Cursor, VS Code...).

    python -m mcp_server            # local, over stdio (stage 1)

The tools call the same functions as the chat agent (agent/tools/*); only the
wrapping differs: structured results with an output schema and an attribution,
no tags and no instructions written for our own model.
"""
