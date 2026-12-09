"""Daily ingestion entry point:  python -m ingestion.run

Steps
  1. Fetch fuel types and every price listing (one request per fuel).
  2. Validate (Pydantic) and run the quality gate against the last success.
  3. Fetch station details for new stations, stations without details,
     and today's weekly rotation bucket.
  4. Apply fuels, SCD2 stations and change-only prices in ONE transaction.
     4b. Housekeeping: delete idle conversations (never fails the job).
  5. Upload the raw payloads to Hugging Face.
  6. Write a small run log (committed by the workflow so the repo stays active).
Exit code 1 on any failure, so GitHub Actions sends an email.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import psycopg

from ingestion import config, load, places, raw_store
from ingestion.dgeg_client import DgegClient, DgegError, PriceRow

log = logging.getLogger("ingestion")

# Station attributes that define a version (order matters only for readability).
_VERSIONED_ATTRS = [
    "name", "brand", "station_type", "address", "locality", "postal_code",
    "municipality", "district", "longitude", "latitude",
    "usage", "opening_hours", "services", "payment_methods",
]


def attr_hash(record: dict[str, Any]) -> str:
    """Stable hash of the versioned attributes. Coordinates rounded to ~10 cm."""
    payload = {k: record[k] for k in _VERSIONED_ATTRS}
    for coord in ("longitude", "latitude"):
        if payload[coord] is not None:
            payload[coord] = round(payload[coord], 6)
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def dedupe_prices(rows_by_fuel: dict[int, list[PriceRow]]) -> list[dict[str, Any]]:
    """One price per station x fuel; if the API repeats one, keep the latest update."""
    latest: dict[tuple[int, int], PriceRow] = {}
    for fuel_id, rows in rows_by_fuel.items():
        for row in rows:
            key = (row.station_id, fuel_id)
            if key not in latest or row.dgeg_updated_at > latest[key].dgeg_updated_at:
                latest[key] = row
    return [
        {"station_id": sid, "fuel_id": fid, "price_eur": row.price_eur,
         "dgeg_updated_at": row.dgeg_updated_at}
        for (sid, fid), row in latest.items()
    ]


def station_basics(rows_by_fuel: dict[int, list[PriceRow]]) -> dict[int, dict[str, Any]]:
    """Listing attributes per station (identical across fuels; first one wins)."""
    basics: dict[int, dict[str, Any]] = {}
    for rows in rows_by_fuel.values():
        for row in rows:
            basics.setdefault(row.station_id, {
                "station_id": row.station_id, "name": row.name, "brand": row.brand,
                "station_type": row.station_type, "address": row.address,
                "locality": row.locality, "postal_code": row.postal_code,
                "municipality": row.municipality, "district": row.district,
                "longitude": row.longitude, "latitude": row.latitude,
            })
    return basics


def stations_needing_details(station_ids: list[int], known: dict[int, dict[str, Any]],
                             run_day: date) -> list[int]:
    """New stations and stations without details first, then today's rotation bucket."""
    bucket = run_day.toordinal() % config.DETAIL_ROTATION_DAYS
    missing = [s for s in station_ids if s not in known or known[s]["opening_hours"] is None]
    missing_set = set(missing)
    rotation = [s for s in station_ids
                if s % config.DETAIL_ROTATION_DAYS == bucket and s not in missing_set]
    return (missing + rotation)[: config.MAX_DETAIL_CALLS]


