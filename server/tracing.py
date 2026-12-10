"""Production traces in Langfuse (ADR-007): one trace per question of the public API.

    with tracing.turn(conversation_id, message) as turn:
        reply = converse(..., callbacks=turn.callbacks)     # model and tool calls, by LangChain
        turn.finish(output=..., metadata=...)                # rung, model, rejections, tokens, cache
    tracing.flush()                                          # serverless: nothing runs after the response

Off unless LANGFUSE_TRACING=true and both keys are set: tests, evaluations and the
CLI never send anything (only the API passes callbacks). The trace holds the user's
message and the answer, never the IP nor the shared coordinates.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from server import config

log = logging.getLogger(__name__)


def enabled() -> bool:
    return (os.getenv("LANGFUSE_TRACING", "false").lower() == "true"
            and bool(os.getenv("LANGFUSE_PUBLIC_KEY")) and bool(os.getenv("LANGFUSE_SECRET_KEY")))


_client = None


def _langfuse():
    """One client per process (it batches and sends in the background until flush)."""
    global _client
    if _client is None:
        from langfuse import Langfuse                    # imported only when tracing is on
        _client = Langfuse(environment=config.ENVIRONMENT)   # keys and host from the environment
    return _client


@dataclass
class Turn:
    """What the API needs from a trace: callbacks for LangChain, and a way to close it."""

    callbacks: list = field(default_factory=list)
    span: Any = None                                     # None = tracing off: finish() does nothing

    def finish(self, output: Any, metadata: dict[str, Any]) -> None:
        if self.span is not None:
            self.span.update(output=output, metadata=metadata)


@contextmanager
def turn(conversation_id: str, message: str) -> Iterator[Turn]:
    """A trace for one question. Tracing problems are logged, never shown to the user."""
    if not enabled():
        yield Turn()
        return
    try:
        from langfuse import propagate_attributes
        from langfuse.langchain import CallbackHandler
        client = _langfuse()
        span_cm = client.start_as_current_observation(name="chat", as_type="agent", input=message)
        attrs_cm = propagate_attributes(session_id=conversation_id, trace_name="chat",
                                        tags=[config.ENVIRONMENT])
    except Exception:  # noqa: BLE001 - observability must never break an answer
        log.warning("Langfuse unavailable; answering without a trace", exc_info=True)
        yield Turn()
        return
    with span_cm as span, attrs_cm:
        yield Turn(callbacks=[CallbackHandler()], span=span)


def flush() -> None:
    """Send what is buffered before the serverless function returns."""
    if _client is not None:
        try:
            _client.flush()
        except Exception:  # noqa: BLE001
            log.warning("Langfuse flush failed", exc_info=True)