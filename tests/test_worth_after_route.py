"""Four faults of one production conversation (2026-12-11): a route from Viana do Castelo
to Faro, then "compensa ir lá?".

1. check_worth_it compared stations of an OLDER search near Viana do Castelo, not the
   station of the route the user meant ("lá");
2. the worth sentence said "poupas -4,40 €" for stations dearer than the nearest one;
3. "{Worth?}", an invented tag, reached the user;
4. the place was written "Viana do Castelo (Viana do Castelo)".
No database: tool results are built by hand.
"""

from datetime import datetime, timezone
from decimal import Decimal

from agent.agent_tools import AgentContext, run_check_worth_it
from agent.answer import Evidence, render, validate
from agent.memory import ConversationState, record
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, GeocodeResult, Location,
                                 RouteStation, WorthItOption, WorthItResult)
from tests.test_answer import CHEAP, HERE, NEAR, NEARBY

UPDATED = datetime(2026, 12, 7, 10, 5, tzinfo=timezone.utc)
VIANA = Location(label="Viana do Castelo (Viana do Castelo)", lat=41.69, lon=-8.83, source="gazetteer")
FARO = Location(label="Faro", lat=37.02, lon=-7.93, source="gazetteer")
CARDOSOS = RouteStation(station_id=444, fuel_id=2101, price_eur=Decimal("1.809"), dgeg_updated_at=UPDATED,
                        station_name="DIGUIPNEUS, LDA - Cardosos", brand="Outro", municipality="Leiria",
                        lat=39.6, lon=-8.8, rank=1, km_from_start=240.8, off_route_km=2.0, detour_km=7.6,
                        detour_minutes=24)
ROUTE = CheapestOnRouteResult(status="ok", origin=VIANA, destination=FARO, fuel_id=2101,
                              fuel_name="Gasóleo simples", unit="litre", corridor_km=2, source="dgeg_live",
                              fetched_at=UPDATED, route_km=600, n_stations=1, results=[CARDOSOS])


# -----------------------------------------------------------------------------
# 1. After a route, "compensa ir lá?" is about the route
# -----------------------------------------------------------------------------
def test_memory_knows_the_last_search_was_a_route():
    state = ConversationState(conversation_id="x", last_nearby=NEARBY, last_search="nearby")
    ev = Evidence()
    ev.add(ROUTE)
    record(state, "de Viana do Castelo a Faro", "TYPE: answer\n...", ev, state.last_nearby)
    assert state.last_search == "route" and state.last_route == ROUTE

    ev = Evidence()
    ev.add(NEARBY)                                       # then a search near a place again
    record(state, "e perto do NorteShopping?", "TYPE: answer\n...", ev, NEARBY)
    assert state.last_search == "nearby"


def test_worth_it_after_a_route_answers_with_the_route_not_an_old_search():
    ctx = AgentContext(conn=None, last_nearby=NEARBY, last_route=ROUTE)   # the old nearby search is ignored

    reply = run_check_worth_it(ctx, None, None, None)

    assert reply["status"] == "route"
    assert reply["stations"][0]["station_id"] == 444
    assert "{detour:ID}" in reply["next"] and "{price:ID:2101}" in reply["next"]
    assert 444 in ctx.evidence.detours                   # the route's station can be cited this turn
    text = "TYPE: answer\nO {station:444} fica a {price:444:2101}, com um desvio de {detour:444}."
    assert validate(text, ctx.evidence) == []


# -----------------------------------------------------------------------------
# 2 and 4. The worth sentence for a dearer station, and the place written once
# -----------------------------------------------------------------------------
def _dearer() -> Evidence:
    """CHEAP (1,919) compared with a reference that is even cheaper: no saving at all."""
    reference = NEAR.model_copy(update={"price_eur": Decimal("1.800")})
    option = WorthItOption(station=CHEAP, price_difference_eur=Decimal("-0.119"), savings_eur=Decimal("-4.76"),
                           extra_km=3.0, extra_minutes=2, fuel_cost_eur=Decimal("0.35"),
                           net_eur=Decimal("-5.11"), worth_it=False)
    ev = Evidence()
    ev.add(NEARBY)
    ev.add(WorthItResult(status="ok", origin=VIANA, reference=reference, litres=40, consumption_l_100km=6.5,
                         litres_assumed=True, consumption_assumed=True, options=[option]))
    return ev


def test_a_dearer_station_is_called_dearer_not_a_negative_saving():
    text = render("TYPE: answer\n{worth:111}.", _dearer()).text
    assert "mais caro" in text and "não há poupança" in text
    assert "-4,76" not in text and "poupas" not in text


def test_a_town_is_not_written_twice():
    text = render("TYPE: answer\n{worth:111}.", _dearer()).text
    assert "Viana do Castelo (Viana do Castelo)" not in text
    assert "o mais perto de Viana do Castelo)" in text


# -----------------------------------------------------------------------------
# 3. No brace reaches the user
# -----------------------------------------------------------------------------
def test_an_invented_tag_is_rejected():
    ev = Evidence()
    ev.add(NEARBY)
    errors = validate("TYPE: answer\nO {station:111}, a {price:111:2101}. {Worth?}", ev)
    assert any("'{Worth?}' is not a valid tag" in e for e in errors)


def test_a_lone_brace_is_rejected_and_good_tags_pass():
    ev = Evidence()
    ev.add(NEARBY)
    assert validate("TYPE: answer\nO {station:111}, a {price:111:2101}.", ev) == []
    assert validate("TYPE: answer\nO {station:111}, a {price:111:2101} }", ev)


def test_a_new_route_search_replaces_the_remembered_route(monkeypatch):
    # "compensa?" in the same turn as a new route must use THAT route, not one from an earlier turn
    import agent.agent_tools as tools
    older = ROUTE.model_copy(update={"destination": VIANA})
    monkeypatch.setattr(tools, "_resolve", lambda ctx, place: GeocodeResult(status="found", query=place,
                                                                           location=FARO if place == "Faro" else VIANA))
    monkeypatch.setattr(tools, "cheapest_on_route", lambda *args, **kwargs: ROUTE)
    ctx = AgentContext(conn=None, last_route=older)

    tools.run_cheapest_on_route(ctx, "Faro", "Viana do Castelo", "diesel")

    assert ctx.last_route is ROUTE


def test_a_new_nearby_search_forgets_the_remembered_route(monkeypatch):
    import agent.agent_tools as tools
    monkeypatch.setattr(tools, "_resolve", lambda ctx, place: GeocodeResult(status="found", query=place,
                                                                           location=VIANA))
    monkeypatch.setattr(tools, "cheapest_nearby", lambda *args, **kwargs: NEARBY)
    ctx = AgentContext(conn=None, last_route=ROUTE)

    tools.run_cheapest_nearby(ctx, "Viana do Castelo", "diesel", 5)

    assert ctx.last_route is None and ctx.last_nearby is NEARBY
