"""Choosing between look-alike stations (bug seen in production on 2026-12-11).

"Aníbal Antunes Bandeira" in Coimbra: DGEG has two stations of the same company with
near-identical names in the same municipality. The buttons said "Name (Coimbra)" twice,
and a click went back to the model, which searched the name again, found the same two
and asked again, in a loop. Now:
  1. the labels always tell the options apart (locality or street);
  2. a click is resolved by code, by station id, like a click on a place.

No database: the search and the station card are faked.
"""

from datetime import date

import pytest

import agent.agent_tools as agent_tools
from agent.agent_tools import AgentContext, run_station_info
from agent.answer import Evidence
from agent.conversation import match_choice
from agent.memory import ConversationState, StationOption, record
from agent.tools.schemas import FindStationResult, StationDetails, StationSummary
from agent.tools.text import station_labels


def _station(sid, name, municipality="Coimbra", locality=None, address=None, score=0.8):
    return StationSummary(station_id=sid, name=name, brand=None, address=address, locality=locality,
                          municipality=municipality, district="Coimbra", lat=40.2, lon=-8.4, score=score)


LOUSA = _station(1, "ANIBAL ANTUNES BANDEIRA LDA", municipality="Lousã", locality="Lousã")
TAVEIRO = _station(2, "Aníbal Antunes Bandeira, Lda.", locality="Taveiro", address="EN 341, Taveiro")
CENTRO = _station(3, "Anibal Antunes Bandeira,LDA", locality="Coimbra", address="Rua General Humberto Delgado 12")
AMBIGUOUS = FindStationResult(status="ambiguous", query="Aníbal Antunes Bandeira", candidates=[LOUSA, TAVEIRO, CENTRO])


# -----------------------------------------------------------------------------
# 1. Labels a person can tell apart
# -----------------------------------------------------------------------------
def test_options_in_the_same_town_get_the_locality_or_the_street():
    assert station_labels([LOUSA, TAVEIRO, CENTRO]) == [
        "ANIBAL ANTUNES BANDEIRA LDA (Lousã)",                                # alone in its town: unchanged
        "Aníbal Antunes Bandeira, Lda. (Taveiro, Coimbra)",                   # its locality
        "Anibal Antunes Bandeira,LDA (Rua General Humberto Delgado 12, Coimbra)",   # locality = town: the street
    ]


def test_labels_are_always_unique():
    same = [_station(1, "Galp", address="Rua A"), _station(2, "Galp", address="Rua A")]
    labels = station_labels(same)
    assert len(set(labels)) == 2


def test_a_long_street_is_shortened():
    long = _station(9, "Galp", address="Avenida Doutor Fernando Augusto de Oliveira Martins Pereira 1500, Coimbra")
    other = _station(8, "Galp", locality="Taveiro")
    label = station_labels([long, other])[0]
    assert "…" in label and len(label) < 70


# -----------------------------------------------------------------------------
# 2. The click is resolved by code
# -----------------------------------------------------------------------------
def test_an_ambiguous_station_turn_leaves_station_options():
    ev = Evidence()
    ev.add(AMBIGUOUS)
    state = ConversationState(conversation_id="x")
    record(state, "o Aníbal Antunes Bandeira de Coimbra está aberto?", "TYPE: clarification\nQual?", ev, None)

    assert state.pending.options == []
    assert [o.station.station_id for o in state.pending.stations] == [1, 2, 3]
    assert [o.label for o in state.pending.stations] == ev.ambiguous    # the buttons the user saw


@pytest.mark.parametrize("message, expected_id", [
    ("Aníbal Antunes Bandeira, Lda. (Taveiro, Coimbra)", 2),            # the button
    ("anibal antunes bandeira, lda. (taveiro, coimbra)", 2),            # typed, no accents
    ("3", 3),                                                            # its number
    ("Aníbal Antunes Bandeira, Lda. (Coimbra)", None),                   # an old, ambiguous label: no guess
])
def test_a_click_picks_the_station(message, expected_id):
    ev = Evidence()
    ev.add(AMBIGUOUS)
    state = ConversationState(conversation_id="x")
    record(state, "q", "TYPE: clarification\nQual?", ev, None)

    chosen = match_choice(state.pending, message)
    assert (chosen.station.station_id if isinstance(chosen, StationOption) else chosen) == expected_id


def test_the_chosen_station_is_used_without_searching_again(monkeypatch):
    """The loop of the bug: with a chosen station, get_station_info must not search the name."""
    def no_search(*args, **kwargs):
        raise AssertionError("searched the name again")

    def card(conn, station_id, **kwargs):
        return StationDetails(station_id=station_id, name="Aníbal Antunes Bandeira, Lda.", brand=None,
                              station_type=None, usage=None, address="EN 341, Taveiro", locality="Taveiro",
                              postal_code=None, municipality="Coimbra", district="Coimbra", lat=40.2, lon=-8.4,
                              opening_hours=None, hours_today="07:00-22:00", open_now=True, services=[],
                              payment_methods=[], prices=[], details_as_of=date(2026, 12, 11))

    monkeypatch.setattr(agent_tools, "find_station", no_search)
    monkeypatch.setattr(agent_tools, "station_details", card)
    ctx = AgentContext(conn=None, chosen_station=TAVEIRO)

    reply = run_station_info(ctx, "Aníbal Antunes Bandeira", "Coimbra", None)

    assert reply["status"] == "ok" and reply["station_id"] == 2
    assert 2 in ctx.evidence.stations and ctx.evidence.pending_station is None   # no new question


def test_the_model_is_told_the_distinct_labels(monkeypatch):
    monkeypatch.setattr(agent_tools, "find_station", lambda *a, **k: AMBIGUOUS)
    reply = run_station_info(AgentContext(conn=None), "Aníbal Antunes Bandeira", None, None)
    assert reply["status"] == "ambiguous"
    assert reply["options"] == station_labels([LOUSA, TAVEIRO, CENTRO])