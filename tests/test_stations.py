"""Tests for find_station and station_details (real stations in the database;
DGEG is faked where a live refresh is involved)."""

import os
from datetime import datetime

import httpx
import psycopg
import pytest

from agent.tools import live_prices as lp
from agent.tools.geocode import geocode
from agent.tools.schemas import Location, StationSummary
from agent.tools.stations import _is_open, _number_bonus, _numbers, find_station, station_details
from ingestion import config as ingestion_config
from ingestion.config import LOCAL_TZ
from ingestion.dgeg_client import DgegClient

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


# -----------------------------------------------------------------------------
# Opening hours (pure)
# -----------------------------------------------------------------------------
def _at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 9, hour, minute, tzinfo=LOCAL_TZ)


@pytest.mark.parametrize("hours, when, expected", [
    ("Aberto 24 horas", _at(3), True),
    ("07:00-23:00", _at(6, 59), False),
    ("07:00-23:00", _at(7), True),
    ("07:00-23:00", _at(23), False),
    ("07:00-00:00", _at(23, 59), True),        # closes at midnight
    ("22:00-06:00", _at(2), True),             # overnight
    ("22:00-06:00", _at(12), False),
    ("", _at(12), None),                       # no data: unknown, never guessed
    ("Fechado ao domingo", _at(12), None),     # free text: unknown
])
def test_is_open(hours, when, expected):
    assert _is_open(hours, when) is expected


# -----------------------------------------------------------------------------
# find_station (real data)
# -----------------------------------------------------------------------------
@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


@needs_db
@pytest.mark.parametrize("query, expected_municipality", [
    ("bp circunvalação", "Porto"),
    ("Intermarché Alcácer do Sal", "Alcácer do Sal"),
    ("Galp NorteShopping", "Matosinhos"),
])
def test_find_station_unique(conn, query, expected_municipality):
    result = find_station(conn, query)
    assert result.status == "found"
    assert result.station.municipality == expected_municipality


@needs_db
def test_two_stations_with_the_same_description_are_ambiguous(conn):
    result = find_station(conn, "Repsol Matosinhos")      # there are two
    assert result.status == "ambiguous"
    assert len(result.candidates) >= 2
    assert all(c.municipality == "Matosinhos" for c in result.candidates)


@needs_db
def test_nonsense_is_not_found(conn):
    assert find_station(conn, "xyzzy qwerty").status == "not_found"


@needs_db
def test_search_near_a_location(conn):
    faro = Location(label="Faro", lat=37.02, lon=-7.93, source="gazetteer")
    result = find_station(conn, "Galp", near=faro)
    stations = [result.station] if result.station else result.candidates
    assert stations and all(s.district == "Faro" for s in stations)


# -----------------------------------------------------------------------------
# station_details
# -----------------------------------------------------------------------------
@needs_db
def test_details_card(conn):
    station = find_station(conn, "Galp NorteShopping").station
    card = station_details(conn, station.station_id, now=_at(12))
    assert card.station_id == station.station_id
    assert card.prices, "a station in current_price sells at least one fuel"
    assert all(p.source == "database_snapshot" for p in card.prices)
    assert all(p.dgeg_updated_at for p in card.prices)


@needs_db
def test_unknown_station_returns_none(conn):
    assert station_details(conn, -1) is None


@needs_db
def test_live_refresh_of_one_fuel(conn, monkeypatch):
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    lp.clear_cache()
    station = find_station(conn, "Galp NorteShopping").station

    def handler(request: httpx.Request) -> httpx.Response:
        row = {"Id": station.station_id, "Nome": station.name, "Municipio": "Matosinhos",
               "Preco": "1,111 €", "DataAtualizacao": "2026-12-09 11:00",
               "Latitude": station.lat, "Longitude": station.lon, "Quantidade": 1}
        return httpx.Response(200, json={"status": True, "resultado": [row]})

    card = station_details(conn, station.station_id, live_fuel_id=2101,
                           client=DgegClient(httpx.MockTransport(handler)))
    diesel = next(p for p in card.prices if p.fuel_id == 2101)
    assert diesel.source == "dgeg_live"
    assert str(diesel.price_eur) == "1.111"
    lp.clear_cache()


# -----------------------------------------------------------------------------
# Numbered stations (station-04 in the evaluations)
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("text, numbers", [
    ("PETROPRIX Matosinhos 2 (Sta Cruz Bispo)", {"2"}),
    ("MOEVE Arganil II (ARG/CBR)", {"2"}),          # roman numerals count as digits
    ("Intermarché Arganil", set()),
])
def test_numbers_in_station_names(text, numbers):
    assert _numbers(text) == numbers


def test_the_station_with_the_users_number_wins():
    common = dict(brand="PETROPRIX", address=None, locality="Matosinhos", municipality="Matosinhos",
                  district="Porto", lat=41.1, lon=-8.6)
    rows = [StationSummary(station_id=1, name="PETROPRIX Matosinhos", score=0.95, **common),
            StationSummary(station_id=2, name="PETROPRIX Matosinhos 2", score=0.90, **common)]
    ranked = _number_bonus("petroprix matosinhos 2", rows)
    assert [r.station_id for r in ranked] == [2, 1]
    assert _number_bonus("petroprix matosinhos", rows) == rows        # no number asked: untouched


@needs_db
def test_numbered_station_is_found_even_with_a_typo(conn):
    """The model wrote "Petropirx": the brand is not recognised, but the number decides."""
    result = find_station(conn, "Petropirx Matosinhos 2 Matosinhos", near=geocode(conn, "Matosinhos").location)
    assert result.status == "found"
    assert "2" in result.station.name