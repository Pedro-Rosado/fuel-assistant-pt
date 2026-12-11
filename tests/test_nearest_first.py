"""'A bomba mais perto' (production, 2026-12-11): the user's words decide the order, and
a station is shown with its brand everywhere, not only in the text.

"da-me a bomba mais perto do CoimbraShopping" was answered with the cheapest station
(Auchan, 0,9 km) instead of the nearest (a Galp at 0,1 km): the model left sort_by out.
That Galp is called "Anibal Antunes Bandeira,LDA" in DGEG, so the list and the map,
which showed the name only, did not look like the station the user knows.
No database needed.
"""

import pytest

from agent.agent_tools import _order
from agent.answer import Evidence
from agent.answer.map import map_points
from agent.tools.schemas import FindStationResult, StationSummary


@pytest.mark.parametrize("question, model_sort_by, expected", [
    ("da-me a bomba mais perto do coimbrashopping", None, "distance"),     # the bug: model left it out
    ("quais são as bombas mais próximas do NorteShopping?", "price", "distance"),   # the words win
    ("qual a bomba mais chegada a mim", None, "distance"),
    ("gasóleo mais barato perto de mim", "distance", "price"),             # "perto de mim" is a place
    ("o posto mais perto e mais barato", "distance", "distance"),          # both: the model decides
    ("o posto mais perto e mais barato", None, "price"),
    ("gasóleo em Braga", None, "price"),                                   # neither: the default
    ("gasóleo em Braga", "distance", "distance"),
])
def test_the_users_words_decide_the_order(question, model_sort_by, expected):
    assert _order(model_sort_by, question) == expected


def test_the_map_shows_the_brand_when_the_name_lacks_it():
    galp = StationSummary(station_id=93364, name="Anibal Antunes Bandeira,LDA", brand="GALP", address=None,
                          locality="Coimbra", municipality="Coimbra", district="Coimbra",
                          lat=40.194, lon=-8.408, score=1.0)
    auchan = StationSummary(station_id=73601, name="AUCHAN Coimbra", brand="AUCHAN", address=None,
                            locality="Coimbra", municipality="Coimbra", district="Coimbra",
                            lat=40.19, lon=-8.41, score=1.0)
    ev = Evidence()
    ev.add(FindStationResult(status="found", query="q", station=galp))
    ev.add(FindStationResult(status="found", query="q", station=auchan))

    names = [p.name for p in map_points("TYPE: answer\n{station:93364} e {station:73601}.", ev)]

    assert names == ["Anibal Antunes Bandeira,LDA (GALP)",     # the Galp people know
                     "AUCHAN Coimbra"]                         # brand already in the name: unchanged