"""The tools the MODEL sees (ADR-002 tools, wrapped for the agent).

Three design rules, because these signatures and docstrings ARE part of the prompt:

1. Few, coarse tools. Each tool does a whole job (e.g. resolve the place AND find
   the cheapest stations), so a question needs fewer model calls -> less quota.
2. Simple arguments. The model passes words and ids ("NorteShopping",
   "gasoleo_simples", 65231), never coordinates or objects. Anything complex stays
   on the server, in the per-request AgentContext. Places are REQUIRED arguments
   ("here" for the user's own location): models skip optional arguments.
3. Compact results. The model gets only what it needs to write tags (ids, names,
   prices, distances) plus a `status` that tells it what to do next. The full,
   typed result goes to the Evidence, where the validator and renderer read it.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
import psycopg
from langchain.tools import ToolRuntime, tool

from agent.answer import Evidence
from agent.tools.cheapest_nearby import cheapest_nearby
from agent.tools.cheapest_on_route import cheapest_on_route
from agent.tools.geocode import geocode
from agent.tools.schemas import CheapestNearbyResult, GeocodeResult, Location
from agent.tools.stations import find_station, station_details
from agent.tools.text import clean_place, fold, is_here, place_key
from agent.tools.worth_it import worth_it
from ingestion.dgeg_client import DgegClient

log = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Fuels the model may ask for. Coloured diesel (agricultural, illegal in private
# cars) and heating diesel are deliberately absent.
# -----------------------------------------------------------------------------
FUELS: dict[str, int] = {
    "gasoleo_simples": 2101,
    "gasoleo_especial": 2105,
    "biodiesel_b15": 2115,
    "gasolina_95": 3201,
    "gasolina_95_especial": 3205,
    "gasolina_98": 3400,
    "gasolina_98_especial": 3405,
    "gasolina_mistura_2_tempos": 3210,
    "gpl": 1120,
    "gnc_m3": 1141,
    "gnc_kg": 1143,
    "gnl_kg": 1142,
}
FuelName = Literal[
    "gasoleo_simples", "gasoleo_especial", "biodiesel_b15", "gasolina_95", "gasolina_95_especial",
    "gasolina_98", "gasolina_98_especial", "gasolina_mistura_2_tempos", "gpl", "gnc_m3", "gnc_kg", "gnl_kg",
]


@dataclass
class AgentContext:
    """Everything a tool needs that the model must not see or invent.
    One per request; tools read and update it through `runtime.context`."""

    conn: psycopg.Connection
    question: str = ""                                   # the user's message: checks what the model claims they said
    evidence: Evidence = field(default_factory=Evidence)
    shared_location: tuple[float, float] | None = None   # (lat, lon) from the browser / Telegram
    last_nearby: CheapestNearbyResult | None = None      # what check_worth_it compares against
    known_places: list[Location] = field(default_factory=list)   # the user's click, then places of this conversation
    dgeg: DgegClient | None = None                       # injectable clients (tests)
    http: httpx.Client | None = None


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _known(ctx: AgentContext, place: str | None) -> Location | None:
    """A place this conversation already resolved: never ask "qual deles?" twice.

    Matches the label as the app wrote it ("São Pedro (Arganil)"), as the model
    rewrites it ("São Pedro, Arganil"), or just its first words ("São Pedro").
    """
    if is_here(place):
        return None
    key = place_key(clean_place(place))
    return next((loc for loc in ctx.known_places
                 if place_key(loc.label) == key or place_key(loc.label).startswith(key + " ")), None)


def _resolve(ctx: AgentContext, place: str | None) -> GeocodeResult:
    known = _known(ctx, place)
    if known is not None:
        result = GeocodeResult(status="found", query=place, location=known)
    else:
        result = geocode(ctx.conn, place, shared=ctx.shared_location, http=ctx.http)
    ctx.evidence.add(result)
    return result


def _not_found_reply(result: GeocodeResult, what: str = "place") -> dict[str, Any]:
    """Tell the model exactly what to do when a place is not resolved."""
    if result.status == "ambiguous":
        return {"status": "ambiguous", "what": what,
                "options": [c.label for c in result.candidates],
                "next": "Reply with TYPE: clarification and ask which one; the app shows the options."}
    if result.status == "out_of_coverage":
        return {"status": "out_of_coverage", "what": what,
                "next": "Reply with TYPE: unavailable: DGEG only covers mainland Portugal."}
    if result.query is None:   # called with no place (or "here") and no shared location
        return {"status": "no_place", "what": what,
                "next": (f"You called without {what}. If the user's message names a place, call this tool "
                         f"again with {what} set to that name. Only if it names none, reply with "
                         "TYPE: clarification and ask where (town, postal code or share the location).")}
    return {"status": "not_found", "what": what,
            "next": "Reply with TYPE: clarification and ask for a town, postal code or the shared location."}


_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _said(value: float | None, text: str) -> float | None:
    """`value` only if the user actually wrote that number; otherwise None (the default is used).

    "only if the user said it" is an instruction a model can ignore (it invented 50 litres):
    here it is checked against the user's own words.
    """
    if value is None:
        return None
    written = {float(n.replace(",", ".")) for n in _NUMBER.findall(text)}
    return value if any(abs(value - n) < 1e-9 for n in written) else None


def _safe(fn):
    """Turn unexpected errors into a status the model can act on, instead of a crash."""
    def wrapper(ctx: AgentContext, *args, **kwargs) -> dict[str, Any]:
        try:
            return fn(ctx, *args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - the agent must always get an answer
            log.exception("Tool %s failed", fn.__name__)
            ctx.evidence.unavailable.append(f"{fn.__name__}: {type(exc).__name__}")
            return {"status": "unavailable", "next": "Reply with TYPE: unavailable; suggest trying again later."}
    wrapper.__name__ = fn.__name__
    return wrapper


# -----------------------------------------------------------------------------
# Plain functions (tested directly) ...
# -----------------------------------------------------------------------------
@_safe
def run_cheapest_nearby(ctx: AgentContext, place: str | None, fuel: str, radius_km: float) -> dict[str, Any]:
    located = _resolve(ctx, place)
    if located.status != "found":
        return _not_found_reply(located)
    fuel_id = FUELS[fuel]
    result = cheapest_nearby(ctx.conn, located.location, fuel_id, radius_km=radius_km, client=ctx.dgeg)
    ctx.evidence.add(result)
    ctx.last_nearby = result
    if not result.results:
        return {"status": "no_stations", "place": located.location.label, "radius_km": result.radius_km,
                "next": "Say none were found and offer a larger radius (call again with radius_km up to 50)."}
    return {
        "status": "ok", "place": located.location.label, "fuel_id": fuel_id, "fuel": result.fuel_name,
        "radius_km": result.radius_km, "stations_in_radius": result.n_stations,
        "cheapest": [{"station_id": s.station_id, "name": s.station_name, "price_eur": str(s.price_eur),
                      "distance_km": s.distance_km} for s in result.results],
        "nearest_station_id": result.nearest.station_id if result.nearest else None,
    }


@_safe
def run_cheapest_on_route(ctx: AgentContext, destination: str, origin: str | None, fuel: str) -> dict[str, Any]:
    start = _resolve(ctx, origin)
    if start.status != "found":
        return _not_found_reply(start, "origin")
    end = _resolve(ctx, destination)
    if end.status != "found":
        return _not_found_reply(end, "destination")
    fuel_id = FUELS[fuel]
    result = cheapest_on_route(ctx.conn, start.location, end.location, fuel_id, client=ctx.dgeg, http=ctx.http)
    ctx.evidence.add(result)
    if result.status == "unavailable":
        return {"status": "unavailable", "next": "Reply with TYPE: unavailable: the route could not be computed."}
    return {
        "status": "ok" if result.results else "no_stations",
        "origin": start.location.label, "destination": end.location.label, "fuel_id": fuel_id,
        "route_km": result.route_km, "route_minutes": result.route_minutes,
        "cheapest": [{"station_id": s.station_id, "name": s.station_name, "price_eur": str(s.price_eur),
                      "km_from_start": s.km_from_start, "detour_minutes": s.detour_minutes,
                      "services": s.services} for s in result.results],
    }


@_safe
def run_check_worth_it(ctx: AgentContext, station_ids: list[int] | None, litres: float | None,
                       consumption_l_100km: float | None) -> dict[str, Any]:
    nearby = ctx.last_nearby
    if nearby is None or nearby.nearest is None:
        return {"status": "error", "next": "Call find_cheapest_nearby first; worth-it compares against its results."}
    if nearby not in ctx.evidence.results:   # search from an earlier turn: its stations become citable
        ctx.evidence.add(nearby)
    candidates = [s for s in nearby.results if not station_ids or s.station_id in station_ids]
    if not candidates:                       # invented ids (e.g. 12345): say which ones exist
        return {"status": "error",
                "next": f"Unknown station_ids. Use ids from the last search "
                        f"{[s.station_id for s in nearby.results]}, or omit station_ids."}
    result = worth_it(nearby.location, nearby.nearest, candidates,
                      litres=_said(litres, ctx.question),                    # invented values -> defaults
                      consumption_l_100km=_said(consumption_l_100km, ctx.question), http=ctx.http)
    ctx.evidence.add(result)
    if result.status == "unavailable":
        return {"status": "unavailable", "next": "Reply with TYPE: unavailable: road distances failed."}
    return {
        "status": "ok", "reference_station_id": nearby.nearest.station_id,
        "litres": result.litres, "litres_assumed": result.litres_assumed,
        "consumption_l_100km": result.consumption_l_100km, "consumption_assumed": result.consumption_assumed,
        "options": [{"station_id": o.station.station_id, "worth_it": o.worth_it, "net_eur": str(o.net_eur),
                     "extra_minutes": o.extra_minutes} for o in result.options],
    }


def _station_query(name: str, place: str | None) -> str:
    """The text to search: the name plus the place, unless the name already has it.

    Models split "o Intermarché de Arganil" into name="Intermarché", place="Arganil".
    The place alone only limits the search to 25 km, where several Intermarché compete;
    in the text it also scores ("Arganil" is in the station's name and locality).
    """
    if not place or fold(clean_place(place)) in fold(name):
        return name
    return f"{name} {clean_place(place)}"


@_safe
def run_station_info(ctx: AgentContext, name: str, place: str | None, fuel: str | None) -> dict[str, Any]:
    near: Location | None = None
    if place:
        located = _resolve(ctx, place)
        if located.status != "found":
            return _not_found_reply(located)
        near = located.location
    found = find_station(ctx.conn, _station_query(name, place), near=near)
    ctx.evidence.add(found)
    if found.status == "ambiguous":
        return {"status": "ambiguous", "what": "station",
                "options": [f"{c.name} ({c.municipality})" for c in found.candidates],
                "next": "Reply with TYPE: clarification and ask which station."}
    if found.status == "not_found":
        return {"status": "not_found", "what": "station",
                "next": "Reply with TYPE: clarification: ask for the brand and the town."}
    card = station_details(ctx.conn, found.station.station_id,
                           live_fuel_id=FUELS[fuel] if fuel else None, client=ctx.dgeg)
    ctx.evidence.add(card)
    return {
        "status": "ok", "station_id": card.station_id, "name": card.name, "open_now": card.open_now,
        "fuels": [{"fuel_id": p.fuel_id, "fuel": p.fuel_name, "price_eur": str(p.price_eur)} for p in card.prices],
        "has_hours": card.hours_today is not None, "has_address": bool(card.address),
        "services": card.services,
    }


# -----------------------------------------------------------------------------
# ... and the tools the model sees. The docstring is what the model reads.
# `runtime` is injected by LangChain and hidden from the model.
# -----------------------------------------------------------------------------
@tool(parse_docstring=True)
def find_cheapest_nearby(runtime: ToolRuntime[AgentContext], place: str,
                         fuel: FuelName = "gasoleo_simples", radius_km: float = 5.0) -> dict[str, Any]:
    """Find the cheapest stations selling a fuel near a place in mainland Portugal.

    Args:
        place: the place the user named, e.g. "NorteShopping", "Matosinhos", "4450-123".
            Write "here" when the user means where they are ("perto de mim").
        fuel: the fuel; if the user only says "gasóleo" use gasoleo_simples, if
            "gasolina" use gasolina_95, and say so in the answer.
        radius_km: search radius in km, straight line (default 5, max 50).
    """
    return run_cheapest_nearby(runtime.context, place, fuel, radius_km)


@tool(parse_docstring=True)
def find_cheapest_on_route(runtime: ToolRuntime[AgentContext], destination: str,
                           origin: str, fuel: FuelName = "gasoleo_simples") -> dict[str, Any]:
    """Find the cheapest stations along a driving route, ranked by price.
    Each result has its position on the route, the detour and the station's services
    (e.g. Restaurante, Cafetaria): mention them when the user plans a stop.

    Args:
        destination: where the user is going, as written ("Braga", "Lisboa").
        origin: where the user starts, as written ("Porto"). Write "here" when the
            user starts where they are or names no origin.
        fuel: the fuel (same rule as find_cheapest_nearby).
    """
    return run_cheapest_on_route(runtime.context, destination, origin, fuel)


@tool(parse_docstring=True)
def check_worth_it(runtime: ToolRuntime[AgentContext], station_ids: list[int] | None = None,
                   litres: float | None = None, consumption_l_100km: float | None = None) -> dict[str, Any]:
    """Is it worth driving to a cheaper station instead of the nearest one?
    Uses the results of the last find_cheapest_nearby call. Savings are in euros;
    the extra minutes are reported, never priced.

    Args:
        station_ids: stations to evaluate (default: all from the last search).
        litres: litres the user will buy, only if the user said it.
        consumption_l_100km: the car's consumption, only if the user said it.
    """
    return run_check_worth_it(runtime.context, station_ids, litres, consumption_l_100km)


@tool(parse_docstring=True)
def get_station_info(runtime: ToolRuntime[AgentContext], name: str, place: str | None = None,
                     fuel: FuelName | None = None) -> dict[str, Any]:
    """Details of one station: address, today's hours and whether it is open now,
    services, payment methods and the price of every fuel it sells.

    Args:
        name: how the user called it ("Galp da Boavista", "Repsol Matosinhos").
        place: town or area, if the user gave one apart from the name.
        fuel: if the user asks about one fuel's price now, to refresh it live.
    """
    return run_station_info(runtime.context, name, place, fuel)


AGENT_TOOLS = [find_cheapest_nearby, find_cheapest_on_route, check_worth_it, get_station_info]