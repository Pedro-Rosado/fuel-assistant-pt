"""Database writes: fuels, SCD2 stations, change-only prices, run log.

Pattern: COPY today's data into temporary staging tables, then apply set-based
SQL statements in a fixed order. Every statement is idempotent for the same
run_date, so re-running a day is safe.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Iterable

import psycopg

from ingestion import config


# -----------------------------------------------------------------------------
# Reads
# -----------------------------------------------------------------------------
def last_successful_price_count(conn: psycopg.Connection) -> int | None:
    """n_prices of the most recent successful run (for the quality gate)."""
    row = conn.execute(
        """
        SELECT n_prices
        FROM ingestion_run
        WHERE status = 'success'
        ORDER BY run_date DESC, run_id DESC
        LIMIT 1
        """
    ).fetchone()
    return None if row is None else row[0]


def current_station_details(conn: psycopg.Connection) -> dict[int, dict[str, Any]]:
    """Detail attributes of current station versions, to carry over between refreshes."""
    rows = conn.execute(
        """
        SELECT station_id, usage, opening_hours, services, payment_methods
        FROM station
        WHERE is_current
        """
    ).fetchall()
    return {
        station_id: {
            "usage": usage,
            "opening_hours": opening_hours,
            "services": services,
            "payment_methods": payment_methods,
        }
        for station_id, usage, opening_hours, services, payment_methods in rows
    }


# -----------------------------------------------------------------------------
# Run log
# -----------------------------------------------------------------------------
def record_run(conn: psycopg.Connection, run: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO ingestion_run
            (run_date, started_at, finished_at, status, n_prices, n_stations, n_details, message)
        VALUES
            (%(run_date)s, %(started_at)s, %(finished_at)s, %(status)s,
             %(n_prices)s, %(n_stations)s, %(n_details)s, %(message)s)
        """,
        run,
    )


