"""find_station and station_details tools (ADR-002, step 7).

find_station:    "a Galp da Boavista" -> one station, or candidates to ask about.
                 Fuzzy match (pg_trgm) over brand + name + address + locality + municipality.
station_details: the station's card: address, hours (and whether it is open now),
                 services, payment methods and the price of every fuel it sells.
"""

from __future__ import annotations

import re
from datetime import datetime

import psycopg
from psycopg.rows import dict_row

from agent import config
from agent.tools.hours import asked_day, asked_time, open_state
from agent.tools.live_prices import live_prices
from agent.tools.schemas import (FindStationResult, FuelPrice, Location, OpenAt, StationDetails,
                                 StationSummary)
from agent.tools.text import clean_station, fold
from ingestion.config import LOCAL_TZ
from ingestion.dgeg_client import DgegClient

# -----------------------------------------------------------------------------
# find_station
# -----------------------------------------------------------------------------
# word_similarity rewards the query appearing inside the long text; similarity
# breaks ties in favour of texts that are mostly the query.
_SEARCH_TEXT = "lower(unaccent(concat_ws(' ', s.brand, s.name, s.address, s.locality, s.municipality)))"
_FIND_SQL = f"""
    SELECT s.station_id, s.name, s.brand, s.address, s.locality, s.municipality, s.district,
           ST_Y(s.geom::geometry) AS lat, ST_X(s.geom::geometry) AS lon,
           word_similarity(lower(unaccent(%(q)s)), {_SEARCH_TEXT})
             + 0.5 * similarity(lower(unaccent(%(q)s)), {_SEARCH_TEXT}) AS score
    FROM station AS s
    WHERE s.is_current
      AND (%(lat)s::float IS NULL
           OR ST_DWithin(s.geom, ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography, %(radius_m)s))
      AND (%(brand)s::text IS NULL OR lower(unaccent(s.brand)) = %(brand)s)
    ORDER BY score DESC
    LIMIT 10
"""


_BRANDS_SQL = """
    SELECT DISTINCT lower(unaccent(brand))
    FROM station
    WHERE is_current AND brand IS NOT NULL
"""
_brands: list[str] | None = None


def _brand_in(conn: psycopg.Connection, query: str) -> str | None:
    """The brand the user named ("bp", "galp", "alves bandeira"), if any. Longest match wins."""
    global _brands
    if _brands is None:   # ~60 brands; read once per process
        _brands = sorted((b for (b,) in conn.execute(_BRANDS_SQL).fetchall() if b and b != "generico"),
                         key=len, reverse=True)
    folded = fold(query)
    return next((b for b in _brands if re.search(rf"\b{re.escape(b)}\b", folded)), None)


# Station numbers are written both ways: "MOEVE Arganil II", "Petroprix Matosinhos 2"
_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}


def _numbers(text: str) -> set[str]:
    """Standalone numbers in a name, roman ones as digits: 'Arganil II' -> {'2'}."""
    tokens = re.findall(r"[a-z0-9]+", fold(text))
    return {_ROMAN.get(t, t) for t in tokens if t.isdigit() or t in _ROMAN}


def _number_bonus(query: str, rows: list[StationSummary]) -> list[StationSummary]:
    """Trigram scores barely see a single "2", so "Matosinhos" and "Matosinhos 2" tie.
    When the user gives a number, the stations whose name has it get a bonus."""
    wanted = _numbers(query)
    if not wanted:
        return rows
    boosted = [r.model_copy(update={"score": round(r.score + config.STATION_NUMBER_BONUS, 3)})
               if wanted <= _numbers(r.name) else r for r in rows]
    return sorted(boosted, key=lambda r: r.score, reverse=True)


def find_station(conn: psycopg.Connection, query: str, near: Location | None = None) -> FindStationResult:
    """Find a station by what the user called it.

    Args:
        conn:  database connection.
        query: e.g. "Galp da Avenida da Boavista", "a bp da circunvalação".
        near:  optional location; limits the search to STATION_NEAR_RADIUS_KM around it.
    """
    cleaned = clean_station(query)                  # "a bp da circunvalação" -> "bp circunvalação"
    brand = _brand_in(conn, cleaned)                # "bp": only BP stations compete
    params = {"q": cleaned, "lat": near.lat if near else None, "lon": near.lon if near else None,
              "radius_m": config.STATION_NEAR_RADIUS_KM * 1000, "brand": brand}

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_FIND_SQL, params)
        rows = cur.fetchall()
        if not rows and brand:                      # brand spelled differently in DGEG: search all
            cur.execute(_FIND_SQL, {**params, "brand": None})
            rows = cur.fetchall()
    rows = [StationSummary(**{**r, "score": round(r["score"], 3)}) for r in rows]
    rows = _number_bonus(cleaned, rows)             # "Petroprix Matosinhos 2" -> the one numbered 2

    rows = [r for r in rows if r.score >= config.STATION_MIN_SCORE]
    if not rows:
        return FindStationResult(status="not_found", query=query)

    best = rows[0]
    second = rows[1].score if len(rows) > 1 else 0.0
    if best.score >= config.STATION_FOUND_SCORE and best.score - second >= config.STATION_FOUND_GAP:
        return FindStationResult(status="found", query=query, station=best)

    # Close contenders only: within the gap of the best one.
    close = [r for r in rows if best.score - r.score < config.STATION_FOUND_GAP * 1.5]
    return FindStationResult(status="ambiguous", query=query, candidates=close[: config.MAX_CANDIDATES])


