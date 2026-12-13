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

from agent import config
from agent.answer import Evidence
from agent.tools.cheapest_nearby import cheapest_nearby
from agent.tools.cheapest_on_route import cheapest_on_route
from agent.tools.erse_search import search_erse as erse_passages
from agent.tools.geocode import geocode
from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, ErseChunk, FindStationResult,
                                 GeocodeResult, Location, StationSummary)
from agent.tools.stations import find_station, station_details
from agent.tools.text import clean_place, fold, is_here, place_key, station_labels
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

# What people (and models) write -> fuel. Keys are compared after _fuel_key().
# The model passes the fuel as free text: a Literal of 12 names, repeated in three
# tool schemas, cost ~300 tokens in EVERY call and rejected near misses ("gasoleo").
_FUEL_ALIASES: dict[str, str] = {
    "gasoleo": "gasoleo_simples", "diesel": "gasoleo_simples", "gasoleo normal": "gasoleo_simples",
    "gasoleo aditivado": "gasoleo_especial", "gasoleo premium": "gasoleo_especial",
    "diesel aditivado": "gasoleo_especial", "diesel premium": "gasoleo_especial",
    "biodiesel": "biodiesel_b15", "b15": "biodiesel_b15",
    "gasolina": "gasolina_95", "95": "gasolina_95", "sem chumbo": "gasolina_95",
    "sem chumbo 95": "gasolina_95", "gasolina normal": "gasolina_95",
    "gasolina 95 aditivada": "gasolina_95_especial", "gasolina aditivada": "gasolina_95_especial",
    "95 especial": "gasolina_95_especial", "gasolina premium": "gasolina_95_especial",
    "98": "gasolina_98", "sem chumbo 98": "gasolina_98", "98 especial": "gasolina_98_especial",
    "gasolina 98 aditivada": "gasolina_98_especial",
    "mistura": "gasolina_mistura_2_tempos", "2 tempos": "gasolina_mistura_2_tempos",
    "gpl auto": "gpl", "autogas": "gpl",
    "gnc": "gnc_m3", "gas natural": "gnc_m3", "gnl": "gnl_kg",
}
# Asked for, but not sold for cars: refused with a reason, never searched.
_OFF_ROAD = ("agricola", "colorido", "aquecimento")


def _fuel_key(text: str) -> str:
    """'Gasóleo_Simples' -> 'gasoleo simples'; 'gasolina 95 simples' -> 'gasolina 95'."""
    key = " ".join(fold(text).replace("_", " ").replace("-", " ").split())
    return key.removesuffix(" simples") if key.endswith(" simples") and key != "gasoleo simples" else key


def fuel_id(text: str | None) -> int | None:
    """The DGEG fuel id for what was written, or None if it is not a road fuel we know.
    Empty means the default, gasóleo simples."""
    if not text or not text.strip():
        return FUELS["gasoleo_simples"]
    key = _fuel_key(text)
    if any(word in key for word in _OFF_ROAD):
        return None
    name = key.replace(" ", "_") if key.replace(" ", "_") in FUELS else _FUEL_ALIASES.get(key)
    return FUELS.get(name) if name else None


def off_road(text: str | None) -> bool:
    """Coloured, agricultural or heating diesel: not for cars, refused (also by the MCP server)."""
    return bool(text) and any(word in _fuel_key(text) for word in _OFF_ROAD)


def _bad_fuel(text: str) -> dict[str, Any]:
    """What the model is told when the fuel is unknown or not for cars."""
    if off_road(text):
        return {"status": "not_allowed",
                "next": "Reply with TYPE: refusal: that fuel is not for road vehicles (illegal in a car)."}
    return {"status": "unknown_fuel",
            "next": "Call again with fuel as one of: gasóleo, gasóleo especial, gasolina 95, "
                    "gasolina 95 especial, gasolina 98, gasolina 98 especial, GPL, GNC, GNL, biodiesel."}


