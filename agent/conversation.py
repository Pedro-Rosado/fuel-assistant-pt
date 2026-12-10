"""A conversation: one message in, one answer out, with memory (ADR-003).

    state  = load(conversation_id)                 # last turns, last search, pending choice
    click? = the message picks a pending option    -> rebuild the question, fix the place
    reply  = ask(question, history=last turns, context with last search and known places)
    record(state, ...); save(state)

`assistant.ask` stays a single-turn function (easy to test and to evaluate);
everything about memory lives here.
"""

from __future__ import annotations

from dataclasses import dataclass

import psycopg

from agent import memory
from agent.agent_tools import AgentContext
from agent.answer import FALLBACK_MEMORY, FinalAnswer, memory_text
from agent.assistant import Trace, ask
from agent.models import Rung
from agent.tools.schemas import Location
from agent.tools.text import fold


@dataclass
class ConversationReply:
    answer: FinalAnswer
    trace: Trace
    question: str                 # what was actually asked (a click becomes the full question)
    model_text: str | None = None # the validated text with tags (None = fallback); for evaluations


def match_choice(pending: memory.Pending | None, message: str) -> Location | None:
    """The option the message picks: its exact label (a button) or its number ("2")."""
    if pending is None:
        return None
    text = fold(message).strip(" .!?")
    if text.isdigit():
        index = int(text) - 1
        return pending.options[index] if 0 <= index < len(pending.options) else None
    return next((o for o in pending.options if fold(o.label) == text), None)


def converse(message: str, conn: psycopg.Connection, conversation_id: str, *,
             shared_location: tuple[float, float] | None = None, ladder: list[Rung] | None = None,
             context: AgentContext | None = None) -> ConversationReply:
    """Answer one message of a conversation and remember it.

    Args:
        message:         what the user wrote or the button they clicked.
        conn:            database connection (autocommit).
        conversation_id: chosen by the client ("tg:12345", a browser uuid).
        shared_location: (lat, lon) shared by the user, if any.
        ladder, context: injected by tests.
    """
    state = memory.load(conn, conversation_id)
    ctx = context or AgentContext(conn=conn, shared_location=shared_location)
    ctx.last_nearby = state.last_nearby                 # "compensa ir lá?" refers to the last search
    ctx.known_places = list(state.places)               # "e gasóleo?" reuses the place, no new question

    # 1. A click on a clarification option: answer the ORIGINAL question, with that place.
    question = message
    chosen = match_choice(state.pending, message)
    if chosen is not None:
        question = f"{state.pending.question} — {chosen.label}"     # "gasolina perto de São Pedro — São Pedro (Tavira)"
        ctx.known_places.insert(0, chosen)              # the click wins over everything remembered

    # 2. The question, after the remembered turns.
    reply = ask(question, conn, history=memory.history_messages(state), ladder=ladder, context=ctx)

    # 3. Remember: the answer without facts, the last search, the places, any new pending choice.
    remembered = (memory_text(reply.model_text, ctx.evidence) if reply.model_text
                  else f"TYPE: {reply.answer.type}\n{FALLBACK_MEMORY}")
    memory.record(state, question, remembered, ctx.evidence, ctx.last_nearby)
    memory.save(conn, state)
    return ConversationReply(answer=reply.answer, trace=reply.trace, question=question,
                             model_text=reply.model_text)