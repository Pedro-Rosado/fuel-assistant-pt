"""The deterministic fallback for a route (2026-12-11, production): "de 3030-183 até à Maia,
gasóleo simples, com cafetaria, dá-me o top 5" got a list that named neither the fuel nor
the start, and did not say which stations have a cafetaria. No database."""

from datetime import datetime, timezone
from decimal import Decimal

from agent.answer import Evidence
from agent.answer.fallback import asked_services, fallback
from agent.answer.map import map_points
from agent.tools.schemas import CheapestOnRouteResult, Location, RouteStation

WHEN = datetime(2026, 12, 10, 9, 25, tzinfo=timezone.utc)
COIMBRA = Location(label="Coimbra (Coimbra)", lat=40.2, lon=-8.4, source="gazetteer")
MAIA = Location(label="Maia (Porto)", lat=41.23, lon=-8.62, source="gazetteer")


def _station(sid: int, price: str, services: list[str]) -> RouteStation:
    return RouteStation(station_id=sid, fuel_id=2101, price_eur=Decimal(price), dgeg_updated_at=WHEN,
                        station_name=f"Posto {sid}", brand="Outro", municipality="Gondomar", lat=41.1, lon=-8.5,
                        rank=sid, km_from_start=120.0, off_route_km=1.0, detour_km=1.6, detour_minutes=4,
                        services=services)


def _evidence() -> Evidence:
    ev = Evidence()
    ev.add(CheapestOnRouteResult(status="ok", origin=COIMBRA, destination=MAIA, fuel_id=2101,
                                 fuel_name="Gasóleo simples", unit="litre", corridor_km=2, route_km=125,
                                 results=[_station(1, "1.869", ["Cafetaria", "WC"]), _station(2, "1.899", ["WC"])]))
    return ev


def test_the_header_names_the_fuel_the_start_and_the_end():
    text = fallback(_evidence(), "de 3030-183 até à Maia, gasóleo simples").text
    assert "Os postos mais baratos de Gasóleo simples no percurso de Coimbra a Maia (Porto):" in text


def test_each_row_says_whether_it_has_the_service_asked_for():
    text = fallback(_evidence(), "gasoleo simples, com cafetaria. da me o top 5").text
    rows = text.splitlines()
    assert rows[1].endswith(", com Cafetaria") and rows[2].endswith(", sem Cafetaria")


def test_no_service_asked_no_service_written():
    text = fallback(_evidence(), "gasóleo de Coimbra à Maia").text
    assert "Cafetaria" not in text


def test_services_are_matched_as_whole_words_without_accents():
    offered = {"Cafetaria", "WC", "Lavagem", "Restaurante"}
    assert asked_services("Com CAFETARIA e wc", offered) == ["Cafetaria", "WC"]
    assert asked_services("com restaurantes", offered) == ["Restaurante"]    # plural
    assert asked_services("cafe", offered) == []                             # whole word only


def test_the_fallback_list_shows_each_station_price():
    points = map_points(None, _evidence())                             # fallback: no model text
    assert [p.price_eur for p in points] == ["1.869", "1.899"]