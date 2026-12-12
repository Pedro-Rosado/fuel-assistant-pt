"""Typed tool results. Every field the answer may quote is here, so the grounding
validator (ADR-004) can check the answer against these values later."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Location(BaseModel):
    """A resolved point the other tools can search around."""

    label: str                                  # what to show the user, e.g. "Matosinhos (Porto)"
    lat: float
    lon: float
    source: Literal["shared", "gazetteer", "nominatim"]
    kind: str | None = None                     # municipality | locality | postal_code | OSM type
    municipality: str | None = None
    municipality_id: int | None = None          # DGEG id, for the live price tool
    district: str | None = None
    attribution: str | None = None              # required when the source is OSM


class GeocodeResult(BaseModel):
    """Outcome of resolving a place name.

    status:
      found            -> `location` is set
      ambiguous        -> `candidates` to offer; the agent must ask (ADR-004). `reason` says why:
                          several_places = same name, different places ("São Pedro")
                          did_you_mean   = no exact match, close spellings ("matozinhos")
      not_found        -> nothing matched; the agent asks the user to rephrase
      out_of_coverage  -> the place exists but outside mainland Portugal (no DGEG data)
    """

    status: Literal["found", "ambiguous", "not_found", "out_of_coverage"]
    query: str | None
    reason: Literal["several_places", "did_you_mean"] | None = None
    location: Location | None = None
    candidates: list[Location] = Field(default_factory=list)


class StationPrice(BaseModel):
    """One station's price for one fuel, exactly as DGEG published it."""

    station_id: int                             # DGEG Id: the grounding key for the validator
    fuel_id: int
    price_eur: Decimal                          # exact, never rounded (DGEG reuse terms)
    dgeg_updated_at: datetime                   # must be shown to the user (DGEG reuse terms)
    station_name: str | None
    brand: str | None
    municipality: str | None
    lat: float | None
    lon: float | None


class LivePricesResult(BaseModel):
    """Current prices for one fuel in some municipalities.

    source:
      dgeg_live          -> from the DGEG API, at most LIVE_CACHE_TTL_S old (fetched_at)
      database_snapshot  -> DGEG was unreachable; last daily snapshot from our database
    """

    fuel_id: int
    municipality_ids: list[int]
    source: Literal["dgeg_live", "database_snapshot"]
    fetched_at: datetime                        # oldest moment any of these prices was read
    prices: list[StationPrice]
    attribution: str = "Fonte: DGEG (Direção-Geral de Energia e Geologia)"


class RankedStation(StationPrice):
    """A station price plus its position in the answer."""

    rank: int                                   # 1 = cheapest
    distance_km: float
    distance_kind: Literal["straight_line", "road"]


class CheapestNearbyResult(BaseModel):
    """The cheapest (or the nearest) stations for one fuel within a radius of a point."""

    location: Location
    fuel_id: int
    fuel_name: str
    unit: str                                   # litre | kg | m3: say "€/l" or "€/kg"
    radius_km: float
    source: Literal["dgeg_live", "database_snapshot"]
    fetched_at: datetime
    n_stations: int                             # stations in the radius selling this fuel
    average_price_eur: Decimal | None           # simple mean in the radius (3 decimals)
    order: Literal["price", "distance"] = "price"   # how `results` are sorted
    results: list[RankedStation]                # cheapest first (or nearest first), at most `limit`
    nearest: RankedStation | None               # reference for "is it worth it?" (ADR-002)
    attribution: str = "Fonte: DGEG (Direção-Geral de Energia e Geologia)"


class WorthItOption(BaseModel):
    """Is driving to one candidate station worth it versus the reference (nearest) station?"""

    station: RankedStation
    price_difference_eur: Decimal               # reference price - candidate price, per unit
    savings_eur: Decimal                        # litres x price difference
    extra_km: float                             # extra road km, round trip, vs the reference
    extra_minutes: int                          # extra driving time, round trip (shown, not priced)
    fuel_cost_eur: Decimal                      # fuel burnt on the extra km, at the candidate price
    net_eur: Decimal                            # savings - fuel cost
    worth_it: bool                              # net > 0 (money only; the user weighs the time)


class WorthItResult(BaseModel):
    """Answer to "compensa ir lá?" for one or more candidate stations.

    status:
      ok           -> `options` computed with road distances (OpenRouteService)
      unavailable  -> road distances could not be obtained; the agent must not guess
    """

    status: Literal["ok", "unavailable"]
    origin: Location
    reference: RankedStation                    # the nearest station: no detour
    litres: float                               # assumption or the user's value
    consumption_l_100km: float                  # assumption or the user's value
    litres_assumed: bool = False                # True = DEFAULT_LITRES (the user gave none)
    consumption_assumed: bool = False           # True = DEFAULT_CONSUMPTION_L_100KM
    round_trip: bool = True                     # extra km/min count going there and back
    distance_kind: Literal["road"] = "road"
    options: list[WorthItOption] = Field(default_factory=list)
    message: str | None = None                  # why it is unavailable
    attribution: str | None = None


