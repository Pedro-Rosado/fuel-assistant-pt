"""The stations of an answer, as points for a map, and the route when there is one (ADR-007).

Only the stations the answer CITES (any tag with their id) are drawn, in the order
they are cited: the map shows what the text talks about, not every station a tool
returned. Coordinates and prices come from the Evidence, like everything the user sees,
and only for the fuels the text cites.

A route answer also gets its lines: the direct route A -> B (already computed by
cheapest_on_route) and, for each cited station off the road, the route A -> station -> B
(one OpenRouteService call each, in parallel, at most MAX_DETOURS). The lines are only
drawn: the km and minutes in the text still come from the tools, through tags.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

import httpx
from pydantic import BaseModel, Field

from agent.answer.evidence import Evidence
from agent.answer.render import station_name
from agent.answer.validate import TAG
from agent.tools.geometry import simplify
from agent.tools.ors import OrsError, directions
from agent.tools.schemas import CheapestOnRouteResult, RouteStation

log = logging.getLogger(__name__)

MAX_POINTS = 10                   # the fallback lists every station found; a map needs few
MAX_DETOURS = 3                   # ORS calls per route answer: about 1 s, and the free quota is ample
MIN_DETOUR_KM = 0.3               # a station on the road itself: its line would be the route again


class MapPoint(BaseModel):
    station_id: int
    name: str
    lat: float
    lon: float
    price_eur: str | None = None  # the price the answer cites for this station, exact ("1.919")
    unit: str | None = None       # litre | kg | m3


def _cited(text: str) -> list[int]:
    """Station ids in the order the tags first mention them: every station tag starts with one.
    {doc:ID} cites an ERSE passage, not a station: its id must never put a station on the map."""
    ids: list[int] = []
    for kind, raw in TAG.findall(text):
        if kind == "doc":
            continue
        first = raw.split(":")[0].strip()
        if first.isdigit() and int(first) not in ids:
            ids.append(int(first))
    return ids


def map_points(model_text: str | None, ev: Evidence) -> list[MapPoint]:
    """The cited stations with coordinates and a price for the map.

    The price of a point is the one the text cites for that station or, when the text
    cites one price for several stations ("quatro postos ao mesmo preço"), that
    station's own price for the same fuel, from the Evidence. For the deterministic
    fallback (no model text) every station of the Evidence is shown."""
    ids = _cited(model_text) if model_text else list(ev.stations)
    fuels: list[int] = []                                 # fuels the text talks about, in order
    for kind, raw in TAG.findall(model_text or ""):
        parts = raw.split(":")
        if kind == "price" and len(parts) == 2 and all(p.isdigit() for p in parts) and int(parts[1]) not in fuels:
            fuels.append(int(parts[1]))

    points = []
    for sid in ids:
        station = ev.stations.get(sid, {})
        if station.get("lat") is None or station.get("lon") is None:
            continue                                      # nothing to draw
        fact = next((ev.prices[(sid, f)] for f in fuels if (sid, f) in ev.prices), None)
        if fact is None and not model_text:               # fallback: no text to follow, the station's own price
            fact = next((p for (s, _), p in ev.prices.items() if s == sid), None)
        points.append(MapPoint(station_id=sid, name=station_name(ev, sid),   # with the brand, as in the text
                               lat=station["lat"], lon=station["lon"],
                               price_eur=str(fact.price_eur) if fact else None,
                               unit=fact.unit if fact else None))
    return points[:MAX_POINTS]


# ----------------------------------------------------------------------------
# The route, with and without the detour
# ----------------------------------------------------------------------------
class MapDetour(BaseModel):
    station_id: int
    line: list[tuple[float, float]]           # A -> station -> B, (lat, lon)


class MapRoute(BaseModel):
    line: list[tuple[float, float]]           # A -> B, the direct route, (lat, lon)
    detours: list[MapDetour] = Field(default_factory=list)


def _detour(route: CheapestOnRouteResult, station: RouteStation, http: httpx.Client | None) -> MapDetour | None:
    """The route through the station, or None if OpenRouteService fails (the map then
    shows the direct route only; the answer does not change)."""
    try:
        geometry, _, _ = directions((route.origin.lat, route.origin.lon),
                                    (route.destination.lat, route.destination.lon),
                                    via=(station.lat, station.lon), http=http)
    except OrsError as exc:
        log.warning("Detour line for station %s unavailable: %s", station.station_id, exc)
        return None
    return MapDetour(station_id=station.station_id, line=simplify(geometry["coordinates"]))

def map_route(model_text: str | None, ev: Evidence, http: httpx.Client | None = None,
              remembered: CheapestOnRouteResult | None = None) -> MapRoute | None:
    """The route the answer talks about, with its detour lines; None when there is none.

    Detours are drawn for the cited stations of that route, in citation order, that are
    at least MIN_DETOUR_KM off the road; for the deterministic fallback (no model text),
    for the cheapest ones.

    `remembered` is the conversation's last route: a follow-up about one of its stations
    ("está aberta até à meia-noite?") runs no route search, but the route stays on the map
    as long as the answer cites a station of it (2026-12-11)."""
    cited = _cited(model_text) if model_text else []
    routes = [r for r in ev.results if isinstance(r, CheapestOnRouteResult) and r.line]
    if (remembered is not None and remembered.line and remembered not in routes
            and any(s.station_id in cited for s in remembered.results)):
        routes.insert(0, remembered)                      # older than any search of this turn
    if not routes:
        return None
    # The route the answer talks about: the last one with a cited station. An older route
    # in the Evidence (check_worth_it adds the remembered one) must not be drawn instead:
    # Viana -> Braganca was drawn under an answer about Viana -> Faro (2026-12-11).
    route = next((r for r in reversed(routes) if any(s.station_id in cited for s in r.results)), routes[-1])
    by_id = {s.station_id: s for s in route.results}
    order = cited if model_text else list(by_id)
    wanted = [by_id[sid] for sid in order
              if sid in by_id and by_id[sid].lat is not None and (by_id[sid].detour_km or 0) >= MIN_DETOUR_KM]
    wanted = wanted[:MAX_DETOURS]
    if not wanted:
        return MapRoute(line=route.line)
    with ThreadPoolExecutor(max_workers=len(wanted)) as pool:        # one ORS call each, at the same time
        detours = list(pool.map(lambda s: _detour(route, s, http), wanted))
    return MapRoute(line=route.line, detours=[d for d in detours if d is not None])