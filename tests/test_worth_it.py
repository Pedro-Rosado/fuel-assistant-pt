"""Tests for worth_it. OpenRouteService is faked, so no key and no database are needed."""

import json
from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from agent import config
from agent.tools.schemas import Location, RankedStation
from agent.tools.worth_it import worth_it

ORIGIN = Location(label="NorteShopping", lat=41.1805, lon=-8.6557, source="nominatim")


def _station(station_id: int, price: str, rank: int) -> RankedStation:
    return RankedStation(
        station_id=station_id, fuel_id=2101, price_eur=Decimal(price),
        dgeg_updated_at=datetime(2026, 12, 9, 8, 30, tzinfo=timezone.utc),
        station_name=f"Posto {station_id}", brand="Teste", municipality="Matosinhos",
        lat=41.18 + station_id / 100, lon=-8.65, rank=rank, distance_km=1.0,
        distance_kind="straight_line",
    )


REFERENCE = _station(1, "2.081", rank=3)      # nearest, expensive
CHEAP_FAR = _station(2, "1.919", rank=1)      # 16.2 cents cheaper, a bit further
CHEAP_NEAR = _station(3, "2.061", rank=2)     # 2 cents cheaper, a bit further


def _fake_ors(distances_km: list[float], durations_s: list[float], status: int = 200):
    """An ORS stand-in that also records the request body."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers.get("Authorization")
        if status != 200:
            return httpx.Response(status, json={"error": "nope"})
        return httpx.Response(200, json={"distances": [distances_km], "durations": [durations_s]})

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", "test-key")


def test_formula_round_trip_and_time_shown_not_priced():
    # Road: reference 1 km / 2 min; cheap_far 4 km / 6 min; cheap_near 1.5 km / 3 min
    http, seen = _fake_ors([1.0, 4.0, 1.5], [120, 360, 180])
    result = worth_it(ORIGIN, REFERENCE, [CHEAP_FAR, CHEAP_NEAR], litres=40, consumption_l_100km=6.5, http=http)

    assert result.status == "ok"
    best = result.options[0]
    assert best.station.station_id == 2
    assert best.extra_km == 6.0                          # 2 x (4 - 1), round trip
    assert best.extra_minutes == 8                       # 2 x (6 - 2)
    assert best.savings_eur == Decimal("6.48")           # 40 x 0.162
    assert best.fuel_cost_eur == Decimal("0.75")         # 6 x 6.5/100 x 1.919
    assert best.net_eur == Decimal("5.73")
    assert best.worth_it is True

    small = result.options[1]                            # 2 cents cheaper, 1 km extra
    assert small.savings_eur == Decimal("0.80")
    assert small.net_eur == Decimal("0.67")              # 0.80 - 1 x 0.065 x 2.061


def test_not_worth_it_when_detour_eats_the_savings():
    http, _ = _fake_ors([1.0, 15.0], [120, 1500])        # 28 km extra round trip
    result = worth_it(ORIGIN, REFERENCE, [CHEAP_NEAR], litres=40, http=http)
    assert result.options[0].worth_it is False


def test_defaults_are_used_and_reported():
    http, _ = _fake_ors([1.0, 2.0], [120, 240])
    result = worth_it(ORIGIN, REFERENCE, [CHEAP_FAR], http=http)
    assert result.litres == config.DEFAULT_LITRES
    assert result.consumption_l_100km == config.DEFAULT_CONSUMPTION_L_100KM
    assert result.litres_assumed and result.consumption_assumed     # the answer must say so


def test_one_matrix_call_with_lon_lat_order_and_key():
    http, seen = _fake_ors([1.0, 2.0, 3.0], [60, 120, 180])
    worth_it(ORIGIN, REFERENCE, [CHEAP_FAR, CHEAP_NEAR], http=http)
    assert seen["body"]["locations"][0] == [ORIGIN.lon, ORIGIN.lat]      # [lon, lat]
    assert seen["body"]["sources"] == [0]
    assert seen["body"]["destinations"] == [1, 2, 3]
    assert seen["auth"] == "test-key"


def test_reference_is_not_its_own_candidate():
    http, _ = _fake_ors([1.0], [60])
    result = worth_it(ORIGIN, REFERENCE, [REFERENCE], http=http)
    assert result.status == "ok" and result.options == []


def test_quota_exceeded_is_reported_not_guessed():
    http, _ = _fake_ors([], [], status=429)
    result = worth_it(ORIGIN, REFERENCE, [CHEAP_FAR], http=http)
    assert result.status == "unavailable"
    assert "quota" in result.message


def test_missing_key_is_reported(monkeypatch):
    monkeypatch.setattr(config, "ORS_API_KEY", None)
    result = worth_it(ORIGIN, REFERENCE, [CHEAP_FAR])
    assert result.status == "unavailable"