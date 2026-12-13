"""Run the MCP server over stdio, for an MCP client on this machine (ADR-008, stage 1).

    python -m mcp_server

The client starts this process and talks to it on stdin/stdout. The database is the
one in .env (DATABASE_URL), as for the chat.
"""

from mcp_server.server import build_server

if __name__ == "__main__":
    build_server().run()               # stdio is the default transport
