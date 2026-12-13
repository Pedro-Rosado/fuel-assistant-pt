"""The MCP server (ADR-008, stage 1), called through the SDK's in-memory client.

No network and no database: the tool functions of agent/tools are faked at the module
level the server calls them through, and `Services.connect` yields None.
"""

import asyncio
from contextlib import nullcontext
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from mcp import Client

from agent.tools import cheapest_nearby as nearby_module
from agent.tools import cheapest_on_route as route_module
from agent.tools import erse_search as erse_module
from agent.tools import geocode as geocode_module
from agent.tools import stations as stations_module
from agent.tools import worth_it as worth_module
from agent.tools.schemas import (CheapestOnRouteResult, ErseChunk, ErseSearchResult, FindStationResult, FuelPrice,
                                 GeocodeResult, Location, OpenAt, RouteStation, StationDetails, StationSummary,
                                 WorthItOption, WorthItResult)
from ingestion.config import LOCAL_TZ
from mcp_server.server import Services, build_server
from tests.test_answer import CHEAP, HERE, NEAR, NEARBY

WHEN = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)
FARO = Location(label="Faro", lat=37.02, lon=-7.93, source="gazetteer")
TOOLS = {"find_cheapest_nearby", "find_cheapest_on_route", "check_worth_it", "get_station_info", "search_erse"}


def call(tool: str, arguments: dict, server=None):
    """Call one tool through the in-memory MCP client; returns (structured content, is_error)."""
    async def run():
        async with Client(server or build_server(Services(connect=lambda: nullcontext(None)))) as client:
            return await client.call_tool(tool, arguments)
    result = asyncio.run(run())
    return result.structured_content, result.is_error


@pytest.fixture()
def found(monkeypatch):
    """Every place name is found: NorteShopping."""
    calls = []

    def fake(conn, query, shared=None, http=None):
        calls.append(query)
        return GeocodeResult(status="found", query=query, location=HERE)
    monkeypatch.setattr(geocode_module, "geocode", fake)
    return calls


@pytest.fixture()
def nearby(monkeypatch):
    seen = {}

    def fake(conn, location, fid, **kwargs):
        seen.update(location=location, fid=fid, **kwargs)
        return NEARBY
    monkeypatch.setattr(nearby_module, "cheapest_nearby", fake)
    return seen


# -----------------------------------------------------------------------------
# The catalogue
# -----------------------------------------------------------------------------
def test_five_read_only_tools_with_schemas():
    async def run():
        async with Client(build_server()) as client:
            return (await client.list_tools()).tools
    tools = {t.name: t for t in asyncio.run(run())}
    assert set(tools) == TOOLS
    for t in tools.values():
        assert t.annotations.read_only_hint and t.annotations.idempotent_hint and t.annotations.open_world_hint
        assert not t.annotations.destructive_hint
        assert "attribution" in t.output_schema["properties"]              # the sources travel with the data
    assert "gasolina 95" in tools["find_cheapest_nearby"].input_schema["properties"]["fuel"]["description"]


# -----------------------------------------------------------------------------
# find_cheapest_nearby
# -----------------------------------------------------------------------------
def test_nearby_returns_exact_prices_with_update_time_and_sources(found, nearby):
    data, error = call("find_cheapest_nearby", {"fuel": "gasóleo", "place": "NorteShopping"})

    assert not error and data["status"] == "ok" and nearby["fid"] == 2101
    first = data["stations"][0]
    assert first["name"] == "PETROPRIX Matosinhos 2" and first["station_id"] == CHEAP.station_id
    assert first["price"]["price_eur"] == "1.919" and first["price"]["unit"] == "€/l"   # exact, with its unit
    assert first["price"]["updated_at"].startswith("2026-12-07")
    assert first["distance_kind"] == "straight_line"
    assert "DGEG" in data["attribution"] and "OpenStreetMap" in data["attribution"]      # place from Nominatim