@dataclass
class AgentContext:
    """Everything a tool needs that the model must not see or invent.
    One per request; tools read and update it through `runtime.context`."""

    conn: psycopg.Connection
    question: str = ""                                   # the user's message: checks what the model claims they said
    evidence: Evidence = field(default_factory=Evidence)
    shared_location: tuple[float, float] | None = None   # (lat, lon) shared by the browser
    last_nearby: CheapestNearbyResult | None = None      # what check_worth_it compares against
    last_route: CheapestOnRouteResult | None = None      # set when the conversation's last search was a route
    known_places: list[Location] = field(default_factory=list)   # the user's click, then places of this conversation
    chosen_station: StationSummary | None = None         # the station the user clicked among same-named ones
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
# "os postos mais perto" / "a bomba mais proxima" (accents folded) versus "o mais barato"
_ASKS_NEAREST = re.compile(r"\bmais\s+(?:perto|proxim|chegad)")
_ASKS_CHEAPEST = re.compile(r"barat|\bpreco|\bcusta|economic")


def _order(sort_by: str | None, question: str) -> str:
    """How to sort the stations: the user's own words win over the model's sort_by.

    In production (2026-12-11) "da-me a bomba mais perto do CoimbraShopping" was searched
    by price: the model left sort_by out, and the answer named the cheapest as the nearest.
    Asking for the nearest and not for the cheapest means distance; the reverse means price;
    both or neither leaves it to the model.
    """
    q = fold(question or "")
    nearest, cheapest = bool(_ASKS_NEAREST.search(q)), bool(_ASKS_CHEAPEST.search(q))
    if nearest and not cheapest:
        return "distance"
    if cheapest and not nearest:
        return "price"
    return "distance" if sort_by == "distance" else "price"


@_safe
def run_cheapest_nearby(ctx: AgentContext, place: str | None, fuel: str, radius_km: float,
                        sort_by: str = "price") -> dict[str, Any]:
    fid = fuel_id(fuel)
    if fid is None:
        return _bad_fuel(fuel)
    order = _order(sort_by, ctx.question)
    located = _resolve(ctx, place)
    if located.status != "found":
        return _not_found_reply(located)
    result = cheapest_nearby(ctx.conn, located.location, fid, radius_km=radius_km, client=ctx.dgeg,
                             order=order)
    ctx.evidence.add(result)
    ctx.last_nearby = result
    ctx.last_route = None                # "compensa ir la?" now means this search, not an older route
    if not result.results:
        return {"status": "no_stations", "place": located.location.label, "radius_km": result.radius_km,
                "next": "Say none were found and offer a larger radius (call again with radius_km up to 50)."}
    reply = {
        "status": "ok", "place": located.location.label, "fuel_id": fid, "fuel": result.fuel_name,
        "radius_km": result.radius_km, "stations_in_radius": result.n_stations, "sorted_by": order,
        "stations": [{"station_id": s.station_id, "name": s.station_name, "price_eur": str(s.price_eur),
                      "distance_km": s.distance_km} for s in result.results],
        "nearest_station_id": result.nearest.station_id if result.nearest else None,
    }
    if order == "distance":   # the user asked for the nearest: say so, and give each distance
        reply["next"] = "These are the nearest first. Give each one's {distance:ID} and {price:ID:FUEL_ID}."
    return reply


@_safe
def run_cheapest_on_route(ctx: AgentContext, destination: str, origin: str | None, fuel: str) -> dict[str, Any]:
    fid = fuel_id(fuel)
    if fid is None:
        return _bad_fuel(fuel)
    start = _resolve(ctx, origin)
    if start.status != "found":
        return _not_found_reply(start, "origin")
    end = _resolve(ctx, destination)
    if end.status != "found":
        return _not_found_reply(end, "destination")
    result = cheapest_on_route(ctx.conn, start.location, end.location, fid, client=ctx.dgeg, http=ctx.http)
    ctx.evidence.add(result)
    if result.results:                   # this route, not an older one, is what "la" means from now on
        ctx.last_route = result
    if result.status == "unavailable":
        return {"status": "unavailable", "next": "Reply with TYPE: unavailable: the route could not be computed."}
    return {
        "status": "ok" if result.results else "no_stations",
        "origin": start.location.label, "destination": end.location.label, "fuel_id": fid,
        "fuel": result.fuel_name,
        "route_km": result.route_km, "route_minutes": result.route_minutes,
        "cheapest": [{"station_id": s.station_id, "name": s.station_name, "price_eur": str(s.price_eur),
                      "km_from_start": s.km_from_start, "detour_minutes": s.detour_minutes,
                      "services": s.services} for s in result.results],
    }


