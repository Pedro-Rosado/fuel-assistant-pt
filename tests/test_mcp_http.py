"""The MCP server over HTTP (ADR-008, stage 2): /mcp on the public API, stateless JSON,
with its own usage limits (kind "mcp", db/008_usage_kind.sql).

The protocol tests need no database: tool calls use coordinates outside mainland
Portugal, answered by the coverage check alone. The limit tests use the test database.
"""

import asyncio
import os
import random
from contextlib import nullcontext
from datetime import date, timedelta

import httpx2
import psycopg
import pytest
from fastapi import FastAPI
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from starlette.routing import Route

import mcp_server.http as mcp_http
from mcp_server.http import CALLER, MCPEndpoint, caller_ip
from mcp_server.server import Services, build_server
from server import config as server_config
from server import limits
from server import main as server_main

AZORES = {"latitude": 38.72, "longitude": -27.2}


def _app(services: Services) -> FastAPI:
    app = FastAPI()
    app.router.routes.append(Route("/mcp", endpoint=MCPEndpoint(build_server(services)),
                                   methods=["GET", "POST", "DELETE"]))
    return app


def _session(app, steps):
    """Run `steps(client)` with the SDK's own HTTP client against `app` (no network),
    behind a proxy that forwards the caller's IP as Vercel's edge does."""
    async def run():
        http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://test",
                                  headers={"X-Forwarded-For": "198.51.100.7, 10.0.0.1"})
        async with Client(streamable_http_client("http://test/mcp", http_client=http)) as client:
            return await steps(client)
    return asyncio.run(run())


async def _nearby_azores(client) -> dict:
    return (await client.call_tool("find_cheapest_nearby", AZORES)).structured_content


# -----------------------------------------------------------------------------
# The protocol over HTTP
# -----------------------------------------------------------------------------
def test_tools_over_stateless_http():
    async def steps(client):
        tools = (await client.list_tools()).tools
        return {t.name for t in tools}, await _nearby_azores(client)
    names, result = _session(_app(Services(connect=lambda: nullcontext(None))), steps)
    assert len(names) == 5 and "find_cheapest_on_route" in names
    assert result["status"] == "out_of_coverage"


def test_the_public_app_serves_mcp():
    async def steps(client):
        return len((await client.list_tools()).tools)
    assert _session(server_main.app, steps) == 5


def test_the_gate_sees_the_callers_ip_and_can_refuse():
    seen, counted = [], []

    def gate():
        seen.append(CALLER.get())                       # set per request, read in the tool's thread
        return "Daily limit reached." if len(seen) > 1 else None
    app = _app(Services(connect=lambda: nullcontext(None), gate=gate, count=lambda: counted.append(1)))

    async def steps(client):
        return [await _nearby_azores(client), await _nearby_azores(client)]
    first, refused = _session(app, steps)

    assert first["status"] == "out_of_coverage"
    assert seen == ["198.51.100.7", "198.51.100.7"]       # the first X-Forwarded-For address
    assert refused["status"] == "rate_limited" and refused["message"] == "Daily limit reached."
    assert counted == [1]                                 # a refused call costs nothing


def test_caller_ip_without_a_proxy():
    assert caller_ip({"headers": [], "client": ("203.0.113.9", 5000)}) == "203.0.113.9"


# -----------------------------------------------------------------------------
# The real limits, in the test database
# -----------------------------------------------------------------------------
needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


@needs_db
def test_mcp_calls_have_their_own_limit(monkeypatch):
    day = date(1990, 1, 1) + timedelta(days=random.randrange(10_000))      # a day of its own
    monkeypatch.setattr(mcp_http, "_today", lambda: day)
    monkeypatch.setattr(server_config, "MCP_IP_DAILY_LIMIT", 2)
    async def steps(client):
        return [(await _nearby_azores(client))["status"] for _ in range(3)]
    try:
        statuses = _session(_app(mcp_http.remote_services()), steps)
        assert statuses == ["out_of_coverage", "out_of_coverage", "rate_limited"]
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
            rows = conn.execute("SELECT kind, questions FROM usage WHERE day = %s", (day,)).fetchall()
            assert rows == [("mcp", 2)]                                     # not counted as chat
            assert limits.blocked(conn, limits.hash_ip("198.51.100.7", day), day, kind="chat") is None
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
            conn.execute("DELETE FROM usage WHERE day = %s", (day,))
