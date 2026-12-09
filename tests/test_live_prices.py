"""Tests for the live_prices tool. DGEG is replaced by an httpx MockTransport.

Need DATABASE_URL (Neon dev branch or local Postgres with the schema and one run),
because municipality names and the snapshot fallback come from the database.
"""

import os
from decimal import Decimal

import httpx
import psycopg
import pytest

from agent.tools import live_prices as lp
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")

MATOSINHOS, GAIA = 188, 198


def _row(station_id: int, municipality: str, price: str) -> dict:
    """One PesquisarPostos row, shaped like the real API."""
    return {"Id": station_id, "Nome": f"Posto {station_id}", "Marca": "Teste", "TipoPosto": "Outro",
            "Municipio": municipality, "Preco": f"{price} €", "DataAtualizacao": "2026-12-09 08:30",
            "Distrito": "Porto", "Morada": "Rua X", "Localidade": "Y", "CodPostal": "4450-000",
            "Latitude": 41.18, "Longitude": -8.65, "Quantidade": 2}


class FakeDgeg:
    """Counts requests and answers like PesquisarPostos for the requested municipalities."""

    def __init__(self, fail: bool = False):
        self.requests: list[httpx.Request] = []
        self.fail = fail

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail:
            return httpx.Response(503)
        ids = request.url.params.get("idsMunicipios", "")
        rows = []
        if str(MATOSINHOS) in ids:
            rows.append(_row(1, "Matosinhos", "1,849"))
        if str(GAIA) in ids:
            rows.append(_row(2, "Vila Nova de Gaia", "1,799"))
        for r in rows:
            r["Quantidade"] = len(rows)
        return httpx.Response(200, json={"status": True, "resultado": rows})


@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@pytest.fixture(autouse=True)
def fast_and_clean(monkeypatch):
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)   # no 1 s pause in tests
    monkeypatch.setattr(ingestion_config, "MAX_RETRIES", 1)       # fail fast in the outage test
    lp.clear_cache()
    yield
    lp.clear_cache()


def test_prices_are_exact_and_split_by_municipality(conn):
    fake = FakeDgeg()
    result = lp.live_prices(conn, 2101, [MATOSINHOS, GAIA], client=DgegClient(httpx.MockTransport(fake)))
    assert result.source == "dgeg_live"
    assert {p.station_id: p.price_eur for p in result.prices} == {1: Decimal("1.849"), 2: Decimal("1.799")}
    assert len(fake.requests) == 1                     # both municipalities in ONE request


def test_cache_avoids_a_second_request(conn):
    fake = FakeDgeg()
    client = DgegClient(httpx.MockTransport(fake))
    lp.live_prices(conn, 2101, [MATOSINHOS], client=client)
    lp.live_prices(conn, 2101, [MATOSINHOS], client=client)
    assert len(fake.requests) == 1


def test_only_missing_municipalities_are_fetched(conn):
    fake = FakeDgeg()
    client = DgegClient(httpx.MockTransport(fake))
    lp.live_prices(conn, 2101, [MATOSINHOS], client=client)
    result = lp.live_prices(conn, 2101, [MATOSINHOS, GAIA], client=client)
    assert len(fake.requests) == 2
    assert fake.requests[1].url.params["idsMunicipios"] == str(GAIA)   # Matosinhos came from cache
    assert len(result.prices) == 2


def test_outage_falls_back_to_snapshot(conn):
    fake = FakeDgeg(fail=True)
    result = lp.live_prices(conn, 2101, [MATOSINHOS], client=DgegClient(httpx.MockTransport(fake)))
    assert result.source == "database_snapshot"
    assert all(p.municipality == "Matosinhos" for p in result.prices)