def test_coordinates_need_no_geocoding_and_are_checked(nearby, monkeypatch):
    data, _ = call("find_cheapest_nearby", {"latitude": 41.18, "longitude": -8.65})
    assert data["status"] == "ok" and nearby["location"].lat == 41.18                   # real coverage check, no name

    data, _ = call("find_cheapest_nearby", {"latitude": 38.72, "longitude": -27.2})     # Azores
    assert data["status"] == "out_of_coverage"


def test_an_ambiguous_place_returns_options_with_coordinates(monkeypatch):
    sao_pedro = [Location(label="São Pedro (Tavira)", lat=37.1, lon=-7.6, source="gazetteer"),
                 Location(label="São Pedro (Arganil)", lat=40.2, lon=-8.0, source="gazetteer")]
    monkeypatch.setattr(geocode_module, "geocode", lambda *a, **k: GeocodeResult(
        status="ambiguous", query="São Pedro", reason="several_places", candidates=sao_pedro))
    data, _ = call("find_cheapest_nearby", {"place": "São Pedro"})
    assert data["status"] == "ambiguous"
    assert data["options"][1] == {"name": "São Pedro (Arganil)", "latitude": 40.2, "longitude": -8.0}


@pytest.mark.parametrize("fuel, status", [("gasóleo agrícola", "not_allowed"), ("querosene", "unknown_fuel")])
def test_off_road_and_unknown_fuels_are_refused(fuel, status):
    data, _ = call("find_cheapest_nearby", {"fuel": fuel, "place": "Porto"})
    assert data["status"] == status and data["message"]


def test_a_failing_source_is_a_status_not_a_crash(found, monkeypatch):
    def broken(*a, **k):
        raise RuntimeError("DGEG down")
    monkeypatch.setattr(nearby_module, "cheapest_nearby", broken)
    data, error = call("find_cheapest_nearby", {"place": "Porto"})
    assert not error and data["status"] == "unavailable"


# -----------------------------------------------------------------------------
# find_cheapest_on_route
# -----------------------------------------------------------------------------
def test_route_has_detours_and_services_but_no_map_line(found, monkeypatch):
    station = RouteStation(**CHEAP.model_dump(exclude={"rank", "distance_km", "distance_kind"}), rank=1,
                           km_from_start=240.8, off_route_km=2.0, detour_km=7.6, detour_minutes=24,
                           services=["Cafetaria"])
    monkeypatch.setattr(route_module, "cheapest_on_route", lambda *a, **k: CheapestOnRouteResult(
        status="ok", origin=HERE, destination=FARO, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
        corridor_km=2, route_km=600, route_minutes=360, source="dgeg_live", results=[station],
        line=[(41.0, -8.0)] * 900))
    data, _ = call("find_cheapest_on_route", {"origin": "Viana do Castelo", "destination": "Faro"})
    first = data["stations"][0]
    assert (first["detour_km"], first["detour_minutes"], first["services"]) == (7.6, 24, ["Cafetaria"])
    assert "line" not in data and "openrouteservice" in data["attribution"]


# -----------------------------------------------------------------------------
# check_worth_it: self-contained
# -----------------------------------------------------------------------------
def test_worth_it_runs_its_own_search_and_compares(found, nearby, monkeypatch):
    seen = {}

    def fake(origin, reference, candidates, litres=None, consumption_l_100km=None, http=None):
        seen.update(reference=reference, candidates=candidates, litres=litres)
        option = WorthItOption(station=CHEAP, price_difference_eur=Decimal("0.162"), savings_eur=Decimal("6.48"),
                               extra_km=7.8, extra_minutes=6, fuel_cost_eur=Decimal("0.97"),
                               net_eur=Decimal("5.51"), worth_it=True)
        return WorthItResult(status="ok", origin=origin, reference=reference, litres=40, consumption_l_100km=6.5,
                             litres_assumed=True, consumption_assumed=True, options=[option])
    monkeypatch.setattr(worth_module, "worth_it", fake)

    data, _ = call("check_worth_it", {"place": "NorteShopping", "station_ids": [CHEAP.station_id]})

    assert seen["reference"] == NEAR and [c.station_id for c in seen["candidates"]] == [CHEAP.station_id]
    assert data["nearest"]["station_id"] == NEAR.station_id and data["litres_assumed"]
    assert data["comparisons"][0]["net_saving_eur"] == "5.51" and data["comparisons"][0]["worth_it"]


