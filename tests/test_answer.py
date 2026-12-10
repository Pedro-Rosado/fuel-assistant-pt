"""Tests for the answer pipeline (ADR-004): evidence, validator, renderer, fallback.
Pure Python: no database, no network, no model."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from agent.answer import Evidence, fallback, memory_text, render, validate
from agent.tools.schemas import (CheapestNearbyResult, GeocodeResult, Location, RankedStation,
                                 StationDetails, FuelPrice, WorthItOption, WorthItResult)

UPDATED = datetime(2026, 12, 7, 23, 5, tzinfo=timezone.utc)      # 23:05 in Lisbon (winter)
HERE = Location(label="NorteShopping", lat=41.18, lon=-8.65, source="nominatim")


def _ranked(sid: int, price: str, rank: int, km: float, name: str, brand: str = "PETROPRIX") -> RankedStation:
    return RankedStation(station_id=sid, fuel_id=2101, price_eur=Decimal(price), dgeg_updated_at=UPDATED,
                         station_name=name, brand=brand, municipality="Matosinhos", lat=41.2, lon=-8.66,
                         rank=rank, distance_km=km, distance_kind="straight_line")


CHEAP = _ranked(111, "1.919", 1, 3.96, "PETROPRIX Matosinhos 2")
NEAR = _ranked(222, "2.081", 2, 0.12, "GALP NORTE SHOPPING", brand="GALP")
NEARBY = CheapestNearbyResult(location=HERE, fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                              radius_km=5, source="dgeg_live", fetched_at=UPDATED, n_stations=2,
                              average_price_eur=Decimal("2.000"), results=[CHEAP, NEAR], nearest=NEAR)


@pytest.fixture()
def ev() -> Evidence:
    evidence = Evidence()
    evidence.add(NEARBY)
    return evidence


# -----------------------------------------------------------------------------
# Validator
# -----------------------------------------------------------------------------
def test_grounded_answer_passes(ev):
    text = "TYPE: answer\nO mais barato é o {station:111}, a {price:111:2101}, a {distance:111}."
    assert validate(text, ev) == []


def test_missing_type_line(ev):
    assert any("TYPE" in e for e in validate("O mais barato é o {station:111}.", ev))


def test_invented_station_is_rejected(ev):
    errors = validate("TYPE: answer\nVai ao {station:999}.", ev)
    assert any("no tool returned" in e for e in errors)


def test_price_for_a_fuel_that_was_not_queried_is_rejected(ev):
    errors = validate("TYPE: answer\n{station:111} a {price:111:3201}.", ev)    # petrol not queried
    assert any("price:111:3201" in e for e in errors)


@pytest.mark.parametrize("typed", ["1,85 €", "1.919€", "4 km", "12 min", "40 litros", "às 23:00", "6,5 l/100"])
def test_facts_typed_by_hand_are_rejected(ev, typed):
    errors = validate(f"TYPE: answer\nO {{station:111}} custa {typed}.", ev)
    assert any("typed by hand" in e for e in errors)


def test_numbers_without_units_are_allowed(ev):
    text = "TYPE: answer\nNa A28 há 2 postos; o {station:111} é o 1.º, a {price:111:2101}."
    assert validate(text, ev) == []


def test_malformed_and_unknown_tags(ev):
    errors = validate("TYPE: answer\n{price:111} {colour:111} {station:abc}", ev)
    assert len(errors) == 3


def test_clarification_needs_a_reason(ev):
    # The tools found a clear answer: asking would be lazy
    errors = validate("TYPE: clarification\nQueres gasóleo ou gasolina?", ev)
    assert any("unambiguous" in e for e in errors)


def test_clarification_is_valid_when_place_is_ambiguous():
    ev = Evidence()
    ev.add(GeocodeResult(status="ambiguous", reason="several_places", query="São Pedro", candidates=[
        Location(label="São Pedro (Tavira)", lat=37.1, lon=-7.6, source="gazetteer"),
        Location(label="São Pedro (Sintra)", lat=38.8, lon=-9.4, source="gazetteer")]))
    assert validate("TYPE: clarification\nQual São Pedro?", ev) == []
    final = render("TYPE: clarification\nQual São Pedro?", ev)
    assert final.options == ["São Pedro (Tavira)", "São Pedro (Sintra)"]   # buttons for the UI


def test_clarification_is_valid_before_any_search():
    # "onde está o gasóleo mais barato?" with no location: asking first is right
    assert validate("TYPE: clarification\nDe onde partes?", Evidence()) == []


def test_refusal_cannot_carry_prices(ev):
    errors = validate("TYPE: refusal\nNão respondo, mas o {station:111} está a {price:111:2101}.", ev)
    assert any("refusal" in e for e in errors)


def test_unavailable_needs_a_failing_tool(ev):
    errors = validate("TYPE: unavailable\nA DGEG não respondeu.", ev)
    assert any("unavailable" in e for e in errors)


def test_answer_with_data_but_no_tags_is_rejected(ev):
    errors = validate("TYPE: answer\nHá postos baratos ali perto, vai ver.", ev)
    assert any("no tags" in e for e in errors)


# -----------------------------------------------------------------------------
# Renderer
# -----------------------------------------------------------------------------
def test_render_prices_names_distances_and_sources(ev):
    final = render("TYPE: answer\nO mais barato é o {station:111}, a {price:111:2101}, a {distance:111}.", ev)
    assert final.type == "answer"
    assert "**PETROPRIX Matosinhos 2**" in final.text
    assert "**1,919 €/l** (DGEG, atualizado 07/12 às 23:05)" in final.text
    assert "4,0 km em linha reta" in final.text
    assert "DGEG" in final.sources[0]
    assert any("OpenStreetMap" in s for s in final.sources)       # location came from Nominatim


def test_brand_is_not_repeated_when_in_the_name(ev):
    final = render("TYPE: answer\n{station:222} a {price:222:2101}", ev)
    assert "**GALP NORTE SHOPPING**" in final.text and "(GALP)" not in final.text


def test_render_worth_it_shows_minutes_not_priced(ev):
    option = WorthItOption(station=CHEAP, price_difference_eur=Decimal("0.162"), savings_eur=Decimal("6.48"),
                           extra_km=10.7, extra_minutes=12, fuel_cost_eur=Decimal("1.33"),
                           net_eur=Decimal("5.15"), worth_it=True)
    ev.add(WorthItResult(status="ok", origin=HERE, reference=NEAR, litres=40, consumption_l_100km=6.5,
                         litres_assumed=True, consumption_assumed=True, options=[option]))
    final = render("TYPE: answer\nNo {station:111} {worth:111}.", ev)
    assert ("poupas **5,15 €** líquidos face ao **GALP NORTE SHOPPING** (o mais perto de NorteShopping), "
            "mais 12 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assumidos)") in final.text
    assert any("openrouteservice" in s for s in final.sources)


def test_worth_it_names_only_the_assumed_values(ev):
    option = WorthItOption(station=CHEAP, price_difference_eur=Decimal("0.162"), savings_eur=Decimal("9.72"),
                           extra_km=10.7, extra_minutes=12, fuel_cost_eur=Decimal("1.33"),
                           net_eur=Decimal("8.39"), worth_it=True)
    ev.add(WorthItResult(status="ok", origin=HERE, reference=NEAR, litres=60, consumption_l_100km=6.5,
                         litres_assumed=False, consumption_assumed=True, options=[option]))
    final = render("TYPE: answer\n{worth:111}", ev)
    assert "contas com 60 l e 6,5 l/100 km (consumo assumido)" in final.text


def test_render_hours_and_services():
    ev = Evidence()
    ev.add(StationDetails(station_id=5, name="BP CIRCUNVALAÇÃO", brand="BP", station_type="Outro", usage="Pública",
                          address="Estrada da Circunvalação, 12033", locality="Porto", postal_code="4200-000",
                          municipality="Porto", district="Porto", lat=41.17, lon=-8.6,
                          opening_hours={"weekdays": "07:00-23:00"}, hours_today="07:00-23:00", open_now=True,
                          services=["WC", "Cafetaria"], payment_methods=["Multibanco"],
                          prices=[FuelPrice(fuel_id=2101, fuel_name="Gasóleo simples", unit="litre",
                                            price_eur=Decimal("1.999"), dgeg_updated_at=UPDATED,
                                            source="database_snapshot")],
                          details_as_of=UPDATED.date()))
    text = "TYPE: answer\nO {station:5} ({address:5}), {hours:5}. Tem {services:5}. Gasóleo a {price:5:2101}."
    assert validate(text, ev) == []
    final = render(text, ev)
    assert "07:00-23:00 (aberto agora)" in final.text
    assert "Tem WC, Cafetaria." in final.text                     # only the list: no "serviços serviços"
    assert any("recolha diária" in s for s in final.sources)      # snapshot price is flagged

    # Hours only: the price note would be noise (no price is shown)
    final = render("TYPE: answer\nO {station:5}: {hours:5}.", ev)
    assert not any("recolha diária" in s for s in final.sources)
    assert "DGEG" in final.sources[0]


# -----------------------------------------------------------------------------
# Fallback
# -----------------------------------------------------------------------------
def test_fallback_lists_the_cheapest_with_real_values(ev):
    final = fallback(ev)
    assert final.used_fallback and final.type == "answer"
    assert "1. **PETROPRIX Matosinhos 2**: **1,919 €/l**" in final.text
    assert "perto de NorteShopping" in final.text


def test_fallback_asks_when_nothing_is_known():
    ev = Evidence()
    ev.add(GeocodeResult(status="not_found", query=None))
    final = fallback(ev)
    assert final.type == "clarification"


# -----------------------------------------------------------------------------
# Conversation memory (ADR-003)
# -----------------------------------------------------------------------------
def test_memory_text_keeps_names_and_drops_facts(ev):
    text = "TYPE: answer\nO mais barato é o {station:111}, a {price:111:2101}, a {distance:111}."
    remembered = memory_text(text, ev)
    assert remembered == "TYPE: answer\nO mais barato é o PETROPRIX Matosinhos 2, a [preço], a [distância]."
    assert "1,919" not in remembered and "{" not in remembered       # no old price, no old id


@pytest.mark.parametrize("placeholder", ["[preço]", "[avaliação de compensação]"])
def test_copied_or_invented_placeholder_is_rejected(ev, placeholder):
    errors = validate(f"TYPE: answer\nO {{station:111}} continua a {placeholder}.", ev)
    assert any("placeholder" in e for e in errors)


def test_answer_without_a_tool_call_this_turn_is_rejected():
    """The step-3 bug: 'Sim, compensa: no Intermarché Arganil ...' with no tool call at all."""
    errors = validate("TYPE: answer\nSim, compensa: no Intermarché Arganil.", Evidence())
    assert any("no tool was called" in e for e in errors)


def test_ambiguous_place_is_kept_with_coordinates():
    ev = Evidence()
    options = [Location(label="São Pedro (Tavira)", lat=37.13, lon=-7.65, source="gazetteer"),
               Location(label="São Pedro (Sintra)", lat=38.79, lon=-9.38, source="gazetteer")]
    ev.add(GeocodeResult(status="ambiguous", reason="several_places", query="São Pedro", candidates=options))
    assert ev.ambiguous == ["São Pedro (Tavira)", "São Pedro (Sintra)"]      # the buttons
    assert ev.pending_place.candidates[0].lat == 37.13                     # what a click resolves to