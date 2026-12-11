"""Tests for cheapest_on_route. OpenRouteService and DGEG are faked; the corridor
search runs on the real stations in the database (Neon dev branch or local).

Route used: NorteShopping (Matosinhos) -> Avenida dos Aliados (Porto), drawn as a
straight two-point line by the fake directions service.
"""

import json
import os
from decimal import Decimal

import httpx
import psycopg
import pytest

from agent import config
from agent.tools import live_prices as lp
from agent.tools.cheapest_on_route import cheapest_on_route
from agent.tools.schemas import Location
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

A = Location(label="NorteShopping", lat=41.1805, lon=-8.6557, source="nominatim")
B = Location(label="Aliados", lat=41.1486, lon=-8.6110, source="nominatim")
LINE = {"type": "LineString", "coordinates": [[A.lon, A.lat], [B.lon, B.lat]]}


@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", "test-key")
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    lp.clear_cache()
    yield
    lp.clear_cache()


def _corridor_stations(conn, corridor_m: float) -> list[tuple[int, str]]:
    """Real stations within the corridor of LINE: (station_id, municipality)."""
    return conn.execute(
        """
        SELECT station_id, municipality
        FROM station
        WHERE is_current
          AND ST_DWithin(geom, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)::geography, %s)
        ORDER BY station_id
        """,
        (json.dumps(LINE), corridor_m),
    ).fetchall()


def _fake_ors(directions_status: int = 200, matrix_status: int = 200) -> tuple[httpx.Client, list[str]]:
    """Directions: LINE, 6 km / 12 min. Matrix: A->B 6 km; every station adds 1 km and 2 min."""
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/directions/driving-car/geojson"):
            if directions_status != 200:
                return httpx.Response(directions_status, json={})
            return httpx.Response(200, json={"features": [{"geometry": LINE, "properties": {
                "summary": {"distance": 6000, "duration": 720}}}]})
        if matrix_status != 200:
            return httpx.Response(matrix_status, json={})
        body = json.loads(request.content)
        n_sources, n_dest = len(body["sources"]), len(body["destinations"])
        # Row 0 = A: A->B = 6 km / 12 min; A->station = 3.5 km / 7 min.
        # Other rows = stations: station->B = 3.5 km / 7 min. Detour = 1 km / 2 min.
        km = [[6.0] + [3.5] * (n_dest - 1)] + [[3.5] + [0.0] * (n_dest - 1) for _ in range(n_sources - 1)]
        sec = [[720.0] + [420.0] * (n_dest - 1)] + [[420.0] + [0.0] * (n_dest - 1) for _ in range(n_sources - 1)]
        return httpx.Response(200, json={"distances": km, "durations": sec})

    return httpx.Client(transport=httpx.MockTransport(handler)), calls


def _fake_dgeg(stations: list[tuple[int, str]], far_station_id: int = 999999) -> DgegClient:
    """DGEG answers with the corridor stations (cheapest = lowest id) plus one far away."""
    def handler(request: httpx.Request) -> httpx.Response:
        rows = [{"Id": sid, "Nome": f"Posto {sid}", "Marca": "Teste", "Municipio": mun,
                 "Preco": f"{1.800 + i / 100:.3f}".replace(".", ",") + " €",
                 "DataAtualizacao": "2026-12-09 08:30", "Distrito": "Porto",
                 "Latitude": 41.16, "Longitude": -8.63}
                for i, (sid, mun) in enumerate(stations)]
        rows.append({"Id": far_station_id, "Nome": "Fora do corredor", "Municipio": stations[0][1],
                     "Preco": "1,000 €", "DataAtualizacao": "2026-12-09 08:30",
                     "Latitude": 41.30, "Longitude": -8.70})
        for r in rows:
            r["Quantidade"] = len(rows)
        return httpx.Response(200, json={"status": True, "resultado": rows})

    return DgegClient(httpx.MockTransport(handler))


def test_corridor_ranking_and_detours(conn):
    stations = _corridor_stations(conn, 2000)
    assert stations, "expected real stations between NorteShopping and Aliados"
    http, calls = _fake_ors()

    result = cheapest_on_route(conn, A, B, 2101, client=_fake_dgeg(stations), http=http)

    assert result.status == "ok"
    assert result.route_km == 6.0 and result.route_minutes == 12
    assert 999999 not in [r.station_id for r in result.results]      # cheap, but off the corridor
    assert result.results[0].price_eur == Decimal("1.800")           # cheapest first
    assert result.results[0].detour_km == 1.0                        # 3.5 + 3.5 - 6
    assert result.results[0].detour_minutes == 2
    assert all(r.off_route_km <= 2.0 for r in result.results)
    assert sum("/matrix/" in c for c in calls) == 1                   # one matrix call
    assert sum("/directions/" in c for c in calls) == 1               # one directions call
    assert result.line == [(A.lat, A.lon), (B.lat, B.lon)]            # the route, (lat, lon), for the map


def test_no_route_is_reported_not_guessed(conn):
    http, _ = _fake_ors(directions_status=429)
    result = cheapest_on_route(conn, A, B, 2101, http=http)
    assert result.status == "unavailable"
    assert "quota" in result.message


def test_matrix_failure_keeps_results_without_detours(conn):
    stations = _corridor_stations(conn, 2000)
    http, _ = _fake_ors(matrix_status=500)
    result = cheapest_on_route(conn, A, B, 2101, client=_fake_dgeg(stations), http=http)
    assert result.status == "ok"
    assert result.results and result.results[0].detour_km is None
    assert "Detours unavailable" in result.message


def test_every_station_is_kept_and_carries_its_services(conn):
    stations = _corridor_stations(conn, 2000)
    http, _ = _fake_ors()
    result = cheapest_on_route(conn, A, B, 2101, client=_fake_dgeg(stations), http=http)
    # No filtering by services: the ranking is by price only (ADR-002)
    assert len(result.results) == min(len(stations), 5)
    assert all(isinstance(s.services, list) for s in result.results)