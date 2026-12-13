"""What the MCP tools return (ADR-008, decision 4): structured data for any client.

Written for models we do not control, so every value is explicit:
  * prices as exact decimal strings with their unit, never rounded (DGEG terms);
  * per price, when DGEG last updated it and whether it was read live or from the
    daily snapshot;
  * distances with their kind (straight line or by road);
  * every result carries `attribution`, the sources a client must show.
No tags and no "next" instructions: those are for our own chat model (ADR-004).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from agent.tools.schemas import FuelPrice, Location, StationPrice

Status = Literal["ok", "no_stations", "ambiguous", "not_found", "out_of_coverage", "unavailable",
                 "unknown_fuel", "not_allowed", "no_results", "rate_limited"]

UNITS = {"litre": "€/l", "kg": "€/kg", "m3": "€/m³"}
DGEG = "Fonte: DGEG (Direção-Geral de Energia e Geologia), precoscombustiveis.dgeg.gov.pt"
ORS = "Distâncias por estrada: © openrouteservice.org by HeiGIT"
OSM = "Localização: © OpenStreetMap contributors"


def with_brand(name: str | None, brand: str | None, station_id: int) -> str:
    """The station as people know it, as in the chat (agent/answer/render.station_name):
    "Anibal Antunes Bandeira,LDA (GALP)"."""
    name = " ".join((name or f"posto {station_id}").split())
    brand = (brand or "").strip()
    if brand and brand.lower() not in name.lower() and brand.lower() != "genérico":
        name = f"{name} ({brand})"
    return name


# -----------------------------------------------------------------------------
# Building blocks
# -----------------------------------------------------------------------------
class Place(BaseModel):
    """A resolved place. To choose between ambiguous places, call again with its coordinates."""

    name: str
    latitude: float
    longitude: float

    @classmethod
    def of(cls, location: Location) -> Place:
        return cls(name=location.label, latitude=location.lat, longitude=location.lon)


class Price(BaseModel):
    fuel: str                                   # "Gasóleo simples"
    price_eur: str                              # exact, as DGEG publishes it: "1.919"
    unit: str                                   # "€/l", "€/kg", "€/m³"
    updated_at: datetime                        # when DGEG last updated this price: show it
    read: Literal["live", "daily_snapshot"]     # live from DGEG, or from the last daily collection


def _price(fuel: str, unit: str | None, price: Decimal, updated_at: datetime, source: str) -> Price:
    return Price(fuel=fuel, price_eur=str(price), unit=UNITS.get(unit or "", "€"), updated_at=updated_at,
                 read="live" if source == "dgeg_live" else "daily_snapshot")


class Station(BaseModel):
    station_id: int                             # DGEG id: use it with get_station_info
    name: str                                   # with the brand when the name lacks it
    brand: str | None
    municipality: str | None
    latitude: float | None
    longitude: float | None
    price: Price

    @classmethod
    def fields_of(cls, s: StationPrice, fuel: str, unit: str | None, source: str) -> dict:
        return dict(station_id=s.station_id, name=with_brand(s.station_name, s.brand, s.station_id),
                    brand=s.brand, municipality=s.municipality, latitude=s.lat, longitude=s.lon,
                    price=_price(fuel, unit, s.price_eur, s.dgeg_updated_at, source))


class NearbyStation(Station):
    rank: int                                   # in the order of the result
    distance_km: float
    distance_kind: Literal["straight_line", "road"]


class RouteStation(Station):
    rank: int                                   # 1 = cheapest along the route
    km_from_start: float                        # where it is along the route
    detour_km: float | None                     # extra road km: start -> station -> end vs start -> end
    detour_minutes: int | None
    services: list[str]                         # DGEG's list: Cafetaria, Restaurante, WC...


# -----------------------------------------------------------------------------
# One result model per tool
# -----------------------------------------------------------------------------
class NearbyResult(BaseModel):
    status: Status
    message: str | None = None                  # what to tell the user when status is not ok
    place: Place | None = None
    options: list[Place] = Field(default_factory=list)          # status ambiguous: call again with one
    fuel: str | None = None
    radius_km: float | None = None
    sorted_by: Literal["price", "distance"] | None = None
    stations_in_radius: int = 0
    average_price_eur: str | None = None
    stations: list[NearbyStation] = Field(default_factory=list)
    attribution: str = DGEG


class RouteResult(BaseModel):
    status: Status
    message: str | None = None
    origin: Place | None = None
    destination: Place | None = None
    options: list[Place] = Field(default_factory=list)          # for the place that is ambiguous
    ambiguous: Literal["origin", "destination"] | None = None
    fuel: str | None = None
    route_km: float | None = None
    route_minutes: int | None = None
    corridor_km: float | None = None
    stations: list[RouteStation] = Field(default_factory=list)
    attribution: str = f"{DGEG}. {ORS}"


class Comparison(BaseModel):
    """Driving to `station` instead of filling up at the nearest one."""

    station: NearbyStation
    worth_it: bool                              # money only: the user weighs the extra time
    net_saving_eur: str                         # price saving minus the fuel burnt on the extra km
    price_saving_eur: str
    extra_km: float                             # round trip, by road
    extra_minutes: int
    detour_fuel_cost_eur: str


class WorthResult(BaseModel):
    status: Status
    message: str | None = None
    place: Place | None = None
    options: list[Place] = Field(default_factory=list)
    fuel: str | None = None
    nearest: NearbyStation | None = None        # the reference: no detour
    litres: float | None = None
    consumption_l_100km: float | None = None
    litres_assumed: bool = False                # say so when the user gave no value
    consumption_assumed: bool = False
    comparisons: list[Comparison] = Field(default_factory=list)
    attribution: str = f"{DGEG}. {ORS}"


class StationChoice(BaseModel):
    """One of several stations that match the name: call again with its station_id."""

    station_id: int
    name: str
    address: str | None
    locality: str | None
    municipality: str | None
    latitude: float | None
    longitude: float | None


class OpenAt(BaseModel):
    """Open at the time asked (computed from DGEG's hours for that day)."""

    time: str                                   # "24:00" is midnight, the end of the day
    day: str                                    # "hoje", "amanhã", "no domingo"...
    hours: str | None                           # DGEG's hours for that day
    state: Literal["open", "closes", "closed"] | None   # closes = it closes exactly then; None = unknown


class StationInfo(BaseModel):
    station_id: int
    name: str
    brand: str | None
    address: str | None
    locality: str | None
    postal_code: str | None
    municipality: str | None
    latitude: float | None
    longitude: float | None
    opening_hours: dict[str, str | None] | None   # weekdays / saturday / sunday / holiday
    hours_today: str | None
    open_now: bool | None                       # None = unknown; holidays are not detected
    open_at: OpenAt | None = None               # only when at_time was given
    services: list[str]
    payment_methods: list[str]
    prices: list[Price]
    details_as_of: date                         # when DGEG last confirmed these details


class StationResult(BaseModel):
    status: Status
    message: str | None = None
    options: list[StationChoice] = Field(default_factory=list)
    station: StationInfo | None = None
    attribution: str = DGEG


class Passage(BaseModel):
    """A passage of an ERSE document: quote or paraphrase it and cite title, date and link."""

    title: str
    url: str
    published_on: date | None
    heading: str
    text: str


class ErseResult(BaseModel):
    status: Status
    message: str | None = None
    passages: list[Passage] = Field(default_factory=list)
    stale: bool = False                         # the latest weekly report is over 14 days old: say so
    attribution: str = "Fonte: ERSE (Entidade Reguladora dos Serviços Energéticos), erse.pt"


def prices_of(prices: list[FuelPrice]) -> list[Price]:
    return [_price(p.fuel_name, p.unit, p.price_eur, p.dgeg_updated_at, p.source) for p in prices]
