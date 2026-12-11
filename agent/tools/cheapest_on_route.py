"""cheapest_on_route tool (ADR-002): "a caminho de Braga, onde abasteço mais barato?".

Steps (2 OpenRouteService calls, 1 DGEG call at most):
  1. ORS directions: the driving route A -> B as a line (kept, simplified, for the map).
  2. PostGIS: current stations within ROUTE_CORRIDOR_KM of that line, with their
     position along it and their municipalities.
  3. live_prices for those municipalities; keep only the corridor stations.
  4. ORS matrix for the `limit` cheapest:
         detour = d(A -> station) + d(station -> B) - d(A -> B)
     If this step fails, results are still returned, without detours.
Results are ranked by PRICE (ADR-002): the detour is information, not a penalty,
because travellers pick their stop (e.g. lunch). Every result lists its DGEG services
so the agent can point out which ones have a restaurant or café; none is filtered out.
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal

import httpx
import psycopg
from psycopg.rows import dict_row

from agent import config
from agent.tools.geometry import simplify
from agent.tools.live_prices import live_prices
from agent.tools.ors import OrsError, directions, matrix
from agent.tools.schemas import CheapestOnRouteResult, Location, RouteStation
from ingestion.dgeg_client import DgegClient

# Stations near the route line. The line is passed as GeoJSON (twice: as geography
# for metric distances, as geometry for the position along the line).
_CORRIDOR_SQL = """
    SELECT s.station_id,
           s.services,
           m.municipality_id,
           ST_LineLocatePoint(ST_SetSRID(ST_GeomFromGeoJSON(%(line)s), 4326), s.geom::geometry) AS fraction,
           ST_Distance(s.geom, ST_SetSRID(ST_GeomFromGeoJSON(%(line)s), 4326)::geography) / 1000 AS off_route_km
    FROM station AS s
    JOIN municipality AS m
      ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
     AND lower(unaccent(m.district)) = lower(unaccent(s.district))
    WHERE s.is_current
      AND ST_DWithin(s.geom, ST_SetSRID(ST_GeomFromGeoJSON(%(line)s), 4326)::geography, %(corridor_m)s)
"""


def cheapest_on_route(conn: psycopg.Connection, origin: Location, destination: Location, fuel_id: int,
                      corridor_km: float = config.ROUTE_CORRIDOR_KM,
                      limit: int = config.DEFAULT_RESULTS,
                      client: DgegClient | None = None,
                      http: httpx.Client | None = None) -> CheapestOnRouteResult:
    """Cheapest `limit` stations selling `fuel_id` near the driving route origin -> destination.

    Args:
        conn:         database connection.
        origin:       start (from geocode).
        destination:  end (from geocode).
        fuel_id:      DGEG fuel code.
        corridor_km:  max straight-line distance from the route.
        limit:        how many stations to return.
        client:       injectable DGEG client (tests).
        http:         injectable HTTP client for OpenRouteService (tests).
    """
    base = dict(origin=origin, destination=destination, fuel_id=fuel_id, corridor_km=corridor_km)

    fuel = conn.execute("SELECT name, unit FROM fuel WHERE fuel_id = %s", (fuel_id,)).fetchone()
    if fuel is None:
        raise ValueError(f"Unknown fuel_id {fuel_id}")
    base.update(fuel_name=fuel[0], unit=fuel[1])

    # 1. The route.
    a, b = (origin.lat, origin.lon), (destination.lat, destination.lon)
    try:
        line, route_km, route_min = directions(a, b, http=http)
    except OrsError as exc:
        return CheapestOnRouteResult(status="unavailable", message=str(exc), **base)
    base.update(route_km=round(route_km, 1), route_minutes=round(route_min),
                line=simplify(line["coordinates"]))           # for the map; the model never sees it

    # 2. Stations in the corridor.
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_CORRIDOR_SQL, {"line": json.dumps(line), "corridor_m": corridor_km * 1000})
        corridor = {r["station_id"]: r for r in cur.fetchall()}
    if not corridor:
        return CheapestOnRouteResult(status="ok", **base)

    # 3. Current prices, corridor stations only.
    municipality_ids = sorted({r["municipality_id"] for r in corridor.values()})
    live = live_prices(conn, fuel_id, municipality_ids, client=client)
    prices = sorted((p for p in live.prices if p.station_id in corridor and p.lat is not None),
                    key=lambda p: (p.price_eur, corridor[p.station_id]["fraction"]))
    base.update(source=live.source, fetched_at=live.fetched_at, n_stations=len(prices))
    if prices:
        mean = sum(p.price_eur for p in prices) / len(prices)
        base["average_price_eur"] = mean.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # 4. Road detours for the cheapest candidates (one matrix call).
    candidates = prices[:limit]
    detours: dict[int, tuple[float, int]] = {}
    message = None
    if candidates:
        # points: 0 = A, 1 = B, 2.. = stations. Rows: A, then each station.
        points = [a, b] + [(p.lat, p.lon) for p in candidates]
        station_idx = list(range(2, len(points)))
        try:
            km, minutes = matrix(points, sources=[0] + station_idx, destinations=[1] + station_idx, http=http)
            a_to_b_km, a_to_b_min = km[0][0], minutes[0][0]
            for i, p in enumerate(candidates):
                a_to_s_km, a_to_s_min = km[0][i + 1], minutes[0][i + 1]       # row A, column station
                s_to_b_km, s_to_b_min = km[i + 1][0], minutes[i + 1][0]       # row station, column B
                if None in (a_to_b_km, a_to_s_km, s_to_b_km):
                    continue
                detours[p.station_id] = (
                    round(max(0.0, a_to_s_km + s_to_b_km - a_to_b_km), 1),
                    round(max(0.0, a_to_s_min + s_to_b_min - a_to_b_min)),
                )
        except OrsError as exc:
            message = f"Detours unavailable: {exc}"

    results = [
        RouteStation(
            **p.model_dump(), rank=rank,
            km_from_start=round(corridor[p.station_id]["fraction"] * route_km, 1),
            off_route_km=round(corridor[p.station_id]["off_route_km"], 2),
            detour_km=detours.get(p.station_id, (None, None))[0],
            detour_minutes=detours.get(p.station_id, (None, None))[1],
            services=corridor[p.station_id]["services"] or [],
        )
        for rank, p in enumerate(prices[:limit], start=1)
    ]
    return CheapestOnRouteResult(status="ok", results=results, message=message, **base)