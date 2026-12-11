"""Tests for the model-facing tools: what the MODEL gets back, and what goes into
the Evidence for the validator. DGEG and OpenRouteService are faked; places and
stations come from the database (Neon dev branch or local)."""

import json
import os

import httpx
import psycopg
import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from agent import config as agent_config
from agent.agent_tools import (AGENT_TOOLS, FUELS, AgentContext, _resolve, _said, _station_query, fuel_id,
                               run_check_worth_it, run_cheapest_nearby, run_station_info)
from agent.tools import live_prices as lp
from agent.tools.schemas import Location
from ingestion import config as ingestion_config
from ingestion.dgeg_client import DgegClient

needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")


# -----------------------------------------------------------------------------
# What the model sees (no database needed)
# -----------------------------------------------------------------------------
def test_runtime_context_is_hidden_from_the_model():
    for t in AGENT_TOOLS:
        params = convert_to_openai_tool(t)["function"]["parameters"]["properties"]
        assert "runtime" not in params


def test_arguments_carry_their_descriptions():
    params = convert_to_openai_tool(AGENT_TOOLS[0])["function"]["parameters"]["properties"]
    assert "gasolina 95" in params["fuel"]["description"]
    assert "enum" not in params["fuel"]                         # free text: no 12-name list in every call


@pytest.mark.parametrize("written, expected", [
    ("gasóleo", 2101), ("Diesel", 2101), ("gasoleo_simples", 2101), (None, 2101),   # default
    ("gasóleo aditivado", 2105), ("gasolina", 3201), ("gasolina 95 simples", 3201),
    ("98", 3400), ("GPL", 1120),
    ("gasóleo agrícola", None), ("gasóleo de aquecimento", None),                   # never for a car
    ("querosene", None),
])
def test_fuel_written_as_people_write_it(written, expected):
    assert fuel_id(written) == expected


def test_place_and_origin_are_required():
    """Models skip optional arguments; required ones are enforced by tool calling itself."""
    nearby, route = (convert_to_openai_tool(t)["function"]["parameters"] for t in AGENT_TOOLS[:2])
    assert list(nearby["properties"])[0] == "place"
    assert "place" in nearby["required"]
    assert {"destination", "origin"} <= set(route["required"])
    assert '"here"' in nearby["properties"]["place"]["description"]


def test_off_road_fuels_cannot_be_requested():
    assert 2150 not in FUELS.values()     # coloured (agricultural) diesel
    assert 2155 not in FUELS.values()     # heating diesel


@pytest.mark.parametrize("value, question, expected", [
    (50, "compensa ir lá?", None),                       # invented by the model -> default
    (60, "compensa ir lá? vou meter 60 litros", 60),     # the user said it
    (5.8, "o meu carro gasta 5,8 aos 100", 5.8),         # Portuguese decimal comma
    (None, "compensa?", None),
])
def test_only_numbers_the_user_wrote_are_used(value, question, expected):
    assert _said(value, question) == expected


@pytest.mark.parametrize("name, place, query", [
    ("Intermarché", "Arganil", "Intermarché Arganil"),               # station-02: the model split it
    ("Alves Bandeira", "Leça da Palmeira", "Alves Bandeira Leça da Palmeira"),
    ("Intermarché Arganil", "Arganil", "Intermarché Arganil"),       # already there: not repeated
    ("BP Circunvalação", None, "BP Circunvalação"),
])
def test_the_place_joins_the_station_search(name, place, query):
    assert _station_query(name, place) == query


ARGANIL = Location(label="São Pedro (Arganil)", lat=40.21, lon=-8.05, source="gazetteer")


@pytest.mark.parametrize("place", ["São Pedro (Arganil)", "São Pedro, Arganil", "São Pedro", "perto de São Pedro"])
def test_known_place_is_reused_without_asking_again(place):
    ctx = AgentContext(conn=None, known_places=[ARGANIL])       # conn=None: no geocoding may happen
    result = _resolve(ctx, place)
    assert result.status == "found" and result.location == ARGANIL
    assert ctx.evidence.results == [result]                     # still recorded as evidence


# -----------------------------------------------------------------------------
# Behaviour (database + fakes)
# -----------------------------------------------------------------------------
def _fake_dgeg(conn) -> DgegClient:
    """Answers with 3 real stations near Matosinhos, at made-up prices."""
    rows = conn.execute(
        """
        SELECT station_id, name, municipality, ST_Y(geom::geometry), ST_X(geom::geometry)
        FROM station
        WHERE is_current AND municipality = 'Matosinhos' AND geom IS NOT NULL
        ORDER BY station_id
        LIMIT 3
        """
    ).fetchall()

    def handler(request: httpx.Request) -> httpx.Response:
        payload = [{"Id": sid, "Nome": name, "Municipio": mun, "Preco": f"{1.9 + i / 50:.3f}".replace(".", ",") + " €",
                    "DataAtualizacao": "2026-12-09 08:30", "Latitude": lat, "Longitude": lon, "Quantidade": 3}
                   for i, (sid, name, mun, lat, lon) in enumerate(rows)]
        return httpx.Response(200, json={"status": True, "resultado": payload})

    return DgegClient(httpx.MockTransport(handler))


def _fake_ors() -> httpx.Client:
    """Every station is 1 km / 2 min further than the reference."""
    def handler(request: httpx.Request) -> httpx.Response:
        n = len(json.loads(request.content)["destinations"])
        return httpx.Response(200, json={"distances": [[1.0] + [2.0] * (n - 1)],
                                         "durations": [[120.0] + [240.0] * (n - 1)]})
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def ctx(monkeypatch):
    monkeypatch.setattr(ingestion_config, "REQUEST_PAUSE_S", 0)
    monkeypatch.setattr(agent_config, "ORS_API_KEY", "test-key")
    lp.clear_cache()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        yield AgentContext(conn=conn, dgeg=_fake_dgeg(conn), http=_fake_ors())
    lp.clear_cache()


