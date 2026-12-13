"""Presentation rules (agent/answer/style.py, ADR-004 rule 7). Pure Python.

The broken examples are real answers from the evaluation run 2026-12-11_0951, which the
LLM judge passed as clear Portuguese."""

from decimal import Decimal

import pytest

from agent.answer import Evidence, fallback, style_errors, validate
from agent.answer.render import render
from agent.tools.schemas import (CheapestOnRouteResult, Location, RouteStation, WorthItOption,
                                 WorthItResult)
from tests.test_answer import CHEAP, HERE, NEAR, NEARBY, UPDATED


@pytest.fixture()
def ev() -> Evidence:
    evidence = Evidence()
    evidence.add(NEARBY)                    # 111 PETROPRIX Matosinhos 2 (cheapest), 222 GALP NORTE SHOPPING
    return evidence


def _worth(ev: Evidence) -> Evidence:
    option = WorthItOption(station=CHEAP, price_difference_eur=Decimal("0.162"), savings_eur=Decimal("6.48"),
                           extra_km=10.7, extra_minutes=12, fuel_cost_eur=Decimal("1.33"),
                           net_eur=Decimal("5.15"), worth_it=True)
    ev.add(WorthItResult(status="ok", origin=HERE, reference=NEAR, litres=40, consumption_l_100km=6.5,
                         litres_assumed=True, consumption_assumed=True, options=[option]))
    return ev


def test_a_good_answer_has_no_style_errors(ev):
    text = ("TYPE: answer\nAssumi gasóleo simples. O mais barato é o {station:111}, a {price:111:2101}, "
            "a {distance:111}. A seguir vem o {station:222}, a {price:222:2101}.")
    assert validate(text, ev) == [] and style_errors(text, ev) == []


@pytest.mark.parametrize("text", [
    "TYPE: answer\nO mais barato é o {station:111} PETROPRIX Matosinhos 2 | {price:111:2101} | {distance:111}",
    "TYPE: answer\nO mais barato é o {station:111} - PETROPRIX  Matosinhos 2, a {price:111:2101}.",
])
def test_name_typed_after_its_tag_and_pipes_are_rejected(ev, text):
    errors = style_errors(text, ev)
    assert any("typed by hand" in e for e in errors)


def test_pipes_alone_are_rejected(ev):
    errors = style_errors("TYPE: answer\n{station:111} | {price:111:2101}", ev)
    assert errors == ["do not use '|' or tables: write short sentences"]


def test_words_the_tag_already_writes_are_rejected():
    route = RouteStation(station_id=333, fuel_id=2101, price_eur=Decimal("1.889"), dgeg_updated_at=UPDATED,
                         station_name="PLENERGY - OURÉM I", brand="PLENERGY", municipality="Ourém", lat=39.6,
                         lon=-8.6, rank=1, km_from_start=12.0, off_route_km=2.0, detour_km=5.6, detour_minutes=10)
    ev = Evidence()
    ev.add(CheapestOnRouteResult(status="ok", origin=HERE, fuel_id=2101, fuel_name="Gasóleo simples",
                                 destination=Location(label="Lisboa", lat=38.7, lon=-9.1, source="gazetteer"),
                                 unit="litre", corridor_km=5, source="dgeg_live", fetched_at=UPDATED,
                                 route_km=200, n_stations=1, results=[route]))
    errors = style_errors("TYPE: answer\nO {station:333}, a {price:333:2101}, com {detour:333} de desvio.", ev)
    assert any("repeats words" in e and "de desvio" in e for e in errors)
    text = "TYPE: answer\nO {station:333} fica a {distance:333}."                     # "a ao km 12,0"
    assert style_errors(text, ev) == []                                  # merged, not rejected (no retry)
    assert "fica ao km 12,0 do percurso" in render(text, ev).text


def test_worth_is_a_whole_sentence(ev):
    ev = _worth(ev)
    final = render("TYPE: answer\n{worth:111}.", ev)
    assert final.text.startswith("Compensa ir ao **PETROPRIX Matosinhos 2**: poupas **5,15 €** líquidos "
                                 "face ao **GALP NORTE SHOPPING** (o mais perto de NorteShopping)")
    assert style_errors("TYPE: answer\n{worth:111}.", ev) == []
    assert style_errors("TYPE: answer\nO mais barato é o {station:111}. {worth:111}.", ev) == []


@pytest.mark.parametrize("text", [
    "TYPE: answer\nCompensa ir ao {station:111} – o {worth:111}.",          # "– o Compensa ir ao..."
    "TYPE: answer\nO mais barato é o {station:111}. {worth:111} compensa.",  # "... (valores assumidos) compensa."
])
def test_worth_inside_a_sentence_is_rejected(ev, text):
    assert any("whole sentence" in e for e in style_errors(text, _worth(ev)))


def test_lowercase_sentence_start_is_rejected_but_not_inside_tag_values(ev):
    errors = style_errors("TYPE: answer\nO mais barato é o {station:111}, a {distance:111}. poupas muito.", ev)
    assert any("lowercase" in e for e in errors)
    ev.stations[111]["address"] = "Av. da Boavista, 100"                    # "Av. da": a value, not a sentence
    assert style_errors("TYPE: answer\nO {station:111} fica na {address:111}.", ev) == []


def test_the_fallback_reads_well(ev):
    """The deterministic answer must pass the rules it would replace."""
    ev = _worth(ev)
    assert "Compensa ir ao **PETROPRIX Matosinhos 2**" in fallback(ev).text