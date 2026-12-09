"""worth_it tool (ADR-002): "compensa ir lá?".

For each candidate station, versus the reference (nearest) station:
    savings   = litres x (reference price - candidate price)
    fuel cost = extra km x consumption / 100 x candidate price
    net       = savings - fuel cost              -> worth it in money when net > 0
The extra time is reported, never priced: the user weighs it.

Extra km and minutes are ROUND TRIP (there and back) and use ROAD distances from
one OpenRouteService matrix call. If ORS is unavailable the tool says so
(status "unavailable") instead of guessing with straight-line distances.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import httpx

from agent import config
from agent.tools.ors import OrsError, road_matrix
from agent.tools.schemas import Location, RankedStation, WorthItOption, WorthItResult

_CENT = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def worth_it(origin: Location, reference: RankedStation, candidates: list[RankedStation],
             litres: float | None = None, consumption_l_100km: float | None = None,
             http: httpx.Client | None = None) -> WorthItResult:
    """Compare driving to each candidate with filling up at the reference station.

    Args:
        origin:              where the user starts (from geocode).
        reference:           the nearest station (CheapestNearbyResult.nearest).
        candidates:          stations to evaluate (e.g. CheapestNearbyResult.results).
        litres:              litres to fill; DEFAULT_LITRES when the user did not say.
        consumption_l_100km: car consumption; DEFAULT_CONSUMPTION_L_100KM when unknown.
        http:                injectable HTTP client (tests).
    """
    base = dict(origin=origin, reference=reference,
                litres=litres or config.DEFAULT_LITRES,
                consumption_l_100km=consumption_l_100km or config.DEFAULT_CONSUMPTION_L_100KM,
                litres_assumed=not litres, consumption_assumed=not consumption_l_100km)
    litres, consumption = base["litres"], base["consumption_l_100km"]

    # The reference itself is not a candidate.
    candidates = [c for c in candidates if c.station_id != reference.station_id]
    if not candidates:
        return WorthItResult(status="ok", **base)

    # One matrix call: origin -> [reference, candidate 1, candidate 2, ...]
    points = [(reference.lat, reference.lon)] + [(c.lat, c.lon) for c in candidates]
    try:
        distances, durations = road_matrix((origin.lat, origin.lon), points, http=http)
    except OrsError as exc:
        return WorthItResult(status="unavailable", message=str(exc), **base)

    ref_km, ref_min = distances[0], durations[0]
    if ref_km is None:
        return WorthItResult(status="unavailable", message="No road route to the reference station", **base)

    options: list[WorthItOption] = []
    for cand, km, minutes in zip(candidates, distances[1:], durations[1:]):
        if km is None:                       # no road route (e.g. island, closed road)
            continue
        # Round trip, and never negative: a candidate that is closer than the
        # reference by road simply costs no extra distance.
        extra_km = max(0.0, 2 * (km - ref_km))
        extra_min = max(0.0, 2 * (minutes - ref_min))

        price_diff = reference.price_eur - cand.price_eur
        savings = Decimal(str(litres)) * price_diff
        fuel_cost = (Decimal(str(round(extra_km, 3))) * Decimal(str(consumption)) / 100) * cand.price_eur
        net = savings - fuel_cost

        options.append(WorthItOption(
            station=cand,
            price_difference_eur=price_diff,
            savings_eur=_money(savings),
            extra_km=round(extra_km, 1),
            extra_minutes=round(extra_min),
            fuel_cost_eur=_money(fuel_cost),
            net_eur=_money(net),
            worth_it=net > 0,
        ))

    options.sort(key=lambda o: o.net_eur, reverse=True)       # best deal first
    return WorthItResult(status="ok", options=options, attribution=config.ORS_ATTRIBUTION, **base)