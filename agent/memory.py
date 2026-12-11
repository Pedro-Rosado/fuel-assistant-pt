"""Conversation memory (ADR-003, option B): a small, structured state per conversation.

What is kept, and why only this:
  * turns        the last MEMORY_TURNS question/answer pairs, as TEXT WITHOUT FACTS
                 (prices and distances replaced by placeholders, see render.memory_text).
                 The model understands the conversation but cannot copy an old price.
  * last_nearby  the last find_cheapest_nearby result: "compensa ir lá?" needs it.
  * last_route   the last find_cheapest_on_route result, and `last_search` says which of
                 the two came last: after a route, "compensa ir lá?" is about a station
                 of the route, whose detour is already known, not about the last
                 search near a place (production, 2026-12-11).
  * pending      the options of an unanswered clarification, with their coordinates
                 (places) or their ids (stations): a click on "São Pedro (Tavira)" or on
                 one of two same-named stations is resolved by code, not by the model.
  * places       the places already resolved in this conversation (newest first):
                 "e gasóleo?" searches São Pedro (Arganil) again without asking which.

Tool results are NOT kept: they are large (tokens on every call) and their station
ids would tempt the model to reuse stale tags.

Storage: table `conversation` (db/003_conversation.sql), one JSON document per
conversation. A conversation idle for CONVERSATION_TTL_S starts fresh; the daily
ingestion job deletes rows idle for over a day (ingestion/load.py).
"""

from __future__ import annotations

from typing import Literal

import psycopg
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from agent import config
from agent.answer import Evidence
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, GeocodeResult, Location,
                                 StationSummary)
from agent.tools.text import place_key, station_labels


# -----------------------------------------------------------------------------
# The state
# -----------------------------------------------------------------------------
class Turn(BaseModel):
    user: str                       # what the user wrote
    assistant: str                  # the answer as memory text: "TYPE: answer\nO mais barato é o X, a [preço]."


class StationOption(BaseModel):
    """One station button: its label and the station it stands for."""

    label: str                      # "Aníbal Antunes Bandeira, Lda. (Taveiro, Coimbra)"
    station: StationSummary


class Pending(BaseModel):
    """A clarification waiting for the user's choice: places OR stations."""

    question: str                   # the question that was ambiguous: "gasolina perto de São Pedro"
    query: str                      # the ambiguous name as the tool received it: "São Pedro"
    options: list[Location] = Field(default_factory=list)          # places, with coordinates
    stations: list[StationOption] = Field(default_factory=list)    # stations, with their ids


class ConversationState(BaseModel):
    conversation_id: str
    turns: list[Turn] = Field(default_factory=list)
    last_nearby: CheapestNearbyResult | None = None
    last_route: CheapestOnRouteResult | None = None
    last_search: Literal["nearby", "route"] | None = None   # which of the two came last
    pending: Pending | None = None
    places: list[Location] = Field(default_factory=list)

    def add_turn(self, user: str, assistant: str) -> None:
        """Append a turn and keep only the last MEMORY_TURNS."""
        self.turns = (self.turns + [Turn(user=user, assistant=assistant)])[-config.MEMORY_TURNS:]


# -----------------------------------------------------------------------------
# What goes in, and what the model sees
# -----------------------------------------------------------------------------
def record(state: ConversationState, question: str, answer_memory: str, ev: Evidence,
           last_nearby: CheapestNearbyResult | None) -> None:
    """Update the state after one turn.

    Args:
        state:         the conversation, changed in place.
        question:      what the user asked (after resolving a click, the full question).
        answer_memory: the answer without facts (render.memory_text, or FALLBACK_MEMORY).
        ev:            this turn's evidence: an ambiguous place becomes the pending choice.
        last_nearby:   this turn's nearby search, if one ran.
    """
    state.add_turn(question, answer_memory)
    if last_nearby is not None:          # a new search replaces the old; otherwise "lá" keeps its meaning
        state.last_nearby = last_nearby
    for result in ev.results:            # this turn's searches, in call order: the last one wins
        if isinstance(result, CheapestOnRouteResult) and result.results:
            state.last_route, state.last_search = result, "route"
        elif isinstance(result, CheapestNearbyResult) and result.results:
            state.last_search = "nearby"
    state.places = _remember_places(ev, state.places)
    place, station = ev.pending_place, ev.pending_station
    if place is not None:
        state.pending = Pending(question=question, query=place.query or "", options=place.candidates)
    elif station is not None:
        labels = station_labels(station.candidates)       # the same labels the buttons showed
        state.pending = Pending(question=question, query=station.query, stations=[
            StationOption(label=label, station=s) for label, s in zip(labels, station.candidates)])
    else:
        state.pending = None                               # any other answer closes the open question


def _remember_places(ev: Evidence, remembered: list[Location]) -> list[Location]:
    """This turn's resolved places first, then the older ones: one per place, at most MEMORY_PLACES.
    The user's own location is not kept (it is sent again with every message)."""
    found = [r.location for r in reversed(ev.results)
             if isinstance(r, GeocodeResult) and r.status == "found" and r.location.source != "shared"]
    places: list[Location] = []
    keys: set[str] = set()
    for location in found + remembered:
        key = place_key(location.label)
        if key not in keys:
            keys.add(key)
            places.append(location)
    return places[: config.MEMORY_PLACES]


def history_messages(state: ConversationState) -> list[BaseMessage]:
    """The last turns as chat messages, oldest first, ready to go before the new question."""
    messages: list[BaseMessage] = []
    for turn in state.turns:
        messages += [HumanMessage(turn.user), AIMessage(turn.assistant)]
    return messages


# -----------------------------------------------------------------------------
# Storage
# -----------------------------------------------------------------------------
_LOAD_SQL = """
    SELECT state
    FROM conversation
    WHERE conversation_id = %(id)s
      AND updated_at > now() - make_interval(secs => %(ttl)s)
"""

_SAVE_SQL = """
    INSERT INTO conversation (conversation_id, state)
    VALUES (%(id)s, %(state)s)
    ON CONFLICT (conversation_id) DO UPDATE
    SET state = EXCLUDED.state,
        updated_at = now()
"""


def _check_id(conversation_id: str) -> str:
    """The id comes from the client: refuse anything empty or oversized."""
    cid = (conversation_id or "").strip()
    if not cid or len(cid) > config.MAX_CONVERSATION_ID_LEN:
        raise ValueError("conversation_id must have 1 to 64 characters")
    return cid


def load(conn: psycopg.Connection, conversation_id: str) -> ConversationState:
    """The conversation's state, or a fresh one if it is new or expired."""
    cid = _check_id(conversation_id)
    row = conn.execute(_LOAD_SQL, {"id": cid, "ttl": config.CONVERSATION_TTL_S}).fetchone()
    if row is None:
        return ConversationState(conversation_id=cid)
    return ConversationState.model_validate(row[0])


def save(conn: psycopg.Connection, state: ConversationState) -> None:
    """Insert or replace the state; touching it restarts the 1-hour clock."""
    cid = _check_id(state.conversation_id)
    conn.execute(_SAVE_SQL, {"id": cid, "state": Jsonb(state.model_dump(mode="json"))})