@_safe
def run_check_worth_it(ctx: AgentContext, station_ids: list[int] | None, litres: float | None,
                       consumption_l_100km: float | None) -> dict[str, Any]:
    route = ctx.last_route
    if route is not None and route.results:
        # "compensa ir la?" after a route: "la" is a station of the route, and its detour is
        # already computed. Comparing with an older search near some other place gave a
        # wrong answer in production (2026-12-11). The route's stations become citable.
        if route not in ctx.evidence.results:
            ctx.evidence.add(route)
        fid = route.results[0].fuel_id
        return {"status": "route",
                "stations": [{"station_id": s.station_id, "name": s.station_name, "price_eur": str(s.price_eur),
                              "detour_km": s.detour_km, "detour_minutes": s.detour_minutes} for s in route.results],
                "next": "The last search was a route: there is no nearest station to compare with. For the "
                        f"station the user means, give {{price:ID:{fid}}} and its extra drive {{detour:ID}}, "
                        "and let the user weigh it; do not call check_worth_it again."}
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
        "status": "ok", "place": nearby.location.label, "fuel_id": nearby.fuel_id,
        "reference_station_id": nearby.nearest.station_id, "reference_name": nearby.nearest.station_name,
        "litres": result.litres, "litres_assumed": result.litres_assumed,
        "consumption_l_100km": result.consumption_l_100km, "consumption_assumed": result.consumption_assumed,
        "options": [{"station_id": o.station.station_id, "name": o.station.station_name,
                     "price_eur": str(o.station.price_eur), "worth_it": o.worth_it, "net_eur": str(o.net_eur),
                     "extra_minutes": o.extra_minutes} for o in result.options],
        # the follow-up turn failed most in the 2026-12-11 run: say exactly which tags to write
        "next": "Write {worth:ID}. as its own sentence for each option you mention; "
                f"a price is {{price:ID:{nearby.fuel_id}}}.",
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
    live_fuel = fuel_id(fuel) if fuel else None          # optional: refresh this fuel's price live
    if fuel and live_fuel is None:
        return _bad_fuel(fuel)
    if ctx.chosen_station is not None:
        # The user clicked one of the options of the last question: that exact station, by id.
        # Searching the name again would find the same look-alikes and ask again, in a loop.
        found = FindStationResult(status="found", query=name, station=ctx.chosen_station)
    else:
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
                "options": station_labels(found.candidates),
                "next": "Reply with TYPE: clarification and ask which station; the app shows the options."}
    if found.status == "not_found":
        return {"status": "not_found", "what": "station",
                "next": "Reply with TYPE: clarification: ask for the brand and the town."}
    card = station_details(ctx.conn, found.station.station_id,
                           live_fuel_id=live_fuel, client=ctx.dgeg, question=ctx.question)
    ctx.evidence.add(card)
    reply = {
        "status": "ok", "station_id": card.station_id, "name": card.name, "open_now": card.open_now,
        "fuels": [{"fuel_id": p.fuel_id, "fuel": p.fuel_name, "price_eur": str(p.price_eur)} for p in card.prices],
        "has_hours": card.hours_today is not None, "has_address": bool(card.address),
        "services": card.services,
    }
    if card.open_at is not None:         # the user named a time: the code answers yes or no, not the model
        reply["next"] = (f"The user asked about {card.open_at.time} {card.open_at.day}: write "
                         f"{{open:{card.station_id}}} alone as a sentence; it already says yes or no.")
    return reply


def _passage_text(chunk: ErseChunk) -> str:
    """The passage as the model reads it, cut at a word near ERSE_PASSAGE_CHARS.

    Cut at a space, never inside a number: the model copies numbers from what it
    sees, and "0,49" cut from "0,49752" is not in the passage, so the validator
    would reject it. The validator checks against the FULL text in the Evidence.
    """
    if len(chunk.text) <= config.ERSE_PASSAGE_CHARS:
        return chunk.text
    return chunk.text[:config.ERSE_PASSAGE_CHARS].rsplit(" ", 1)[0] + " (...)"


