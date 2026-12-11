"""Answer cache (ADR-003): the same first question, within 30 minutes, gets the same
answer without calling any model. Free-tier quotas are the bottleneck, and the most
common questions ("gasóleo mais barato no Porto") repeat.

What is stored, and why:
  * model_text  the validated answer WITH tags ("O mais barato é o {station:65231}...").
  * results     the tool results of that turn. On a hit they rebuild the Evidence, so
                the answer is rendered exactly as the first time, AND the conversation
                memory gets the same state (last search, places, pending choice):
                a follow-up "compensa ir lá?" works after a cached answer too.

What is never cached (`cacheable`):
  * follow-ups and clicks: their meaning depends on the conversation (only first questions);
  * the deterministic fallback, and "unavailable": a model or a service failed, try again;
  * answers with {hours}: "aberto agora" changes by the minute.

Key: the question normalized (lowercase, no accents, no punctuation, single spaces),
plus the shared location rounded to 3 decimals (~100 m) when there is one:
"perto de mim" in Porto and in Faro are different questions.

Prices: the TTL equals the live-price cache (30 min), so a cached answer is never
older than the prices it would have used anyway.
"""

from __future__ import annotations

import re

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from agent import config
from agent.answer import Evidence, FinalAnswer
from agent.answer.validate import TAG
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, ErseSearchResult, FindStationResult,
                                 GeocodeResult, LivePricesResult, StationDetails, WorthItResult)
from agent.tools.text import fold

# Every type a tool can put in Evidence.results, by name: the JSON says which one to rebuild.
_RESULT_TYPES: dict[str, type[BaseModel]] = {cls.__name__: cls for cls in (
    GeocodeResult, FindStationResult, LivePricesResult, CheapestNearbyResult,
    CheapestOnRouteResult, WorthItResult, StationDetails, ErseSearchResult)}

_NOT_WORD = re.compile(r"[^\w]+")


class CachedTurn(BaseModel):
    """What one cache row holds."""

    model_text: str
    results: list[dict]           # [{"type": "CheapestNearbyResult", "data": {...}}, ...] in call order


# -----------------------------------------------------------------------------
# Pure: the key, the rule, the (de)serialization
# -----------------------------------------------------------------------------
def cache_key(question: str, shared_location: tuple[float, float] | None) -> str:
    """'Gasóleo mais barato perto do NorteShopping?' -> 'gasoleo mais barato perto do norteshopping'.
    With a shared location: '... | 41.178,-8.651'."""
    key = " ".join(_NOT_WORD.sub(" ", fold(question)).split())
    if shared_location is not None:
        d = config.ANSWER_CACHE_LOCATION_DECIMALS
        key += f" | {shared_location[0]:.{d}f},{shared_location[1]:.{d}f}"
    return key


def cacheable(answer: FinalAnswer, model_text: str | None) -> bool:
    """Only answers a model wrote and validated, that will still be true in 30 minutes."""
    if model_text is None or answer.used_fallback or answer.type == "unavailable":
        return False
    return all(kind != "hours" for kind, _ in TAG.findall(model_text))


def dump_results(ev: Evidence) -> list[dict]:
    return [{"type": type(r).__name__, "data": r.model_dump(mode="json")} for r in ev.results]


def load_evidence(results: list[dict]) -> Evidence:
    """Rebuild the Evidence by adding the stored tool results again, in the same order."""
    ev = Evidence()
    for item in results:
        ev.add(_RESULT_TYPES[item["type"]].model_validate(item["data"]))
    return ev


# -----------------------------------------------------------------------------
# Storage
# -----------------------------------------------------------------------------
_GET_SQL = """
    SELECT payload
    FROM answer_cache
    WHERE cache_key = %(key)s
      AND created_at > now() - make_interval(secs => %(ttl)s)
"""

_PUT_SQL = """
    INSERT INTO answer_cache (cache_key, payload)
    VALUES (%(key)s, %(payload)s)
    ON CONFLICT (cache_key) DO UPDATE
    SET payload = EXCLUDED.payload,
        created_at = now()
"""

# Expired rows are never read again: remove them on every write (index range scan).
_PURGE_SQL = """
    DELETE FROM answer_cache
    WHERE created_at < now() - make_interval(secs => %(ttl)s)
"""


def get(conn: psycopg.Connection, key: str) -> CachedTurn | None:
    """The cached turn for this key, if it is younger than the TTL."""
    row = conn.execute(_GET_SQL, {"key": key, "ttl": config.ANSWER_CACHE_TTL_S}).fetchone()
    return CachedTurn.model_validate(row[0]) if row else None


def put(conn: psycopg.Connection, key: str, model_text: str, ev: Evidence) -> None:
    """Store (or refresh) a turn, and drop the expired ones."""
    payload = CachedTurn(model_text=model_text, results=dump_results(ev))
    conn.execute(_PUT_SQL, {"key": key, "payload": Jsonb(payload.model_dump(mode="json"))})
    conn.execute(_PURGE_SQL, {"ttl": config.ANSWER_CACHE_TTL_S})