@needs_db
def test_nearby_returns_compact_ids_and_fills_evidence(ctx):
    reply = run_cheapest_nearby(ctx, "Matosinhos", "gasoleo_simples", 10)
    assert reply["status"] == "ok"
    assert reply["fuel_id"] == 2101
    assert reply["sorted_by"] == "price"
    first = reply["stations"][0]
    assert set(first) == {"station_id", "name", "price_eur", "distance_km"}     # compact
    # The validator can now accept tags about these stations
    assert first["station_id"] in ctx.evidence.stations
    assert (first["station_id"], 2101) in ctx.evidence.prices
    assert ctx.last_nearby is not None


def test_off_road_fuel_is_refused_before_any_search():
    reply = run_cheapest_nearby(AgentContext(conn=None), "Braga", "gasóleo agrícola", 5)   # no DB touched
    assert reply["status"] == "not_allowed" and "refusal" in reply["next"]


@needs_db
def test_ambiguous_place_tells_the_model_to_ask(ctx):
    reply = run_cheapest_nearby(ctx, "São Pedro", "gasoleo_simples", 5)
    assert reply["status"] == "ambiguous"
    assert len(reply["options"]) >= 2
    assert "clarification" in reply["next"]


@needs_db
def test_near_me_without_location_asks_for_it(ctx):
    reply = run_cheapest_nearby(ctx, None, "gasoleo_simples", 5)
    assert reply["status"] == "no_place"
    assert "call this tool again with place" in reply["next"]   # the model can fix its own call
    assert ctx.evidence.missing_input


@needs_db
def test_worth_it_requires_a_search_first(ctx):
    assert run_check_worth_it(ctx, None, None, None)["status"] == "error"


@needs_db
def test_worth_it_after_search(ctx):
    run_cheapest_nearby(ctx, "Matosinhos", "gasoleo_simples", 10)
    ctx.question = "compensa? vou meter 60 litros"
    reply = run_check_worth_it(ctx, None, 60, 7.5)          # 60 was said, 7.5 was invented
    assert reply["status"] == "ok"
    assert reply["litres"] == 60 and not reply["litres_assumed"]
    assert reply["consumption_l_100km"] == 6.5 and reply["consumption_assumed"]
    assert all("extra_minutes" in o for o in reply["options"])


@needs_db
def test_worth_it_with_invented_ids_says_which_exist(ctx):
    run_cheapest_nearby(ctx, "Matosinhos", "gasoleo_simples", 10)
    reply = run_check_worth_it(ctx, [12345, 67890], None, None)
    assert reply["status"] == "error"
    assert str(ctx.last_nearby.results[0].station_id) in reply["next"]


@needs_db
def test_station_info_card(ctx):
    reply = run_station_info(ctx, "bp circunvalação", None, None)
    assert reply["status"] == "ok"
    assert reply["station_id"] in ctx.evidence.hours          # {hours:ID} becomes valid
    assert reply["has_address"] is True                        # station-03: the model must know it can use {address}


@needs_db
def test_station_named_and_placed_separately_is_found(ctx):
    """station-02 in the first full run: name="Intermarché", place="Arganil" was ambiguous."""
    reply = run_station_info(ctx, "Intermarché", "Arganil", None)
    assert reply["status"] == "ok"
    assert "arganil" in reply["name"].lower()


@needs_db
def test_unexpected_errors_become_unavailable(ctx, monkeypatch):
    import agent.agent_tools as tools

    def boom(*args, **kwargs):
        raise RuntimeError("database down")
    monkeypatch.setattr(tools, "cheapest_nearby", boom)
    reply = run_cheapest_nearby(ctx, "Matosinhos", "gasoleo_simples", 5)
    assert reply["status"] == "unavailable"
    assert ctx.evidence.unavailable                           # TYPE: unavailable becomes valid


# -----------------------------------------------------------------------------
# "Os postos mais perto": nearest first (no database: search and geocoding faked)
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("asked, used", [("distance", "distance"), ("price", "price"), ("nearest", "price")])
def test_sort_by_reaches_the_search_and_the_model_is_told(monkeypatch, asked, used):
    import agent.agent_tools as agent_tools
    from datetime import datetime, timezone
    from agent.tools.schemas import CheapestNearbyResult, GeocodeResult

    place = Location(label="CoimbraShopping", lat=40.21, lon=-8.41, source="nominatim")
    seen = {}

    def fake_search(conn, location, fid, radius_km, client, order):
        seen["order"] = order
        return CheapestNearbyResult(location=location, fuel_id=fid, fuel_name="Diesel", unit="litre",
                                    radius_km=radius_km, source="dgeg_live", order=order,
                                    fetched_at=datetime(2026, 12, 11, tzinfo=timezone.utc), n_stations=0,
                                    average_price_eur=None, results=[], nearest=None)

    monkeypatch.setattr(agent_tools, "_resolve", lambda ctx, p: GeocodeResult(status="found", query=p, location=place))
    monkeypatch.setattr(agent_tools, "cheapest_nearby", fake_search)
    run_cheapest_nearby(AgentContext(conn=None), "CoimbraShopping", "diesel", 5, asked)
    assert seen["order"] == used                       # an unknown value falls back to price


def test_the_sort_by_argument_is_offered_to_the_model():
    params = convert_to_openai_tool(AGENT_TOOLS[0])["function"]["parameters"]["properties"]
    assert params["sort_by"]["enum"] == ["price", "distance"]
    assert params["sort_by"]["default"] == "price"