# -----------------------------------------------------------------------------
# station_details
# -----------------------------------------------------------------------------
_HOURS = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")
_DAY_KEY = {5: "saturday", 6: "sunday"}          # Monday..Friday -> "weekdays"


def _is_open(hours: str | None, now: datetime) -> bool | None:
    """Open at `now`? Understands "Aberto 24 horas" and "HH:MM-HH:MM" (also overnight).
    Anything else (empty, free text) -> None: unknown, the agent must not guess."""
    if not hours or not hours.strip():
        return None
    if "24" in hours and "hora" in hours.lower():
        return True
    match = _HOURS.match(hours)
    if not match:
        return None
    h1, m1, h2, m2 = map(int, match.groups())
    start, end = h1 * 60 + m1, h2 * 60 + m2
    end = 24 * 60 if end == 0 else end           # "07:00-00:00" closes at midnight
    t = now.hour * 60 + now.minute
    if end > start:
        return start <= t < end
    return t >= start or t < end                 # overnight, e.g. "22:00-06:00"


_STATION_SQL = """
    SELECT s.station_id, s.name, s.brand, s.station_type, s.usage, s.address, s.locality,
           s.postal_code, s.municipality, s.district,
           ST_Y(s.geom::geometry) AS lat, ST_X(s.geom::geometry) AS lon,
           s.opening_hours, s.services, s.payment_methods, s.valid_from, s.last_seen_date,
           m.municipality_id
    FROM station AS s
    LEFT JOIN municipality AS m
           ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
          AND lower(unaccent(m.district)) = lower(unaccent(s.district))
    WHERE s.station_id = %s
      AND s.is_current
"""

_PRICES_SQL = """
    SELECT p.fuel_id, f.name AS fuel_name, f.unit, p.price_eur, p.dgeg_updated_at
    FROM current_price AS p
    JOIN fuel AS f ON f.fuel_id = p.fuel_id
    WHERE p.station_id = %s
    ORDER BY f.name
"""


def station_details(conn: psycopg.Connection, station_id: int, live_fuel_id: int | None = None,
                    now: datetime | None = None, client: DgegClient | None = None,
                    question: str = "") -> StationDetails | None:
    """The station's card, or None if it is unknown or closed.

    Prices come from the last daily snapshot, each with its DGEG update time. When
    the user asks about one fuel "now", pass `live_fuel_id`: that price is refreshed
    live from DGEG (one cached request for the station's municipality).
    When the `question` names a time ("aberta até à meia-noite?", "e no domingo às 9h?"),
    `open_at` says whether it is open then (agent/tools/hours.py).
    """
    now = now or datetime.now(LOCAL_TZ)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_STATION_SQL, (station_id,))
        s = cur.fetchone()
        if s is None:
            return None
        cur.execute(_PRICES_SQL, (station_id,))
        prices = [FuelPrice(**r, source="database_snapshot") for r in cur.fetchall()]

    # Optional live refresh of one fuel.
    if live_fuel_id is not None and s["municipality_id"] is not None:
        live = live_prices(conn, live_fuel_id, [s["municipality_id"]], client=client)
        fresh = next((p for p in live.prices if p.station_id == station_id), None)
        if fresh is not None:
            prices = [p for p in prices if p.fuel_id != live_fuel_id]
            name, unit = conn.execute("SELECT name, unit FROM fuel WHERE fuel_id = %s",
                                      (live_fuel_id,)).fetchone()
            prices.append(FuelPrice(fuel_id=live_fuel_id, fuel_name=name, unit=unit,
                                    price_eur=fresh.price_eur, dgeg_updated_at=fresh.dgeg_updated_at,
                                    source=live.source))

    hours = s["opening_hours"]
    hours_today = hours.get(_DAY_KEY.get(now.weekday(), "weekdays")) if hours else None
    open_at = None
    if (asked := asked_time(question)) is not None:
        day_key, day = asked_day(question, now)
        day_hours = hours.get(day_key) if hours else None
        open_at = OpenAt(time=asked[1], day=day, hours=day_hours, state=open_state(day_hours, asked[0]))
    return StationDetails(
        **{k: s[k] for k in ("station_id", "name", "brand", "station_type", "usage", "address",
                             "locality", "postal_code", "municipality", "district", "lat", "lon")},
        opening_hours=hours, hours_today=hours_today, open_now=_is_open(hours_today, now), open_at=open_at,
        services=s["services"] or [], payment_methods=s["payment_methods"] or [],
        prices=sorted(prices, key=lambda p: p.fuel_name), details_as_of=s["last_seen_date"],
    )