def test_worth_it_rejects_ids_from_elsewhere(found, nearby):
    data, _ = call("check_worth_it", {"place": "NorteShopping", "station_ids": [12345]})
    assert data["status"] == "not_found" and str(CHEAP.station_id) in data["message"]


# -----------------------------------------------------------------------------
# get_station_info
# -----------------------------------------------------------------------------
def _card(open_at=None) -> StationDetails:
    return StationDetails(station_id=5, name="PRIO Póvoa do Varzim", brand="PRIO", station_type="Outro",
                          usage="Pública", address="Rua A", locality="Póvoa de Varzim", postal_code="4490-000",
                          municipality="Póvoa de Varzim", district="Porto", lat=41.38, lon=-8.76,
                          opening_hours={"weekdays": "07:00-23:00"}, hours_today="07:00-23:00", open_now=True,
                          open_at=open_at, services=["Cafetaria"], payment_methods=["Multibanco"],
                          prices=[FuelPrice(fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                            price_eur=Decimal("1.859"), dgeg_updated_at=WHEN,
                                            source="database_snapshot")],
                          details_as_of=date(2026, 12, 11))


def test_station_choices_then_the_card_by_id_with_open_at(monkeypatch):
    twins = [StationSummary(station_id=i, name="Aníbal Antunes Bandeira, Lda.", brand="GALP", address=None,
                            locality=loc, municipality="Coimbra", district="Coimbra", lat=40.2, lon=-8.4, score=1.0)
             for i, loc in ((1, "Taveiro"), (2, "Eiras"))]
    monkeypatch.setattr(stations_module, "find_station",
                        lambda *a, **k: FindStationResult(status="ambiguous", query="x", candidates=twins))
    data, _ = call("get_station_info", {"name": "Galp Aníbal Antunes Bandeira"})
    assert data["status"] == "ambiguous" and data["options"][1]["station_id"] == 2
    assert data["options"][0]["name"] == "Aníbal Antunes Bandeira, Lda. (GALP)"

    seen = {}

    def details(conn, sid, **kwargs):
        seen.update(sid=sid, **kwargs)
        return _card(OpenAt(time="24:00", day="hoje", hours="07:00-23:00", state="closed"))
    monkeypatch.setattr(stations_module, "station_details", details)
    data, _ = call("get_station_info", {"station_id": 5, "at_time": "24:00"})

    assert seen["sid"] == 5 and seen["question"] == "às 24:00"           # read by the chat's own parser
    assert data["station"]["open_at"]["state"] == "closed"
    assert data["station"]["prices"][0] == {"fuel": "Gasóleo simples", "price_eur": "1.859", "unit": "€/l",
                                            "updated_at": "2026-12-11T09:00:00Z", "read": "daily_snapshot"}


def test_a_bad_time_is_refused_by_the_schema():
    _, error = call("get_station_info", {"station_id": 5, "at_time": "meia-noite"})
    assert error


# -----------------------------------------------------------------------------
# search_erse
# -----------------------------------------------------------------------------
def test_erse_passages_carry_title_date_and_link(monkeypatch):
    chunk = ErseChunk(chunk_id=140, kind="explainer", title="ERSE, Como se forma o preço", url="https://erse.pt/x",
                      published_on=date(2026, 3, 1), heading="Preço", text="Mudam as cotações e o câmbio.", score=0.03)
    monkeypatch.setattr(erse_module, "search_erse", lambda *a, **k: ErseSearchResult(
        status="ok", query="q", chunks=[chunk]))
    data, _ = call("search_erse", {"question": "porque é que o preço muda?"})
    assert data["passages"][0]["url"] == "https://erse.pt/x" and "ERSE" in data["attribution"]
