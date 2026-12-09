"""Tests for the geocode tool.

Pure tests always run. Database tests need DATABASE_URL (the Neon *dev* branch or
a local Postgres with db/schema.sql + db/002_places.sql and one ingestion run).
Nominatim is never called: an httpx MockTransport stands in for it.
"""

import os

import httpx
import psycopg
import pytest

from agent.tools.geocode import _in_mainland, _resolve, geocode
from agent.tools.schemas import Location

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


def _loc(label: str, lat: float, lon: float) -> Location:
    return Location(label=label, lat=lat, lon=lon, source="gazetteer")


# -----------------------------------------------------------------------------
# Pure logic
# -----------------------------------------------------------------------------
def test_close_candidates_are_one_place():
    # Two points ~1 km apart are the same place -> found, best-ranked one kept
    result = _resolve("x", [_loc("A", 41.15, -8.61), _loc("B", 41.155, -8.615)])
    assert result.status == "found"
    assert result.location.label == "A"


def test_distant_candidates_are_ambiguous():
    # Porto and Faro share a name in this test -> ask the user
    result = _resolve("x", [_loc("Porto", 41.15, -8.61), _loc("Faro", 37.02, -7.93)])
    assert result.status == "ambiguous"
    assert result.reason == "several_places"
    assert [c.label for c in result.candidates] == ["Porto", "Faro"]


@pytest.mark.parametrize("lat, lon, expected", [
    (41.15, -8.61, True),    # Porto
    (32.65, -16.91, False),  # Funchal, Madeira
    (37.74, -25.67, False),  # Ponta Delgada, Azores
    (40.42, -3.70, False),   # Madrid
])
def test_mainland_bbox(lat, lon, expected):
    assert _in_mainland(lat, lon) is expected


# -----------------------------------------------------------------------------
# Database-backed
# -----------------------------------------------------------------------------
@pytest.fixture()
def conn():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        yield connection


def _fake_nominatim(payload: list[dict]) -> httpx.Client:
    """An HTTP client whose every request returns `payload` (no network)."""
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)))


@needs_db
def test_municipality_exact(conn):
    result = geocode(conn, "Matosinhos")
    assert result.status == "found"
    assert result.location.kind == "municipality"
    assert result.location.municipality_id is not None


@needs_db
def test_accents_and_case_are_ignored(conn):
    result = geocode(conn, "SAO JOAO DA MADEIRA")
    assert result.status == "found"
    assert result.location.municipality == "São João da Madeira"


@needs_db
def test_postal_code(conn):
    result = geocode(conn, "4450-123")
    assert result.status == "found"
    assert result.location.kind == "postal_code"


@needs_db
def test_same_name_in_several_places_is_ambiguous(conn):
    result = geocode(conn, "São Pedro")
    assert result.status == "ambiguous"
    assert len(result.candidates) >= 2


@needs_db
def test_here_uses_the_shared_location():
    """The model writes "here" for "perto de mim" (place is a required argument)."""
    result = geocode(None, "here", shared=(41.15, -8.61))
    assert result.status == "found" and result.location.source == "shared"


@needs_db
def test_shared_location():
    result = geocode(None, None, shared=(41.15, -8.61))   # no DB needed for this path
    assert result.status == "found"
    assert result.location.source == "shared"


@needs_db
def test_no_query_and_no_location():
    assert geocode(None, None).status == "not_found"


@needs_db
def test_place_outside_mainland(conn):
    query = "zz-test Funchal"      # unique key, so the cache never collides with real data
    try:
        http = _fake_nominatim([{"display_name": "Funchal, Madeira", "lat": "32.65",
                                 "lon": "-16.91", "addresstype": "city", "importance": 0.6}])
        assert geocode(conn, query, http=http).status == "out_of_coverage"
    finally:
        conn.execute("DELETE FROM geocode_cache WHERE query_norm = lower(unaccent(%s))", (query,))


@needs_db
def test_nominatim_answer_is_cached(conn):
    query = "zz-test NorteShopping"
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=[{"display_name": "NorteShopping, Matosinhos",
                                          "lat": "41.1813", "lon": "-8.6540",
                                          "addresstype": "shop", "importance": 0.4}])
    try:
        http = httpx.Client(transport=httpx.MockTransport(handler))
        first = geocode(conn, query, http=http)
        second = geocode(conn, query, http=http)
        assert first.status == second.status == "found"
        assert first.location.attribution          # OSM attribution travels with the result
        assert calls["n"] == 1                     # second answer came from geocode_cache
    finally:
        conn.execute("DELETE FROM geocode_cache WHERE query_norm = lower(unaccent(%s))", (query,))