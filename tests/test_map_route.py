"""The route of an answer on the map, with and without the detour (agent/answer/map.py).

OpenRouteService is faked; no database. The direct line comes from the route result
(cheapest_on_route keeps it); each detour line is one directions call A -> station -> B.
"""

import json
from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from agent import config
from agent.answer import Evidence
from agent.answer.map import MAX_DETOURS, map_route
from agent.tools.schemas import CheapestOnRouteResult, Location, RouteStation

WHEN = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
VIANA = Location(label="Viana do Castelo", lat=41.69, lon=-8.83, source="gazetteer")
FARO = Location(label="Faro", lat=37.02, lon=-7.93, source="gazetteer")
LINE = [(41.69, -8.83), (39.5, -8.6), (37.02, -7.93)]


@pytest.fixture(autouse=True)
def ors_key(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", "test-key")


def _station(sid: int, detour_km: float | None) -> RouteStation:
    return RouteStation(station_id=sid, fuel_id=2101, price_eur=Decimal("1.8") + sid / Decimal(1000),
                        dgeg_updated_at=WHEN, station_name=f"Posto {sid}", brand="GALP", municipality="Leiria",
                        lat=round(39.6 + sid / 100, 2), lon=-8.8, rank=sid, km_from_start=200.0, off_route_km=1.0,
                        detour_km=detour_km, detour_minutes=None if detour_km is None else 5)


def _evidence(*stations: RouteStation, line=LINE) -> Evidence:
    ev = Evidence()
    ev.add(CheapestOnRouteResult(status="ok", origin=VIANA, destination=FARO, fuel_id=2101, unit="litre",
                                 corridor_km=2, route_km=600, results=list(stations), line=list(line)))
    return ev


def _fake_ors(status: int = 200) -> tuple[httpx.Client, list[list]]:
    """Each directions call returns A -> via -> B as a three-point line; the bodies are kept."""
    bodies: list[list] = []

    def handler(request: httpx.Request) -> httpx.Response:
        coordinates = json.loads(request.content)["coordinates"]
        bodies.append(coordinates)
        if status != 200:
            return httpx.Response(status, json={})
        return httpx.Response(200, json={"features": [{"geometry": {"type": "LineString", "coordinates": coordinates},
                                                       "properties": {"summary": {"distance": 1, "duration": 1}}}]})

    return httpx.Client(transport=httpx.MockTransport(handler)), bodies


def test_no_route_no_lines():
    assert map_route("TYPE: answer\nNada.", Evidence()) is None


def test_the_direct_route_and_one_detour_per_cited_station_through_that_station():
    http, bodies = _fake_ors()
    ev = _evidence(_station(1, 7.6), _station(2, 3.0), _station(3, 1.0))

    route = map_route("TYPE: answer\nO {station:2} e o {station:1}.", ev, http=http)

    assert route.line == LINE                                      # the line the route search already had
    assert [d.station_id for d in route.detours] == [2, 1]         # cited only, in citation order
    station_2 = [-8.8, 39.62]
    assert [[-8.83, 41.69], station_2, [-7.93, 37.02]] in bodies     # A -> station 2 -> B, as [lon, lat]
    assert route.detours[0].line == [(41.69, -8.83), (39.62, -8.8), (37.02, -7.93)]


def test_no_detour_line_for_a_station_on_the_road_or_with_an_unknown_detour():
    http, bodies = _fake_ors()
    ev = _evidence(_station(1, 0.1), _station(2, None))
    route = map_route("TYPE: answer\nO {station:1} e o {station:2}.", ev, http=http)
    assert route.line == LINE and route.detours == [] and bodies == []      # no call at all


def test_at_most_max_detours_calls():
    http, bodies = _fake_ors()
    ev = _evidence(*[_station(i, 2.0) for i in range(1, 6)])
    text = "TYPE: answer\n" + " ".join(f"{{station:{i}}}" for i in range(1, 6))
    route = map_route(text, ev, http=http)
    assert len(route.detours) == len(bodies) == MAX_DETOURS


def test_without_model_text_the_cheapest_get_their_detours():
    http, _ = _fake_ors()
    route = map_route(None, _evidence(_station(1, 2.0), _station(2, 2.0)), http=http)
    assert [d.station_id for d in route.detours] == [1, 2]


def test_when_openrouteservice_fails_the_direct_route_is_still_drawn():
    http, _ = _fake_ors(status=429)
    route = map_route("TYPE: answer\nO {station:1}.", _evidence(_station(1, 7.6)), http=http)
    assert route.line == LINE and route.detours == []


def test_a_route_without_a_line_draws_nothing():
    assert map_route("TYPE: answer\nO {station:1}.", _evidence(_station(1, 7.6), line=[])) is None


def test_the_route_drawn_is_the_one_the_answer_talks_about():
    # 2026-12-11: an older route (Viana -> Braganca), added again by check_worth_it, was drawn
    # under an answer about Viana -> Faro
    http, _ = _fake_ors()
    ev = _evidence(_station(1, 7.6))                                  # Viana -> Faro, station 1
    older = [(41.69, -8.83), (41.8, -6.76)]
    ev.add(CheapestOnRouteResult(status="ok", origin=VIANA, destination=VIANA, fuel_id=2101, unit="litre",
                                 corridor_km=2, route_km=250, results=[_station(9, 4.2)], line=older))

    route = map_route("TYPE: answer\nO {station:1}.", ev, http=http)

    assert route.line == LINE and [d.station_id for d in route.detours] == [1]


def test_a_follow_up_about_a_station_of_the_route_keeps_the_route():
    # 2026-12-11: "esta aberta ate a meia-noite?" after a route answer only asked for the
    # station's details, and the route vanished from the map
    http, _ = _fake_ors()
    remembered = _evidence(_station(1, 2.4)).results[0]
    ev = Evidence()                                                   # this turn: no route search
    ev.stations[1] = {"name": "Posto 1", "lat": 39.61, "lon": -8.8}

    route = map_route("TYPE: answer\nO {station:1} fecha mais cedo.", ev, http=http, remembered=remembered)

    assert route.line == LINE and [d.station_id for d in route.detours] == [1]


def test_the_remembered_route_is_not_drawn_for_an_answer_about_other_stations():
    remembered = _evidence(_station(1, 2.4)).results[0]
    assert map_route("TYPE: answer\nO {station:7}.", Evidence(), remembered=remembered) is None
