"""geocode tool (ADR-002): turn "perto de X" into coordinates.

Resolution order, cheapest first:
  1. location shared by the browser / Telegram (no query, or "here")
  2. local gazetteer, exact match      (municipalities > localities > postal codes)
  3. local gazetteer, fuzzy match      (pg_trgm, tolerates typos: "povoa de varzin")
  4. Nominatim, cached forever         (points of interest, addresses, and loose
                                        fuzzy matches; "did you mean?" is the last resort)
Several distinct places -> status "ambiguous" with candidates, so the agent asks.
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from typing import Any

import httpx
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from agent import config
from agent.tools.schemas import GeocodeResult, Location
from agent.tools.text import clean_place, is_here

log = logging.getLogger(__name__)

_POSTAL_CODE = re.compile(r"^\s*(\d{4})(-\d{3})?\s*$")
_TYPE_RANK_SQL = "CASE place_type WHEN 'municipality' THEN 0 WHEN 'locality' THEN 1 ELSE 2 END"

# Nominatim allows 1 request/s for the whole application: one shared clock per process.
_nominatim_lock = threading.Lock()
_nominatim_last_call = 0.0


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _km(a: Location, b: Location) -> float:
    """Great-circle distance in km."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat, dlon = lat2 - lat1, math.radians(b.lon - a.lon)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _in_mainland(lat: float, lon: float) -> bool:
    box = config.MAINLAND_BBOX
    return box["lat_min"] <= lat <= box["lat_max"] and box["lon_min"] <= lon <= box["lon_max"]


def _resolve(query: str, ranked: list[Location]) -> GeocodeResult:
    """Group candidates closer than SAME_PLACE_KM; one group = found, several = ambiguous.

    `ranked` must be best-first: the first member of each group represents it.
    """
    groups: list[Location] = []
    for cand in ranked:
        if all(_km(cand, rep) > config.SAME_PLACE_KM for rep in groups):
            groups.append(cand)
    if len(groups) == 1:
        return GeocodeResult(status="found", query=query, location=groups[0])
    return GeocodeResult(status="ambiguous", reason="several_places", query=query,
                         candidates=groups[: config.MAX_CANDIDATES])


# -----------------------------------------------------------------------------
# 2-3. Local gazetteer
# -----------------------------------------------------------------------------
_EXACT_SQL = f"""
    SELECT place_type, name, municipality, municipality_id, district, n_stations,
           ST_Y(geom::geometry) AS lat, ST_X(geom::geometry) AS lon
    FROM place
    WHERE name_norm = lower(unaccent(%(q)s))
    ORDER BY {_TYPE_RANK_SQL}, n_stations DESC
    LIMIT 20
"""

# `%%` is the pg_trgm similarity operator (escaped for psycopg); it uses the GIN index.
_FUZZY_SQL = f"""
    SELECT place_type, name, municipality, municipality_id, district, n_stations,
           ST_Y(geom::geometry) AS lat, ST_X(geom::geometry) AS lon,
           similarity(name_norm, lower(unaccent(%(q)s))) AS sim
    FROM place
    WHERE name_norm %% lower(unaccent(%(q)s))
      AND similarity(name_norm, lower(unaccent(%(q)s))) >= %(min_sim)s
    ORDER BY sim DESC, {_TYPE_RANK_SQL}, n_stations DESC
    LIMIT 20
"""


def _gazetteer_rows(conn: psycopg.Connection, query: str) -> tuple[list[dict[str, Any]], bool]:
    """Exact matches first; if none, fuzzy matches. Returns (rows, is_exact)."""
    postal = _POSTAL_CODE.match(query)
    key = postal.group(1) if postal else query

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_EXACT_SQL, {"q": key})
        rows = cur.fetchall()
        if rows or postal:
            return rows, True

        # Fuzzy: typo tolerant. Keep only the best similarity tier.
        cur.execute(_FUZZY_SQL, {"q": key, "min_sim": config.FUZZY_MIN_SIMILARITY})
        rows = cur.fetchall()
        if rows:
            best = rows[0]["sim"]
            rows = [r for r in rows if r["sim"] >= best - 0.05]
        return rows, False


def _row_to_location(row: dict[str, Any]) -> Location:
    if row["place_type"] == "postal_code":
        label = f"Código postal {row['name']} ({row['municipality']})"
    elif row["name"] == row["municipality"]:
        label = f"{row['name']} ({row['district']})"
    else:
        label = f"{row['name']} ({row['municipality']})"
    return Location(
        label=label, lat=row["lat"], lon=row["lon"], source="gazetteer",
        kind=row["place_type"], municipality=row["municipality"],
        municipality_id=row["municipality_id"], district=row["district"],
    )