@_safe
def run_search_erse(ctx: AgentContext, question: str) -> dict[str, Any]:
    """ERSE passages for the model (ADR-005). The full passages go to the Evidence:
    the validator checks every number of a sentence with {doc:ID} against them."""
    result = erse_passages(ctx.conn, question)
    ctx.evidence.add(result)
    if not result.chunks:
        return {"status": "no_results",
                "next": "Reply with TYPE: refusal: the ERSE documents do not cover this. "
                        "Never answer from memory."}
    reply: dict[str, Any] = {
        "status": "ok",
        "passages": [{"chunk_id": c.chunk_id, "source": c.title, "heading": c.heading,
                      "text": _passage_text(c)} for c in result.chunks],
        "next": "Answer only from these passages; if none answers the question, reply with TYPE: refusal "
                "and say the ERSE documents do not cover it. End every sentence taken from a passage "
                "with {doc:CHUNK_ID}. Copy its numbers exactly as printed; never compute or convert one.",
    }
    if result.stale:                  # the weekly job failed: the app adds "(pode estar desatualizado)"
        reply["stale"] = True
    return reply


# -----------------------------------------------------------------------------
# ... and the tools the model sees. The docstring is what the model reads.
# `runtime` is injected by LangChain and hidden from the model.
# -----------------------------------------------------------------------------
@tool(parse_docstring=True)
def find_cheapest_nearby(runtime: ToolRuntime[AgentContext], place: str, fuel: str = "gasóleo",
                         radius_km: float = 5.0, sort_by: Literal["price", "distance"] = "price") -> dict[str, Any]:
    """Stations selling a fuel near a place in mainland Portugal, cheapest first.

    Args:
        place: the place named, e.g. "NorteShopping", "4450-123"; "here" for "perto de mim".
        fuel: as the user said it, e.g. "gasóleo", "gasolina 95", "GPL".
        radius_km: search radius in km (default 5, max 50).
        sort_by: "distance" if the user wants the nearest ("mais perto").
    """
    return run_cheapest_nearby(runtime.context, place, fuel, radius_km, sort_by)


@tool(parse_docstring=True)
def find_cheapest_on_route(runtime: ToolRuntime[AgentContext], destination: str, origin: str,
                           fuel: str = "gasóleo") -> dict[str, Any]:
    """Cheapest stations along a driving route, by price, with detour and services
    (mention services such as Restaurante when the user plans a stop).

    Args:
        destination: where the user is going, e.g. "Braga".
        origin: where the user starts; "here" if they start where they are or say nothing.
        fuel: as the user said it, e.g. "gasóleo", "gasolina 95".
    """
    return run_cheapest_on_route(runtime.context, destination, origin, fuel)


@tool(parse_docstring=True)
def check_worth_it(runtime: ToolRuntime[AgentContext], station_ids: list[int] | None = None,
                   litres: float | None = None, consumption_l_100km: float | None = None) -> dict[str, Any]:
    """Is a cheaper station worth the drive, instead of the nearest one? Call it for every
    "compensa?" / "vale a pena?", also as a follow-up: it uses the last find_cheapest_nearby
    search of the conversation, so there is no need to search again.

    Args:
        station_ids: stations to compare (default: all from that search).
        litres: only if the user said it.
        consumption_l_100km: only if the user said it.
    """
    return run_check_worth_it(runtime.context, station_ids, litres, consumption_l_100km)


@tool(parse_docstring=True)
def get_station_info(runtime: ToolRuntime[AgentContext], name: str, place: str | None = None,
                     fuel: str | None = None) -> dict[str, Any]:
    """One station: address, today's hours and open now, services, and its fuel prices.

    Args:
        name: as the user called it, e.g. "Galp da Boavista".
        place: town or area, if given apart from the name.
        fuel: if the user asks one fuel's price now (refreshed live).
    """
    return run_station_info(runtime.context, name, place, fuel)


@tool(parse_docstring=True)
def search_erse(runtime: ToolRuntime[AgentContext], question: str) -> dict[str, Any]:
    """ERSE documents on how fuel prices are formed in Portugal: taxes (ISP, IVA), this
    week's Preço Eficiente, margins, why prices change.

    Args:
        question: the user's question.
    """
    return run_search_erse(runtime.context, question)


AGENT_TOOLS = [find_cheapest_nearby, find_cheapest_on_route, check_worth_it, get_station_info, search_erse]