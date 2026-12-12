"""Evidence: everything the tools returned in the current turn, indexed for the
validator and the renderer (ADR-004).

Only values that appear here may reach the user. The model refers to them with
tags such as {price:65231:2101}; anything it cannot point to does not exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from datetime import datetime

from agent.tools.schemas import (CheapestNearbyResult, CheapestOnRouteResult, ErseChunk, ErseSearchResult,
                                 FindStationResult, GeocodeResult, LivePricesResult, OpenAt, StationDetails,
                                 WorthItOption, WorthItResult)
from agent.tools.text import station_labels


@dataclass
class PriceFact:
    price_eur: Decimal
    unit: str | None                 # litre | kg | m3 | None (unknown)
    updated_at: datetime             # DGEG "DataAtualizacao"
    source: str                      # dgeg_live | database_snapshot


@dataclass
class WorthFact:
    """One "compensa?" option with everything the answer must state: from where,
    compared with which station, and which values were assumed."""

    option: WorthItOption
    litres: float
    consumption: float
    litres_assumed: bool
    consumption_assumed: bool
    reference_name: str              # the nearest station, the comparison
    origin_label: str                # where the trip starts
    origin_is_user: bool             # the user's shared location


@dataclass
class Evidence:
    """Facts by key. Later tool results overwrite earlier ones for the same key."""

    stations: dict[int, dict] = field(default_factory=dict)          # name, brand, address, lat, lon, ...
    prices: dict[tuple[int, int], PriceFact] = field(default_factory=dict)
    distances: dict[int, str] = field(default_factory=dict)          # rendered text, kind included
    detours: dict[int, tuple[float | None, int | None]] = field(default_factory=dict)
    worth: dict[int, WorthFact] = field(default_factory=dict)
    hours: dict[int, tuple[str | None, bool | None]] = field(default_factory=dict)
    open: dict[int, OpenAt] = field(default_factory=dict)          # open at the time asked ({open:ID})
    services: dict[int, list[str]] = field(default_factory=dict)
    docs: dict[int, ErseChunk] = field(default_factory=dict)         # ERSE passages by chunk_id (ADR-005)

    # Signals for the response type and the fallback
    ambiguous: list[str] = field(default_factory=list)               # options to offer
    pending_place: GeocodeResult | None = None                       # ambiguous place, with coordinates
    pending_station: FindStationResult | None = None                 # ambiguous station, with ids
    missing_input: bool = False                                      # e.g. no location at all
    unavailable: list[str] = field(default_factory=list)             # why data is missing
    used_osm: bool = False
    used_ors: bool = False
    used_snapshot: bool = False
    erse_stale: bool = False                                         # the weekly report is over 14 days old
    results: list = field(default_factory=list)                      # raw, in call order (fallback)

    # ------------------------------------------------------------------
    def _station(self, station_id: int, **attrs) -> None:
        if isinstance(attrs.get("name"), str):              # DGEG names come with double spaces
            attrs["name"] = " ".join(attrs["name"].split())   # "PLENERGY -  MATOSINHOS I"
        current = self.stations.setdefault(station_id, {})
        current.update({k: v for k, v in attrs.items() if v is not None})

    def _price(self, station_id: int, fuel_id: int, price: Decimal, unit: str | None,
               updated_at: datetime, source: str) -> None:
        self.prices[(station_id, fuel_id)] = PriceFact(price, unit, updated_at, source)
        self.used_snapshot |= source == "database_snapshot"

    # ------------------------------------------------------------------
    def add(self, result) -> None:
        """Index one tool result."""
        self.results.append(result)

        if isinstance(result, GeocodeResult):
            if result.status == "ambiguous":
                self.ambiguous = [c.label for c in result.candidates]
                self.pending_place = result                          # memory: the click is resolved by code
            elif result.status == "not_found":
                self.missing_input = True
            elif result.status == "out_of_coverage":
                self.unavailable.append("outside mainland Portugal (no DGEG data)")
            loc = result.location
            self.used_osm |= bool(loc and loc.source == "nominatim")

        elif isinstance(result, FindStationResult):
            if result.status == "ambiguous":
                self.ambiguous = station_labels(result.candidates)
                self.pending_station = result                        # memory: the click is resolved by code
            elif result.status == "not_found":
                self.missing_input = True
            for s in ([result.station] if result.station else []) + result.candidates:
                self._station(s.station_id, name=s.name, brand=s.brand, address=s.address,
                              locality=s.locality, municipality=s.municipality, lat=s.lat, lon=s.lon)

        elif isinstance(result, LivePricesResult):
            for p in result.prices:
                self._station(p.station_id, name=p.station_name, brand=p.brand, municipality=p.municipality,
                              lat=p.lat, lon=p.lon)
                self._price(p.station_id, p.fuel_id, p.price_eur, None, p.dgeg_updated_at, result.source)

        elif isinstance(result, CheapestNearbyResult):
            self.used_osm |= result.location.source == "nominatim"
            for s in result.results + ([result.nearest] if result.nearest else []):
                self._station(s.station_id, name=s.station_name, brand=s.brand, municipality=s.municipality,
                              lat=s.lat, lon=s.lon)
                self._price(s.station_id, s.fuel_id, s.price_eur, result.unit, s.dgeg_updated_at, result.source)
                kind = "em linha reta" if s.distance_kind == "straight_line" else "por estrada"
                self.distances[s.station_id] = f"{_num(s.distance_km, 1)} km {kind}"

        elif isinstance(result, CheapestOnRouteResult):
            self.used_ors = True
            if result.status == "unavailable":
                self.unavailable.append(result.message or "route unavailable")
            for s in result.results:
                self._station(s.station_id, name=s.station_name, brand=s.brand, municipality=s.municipality,
                              lat=s.lat, lon=s.lon)
                self._price(s.station_id, s.fuel_id, s.price_eur, result.unit, s.dgeg_updated_at,
                            result.source or "dgeg_live")
                self.distances[s.station_id] = f"ao km {_num(s.km_from_start, 1)} do percurso"
                self.detours[s.station_id] = (s.detour_km, s.detour_minutes)
                self.services[s.station_id] = s.services

        elif isinstance(result, WorthItResult):
            self.used_ors = True
            if result.status == "unavailable":
                self.unavailable.append(result.message or "road distances unavailable")
            for o in result.options:
                self._station(o.station.station_id, name=o.station.station_name, brand=o.station.brand,
                              lat=o.station.lat, lon=o.station.lon)
                # the extra drive is a detour too: models cite it as {detour:ID} (run 2026-12-11)
                self.detours.setdefault(o.station.station_id, (o.extra_km, o.extra_minutes))
                self.worth[o.station.station_id] = WorthFact(
                    option=o, litres=result.litres, consumption=result.consumption_l_100km,
                    litres_assumed=result.litres_assumed, consumption_assumed=result.consumption_assumed,
                    reference_name=result.reference.station_name, origin_label=result.origin.label,
                    origin_is_user=result.origin.source == "shared")

        elif isinstance(result, ErseSearchResult):
            for chunk in result.chunks:
                self.docs[chunk.chunk_id] = chunk
            self.erse_stale |= result.stale

        elif isinstance(result, StationDetails):
            self._station(result.station_id, name=result.name, brand=result.brand, address=result.address,
                          locality=result.locality, municipality=result.municipality, lat=result.lat, lon=result.lon)
            for p in result.prices:
                self._price(result.station_id, p.fuel_id, p.price_eur, p.unit, p.dgeg_updated_at, p.source)
            self.hours[result.station_id] = (result.hours_today, result.open_now)
            if result.open_at is not None:
                self.open[result.station_id] = result.open_at
            self.services[result.station_id] = result.services

    @property
    def has_data(self) -> bool:
        """True when at least one station fact or ERSE passage is known."""
        return bool(self.stations or self.docs)


def _num(value: float | Decimal, decimals: int) -> str:
    """Portuguese number: 3.96 -> '4,0' (1 decimal), Decimal('1.919') -> '1,919'."""
    return f"{value:.{decimals}f}".replace(".", ",")