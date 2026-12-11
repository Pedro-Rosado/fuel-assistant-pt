"""Tests for cheapest_nearby. DGEG is faked; stations and municipalities come from the DB.

The fake answers for whatever municipalities are requested, with three stations
placed relative to the search point: two inside the 5 km radius, one far outside.
"""

import os
from decimal import Decimal

import httpx
import psycopg
import pytest

from agent.tools import live_prices as lp
from agent.tools.cheapest_nearby import cheapest_nearby
from agent.tools.schemas import Location
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

# NorteShopping, Matosinhos: real stations around it in the database
POINT = Location(label="NorteShopping", lat=41.1805, lon=-8.6557, source="nominatim")


def _row(station_id: int, price: str, lat: float, lon: float) -> dict:
    return {"Id": station_id, "Nome": f"Posto {station_id}", "Marca": "Teste", "TipoPosto": "Outro",
            "Municipio": "Matosinhos", "Preco": f"{price} €", "DataAtualizacao": "2026-12-09 08:30",
            "Distrito": "Porto", "Morada": "Rua X", "Localidade": "Y", "CodPostal": "4450-000",
            "Latitude": lat, "Longitude": lon, "Quantidade": 3}


class FakeDgeg:
    def __init__(self):
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        rows = [
            _row(1, "1,899", 41.1810, -8.6560),   # ~0.06 km: nearest, not the cheapest
            _row(2, "1,849", 41.1900, -8.6700),   # ~1.6 km: cheapest inside the radius
            _row(3, "1,500", 41.4000, -8.6500),   # ~24 km: cheapest overall, OUTSIDE the radius
        ]
        return httpx.Response(200, json={"status": True, "resultado": rows})


@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@pytest.fixture(autouse=True)
def fast_and_clean(monkeypatch):
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    lp.clear_cache()
    yield
    lp.clear_cache()


def test_ranks_by_price_inside_the_radius(conn):
    fake = FakeDgeg()
    result = cheapest_nearby(conn, POINT, 2101, radius_km=5, client=DgegClient(httpx.MockTransport(fake)))

    assert [r.station_id for r in result.results] == [2, 1]          # station 3 is too far
    assert result.results[0].price_eur == Decimal("1.849")
    assert result.results[0].distance_kind == "straight_line"
    assert result.n_stations == 2
    assert result.average_price_eur == Decimal("1.874")              # (1.849 + 1.899) / 2
    assert len(fake.requests) == 1                                     # one DGEG request


def test_nearest_first_when_the_user_asks_for_the_nearest(conn):
    """ "quais são as bombas mais perto do CoimbraShopping?" (asked in production, 2026-12-11):
    the nearest first, not the cheapest. Each keeps its rank by price."""
    result = cheapest_nearby(conn, POINT, 2101, radius_km=5, client=DgegClient(httpx.MockTransport(FakeDgeg())),
                             order="distance")
    assert [r.station_id for r in result.results] == [1, 2]          # station 1 is nearer, 2 is cheaper
    assert [r.rank for r in result.results] == [2, 1]                # rank is still by price
    assert result.order == "distance"
    assert result.nearest.station_id == 1


def test_nearest_station_is_the_reference(conn):
    result = cheapest_nearby(conn, POINT, 2101, client=DgegClient(httpx.MockTransport(FakeDgeg())))
    assert result.nearest.station_id == 1
    assert result.nearest.rank == 2                                    # its rank by price


def test_fuel_name_and_unit_come_from_the_database(conn):
    result = cheapest_nearby(conn, POINT, 2101, client=DgegClient(httpx.MockTransport(FakeDgeg())))
    assert result.fuel_name == "Gasóleo simples"
    assert result.unit == "litre"


def test_nothing_nearby_makes_no_request(conn):
    at_sea = Location(label="Atlântico", lat=41.2, lon=-9.5, source="shared")
    fake = FakeDgeg()
    result = cheapest_nearby(conn, at_sea, 2101, radius_km=5, client=DgegClient(httpx.MockTransport(fake)))
    assert result.results == [] and result.nearest is None
    assert fake.requests == []


def test_unknown_fuel_is_rejected(conn):
    with pytest.raises(ValueError):
        cheapest_nearby(conn, POINT, 999999)