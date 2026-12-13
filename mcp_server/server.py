"""The MCP server (ADR-008): five read-only tools over the same functions as the chat.

    server = build_server()         # stdio: server.run(); tests: mcp.Client(server)

Every tool is self-contained (decision 5): the server keeps no conversation, so a
place comes as a name or as coordinates, and check_worth_it runs its own search.
Everything external (database, DGEG, openrouteservice, Nominatim) goes through
`Services`, so tests replace it without a network.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Literal

import httpx
import psycopg
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from agent import config
from agent.agent_tools import fuel_id, off_road
from agent.tools import cheapest_nearby as nearby_module
from agent.tools import cheapest_on_route as route_module
from agent.tools import erse_search as erse_module
from agent.tools import geocode as geocode_module
from agent.tools import stations as stations_module
from agent.tools import worth_it as worth_module
from agent.tools.schemas import GeocodeResult, Location
from ingestion.config import LOCAL_TZ
from ingestion.dgeg_client import DgegClient
from mcp_server.schemas import (OSM, Comparison, ErseResult, NearbyResult, NearbyStation, OpenAt, Passage, Place,
                                RouteResult, RouteStation, StationChoice, StationInfo, StationResult, WorthResult,
                                prices_of, with_brand)

log = logging.getLogger(__name__)

INSTRUCTIONS = """\
Fuel prices and stations in mainland Portugal, from DGEG (the official source), and \
ERSE documents on how prices are formed.
- Show prices exactly as returned (e.g. 1.919 €/l), never rounded or converted, each \
with its DGEG update time (updated_at). Show the attribution of every result you use.
- A price read "daily_snapshot" comes from the last daily collection, not live: say so.
- status "ambiguous": ask the user which option, then call again with that option's \
latitude and longitude (places) or station_id (stations).
- check_worth_it compares money only; mention the extra minutes and let the user weigh them.
- Off-road fuels (coloured, agricultural or heating diesel) are refused: they are \
illegal in a car.
- For taxes and price formation, use search_erse and answer only from its passages, \
citing title, date and link."""

FUELS_HELP = ("Fuel as people write it: gasóleo (default), gasóleo especial, gasolina 95, gasolina 95 especial, "
              "gasolina 98, gasolina 98 especial, GPL, GNC, GNL, biodiesel")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)

Lat = Annotated[float | None, Field(ge=-90, le=90, description="Latitude, instead of a place name")]
Lon = Annotated[float | None, Field(ge=-180, le=180, description="Longitude, instead of a place name")]
Fuel = Annotated[str, Field(description=FUELS_HELP)]


# -----------------------------------------------------------------------------
# What the tools reach outside: replaced in tests
# -----------------------------------------------------------------------------
def _connect() -> AbstractContextManager[psycopg.Connection]:
    return psycopg.connect(config.DATABASE_URL, autocommit=True)


@dataclass
class Services:
    connect: Callable[[], AbstractContextManager[Any]] = _connect
    http: httpx.Client | None = None            # openrouteservice and Nominatim (None = a new client per call)
    dgeg: DgegClient | None = None
    now: Callable[[], datetime] = field(default=lambda: datetime.now(LOCAL_TZ))
    # Usage limits, remote only (mcp_server/http.py): `gate` returns why the caller may not
    # call now (None = go ahead), `count` records one call. Locally (stdio) there are none.
    gate: Callable[[], str | None] | None = None
    count: Callable[[], None] | None = None


# -----------------------------------------------------------------------------
# Shared steps: fuel and place, as the chat resolves them
# -----------------------------------------------------------------------------
def _fuel(text: str) -> tuple[int | None, str | None, str | None]:
    """(fuel_id, status, message): the same names as the chat (agent_tools.fuel_id)."""
    if off_road(text):
        return None, "not_allowed", "That fuel is not for road vehicles: using it in a car is illegal in Portugal."
    fid = fuel_id(text)
    if fid is None:
        return None, "unknown_fuel", f"Unknown fuel '{text}'. {FUELS_HELP}."
    return fid, None, None


def _place(services: Services, conn: Any, name: str | None, lat: float | None, lon: float | None) -> GeocodeResult:
    """A place from coordinates (checked against mainland Portugal) or from a name
    (geocode: local gazetteer first, then Nominatim). Coordinates win when both are given."""
    if lat is not None and lon is not None:
        located = geocode_module.geocode(conn, None, shared=(lat, lon))     # the coverage check of the chat
        if located.location is not None:
            label = name or f"{lat:.5f}, {lon:.5f}"
            located.location = located.location.model_copy(update={"label": label})
        return located
    if not name or not name.strip():
        return GeocodeResult(status="not_found", query=None)
    return geocode_module.geocode(conn, name, http=services.http)


def _not_located(located: GeocodeResult, what: str = "place") -> tuple[str, str, list[Place]]:
    """(status, message, options) for a place that was not found."""
    if located.status == "ambiguous":
        return "ambiguous", f"Several places match this {what}: ask which one.", \
            [Place.of(c) for c in located.candidates]
    if located.status == "out_of_coverage":
        return "out_of_coverage", "Only mainland Portugal is covered (DGEG data).", []
    return "not_found", f"No such {what} in mainland Portugal: give a town, a postal code or coordinates.", []


def _attribution(base: str, *locations: Location | None) -> str:
    """The base sources, plus OpenStreetMap when a place came from Nominatim."""
    return f"{base}. {OSM}" if any(loc is not None and loc.source == "nominatim" for loc in locations) else base


def _logged(services: Services, name: str, call: Callable[[], Any], failure: Callable[..., Any]) -> Any:
    """Run one tool call: apply the usage limits (remote only), log name, status and duration
    (no arguments: they may be personal), and turn an unexpected error into status
    "unavailable" instead of a protocol error."""
    started = time.monotonic()
    refused = services.gate() if services.gate else None
    if refused:
        result = failure(refused, "rate_limited")
    else:
        try:
            result = call()
        except Exception:  # noqa: BLE001 - the client always gets a structured answer
            log.exception("MCP tool %s failed", name)
            result = failure("A data source failed: try again in a moment.")
        if services.count:
            services.count()                     # every call that ran costs the sources a request
    log.info("MCP tool=%s status=%s seconds=%.2f", name, result.status, time.monotonic() - started)
    return result


# -----------------------------------------------------------------------------
# The server
# -----------------------------------------------------------------------------
def build_server(services: Services | None = None) -> MCPServer:
    services = services or Services()
    server = MCPServer(name="fuel-assistant-pt", title="Combustíveis em Portugal (DGEG)",
                       instructions=INSTRUCTIONS, website_url="https://pedro-rosado.github.io/fuel-assistant-pt/")

    @server.tool(annotations=READ_ONLY)
    def find_cheapest_nearby(
        fuel: Fuel = "gasóleo",
        place: Annotated[str | None, Field(description='A town, address, postal code or landmark, e.g. "NorteShopping"')] = None,
        latitude: Lat = None, longitude: Lon = None,
        radius_km: Annotated[float, Field(gt=0, le=config.MAX_RADIUS_KM)] = config.DEFAULT_RADIUS_KM,
        sort_by: Annotated[Literal["price", "distance"], Field(description='"distance" for the nearest stations')] = "price",
        limit: Annotated[int, Field(ge=1, le=10)] = config.DEFAULT_RESULTS,
    ) -> NearbyResult:
        """The cheapest (or the nearest) stations selling one fuel near a place in mainland Portugal,
        with exact DGEG prices and their update time."""
        def call() -> NearbyResult:
            fid, status, message = _fuel(fuel)
            if fid is None:
                return NearbyResult(status=status, message=message)
            with services.connect() as conn:
                located = _place(services, conn, place, latitude, longitude)
                if located.status != "found":
                    status, message, options = _not_located(located)
                    return NearbyResult(status=status, message=message, options=options)
                r = nearby_module.cheapest_nearby(conn, located.location, fid, radius_km=radius_km, limit=limit,
                                                  client=services.dgeg, order=sort_by)
            return NearbyResult(
                status="ok" if r.results else "no_stations",
                message=None if r.results else "No station sells this fuel in the radius: try a larger radius_km.",
                place=Place.of(r.location), fuel=r.fuel_name, radius_km=r.radius_km, sorted_by=r.order,
                stations_in_radius=r.n_stations,
                average_price_eur=str(r.average_price_eur) if r.average_price_eur is not None else None,
                stations=[NearbyStation(**NearbyStation.fields_of(s, r.fuel_name, r.unit, r.source), rank=s.rank,
                                        distance_km=s.distance_km, distance_kind=s.distance_kind) for s in r.results],
                attribution=_attribution(NearbyResult.model_fields["attribution"].default, r.location))
        return _logged(services, "find_cheapest_nearby", call, lambda m, status="unavailable": NearbyResult(status=status, message=m))

    @server.tool(annotations=READ_ONLY)
    def find_cheapest_on_route(
        fuel: Fuel = "gasóleo",
        origin: Annotated[str | None, Field(description="Where the trip starts")] = None,
        origin_latitude: Lat = None, origin_longitude: Lon = None,
        destination: Annotated[str | None, Field(description="Where the trip ends")] = None,
        destination_latitude: Lat = None, destination_longitude: Lon = None,
        limit: Annotated[int, Field(ge=1, le=10)] = config.DEFAULT_RESULTS,
    ) -> RouteResult:
        """The cheapest stations within 2 km of the driving route between two places in mainland
        Portugal, each with its extra drive (detour) and its DGEG services (Cafetaria, WC...)."""
        def call() -> RouteResult:
            fid, status, message = _fuel(fuel)
            if fid is None:
                return RouteResult(status=status, message=message)
            with services.connect() as conn:
                ends = {}
                for end, name, lat, lon in (("origin", origin, origin_latitude, origin_longitude),
                                            ("destination", destination, destination_latitude, destination_longitude)):
                    located = _place(services, conn, name, lat, lon)
                    if located.status != "found":
                        status, message, options = _not_located(located, end)
                        return RouteResult(status=status, message=message, options=options, ambiguous=end
                                           if status == "ambiguous" else None)
                    ends[end] = located.location
                r = route_module.cheapest_on_route(conn, ends["origin"], ends["destination"], fid, limit=limit,
                                                   client=services.dgeg, http=services.http)
            if r.status == "unavailable":
                return RouteResult(status="unavailable", message="The route could not be computed: try again later.")
            fuel_name = r.fuel_name or fuel
            return RouteResult(
                status="ok" if r.results else "no_stations",
                message=r.message if r.results else "No station sells this fuel along this route.",
                origin=Place.of(r.origin), destination=Place.of(r.destination), fuel=fuel_name,
                route_km=r.route_km, route_minutes=r.route_minutes, corridor_km=r.corridor_km,
                stations=[RouteStation(**RouteStation.fields_of(s, fuel_name, r.unit, r.source or "dgeg_live"),
                                       rank=s.rank, km_from_start=s.km_from_start, detour_km=s.detour_km,
                                       detour_minutes=s.detour_minutes, services=s.services) for s in r.results],
                attribution=_attribution(RouteResult.model_fields["attribution"].default, r.origin, r.destination))
        return _logged(services, "find_cheapest_on_route", call, lambda m, status="unavailable": RouteResult(status=status, message=m))

    @server.tool(annotations=READ_ONLY)
    def check_worth_it(
        fuel: Fuel = "gasóleo",
        place: Annotated[str | None, Field(description="Where the user is")] = None,
        latitude: Lat = None, longitude: Lon = None,
        station_ids: Annotated[list[int] | None, Field(description="Stations to compare, from find_cheapest_nearby "
                                                                   "for the same place; default: all")] = None,
        litres: Annotated[float | None, Field(gt=0, le=200, description="Only if the user said it")] = None,
        consumption_l_100km: Annotated[float | None, Field(gt=0, le=40, description="Only if the user said it")] = None,
        radius_km: Annotated[float, Field(gt=0, le=config.MAX_RADIUS_KM)] = config.DEFAULT_RADIUS_KM,
    ) -> WorthResult:
        """Is driving to a cheaper station worth it, against filling up at the nearest one? Searches
        the place itself, then compares by road (round trip): price saving minus the fuel burnt."""
        def call() -> WorthResult:
            fid, status, message = _fuel(fuel)
            if fid is None:
                return WorthResult(status=status, message=message)
            with services.connect() as conn:
                located = _place(services, conn, place, latitude, longitude)
                if located.status != "found":
                    status, message, options = _not_located(located)
                    return WorthResult(status=status, message=message, options=options)
                r = nearby_module.cheapest_nearby(conn, located.location, fid, radius_km=radius_km,
                                                  client=services.dgeg)
            if r.nearest is None:
                return WorthResult(status="no_stations", message="No station sells this fuel in the radius.",
                                   place=Place.of(r.location), fuel=r.fuel_name)
            candidates = [s for s in r.results if not station_ids or s.station_id in station_ids]
            if not candidates:
                return WorthResult(status="not_found", place=Place.of(r.location), fuel=r.fuel_name,
                                   message=f"None of station_ids is among this search's stations "
                                           f"{[s.station_id for s in r.results]}.")
            w = worth_module.worth_it(r.location, r.nearest, candidates, litres=litres,
                                      consumption_l_100km=consumption_l_100km, http=services.http)
            if w.status == "unavailable":
                return WorthResult(status="unavailable", message="Road distances could not be computed.")

            def station(s) -> NearbyStation:
                return NearbyStation(**NearbyStation.fields_of(s, r.fuel_name, r.unit, r.source), rank=s.rank,
                                     distance_km=s.distance_km, distance_kind=s.distance_kind)
            return WorthResult(
                status="ok", place=Place.of(r.location), fuel=r.fuel_name, nearest=station(r.nearest),
                litres=w.litres, consumption_l_100km=w.consumption_l_100km, litres_assumed=w.litres_assumed,
                consumption_assumed=w.consumption_assumed,
                comparisons=[Comparison(station=station(o.station), worth_it=o.worth_it, net_saving_eur=str(o.net_eur),
                                        price_saving_eur=str(o.savings_eur), extra_km=o.extra_km,
                                        extra_minutes=o.extra_minutes, detour_fuel_cost_eur=str(o.fuel_cost_eur))
                             for o in w.options],
                attribution=_attribution(WorthResult.model_fields["attribution"].default, r.location))
        return _logged(services, "check_worth_it", call, lambda m, status="unavailable": WorthResult(status=status, message=m))

    @server.tool(annotations=READ_ONLY)
    def get_station_info(
        name: Annotated[str | None, Field(description='As people call it, e.g. "Galp da Boavista"')] = None,
        place: Annotated[str | None, Field(description="Town or area, to tell same-named stations apart")] = None,
        station_id: Annotated[int | None, Field(description="DGEG id from another result or from the options")] = None,
        fuel: Annotated[str | None, Field(description="Refresh this fuel's price live; " + FUELS_HELP)] = None,
        at_time: Annotated[str | None, Field(pattern=r"^([01]?\d|2[0-4]):[0-5]\d$",
                                             description='"Is it open at...?", as HH:MM; midnight is "24:00"')] = None,
        day: Annotated[Literal["today", "tomorrow", "weekday", "saturday", "sunday", "holiday"],
                       Field(description="The day at_time refers to")] = "today",
    ) -> StationResult:
        """One station: address, opening hours (open now; open at a time), DGEG services and all its
        fuel prices. Give station_id when you have it; otherwise the name (and the place)."""
        def call() -> StationResult:
            live = None
            if fuel:
                live, status, message = _fuel(fuel)
                if live is None:
                    return StationResult(status=status, message=message)
            with services.connect() as conn:
                sid = station_id
                if sid is None:
                    if not name or not name.strip():
                        return StationResult(status="not_found", message="Give the station's name or its station_id.")
                    near = None
                    if place:
                        located = _place(services, conn, place, None, None)
                        if located.status != "found":
                            status, message, _ = _not_located(located)
                            return StationResult(status=status, message=message)
                        near = located.location
                    found = stations_module.find_station(conn, name if not place else f"{name} {place}", near=near)
                    if found.status == "ambiguous":
                        return StationResult(status="ambiguous", message="Several stations match: ask which one.",
                                             options=[StationChoice(
                                                 station_id=c.station_id, name=with_brand(c.name, c.brand, c.station_id),
                                                 address=c.address, locality=c.locality, municipality=c.municipality,
                                                 latitude=c.lat, longitude=c.lon) for c in found.candidates])
                    if found.status == "not_found":
                        return StationResult(status="not_found", message="No station matches: give the brand and the town.")
                    sid = found.station.station_id
                card = stations_module.station_details(conn, sid, live_fuel_id=live, client=services.dgeg,
                                                       now=services.now(), question=_time_question(at_time, day))
            if card is None:
                return StationResult(status="not_found", message=f"No current station with station_id {sid}.")
            return StationResult(status="ok", station=StationInfo(
                station_id=card.station_id, name=with_brand(card.name, card.brand, card.station_id), brand=card.brand,
                address=card.address, locality=card.locality, postal_code=card.postal_code,
                municipality=card.municipality, latitude=card.lat, longitude=card.lon,
                opening_hours=card.opening_hours, hours_today=card.hours_today, open_now=card.open_now,
                open_at=OpenAt(**card.open_at.model_dump()) if card.open_at else None,
                services=card.services, payment_methods=card.payment_methods, prices=prices_of(card.prices),
                details_as_of=card.details_as_of))
        return _logged(services, "get_station_info", call, lambda m, status="unavailable": StationResult(status=status, message=m))

    @server.tool(annotations=READ_ONLY)
    def search_erse(
        question: Annotated[str, Field(min_length=3, max_length=500, description="The user's question, in Portuguese")],
    ) -> ErseResult:
        """Passages of ERSE documents (the energy regulator) on how fuel prices are formed in Portugal:
        taxes (ISP, IVA), this week's Preço Eficiente, margins, why prices change."""
        def call() -> ErseResult:
            with services.connect() as conn:
                r = erse_module.search_erse(conn, question, http=services.http)
            return ErseResult(
                status="ok" if r.chunks else "no_results",
                message=None if r.chunks else "Nothing in the ERSE documents answers this: do not answer from memory.",
                passages=[Passage(title=c.title, url=c.url, published_on=c.published_on, heading=c.heading,
                                  text=c.text) for c in r.chunks],
                stale=r.stale)
        return _logged(services, "search_erse", call, lambda m, status="unavailable": ErseResult(status=status, message=m))

    return server


_DAY_WORDS = {"today": "", "tomorrow": "amanhã", "weekday": "segunda", "saturday": "sábado",
              "sunday": "domingo", "holiday": "feriado"}


def _time_question(at_time: str | None, day: str) -> str:
    """at_time and day as the words the chat reads (agent/tools/hours.py): one parser for both."""
    return f"{_DAY_WORDS[day]} às {at_time}".strip() if at_time else ""