def write_log(run: dict[str, Any]) -> None:
    path = Path(config.LOG_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run, indent=2, default=str) + "\n")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not config.DATABASE_URL:
        log.error("DATABASE_URL is not set")
        return 1

    run_day = config.run_date()
    run: dict[str, Any] = {
        "run_date": run_day, "started_at": datetime.now(timezone.utc), "finished_at": None,
        "status": "failed", "n_prices": None, "n_stations": None, "n_details": None,
        "message": None,
    }
    client = DgegClient()
    try:
        # --- 1. Prices (API only, no database connection open) ------------------
        fuels = client.fuel_types()
        municipalities = client.municipalities()
        rows_by_fuel: dict[int, list[PriceRow]] = {}
        raw_by_fuel: dict[int, list[dict[str, Any]]] = {}
        for fuel in fuels:
            rows_by_fuel[fuel.fuel_id], raw_by_fuel[fuel.fuel_id] = \
                client.prices_for_fuel(fuel.fuel_id)
        prices = dedupe_prices(rows_by_fuel)
        basics = station_basics(rows_by_fuel)
        run["n_prices"], run["n_stations"] = len(prices), len(basics)
        log.info("Fetched %s prices for %s stations", len(prices), len(basics))

        # --- 2. Short read-only connection: quality gate + known details -------
        # Autocommit, so no transaction stays open; closed before the slow API phase.
        with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
            previous = load.last_successful_price_count(conn)
            known = load.current_station_details(conn)
        if previous and len(prices) < config.MIN_ROWS_RATIO * previous:
            run["status"] = "failed_gate"
            run["message"] = f"{len(prices)} prices vs {previous} last success"
            raise DgegError(run["message"])

        # --- 3. Station details (can take ~1 h on the first run) ---------------
        to_fetch = stations_needing_details(sorted(basics), known, run_day)
        details, raw_details = {}, {}
        for station_id in to_fetch:
            try:
                details[station_id], raw_details[station_id] = client.station_detail(station_id)
            except DgegError as exc:        # one bad station must not stop the day
                log.warning("Details failed for station %s: %s", station_id, exc)
        run["n_details"] = len(details)
        log.info("Fetched details for %s of %s stations", len(details), len(to_fetch))

        stations = []
        for station_id, record in basics.items():
            if station_id in details:
                record = {**record, **details[station_id].model_dump()}
            elif station_id in known:
                record = {**record, **known[station_id]}
            else:
                record = {**record, "usage": None, "opening_hours": None,
                          "services": None, "payment_methods": None}
            stations.append({**record, "attr_hash": attr_hash(record)})

        # --- 4. Fresh connection, one explicit transaction for all writes ------
        # Autocommit + conn.transaction() sends a real BEGIN/COMMIT (not a SAVEPOINT).
        with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
            with conn.transaction():
                load.upsert_fuels(conn, fuels)
                counts = load.apply_day(conn, run_day, stations, prices)
                places.upsert_municipalities(conn, municipalities)
                counts.update({f"places_{k}": v for k, v in places.rebuild_places(conn).items()})
                run.update(status="success", finished_at=datetime.now(timezone.utc),
                           message=json.dumps(counts))
                load.record_run(conn, run)
        log.info("Database updated: %s", counts)

        # --- 4b. Housekeeping (ADR-003): never fails the day's collection -------
        try:
            with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
                log.info("Purged %s idle conversations", load.purge_conversations(conn))
        except Exception:  # noqa: BLE001 - e.g. the conversation table is missing on a branch
            log.warning("Conversation purge failed", exc_info=True)

        # --- 5. Raw layer (after the DB commit; a failure still fails the job) -
        raw_store.upload_raw(run_day, run["started_at"], raw_by_fuel, raw_details)
        return 0

    except Exception as exc:  # noqa: BLE001 - log every failure, then fail the job
        log.exception("Ingestion failed")
        run["finished_at"] = datetime.now(timezone.utc)
        run["message"] = run["message"] or f"{type(exc).__name__}: {exc}"
        if run["status"] != "success":
            try:
                with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
                    load.record_run(conn, run)
            except Exception:  # noqa: BLE001 - the DB may be the thing that failed
                log.exception("Could not record the failed run")
        return 1
    finally:
        client.close()
        run["n_requests"] = client.n_requests
        write_log(run)


if __name__ == "__main__":
    sys.exit(main())