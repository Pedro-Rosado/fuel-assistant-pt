"""Conversation memory: what is kept, for how long, and how it round-trips.

Pure tests always run; storage tests need DATABASE_URL with db/003_conversation.sql."""

import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent import config
from agent.answer import Evidence
from agent.memory import ConversationState, Pending, history_messages, load, record, save
from agent.tools.schemas import CheapestNearbyResult, GeocodeResult, Location
from ingestion.load import purge_conversations

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

TAVIRA = Location(label="São Pedro (Tavira)", lat=37.13, lon=-7.65, source="gazetteer")
SINTRA = Location(label="São Pedro (Sintra)", lat=38.79, lon=-9.38, source="gazetteer")


# -----------------------------------------------------------------------------
# Pure
# -----------------------------------------------------------------------------
def test_only_the_last_turns_are_kept():
    state = ConversationState(conversation_id="x")
    for i in range(config.MEMORY_TURNS + 2):
        state.add_turn(f"pergunta {i}", f"TYPE: answer\nresposta {i}")
    assert len(state.turns) == config.MEMORY_TURNS
    assert state.turns[-1].user == f"pergunta {config.MEMORY_TURNS + 1}"     # newest kept
    assert state.turns[0].user == "pergunta 2"                                # oldest dropped


def _nearby(place: Location) -> CheapestNearbyResult:
    return CheapestNearbyResult(location=place, fuel_id=3201, fuel_name="Gasolina simples 95", unit="litre",
                                radius_km=5, source="dgeg_live",
                                fetched_at=datetime(2026, 12, 9, 18, 0, tzinfo=timezone.utc), n_stations=0,
                                average_price_eur=None, results=[], nearest=None)


def test_ambiguous_turn_leaves_a_pending_choice():
    ev = Evidence()
    ev.add(GeocodeResult(status="ambiguous", reason="several_places", query="São Pedro",
                         candidates=[TAVIRA, SINTRA]))
    state = ConversationState(conversation_id="x")
    record(state, "gasolina perto de São Pedro", "TYPE: clarification\nQual deles?", ev, None)
    assert state.pending.question == "gasolina perto de São Pedro"
    assert state.pending.query == "São Pedro"
    assert [o.label for o in state.pending.options] == ["São Pedro (Tavira)", "São Pedro (Sintra)"]


def test_any_other_answer_closes_the_pending_choice():
    state = ConversationState(conversation_id="x",
                              pending=Pending(question="q", query="São Pedro", options=[TAVIRA]))
    record(state, "gasolina perto de São Pedro (Tavira)", "TYPE: answer\n...", Evidence(), _nearby(TAVIRA))
    assert state.pending is None


def test_last_search_survives_a_turn_without_a_search():
    """'compensa ir lá?' after a station question still refers to the last search."""
    state = ConversationState(conversation_id="x")
    record(state, "gasolina em Tavira", "TYPE: answer\n...", Evidence(), _nearby(TAVIRA))
    record(state, "a que horas fecha?", "TYPE: answer\n...", Evidence(), None)
    assert state.last_nearby.location == TAVIRA
    record(state, "e em Sintra?", "TYPE: answer\n...", Evidence(), _nearby(SINTRA))
    assert state.last_nearby.location == SINTRA                              # a new search replaces it

def test_resolved_places_are_remembered_once_newest_first():
    braga = Location(label="Braga (Braga)", lat=41.55, lon=-8.42, source="gazetteer")
    here = Location(label="A tua localização", lat=41.1, lon=-8.6, source="shared")
    state = ConversationState(conversation_id="x", places=[TAVIRA])
    ev = Evidence()
    for location in (braga, here, TAVIRA):
        ev.add(GeocodeResult(status="found", query=location.label, location=location))
    record(state, "q", "TYPE: answer\n...", ev, None)
    assert state.places == [TAVIRA, braga]          # newest first, no duplicate, no shared location

def test_history_alternates_user_and_assistant():
    state = ConversationState(conversation_id="x")
    state.add_turn("gasóleo em Braga", "TYPE: answer\nO mais barato é o X, a [preço].")
    messages = history_messages(state)
    assert isinstance(messages[0], HumanMessage) and messages[0].content == "gasóleo em Braga"
    assert isinstance(messages[1], AIMessage) and "[preço]" in messages[1].content


# -----------------------------------------------------------------------------
# Storage
# -----------------------------------------------------------------------------
@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@pytest.fixture()
def cid(conn):
    """A unique conversation id, removed after the test."""
    value = f"test-{uuid.uuid4()}"
    yield value
    conn.execute("DELETE FROM conversation WHERE conversation_id = %s", (value,))


@needs_db
def test_new_conversation_starts_empty(conn, cid):
    state = load(conn, cid)
    assert state.turns == [] and state.last_nearby is None and state.pending is None


@needs_db
def test_state_round_trips(conn, cid):
    state = ConversationState(conversation_id=cid)
    state.add_turn("gasolina perto de São Pedro", "TYPE: clarification\nQual deles?")
    state.pending = Pending(question="gasolina perto de São Pedro", query="São Pedro", options=[TAVIRA, SINTRA])
    state.last_nearby = CheapestNearbyResult(
        location=TAVIRA, fuel_id=3201, fuel_name="Gasolina simples 95", unit="litre", radius_km=5,
        source="dgeg_live", fetched_at=datetime(2026, 12, 9, 18, 0, tzinfo=timezone.utc), n_stations=0,
        average_price_eur=Decimal("1.789"), results=[], nearest=None)
    save(conn, state)

    loaded = load(conn, cid)
    assert loaded == state                                     # every field, typed again
    assert loaded.pending.options[0].lat == 37.13              # the click can be resolved by code
    assert loaded.last_nearby.average_price_eur == Decimal("1.789")


@needs_db
def test_saving_again_replaces_the_state(conn, cid):
    state = ConversationState(conversation_id=cid)
    state.add_turn("a", "TYPE: answer\nb")
    save(conn, state)
    state.pending = None
    state.add_turn("c", "TYPE: answer\nd")
    save(conn, state)
    assert [t.user for t in load(conn, cid).turns] == ["a", "c"]


@needs_db
def test_idle_conversation_expires(conn, cid):
    state = ConversationState(conversation_id=cid)
    state.add_turn("a", "TYPE: answer\nb")
    save(conn, state)
    conn.execute("UPDATE conversation SET updated_at = now() - make_interval(secs => %s) "
                 "WHERE conversation_id = %s", (config.CONVERSATION_TTL_S + 60, cid))
    assert load(conn, cid).turns == []                         # starts fresh (the row is still there)


@needs_db
def test_daily_job_deletes_old_conversations(conn, cid):
    save(conn, ConversationState(conversation_id=cid))
    conn.execute("UPDATE conversation SET updated_at = now() - interval '2 days' "
                 "WHERE conversation_id = %s", (cid,))
    assert purge_conversations(conn) >= 1
    assert conn.execute("SELECT 1 FROM conversation WHERE conversation_id = %s", (cid,)).fetchone() is None


@pytest.mark.parametrize("bad", ["", "   ", "x" * 65])
def test_bad_conversation_ids_are_refused(bad):
    with pytest.raises(ValueError):
        load(None, bad)