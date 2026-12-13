"""The public API (ADR-007): one question in, one validated answer out, over HTTP.

    POST /chat     {message, conversation_id, location?} -> {type, text, options, stations, route, ...}
    POST /mcp      the MCP server (ADR-008): the five tools for any MCP client
    GET  /health   for uptime checks

Run locally:   uvicorn server.main:app --reload
In production the same `app` runs as a Vercel Python function.

Everything the assistant does is in agent/ (conversation memory, answer cache,
models, validator). This module only adds what a public endpoint needs: input
validation, CORS, the usage limits and a clean error when something breaks.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from datetime import date, datetime

import psycopg
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.routing import Route

from agent import config as agent_config
from agent.agent_tools import AgentContext
from agent.conversation import converse
from agent.models import Rung
from ingestion.config import LOCAL_TZ
from mcp_server.http import MCPEndpoint
from server import config, limits, tracing
from server.schemas import ChatRequest, ChatResponse, LimitReached

log = logging.getLogger(__name__)

# A function that builds the per-request AgentContext; tests inject fake DGEG / ORS clients.
ContextFactory = Callable[[psycopg.Connection, tuple[float, float] | None], AgentContext]


# -----------------------------------------------------------------------------
# Dependencies (one database connection per request: serverless instances are short-lived)
# -----------------------------------------------------------------------------
def get_conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(agent_config.DATABASE_URL, autocommit=True) as conn:
        yield conn


def get_ladder() -> list[Rung] | None:
    return None                       # None = models.yaml (tests return scripted models)


def get_context_factory() -> ContextFactory | None:
    return None                       # None = real clients


def today() -> date:
    """The limits' day: Lisbon midnight, like the user's."""
    return datetime.now(LOCAL_TZ).date()


def client_ip(request: Request) -> str:
    """The caller's IP. Behind Vercel's edge the socket peer is the proxy, and the first
    address of X-Forwarded-For is the client."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# -----------------------------------------------------------------------------
# The app
# -----------------------------------------------------------------------------
app = FastAPI(
    title="fuel-assistant-pt",
    description="Fuel prices in mainland Portugal (DGEG data), answered by a validated AI assistant.",
    docs_url=None if config.IS_PRODUCTION else "/docs",          # no public API explorer in production
    redoc_url=None,
    openapi_url=None if config.IS_PRODUCTION else "/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Log the cause; tell the user something they can act on, and nothing internal."""
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500,
                        content={"detail": "Ocorreu um erro inesperado. Tenta outra vez daqui a pouco."})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# The MCP server (ADR-008): stateless Streamable HTTP, its own usage limits (kind "mcp").
# A plain ASGI route, not a FastAPI endpoint: the SDK speaks the protocol itself.
# GET and DELETE answer 405 (no streams, no sessions in stateless mode).
app.router.routes.append(Route("/mcp", endpoint=MCPEndpoint(), methods=["GET", "POST", "DELETE"]))


@app.post("/chat", response_model=ChatResponse, responses={429: {"model": LimitReached}})
def chat(body: ChatRequest, request: Request,
         conn: psycopg.Connection = Depends(get_conn),
         ladder: list[Rung] | None = Depends(get_ladder),
         make_context: ContextFactory | None = Depends(get_context_factory)):
    """Answer one message of a conversation.

    1. Is this user, or everybody together, over today's limit?
    2. Answer: from the cache always; from the models only when no limit is reached.
    3. Count the question if the models answered it.
    Everything is traced in Langfuse when tracing is on (server/tracing.py).
    """
    day = today()
    ip_hash = limits.hash_ip(client_ip(request), day)
    limit = limits.blocked(conn, ip_hash, day)

    shared = (body.location.lat, body.location.lon) if body.location else None
    context = make_context(conn, shared) if make_context else None
    try:
        with tracing.turn(body.conversation_id, body.message) as turn:
            reply = converse(body.message, conn, body.conversation_id, shared_location=shared,
                             ladder=ladder, context=context, allow_models=limit is None,
                             callbacks=turn.callbacks)
            turn.finish(output=reply.answer.text if reply else None,
                        metadata=_trace_metadata(reply, limit, shared is not None))
    finally:
        tracing.flush()                                 # serverless: nothing runs after the response

    if reply is None:                                   # over a limit, and not in the cache
        return JSONResponse(status_code=429, content=LimitReached(
            limit=limit.value, message=limits.MESSAGES[limit]).model_dump())

    cached = reply.trace.rung == "cache"
    if not cached:
        limits.record(conn, ip_hash, day)
    return ChatResponse(type=reply.answer.type, text=reply.answer.text, options=reply.answer.options,
                        stations=reply.stations, route=reply.route, question=reply.question, cached=cached)


def _trace_metadata(reply, limit: limits.Blocked | None, shared_location: bool) -> dict:
    """What production monitoring needs (ADR-007): which rung and model answered, whether
    the validator rejected, provider failures, tokens, cache and limits. No IP, no coordinates."""
    if reply is None:
        return {"limit": limit.value if limit else None, "answered": False}
    t = reply.trace
    return {"answered": True, "type": reply.answer.type, "rung": t.rung, "model": t.model,
            "primary_model": t.primary, "attempts": t.attempts, "rejections": t.rejections,
            "provider_errors": t.errors, "fallback": reply.answer.used_fallback,
            "cached": t.rung == "cache", "limit": limit.value if limit else None,
            "model_calls": t.model_calls, "tokens_in": t.tokens_in, "tokens_cached": t.tokens_cached,
            "tokens_out": t.tokens_out, "seconds": t.seconds, "shared_location": shared_location}