class RouteStation(StationPrice):
    """A station along a route, with how far off the road it is."""

    rank: int                                   # 1 = cheapest along the route
    km_from_start: float                        # position along the route
    off_route_km: float                         # straight line from the route
    detour_km: float | None                     # road: A->station->B minus A->B (None if unknown)
    detour_minutes: int | None
    services: list[str] = Field(default_factory=list)   # e.g. Restaurante, Cafetaria, WC


class CheapestOnRouteResult(BaseModel):
    """The cheapest stations for one fuel close to a driving route.

    status:
      ok           -> route computed; `results` may still be empty
      unavailable  -> no route (OpenRouteService failed); the agent must not guess
    """

    status: Literal["ok", "unavailable"]
    origin: Location
    destination: Location
    fuel_id: int
    fuel_name: str | None = None
    unit: str | None = None
    route_km: float | None = None
    route_minutes: int | None = None
    corridor_km: float
    source: Literal["dgeg_live", "database_snapshot"] | None = None
    fetched_at: datetime | None = None
    n_stations: int = 0                         # stations in the corridor selling this fuel
    average_price_eur: Decimal | None = None
    results: list[RouteStation] = Field(default_factory=list)
    message: str | None = None                  # why unavailable, or why detours are missing
    line: list[tuple[float, float]] = Field(default_factory=list)   # the route, simplified, (lat, lon): map only
    attribution: str = ("Fonte: DGEG (Direção-Geral de Energia e Geologia). "
                        "Rotas: © openrouteservice.org by HeiGIT | Map data © OpenStreetMap contributors")


class StationSummary(BaseModel):
    """A station candidate from a name search."""

    station_id: int
    name: str | None
    brand: str | None
    address: str | None
    locality: str | None
    municipality: str | None
    district: str | None
    lat: float | None
    lon: float | None
    score: float                                # match quality, 0..1.5 (higher is better)


class FindStationResult(BaseModel):
    """Outcome of finding a station by what the user called it ("a Galp da Boavista").

    status:
      found      -> `station` is the match
      ambiguous  -> `candidates` to offer; the agent must ask (ADR-004)
      not_found  -> nothing close enough
    """

    status: Literal["found", "ambiguous", "not_found"]
    query: str
    station: StationSummary | None = None
    candidates: list[StationSummary] = Field(default_factory=list)


class FuelPrice(BaseModel):
    """One fuel's price at one station."""

    fuel_id: int
    fuel_name: str
    unit: str
    price_eur: Decimal
    dgeg_updated_at: datetime
    source: Literal["dgeg_live", "database_snapshot"]


class OpenAt(BaseModel):
    """Is the station open at the time the user asked about? Computed by code, written by
    the renderer as {open:ID}: the model never says yes or no itself (production, 2026-12-11)."""

    time: str                                   # "24:00" (midnight is the end of the day), "23:00"
    day: str                                    # "hoje", "amanhã", "no domingo", "num feriado"
    hours: str | None                           # DGEG's hours for that day, as written
    state: Literal["open", "closes", "closed"] | None   # None = no hours or unreadable: unknown


class StationDetails(BaseModel):
    """Everything known about one station (ADR-002, step 7)."""

    station_id: int
    name: str | None
    brand: str | None
    station_type: str | None
    usage: str | None                           # Pública / Privada
    address: str | None
    locality: str | None
    postal_code: str | None
    municipality: str | None
    district: str | None
    lat: float | None
    lon: float | None
    opening_hours: dict[str, str | None] | None  # weekdays / saturday / sunday / holiday
    hours_today: str | None                     # the entry that applies today
    open_now: bool | None                       # None = unknown format or no data; holidays not detected
    open_at: OpenAt | None = None               # only when the question names a time ("até à meia-noite?")
    services: list[str]
    payment_methods: list[str]
    prices: list[FuelPrice]                     # every fuel it sells
    details_as_of: date                         # when these attributes were last confirmed
    attribution: str = "Fonte: DGEG (Direção-Geral de Energia e Geologia)"


class ErseChunk(BaseModel):
    """One passage of an ERSE document (ADR-005). The model cites it as {doc:chunk_id}."""

    chunk_id: int
    kind: Literal["weekly_report", "explainer", "study"]
    title: str                                  # the document, with its date or week
    url: str
    published_on: date | None
    period_start: date | None = None            # weekly report: the week it covers
    period_end: date | None = None
    heading: str
    text: str                                   # numbers exactly as printed: answers are checked against it
    score: float                                # Reciprocal Rank Fusion score (higher = better)


class ErseSearchResult(BaseModel):
    """search_erse (ADR-005).

    status:
      ok          -> `chunks`, best first
      no_results  -> nothing in the ERSE documents matches; the agent says so, never answers from memory
    used_vectors: False when the embedding call failed and only full-text was used.
    stale:        the latest weekly report is older than 14 days (the weekly job failed).
    """

    status: Literal["ok", "no_results"]
    query: str
    chunks: list[ErseChunk] = Field(default_factory=list)
    used_vectors: bool = False
    stale: bool = False
    latest_week_end: date | None = None