def _from_gazetteer(conn: psycopg.Connection, query: str) -> GeocodeResult | None:
    rows, is_exact = _gazetteer_rows(conn, query)
    if not rows:
        return None
    best_similarity = rows[0].get("sim", 1.0)

    # A municipality match is the most authoritative: ignore same-named localities.
    municipalities = [r for r in rows if r["place_type"] == "municipality"]
    if municipalities:
        rows = municipalities
    # Drop noisy candidates (e.g. a locality with 1 station mis-filed under another
    # municipality) that have far fewer stations than the best candidate.
    top = max(r["n_stations"] for r in rows)
    rows = [r for r in rows if r["n_stations"] >= config.MIN_STATION_SHARE * top]

    # One candidate per label (a municipality and its locality share the same label).
    locations: dict[str, Location] = {}
    for row in rows:
        loc = _row_to_location(row)
        locations.setdefault(loc.label, loc)
    ranked = list(locations.values())

    # A loose fuzzy match is never assumed: offer it as "did you mean ...?".
    if not is_exact and best_similarity < config.FUZZY_FOUND_SIMILARITY:
        return GeocodeResult(status="ambiguous", reason="did_you_mean", query=query,
                             candidates=ranked[: config.MAX_CANDIDATES])
    return _resolve(query, ranked)


# -----------------------------------------------------------------------------
# 4. Nominatim (cached)
# -----------------------------------------------------------------------------
def _nominatim_search(http: httpx.Client, query: str) -> list[dict[str, Any]]:
    """One polite request: shared 1 request/s clock, identified User-Agent."""
    global _nominatim_last_call
    with _nominatim_lock:
        wait = config.NOMINATIM_MIN_INTERVAL_S - (time.monotonic() - _nominatim_last_call)
        if wait > 0:
            time.sleep(wait)
        _nominatim_last_call = time.monotonic()
        response = http.get(
            config.NOMINATIM_URL,
            params={"q": query, "format": "jsonv2", "countrycodes": "pt",
                    "limit": 5, "accept-language": "pt"},
            headers={"User-Agent": config.NOMINATIM_USER_AGENT},
            timeout=15.0,
        )
    response.raise_for_status()
    return [
        {"name": r["display_name"], "lat": float(r["lat"]), "lon": float(r["lon"]),
         "kind": r.get("addresstype") or r.get("type"), "importance": r.get("importance", 0)}
        for r in response.json()
    ]


def _cached_nominatim(conn: psycopg.Connection, http: httpx.Client, query: str) -> list[dict[str, Any]]:
    """Read the cache; on a miss, ask Nominatim once and store the answer (even if empty)."""
    row = conn.execute(
        "SELECT results FROM geocode_cache WHERE query_norm = lower(unaccent(%s))", (query,)
    ).fetchone()
    if row is not None:
        return row[0]

    results = _nominatim_search(http, query)
    conn.execute(
        """
        INSERT INTO geocode_cache (query_norm, provider, status, results)
        VALUES (lower(unaccent(%s)), 'nominatim', %s, %s)
        ON CONFLICT (query_norm) DO NOTHING
        """,
        (query, "found" if results else "not_found", Jsonb(results)),
    )
    return results


def _from_nominatim(conn: psycopg.Connection, http: httpx.Client, query: str) -> GeocodeResult:
    results = _cached_nominatim(conn, http, query)
    if not results:
        return GeocodeResult(status="not_found", query=query)

    mainland = [r for r in results if _in_mainland(r["lat"], r["lon"])]
    if not mainland:   # e.g. "Funchal": exists, but DGEG has no data there
        return GeocodeResult(status="out_of_coverage", query=query)

    ranked = sorted(mainland, key=lambda r: r["importance"], reverse=True)
    locations = [
        Location(label=", ".join(r["name"].split(", ")[:2]), lat=r["lat"], lon=r["lon"],
                 source="nominatim", kind=r["kind"], attribution=config.OSM_ATTRIBUTION)
        for r in ranked
    ]
    return _resolve(query, locations)


# -----------------------------------------------------------------------------
# Public tool
# -----------------------------------------------------------------------------
def geocode(conn: psycopg.Connection, query: str | None,
            shared: tuple[float, float] | None = None,
            http: httpx.Client | None = None) -> GeocodeResult:
    """Resolve a place name (or the user's shared location) to coordinates.

    Args:
        conn:   open database connection (autocommit, so cache writes persist).
        query:  the place as the user wrote it, e.g. "NorteShopping";
                None, "here" or "perto de mim" for the user's own location.
        shared: (lat, lon) shared by the browser or Telegram, if any.
        http:   injectable HTTP client (tests); a default client is created otherwise.
    """
    # 1. "Near me": use the shared location, if there is one.
    if is_here(query):                  # None, "", "here", "aqui", "perto de mim"
        if shared is None:
            return GeocodeResult(status="not_found", query=None)
        lat, lon = shared
        if not _in_mainland(lat, lon):
            return GeocodeResult(status="out_of_coverage", query=None)
        return GeocodeResult(status="found", query=None,
                             location=Location(label="A tua localização", lat=lat, lon=lon,
                                               source="shared"))

    query = clean_place(query)          # "ao pé do NorteShopping" -> "NorteShopping"

    # 2-3. Local gazetteer: no external call. A confident match ends here.
    local = _from_gazetteer(conn, query)
    if local is not None and local.reason != "did_you_mean":
        return local

    # 4. Nominatim, cached. Also tried after a loose fuzzy match: "Santa Maria" is
    #    better answered by real places than by "did you mean Prado Santa Maria?".
    owns_client = http is None
    http = http or httpx.Client()
    try:
        remote = _from_nominatim(conn, http, query)
    finally:
        if owns_client:
            http.close()
    if remote.status == "not_found" and local is not None:
        return local          # e.g. "matozinhos": OSM has nothing, so ask "did you mean Matosinhos?"
    return remote