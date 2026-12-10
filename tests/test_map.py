"""Map points of an answer (agent/answer/map.py): pure, no database."""

from datetime import datetime, timezone
from decimal import Decimal

from agent.answer import Evidence
from agent.answer.map import map_points
from agent.tools.schemas import CheapestNearbyResult, Location, RankedStation

WHEN = datetime(2026, 12, 10, 8, 30, tzinfo=timezone.utc)
MATOSINHOS = Location(label="Matosinhos (Porto)", lat=41.18, lon=-8.69, source="gazetteer")


def _station(sid: int, price: str, rank: int) -> RankedStation:
    return RankedStation(station_id=sid, fuel_id=2101, price_eur=Decimal(price), dgeg_updated_at=WHEN,
                         station_name=f"Posto {sid}", brand="GALP", municipality="Matosinhos",
                         lat=41.18 + sid / 100, lon=-8.69, rank=rank, distance_km=1.2 * rank,
                         distance_kind="straight_line")


def _evidence() -> Evidence:
    """Two stations near Matosinhos: 1 at 1,919 € and 2 at 1,929 €, both with coordinates."""
    ev = Evidence()
    ev.add(CheapestNearbyResult(location=MATOSINHOS, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                radius_km=5, source="dgeg_live", fetched_at=WHEN, n_stations=2,
                                average_price_eur=Decimal("1.924"),
                                results=[_station(1, "1.919", 1), _station(2, "1.929", 2)],
                                nearest=_station(1, "1.919", 1)))
    return ev


def test_the_evidence_keeps_the_coordinates():
    ev = _evidence()
    assert (ev.stations[2]["lat"], ev.stations[2]["lon"]) == (41.2, -8.69)


def test_only_cited_stations_in_citation_order_each_with_its_own_price():
    # one price tag for two stations ("ao mesmo preço"): each point gets its own price, same fuel
    points = map_points("TYPE: answer\nO {station:2} vale {price:2:2101}; o {station:1} também.", _evidence())
    assert [p.station_id for p in points] == [2, 1]
    assert (points[0].price_eur, points[0].unit) == ("1.929", "litre")
    assert points[1].price_eur == "1.919"


def test_no_price_on_the_map_when_the_text_cites_none():
    points = map_points("TYPE: answer\nO {station:1} fica a {distance:1}.", _evidence())
    assert points[0].price_eur is None                 # the text talks about distance, not price


def test_station_names_lose_double_spaces():
    ev = _evidence()
    ev.add(CheapestNearbyResult(location=MATOSINHOS, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                radius_km=5, source="dgeg_live", fetched_at=WHEN, n_stations=1,
                                average_price_eur=Decimal("1.919"),
                                results=[_station(3, "1.919", 1).model_copy(
                                    update={"station_name": "PLENERGY -  MATOSINHOS I"})],   # as DGEG has it
                                nearest=None))
    assert ev.stations[3]["name"] == "PLENERGY - MATOSINHOS I"


def test_the_fallback_shows_every_station_and_no_coordinates_no_point():
    ev = _evidence()
    assert [p.station_id for p in map_points(None, ev)] == [1, 2]
    ev.stations[2].pop("lat")
    assert [p.station_id for p in map_points("{station:1} {station:2}", ev)] == [1]