"""Answer cache (agent/answer_cache.py): the key, what may be cached, and that a
cached turn renders exactly like the original. Storage tests need the database."""

import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
import pytest

from agent import answer_cache, config
from agent.answer import Evidence, FinalAnswer, render
from agent.tools.schemas import CheapestNearbyResult, GeocodeResult, Location, RankedStation

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

MATOSINHOS = Location(label="Matosinhos (Porto)", lat=41.18, lon=-8.69, source="gazetteer")
WHEN = datetime(2026, 12, 10, 8, 30, tzinfo=timezone.utc)


def _station(sid: int, price: str, rank: int) -> RankedStation:
    return RankedStation(station_id=sid, fuel_id=2101, price_eur=Decimal(price), dgeg_updated_at=WHEN,
                         station_name=f"Posto {sid}", brand="GALP", municipality="Matosinhos", lat=41.18,
                         lon=-8.69, rank=rank, distance_km=1.2 * rank, distance_kind="straight_line")


def _evidence() -> Evidence:
    ev = Evidence()
    ev.add(GeocodeResult(status="found", query="Matosinhos", location=MATOSINHOS))
    ev.add(CheapestNearbyResult(location=MATOSINHOS, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                radius_km=5, source="dgeg_live", fetched_at=WHEN, n_stations=2,
                                average_price_eur=Decimal("1.924"),
                                results=[_station(1, "1.919", 1), _station(2, "1.929", 2)],
                                nearest=_station(1, "1.919", 1)))
    return ev


TEXT = "TYPE: answer\nO mais barato é o {station:1}, a {price:1:2101}, a {distance:1}."


# -----------------------------------------------------------------------------
# Pure
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("question", ["Gasóleo mais barato em Matosinhos?", "gasoleo  mais barato em matosinhos",
                                      "  GASÓLEO mais barato, em Matosinhos!! "])
def test_the_same_question_written_differently_has_one_key(question):
    assert answer_cache.cache_key(question, None) == "gasoleo mais barato em matosinhos"


def test_the_shared_location_is_part_of_the_key_rounded():
    near_me = "gasóleo perto de mim"
    porto = answer_cache.cache_key(near_me, (41.17812, -8.65149))
    assert porto == "gasoleo perto de mim | 41.178,-8.651"
    assert answer_cache.cache_key(near_me, (41.17841, -8.65121)) == porto       # same ~100 m
    assert answer_cache.cache_key(near_me, (37.01, -7.93)) != porto             # Faro is another question


@pytest.mark.parametrize("answer, text, expected", [
    (FinalAnswer(type="answer", text="x"), TEXT, True),
    (FinalAnswer(type="refusal", text="x"), "TYPE: refusal\nNão.", True),
    (FinalAnswer(type="answer", text="x", used_fallback=True), None, False),     # no model answered
    (FinalAnswer(type="unavailable", text="x"), "TYPE: unavailable\nTenta mais tarde.", False),
    (FinalAnswer(type="answer", text="x"), "TYPE: answer\nO {station:1}: {hours:1}.", False),   # open now
])
def test_what_may_be_cached(answer, text, expected):
    assert answer_cache.cacheable(answer, text) is expected


def test_a_cached_turn_renders_exactly_like_the_original():
    ev = _evidence()
    rebuilt = answer_cache.load_evidence(answer_cache.dump_results(ev))
    assert render(TEXT, rebuilt) == render(TEXT, ev)
    assert rebuilt.prices == ev.prices                              # Decimal and datetime survive JSON
    assert [type(r) for r in rebuilt.results] == [type(r) for r in ev.results]


# -----------------------------------------------------------------------------
# Storage
# -----------------------------------------------------------------------------
@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@needs_db
def test_put_then_get(conn):
    key = f"test {uuid.uuid4()}"
    try:
        assert answer_cache.get(conn, key) is None
        answer_cache.put(conn, key, TEXT, _evidence())
        cached = answer_cache.get(conn, key)
        assert cached.model_text == TEXT and len(cached.results) == 2
    finally:
        conn.execute("DELETE FROM answer_cache WHERE cache_key = %s", (key,))


@needs_db
def test_an_expired_answer_is_a_miss_and_is_removed(conn):
    key = f"test {uuid.uuid4()}"
    answer_cache.put(conn, key, TEXT, _evidence())
    conn.execute("UPDATE answer_cache SET created_at = now() - make_interval(secs => %s) WHERE cache_key = %s",
                 (config.ANSWER_CACHE_TTL_S + 60, key))
    assert answer_cache.get(conn, key) is None
    answer_cache.put(conn, f"{key} other", TEXT, _evidence())       # any write purges the expired rows
    assert conn.execute("SELECT count(*) FROM answer_cache WHERE cache_key = %s", (key,)).fetchone()[0] == 0
    conn.execute("DELETE FROM answer_cache WHERE cache_key = %s", (f"{key} other",))