"""The MCP server over HTTP, at /mcp on the public API (ADR-008, stage 2).

Stateless Streamable HTTP with plain JSON responses (spec 2026-07-28): every request
stands alone, which is what a serverless function needs. Each request gets its own
session manager, run for that request only, so nothing depends on the ASGI lifespan
(a mounted app's lifespan is not run by FastAPI, and Vercel may not run one either).

Usage limits (server/limits.py, kind "mcp"): per caller IP and in total per day. The
caller's IP is set for the request in a context variable; the tools run in a worker
thread that inherits it.

No DNS-rebinding check: that protects servers on a user's own machine (localhost)
from web pages; this one is public, read-only and keeps no session or cookie.
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import datetime

from mcp.server.mcpserver import MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import Receive, Scope, Send

from ingestion.config import LOCAL_TZ
from mcp_server.server import Services, build_server
from server import limits

CALLER: ContextVar[str | None] = ContextVar("mcp_caller_ip", default=None)
_PUBLIC = TransportSecuritySettings(enable_dns_rebinding_protection=False)

LIMIT_MESSAGES = {
    limits.Blocked.IP: "This client reached today's limit of this free server ({} calls). Try again tomorrow.",
    limits.Blocked.GLOBAL: "This free server reached today's limit for everybody ({} calls). Try again tomorrow.",
}


def caller_ip(scope: Scope) -> str:
    """As server.main.client_ip: the first X-Forwarded-For address behind Vercel's edge."""
    headers = dict(scope.get("headers") or [])
    forwarded = headers.get(b"x-forwarded-for", b"").decode()
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


def _today():
    return datetime.now(LOCAL_TZ).date()


def _gate() -> str | None:
    """Why this caller may not call now, or None."""
    day = _today()
    with Services().connect() as conn:
        refused = limits.blocked(conn, limits.hash_ip(CALLER.get() or "unknown", day), day, kind="mcp")
    if refused is None:
        return None
    per_ip, total = limits.daily_limits("mcp")
    return LIMIT_MESSAGES[refused].format(per_ip if refused is limits.Blocked.IP else total)


def _count() -> None:
    day = _today()
    with Services().connect() as conn:
        limits.record(conn, limits.hash_ip(CALLER.get() or "unknown", day), day, kind="mcp")


def remote_services() -> Services:
    """The real sources, with the usage limits of the public server."""
    return Services(gate=_gate, count=_count)


class MCPEndpoint:
    """An ASGI app for the /mcp route: one stateless MCP exchange per HTTP request."""

    def __init__(self, server: MCPServer | None = None):
        self.server = server or build_server(remote_services())

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        CALLER.set(caller_ip(scope))
        # The low-level server is what the session manager drives (the SDK exposes no public name)
        manager = StreamableHTTPSessionManager(app=self.server._lowlevel_server, stateless=True,
                                               json_response=True, security_settings=_PUBLIC)
        async with manager.run():
            await manager.handle_request(scope, receive, send)


__all__ = ["CALLER", "MCPEndpoint", "caller_ip", "remote_services"]