# -----------------------------------------------------------------------------
# Fuels
# -----------------------------------------------------------------------------
def upsert_fuels(conn: psycopg.Connection, fuels: Iterable[Any]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO fuel (fuel_id, name, unit, family, is_road)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (fuel_id) DO UPDATE
            SET name = EXCLUDED.name,
                unit = EXCLUDED.unit,
                family = EXCLUDED.family,
                is_road = EXCLUDED.is_road,
                updated_at = now()
            WHERE (fuel.name, fuel.unit, fuel.family, fuel.is_road)
                  IS DISTINCT FROM (EXCLUDED.name, EXCLUDED.unit, EXCLUDED.family, EXCLUDED.is_road)
            """,
            [(f.fuel_id, f.name, f.unit, f.family, f.is_road) for f in fuels],
        )


# -----------------------------------------------------------------------------
# Stations (SCD type 2)
# -----------------------------------------------------------------------------
_STATION_COLUMNS = [
    "station_id", "name", "brand", "station_type", "address", "locality",
    "postal_code", "municipality", "district", "longitude", "latitude",
    "usage", "opening_hours", "services", "payment_methods", "attr_hash",
]

_STATION_SQL = [
    # 1. Close current versions whose attributes changed (opened before today).
    """
    UPDATE station AS s
    SET valid_to = %(d)s::date - 1,
        is_current = false
    FROM stg_station AS t
    WHERE s.station_id = t.station_id
      AND s.is_current
      AND s.valid_from < %(d)s
      AND s.attr_hash <> t.attr_hash
    """,
    # 2. Same-day re-run: overwrite today's version in place (one version per day).
    """
    UPDATE station AS s
    SET name = t.name, brand = t.brand, station_type = t.station_type,
        address = t.address, locality = t.locality, postal_code = t.postal_code,
        municipality = t.municipality, district = t.district,
        geom = ST_SetSRID(ST_MakePoint(t.longitude, t.latitude), 4326)::geography,
        usage = t.usage, opening_hours = t.opening_hours, services = t.services,
        payment_methods = t.payment_methods, attr_hash = t.attr_hash
    FROM stg_station AS t
    WHERE s.station_id = t.station_id
      AND s.is_current
      AND s.valid_from = %(d)s
      AND s.attr_hash <> t.attr_hash
    """,
    # 3. New current version for stations without one (new, changed or re-opened).
    #    first_seen_date is inherited from the version closed today, if any.
    """
    INSERT INTO station (
        station_id, name, brand, station_type, address, locality, postal_code,
        municipality, district, geom, usage, opening_hours, services,
        payment_methods, attr_hash, valid_from, valid_to, is_current,
        first_seen_date, last_seen_date)
    SELECT
        t.station_id, t.name, t.brand, t.station_type, t.address, t.locality,
        t.postal_code, t.municipality, t.district,
        ST_SetSRID(ST_MakePoint(t.longitude, t.latitude), 4326)::geography,
        t.usage, t.opening_hours, t.services, t.payment_methods, t.attr_hash,
        %(d)s, NULL, true,
        COALESCE(prev.first_seen_date, %(d)s), %(d)s
    FROM stg_station AS t
    LEFT JOIN station AS cur
           ON cur.station_id = t.station_id
          AND cur.is_current
    LEFT JOIN station AS prev
           ON prev.station_id = t.station_id
          AND prev.valid_to = %(d)s::date - 1
          AND NOT prev.is_current
    WHERE cur.station_id IS NULL
    """,
    # 4. Mark every station seen today.
    """
    UPDATE station AS s
    SET last_seen_date = %(d)s
    FROM stg_station AS t
    WHERE s.station_id = t.station_id
      AND s.is_current
    """,
    # 5. Close stations absent from the API for CLOSE_AFTER_DAYS days.
    """
    UPDATE station
    SET valid_to = last_seen_date,
        is_current = false
    WHERE is_current
      AND last_seen_date < %(d)s::date - %(close_after)s
    """,
]


# -----------------------------------------------------------------------------
# Prices (changes only)
# -----------------------------------------------------------------------------
_PRICE_COLUMNS = ["station_id", "fuel_id", "price_eur", "dgeg_updated_at"]

_PRICE_SQL = [
    # 1. Close open prices that changed (opened before today).
    """
    UPDATE price AS p
    SET valid_to = %(d)s::date - 1
    FROM stg_price AS t
    WHERE p.station_id = t.station_id
      AND p.fuel_id = t.fuel_id
      AND p.valid_to IS NULL
      AND p.valid_from < %(d)s
      AND p.price_eur <> t.price_eur
    """,
    # 2. Same-day re-run: overwrite today's row (at most one change per day).
    """
    UPDATE price AS p
    SET price_eur = t.price_eur
    FROM stg_price AS t
    WHERE p.station_id = t.station_id
      AND p.fuel_id = t.fuel_id
      AND p.valid_to IS NULL
      AND p.valid_from = %(d)s
      AND p.price_eur <> t.price_eur
    """,
    # 3. Open a row for every station x fuel without an open price.
    """
    INSERT INTO price (station_id, fuel_id, price_eur, valid_from, valid_to,
                       dgeg_updated_at, last_seen_date)
    SELECT t.station_id, t.fuel_id, t.price_eur, %(d)s, NULL, t.dgeg_updated_at, %(d)s
    FROM stg_price AS t
    LEFT JOIN price AS p
           ON p.station_id = t.station_id
          AND p.fuel_id = t.fuel_id
          AND p.valid_to IS NULL
    WHERE p.station_id IS NULL
    """,
    # 4. Mark every open price seen today and keep the DGEG timestamp fresh.
    """
    UPDATE price AS p
    SET last_seen_date = %(d)s,
        dgeg_updated_at = t.dgeg_updated_at
    FROM stg_price AS t
    WHERE p.station_id = t.station_id
      AND p.fuel_id = t.fuel_id
      AND p.valid_to IS NULL
    """,
    # 5. Close prices absent from the API for CLOSE_AFTER_DAYS days.
    """
    UPDATE price
    SET valid_to = last_seen_date
    WHERE valid_to IS NULL
      AND last_seen_date < %(d)s::date - %(close_after)s
    """,
]


def _copy_rows(cur: psycopg.Cursor, table: str, columns: list[str], rows: list[dict]) -> None:
    with cur.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row([_to_db(row[c]) for c in columns])


def _to_db(value: Any) -> Any:
    """Serialise dict/list values as JSON for jsonb columns."""
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value


def apply_day(conn: psycopg.Connection, run_day: date,
              stations: list[dict], prices: list[dict]) -> dict[str, int]:
    """Stage today's data and apply SCD2 + change-only logic. Caller owns the transaction."""
    params = {"d": run_day, "close_after": config.CLOSE_AFTER_DAYS}
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TEMP TABLE stg_station (
                station_id integer PRIMARY KEY, name text, brand text, station_type text,
                address text, locality text, postal_code text, municipality text,
                district text, longitude double precision, latitude double precision,
                usage text, opening_hours jsonb, services jsonb, payment_methods jsonb,
                attr_hash text NOT NULL
            ) ON COMMIT DROP
        """)
        cur.execute("""
            CREATE TEMP TABLE stg_price (
                station_id integer, fuel_id integer, price_eur numeric(6,3),
                dgeg_updated_at timestamptz, PRIMARY KEY (station_id, fuel_id)
            ) ON COMMIT DROP
        """)
        _copy_rows(cur, "stg_station", _STATION_COLUMNS, stations)
        _copy_rows(cur, "stg_price", _PRICE_COLUMNS, prices)

        for i, sql in enumerate(_STATION_SQL, start=1):
            cur.execute(sql, params)
            counts[f"station_step{i}"] = cur.rowcount
        for i, sql in enumerate(_PRICE_SQL, start=1):
            cur.execute(sql, params)
            counts[f"price_step{i}"] = cur.rowcount
    return counts



# -----------------------------------------------------------------------------
# Housekeeping: conversation memory (ADR-003)
# -----------------------------------------------------------------------------
_PURGE_CONVERSATIONS_SQL = """
    DELETE FROM conversation
    WHERE updated_at < now() - interval '1 day'
"""


def purge_conversations(conn: psycopg.Connection) -> int:
    """Delete conversations idle for more than a day. Returns how many.

    The agent already ignores conversations idle for over 1 hour (agent/memory.py);
    this only stops the table from growing. Plain SQL here, so the ingestion job
    does not import the agent.
    """
    return conn.execute(_PURGE_CONVERSATIONS_SQL).rowcount