"""cheapest_nearby tool (ADR-002): the cheapest (or the nearest) stations for one fuel
around a point.

Steps:
  1. PostGIS finds the municipalities that have stations inside the radius
     (straight line, ST_DWithin on the GiST index).
  2. live_prices reads current DGEG prices for those municipalities (one request,
     30-minute cache, database fallback).
  3. Prices outside the radius are dropped (a municipality can be bigger than the
     radius), the rest are listed cheapest first (ties broken by distance) or, for
     "os postos mais perto", nearest first (ties broken by price).
The nearest station is returned too: it is the reference for "is it worth it?".
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

import psycopg

from agent import config
from agent.tools.live_prices import live_prices
from agent.tools.schemas import CheapestNearbyResult, Location, RankedStation, StationPrice
from ingestion.dgeg_client import DgegClient

# Municipalities with at least one current station inside the radius.
_MUNICIPALITIES_IN_RADIUS_SQL = """
    SELECT DISTINCT m.municipality_id
    FROM station AS s
    JOIN municipality AS m
      ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
     AND lower(unaccent(m.district)) = lower(unaccent(s.district))
    WHERE s.is_current
      AND ST_DWithin(s.geom, ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography, %(radius_m)s)
"""


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def _ranked(price: StationPrice, rank: int, distance_km: float) -> RankedStation:
    return RankedStation(**price.model_dump(), rank=rank,
                         distance_km=round(distance_km, 2), distance_kind="straight_line")


def cheapest_nearby(conn: psycopg.Connection, location: Location, fuel_id: int,
                    radius_km: float = config.DEFAULT_RADIUS_KM,
                    limit: int = config.DEFAULT_RESULTS,
                    client: DgegClient | None = None,
                    order: Literal["price", "distance"] = "price") -> CheapestNearbyResult:
    """Cheapest (or nearest) `limit` stations selling `fuel_id` within `radius_km` of `location`.

    Args:
        conn:      database connection.
        location:  a found Location (from geocode).
        fuel_id:   DGEG fuel code, e.g. 2101 = Gasóleo simples.
        radius_km: search radius, straight line (capped at MAX_RADIUS_KM).
        limit:     how many stations to return.
        client:    injectable DGEG client (tests).
        order:     "price" (cheapest first) or "distance" (nearest first).
    """
    radius_km = min(max(radius_km, 0.5), config.MAX_RADIUS_KM)

    fuel = conn.execute("SELECT name, unit FROM fuel WHERE fuel_id = %s", (fuel_id,)).fetchone()
    if fuel is None:
        raise ValueError(f"Unknown fuel_id {fuel_id}")
    fuel_name, unit = fuel

    # 1. Which municipalities to ask DGEG about.
    municipality_ids = [row[0] for row in conn.execute(
        _MUNICIPALITIES_IN_RADIUS_SQL,
        {"lat": location.lat, "lon": location.lon, "radius_m": radius_km * 1000},
    ).fetchall()]

    # 2. Current prices for those municipalities (skipped when there is nothing nearby).
    live = live_prices(conn, fuel_id, municipality_ids, client=client) if municipality_ids else None

    # 3. Keep prices inside the radius.
    in_radius: list[tuple[StationPrice, float]] = []
    for price in live.prices if live else []:
        if price.lat is None or price.lon is None:
            continue
        distance = _km(location.lat, location.lon, price.lat, price.lon)
        if distance <= radius_km:
            in_radius.append((price, distance))

    # `rank` is always the position by price (1 = cheapest), whatever the order of the list
    by_price = sorted(in_radius, key=lambda pd: (pd[0].price_eur, pd[1]))
    price_rank = {id(p): rank for rank, (p, _) in enumerate(by_price, start=1)}
    if order == "distance":
        listed = sorted(in_radius, key=lambda pd: (pd[1], pd[0].price_eur))
    else:
        listed = by_price
    results = [_ranked(p, price_rank[id(p)], d) for p, d in listed[:limit]]

    nearest = None
    if in_radius:
        p, d = min(in_radius, key=lambda pd: pd[1])
        nearest = _ranked(p, price_rank[id(p)], d)

    average = None
    if in_radius:
        mean = sum(p.price_eur for p, _ in in_radius) / len(in_radius)
        average = mean.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    return CheapestNearbyResult(
        location=location, fuel_id=fuel_id, fuel_name=fuel_name, unit=unit,
        radius_km=radius_km, order=order,
        source=live.source if live else "dgeg_live",
        fetched_at=live.fetched_at if live else conn.execute("SELECT now()").fetchone()[0],
        n_stations=len(in_radius), average_price_eur=average,
        results=results, nearest=nearest,
    )