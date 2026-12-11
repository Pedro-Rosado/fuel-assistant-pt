"""A conversation: one message in, one answer out, with memory (ADR-003).

    state  = load(conversation_id)                 # last turns, last search, pending choice
    click? = the message picks a pending option    -> rebuild the question, fix the place
    cached? = a first question asked in the last 30 min -> its answer, no model (answer_cache)
    reply  = ask(question, history=last turns, context with last search and known places)
    record(state, ...); save(state)

`assistant.ask` stays a single-turn function (easy to test and to evaluate);
everything about memory lives here.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import psycopg

from agent import answer_cache, memory
from agent.agent_tools import AgentContext
from agent.answer import FALLBACK_MEMORY, FinalAnswer, memory_text, render
from agent.answer.map import MapPoint, MapRoute, map_points, map_route
from agent.assistant import AssistantReply, Trace, ask
from agent.models import Rung
from agent.tools.schemas import CheapestNearbyResult, Location
from agent.tools.text import fold

log = logging.getLogger(__name__)


@dataclass
class ConversationReply:
    answer: FinalAnswer
    trace: Trace
    question: str                 # what was actually asked (a click becomes the full question)
    model_text: str | None = None # the validated text with tags (None = fallback); for evaluations
    stations: list[MapPoint] = field(default_factory=list)   # the cited stations, for a map
    route: MapRoute | None = None                            # a route answer: its line and detour lines


def match_choice(pending: memory.Pending | None, message: str) -> Location | memory.StationOption | None:
    """The option the message picks: its exact label (a button) or its number ("2").
    A place option is a Location; a station option is a StationOption."""
    if pending is None:
        return None
    options: list = pending.options or pending.stations
    text = fold(message).strip(" .!?")
    if text.isdigit():
        index = int(text) - 1
        return options[index] if 0 <= index < len(options) else None
    return next((o for o in options if fold(o.label).strip(" .!?") == text), None)


def _from_cache(conn: psycopg.Connection, key: str, ctx: AgentContext) -> AssistantReply | None:
    """The cached answer, rendered again from its stored tool results; None on a miss.
    The context gets that Evidence and that search, so memory is recorded as if the
    tools had just run. A cache failure is a miss, never an error for the user."""
    started = time.monotonic()
    try:
        cached = answer_cache.get(conn, key)
    except Exception:  # noqa: BLE001 - e.g. the table is missing on a branch
        log.warning("Answer cache lookup failed", exc_info=True)
        return None
    if cached is None:
        return None
    ctx.evidence = answer_cache.load_evidence(cached.results)
    searches = [r for r in ctx.evidence.results if isinstance(r, CheapestNearbyResult)]
    ctx.last_nearby = searches[-1] if searches else ctx.last_nearby
    trace = Trace(rung="cache", seconds=round(time.monotonic() - started, 2))
    return AssistantReply(render(cached.model_text, ctx.evidence), trace, model_text=cached.model_text)


def _to_cache(conn: psycopg.Connection, key: str, reply: AssistantReply, ctx: AgentContext) -> None:
    """Keep the answer for the next user who asks the same, if it may be kept."""
    if not answer_cache.cacheable(reply.answer, reply.model_text):
        return
    try:
        answer_cache.put(conn, key, reply.model_text, ctx.evidence)
    except Exception:  # noqa: BLE001 - the user already has the answer
        log.warning("Answer cache write failed", exc_info=True)


def converse(message: str, conn: psycopg.Connection, conversation_id: str, *,
             shared_location: tuple[float, float] | None = None, ladder: list[Rung] | None = None,
             context: AgentContext | None = None, use_cache: bool = True,
             allow_models: bool = True, callbacks: list | None = None) -> ConversationReply | None:
    """Answer one message of a conversation and remember it.

    Args:
        message:         what the user wrote or the button they clicked.
        conn:            database connection (autocommit).
        conversation_id: chosen by the client (a UUID kept by the browser).
        shared_location: (lat, lon) shared by the user, if any.
        ladder, context: injected by tests.
        use_cache:       False in evaluations and tests: they measure the models, not the cache.
        allow_models:    False when the user is over a usage limit (ADR-007): only a cached
                         answer is given, and None is returned if there is none.
        callbacks:       LangChain callbacks for the model calls (tracing, server/tracing.py).
    """
    state = memory.load(conn, conversation_id)
    ctx = context or AgentContext(conn=conn, shared_location=shared_location)
    ctx.last_nearby = state.last_nearby                 # "compensa ir lá?" refers to the last search
    ctx.last_route = state.last_route if state.last_search == "route" else None   # ...or to the last route
    ctx.known_places = list(state.places)               # "e gasóleo?" reuses the place, no new question

    # 1. A click on a clarification option: answer the ORIGINAL question, with that place.
    question = message
    chosen = match_choice(state.pending, message)
    if chosen is not None:
        question = f"{state.pending.question} — {chosen.label}"     # "gasolina perto de São Pedro — São Pedro (Tavira)"
        if isinstance(chosen, memory.StationOption):
            ctx.chosen_station = chosen.station         # get_station_info uses it: no new search
        else:
            ctx.known_places.insert(0, chosen)          # the click wins over everything remembered

    # 2. A first question (no turns, no click) may have been asked by someone else already.
    first = use_cache and not state.turns and chosen is None
    key = answer_cache.cache_key(question, shared_location or ctx.shared_location) if first else ""
    reply = _from_cache(conn, key, ctx) if first else None

    # 3. Otherwise the models answer, after the remembered turns (if the user may use them).
    if reply is None and not allow_models:
        return None                                     # nothing remembered: the turn did not happen
    if reply is None:
        reply = ask(question, conn, history=memory.history_messages(state), ladder=ladder, context=ctx,
                    callbacks=callbacks)
        if first:
            _to_cache(conn, key, reply, ctx)

    # 4. Remember: the answer without facts, the last search, any new pending choice.
    remembered = (memory_text(reply.model_text, ctx.evidence) if reply.model_text
                  else f"TYPE: {reply.answer.type}\n{FALLBACK_MEMORY}")
    memory.record(state, question, remembered, ctx.evidence, ctx.last_nearby)
    memory.save(conn, state)
    return ConversationReply(answer=reply.answer, trace=reply.trace, question=question,
                             model_text=reply.model_text, stations=map_points(reply.model_text, ctx.evidence),
                             route=map_route(reply.model_text, ctx.evidence, http=ctx.http,
                                             remembered=ctx.last_route))   # a follow-up keeps the route