"""Map points of an answer (agent/answer/map.py): pure, no database."""

from tests.test_answer_cache import _evidence

from agent.answer.map import map_points


def test_only_cited_stations_in_citation_order_with_their_cited_price():
    ev = _evidence()                                   # stations 1 (1,919 €) and 2 (1,929 €)
    points = map_points("TYPE: answer\nO {station:2} vale {price:2:2101}; o {station:1} também.", ev)
    assert [p.station_id for p in points] == [2, 1]
    assert (points[0].price_eur, points[0].unit) == ("1.929", "litre")
    assert points[1].price_eur is None                 # cited, but not its price


def test_the_fallback_shows_every_station_and_no_coordinates_no_point():
    ev = _evidence()
    assert [p.station_id for p in map_points(None, ev)] == [1, 2]
    ev.stations[2].pop("lat")
    assert [p.station_id for p in map_points("{station:1} {station:2}", ev)] == [1]