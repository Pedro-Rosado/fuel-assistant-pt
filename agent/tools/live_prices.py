"""live_prices tool (ADR-002): current DGEG prices for one fuel in some municipalities.

* One DGEG request per call at most: municipalities not in the cache are asked for
  together (idsMunicipios=188,198,...).
* Each (fuel, municipality) answer is cached for LIVE_CACHE_TTL_S (30 min), so a
  conversation about the same area does not hit DGEG again.
* If DGEG is unreachable, the tool falls back to the last daily snapshot in the
  database and says so (source = "database_snapshot"), instead of failing.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row

from agent import config
from agent.tools.schemas import LivePricesResult, StationPrice
from ingestion.dgeg_client import DgegClient, DgegError, PriceRow

log = logging.getLogger(__name__)

# (fuel_id, municipality_id) -> (monotonic read time, UTC read time, prices)
_cache: dict[tuple[int, int], tuple[float, datetime, list[StationPrice]]] = {}
_cache_lock = threading.Lock()


def clear_cache() -> None:
    """Forget every cached answer (used by tests)."""
    with _cache_lock:
        _cache.clear()


def _to_station_price(row: PriceRow, fuel_id: int) -> StationPrice:
    return StationPrice(
        station_id=row.station_id, fuel_id=fuel_id, price_eur=row.price_eur,
        dgeg_updated_at=row.dgeg_updated_at, station_name=row.name, brand=row.brand,
        municipality=row.municipality, lat=row.latitude, lon=row.longitude,
    )


def _municipality_names(conn: psycopg.Connection, municipality_ids: list[int]) -> dict[str, int]:
    """DGEG municipality name (case-folded) -> id, to split a combined answer per municipality."""
    rows = conn.execute(
        "SELECT municipality_id, name FROM municipality WHERE municipality_id = ANY(%s)",
        (municipality_ids,),
    ).fetchall()
    return {name.casefold(): municipality_id for municipality_id, name in rows}


_SNAPSHOT_SQL = """
    SELECT cp.station_id, cp.fuel_id, cp.price_eur, cp.dgeg_updated_at,
           cp.station_name, cp.brand, cp.municipality,
           ST_Y(cp.geom::geometry) AS lat, ST_X(cp.geom::geometry) AS lon
    FROM current_price AS cp
    JOIN municipality AS m
      ON lower(unaccent(m.name)) = lower(unaccent(cp.municipality))
    WHERE cp.fuel_id = %(fuel_id)s
      AND m.municipality_id = ANY(%(ids)s)
"""


def _from_snapshot(conn: psycopg.Connection, fuel_id: int, municipality_ids: list[int]) -> LivePricesResult:
    """Fallback: the last successful daily run, clearly labelled as such."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_SNAPSHOT_SQL, {"fuel_id": fuel_id, "ids": municipality_ids})
        rows = cur.fetchall()
        last_run = conn.execute(
            "SELECT max(finished_at) FROM ingestion_run WHERE status = 'success'"
        ).fetchone()[0]
    return LivePricesResult(
        fuel_id=fuel_id, municipality_ids=municipality_ids, source="database_snapshot",
        fetched_at=last_run or datetime.now(timezone.utc),
        prices=[StationPrice(**r) for r in rows],
    )


def live_prices(conn: psycopg.Connection, fuel_id: int, municipality_ids: list[int],
                client: DgegClient | None = None) -> LivePricesResult:
    """Current prices of `fuel_id` in `municipality_ids`, live from DGEG with a 30-minute cache.

    Args:
        conn:             database connection (municipality names; snapshot fallback).
        fuel_id:          DGEG fuel code, e.g. 2101 = Gasóleo simples.
        municipality_ids: DGEG municipality ids (Location.municipality_id, or the
                          municipalities of the stations found within a radius).
        client:           injectable DGEG client (tests); one is created otherwise.
    """
    municipality_ids = sorted(set(municipality_ids))
    now = time.monotonic()

    # 1. Split into fresh cache hits and municipalities that must be fetched.
    with _cache_lock:
        fresh = {m: _cache[(fuel_id, m)] for m in municipality_ids
                 if (fuel_id, m) in _cache and now - _cache[(fuel_id, m)][0] < config.LIVE_CACHE_TTL_S}
    missing = [m for m in municipality_ids if m not in fresh]

    # 2. One request for everything missing.
    if missing:
        owns_client = client is None
        client = client or DgegClient()
        try:
            rows, _ = client.prices_for_fuel(fuel_id, missing)
        except (DgegError, OSError) as exc:      # DGEG down or unreachable
            log.warning("Live DGEG prices failed (%s); using the database snapshot", exc)
            return _from_snapshot(conn, fuel_id, municipality_ids)
        finally:
            if owns_client:
                client.close()

        read_at = datetime.now(timezone.utc)
        by_municipality: dict[int, list[StationPrice]] = {m: [] for m in missing}
        name_to_id = _municipality_names(conn, missing)
        for row in rows:
            municipality_id = name_to_id.get((row.municipality or "").casefold())
            if municipality_id in by_municipality:
                by_municipality[municipality_id].append(_to_station_price(row, fuel_id))
        with _cache_lock:
            for municipality_id, prices in by_municipality.items():
                _cache[(fuel_id, municipality_id)] = (now, read_at, prices)
                fresh[municipality_id] = (now, read_at, prices)

    # 3. Assemble; fetched_at is the oldest read among the pieces used.
    prices = [p for m in municipality_ids for p in fresh[m][2]]
    fetched_at = min(fresh[m][1] for m in municipality_ids) if municipality_ids else datetime.now(timezone.utc)
    return LivePricesResult(fuel_id=fuel_id, municipality_ids=municipality_ids,
                            source="dgeg_live", fetched_at=fetched_at, prices=prices)