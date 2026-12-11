"""Thin OpenRouteService client (ADR-002): road distances and times.

Only what the tools need: a route (directions) and road distance matrices.
The API key goes in the Authorization header. Coordinates are [lon, lat].
"""

from __future__ import annotations

import httpx

from agent import config


class OrsError(RuntimeError):
    """OpenRouteService is not configured, refused the request, or failed."""


def _post(path: str, body: dict, http: httpx.Client | None) -> dict:
    """POST to ORS with the key, mapping every failure to OrsError."""
    if not config.ORS_API_KEY:
        raise OrsError("ORS_API_KEY is not set")
    owns_client = http is None
    http = http or httpx.Client()
    try:
        response = http.post(f"{config.ORS_BASE_URL}{path}", json=body,
                             headers={"Authorization": config.ORS_API_KEY}, timeout=20.0)
    except httpx.TransportError as exc:
        raise OrsError(f"OpenRouteService unreachable: {exc}") from exc
    finally:
        if owns_client:
            http.close()
    if response.status_code == 429:
        raise OrsError("OpenRouteService daily or per-minute quota exceeded")
    if response.status_code >= 400:
        raise OrsError(f"OpenRouteService HTTP {response.status_code}: {response.text[:200]}")
    return response.json()


def matrix(points: list[tuple[float, float]], sources: list[int], destinations: list[int],
           http: httpx.Client | None = None) -> tuple[list[list[float | None]], list[list[float | None]]]:
    """Road km and minutes between `points` (lat, lon): one row per source, one column
    per destination. None = no road route."""
    data = _post("/matrix/driving-car", {
        "locations": [[lon, lat] for lat, lon in points],   # ORS expects [lon, lat]
        "sources": sources,
        "destinations": destinations,
        "metrics": ["distance", "duration"],
        "units": "km",
    }, http)
    minutes = [[None if s is None else s / 60 for s in row] for row in data["durations"]]
    return data["distances"], minutes


def road_matrix(origin: tuple[float, float], destinations: list[tuple[float, float]],
                http: httpx.Client | None = None) -> tuple[list[float | None], list[float | None]]:
    """Road distance (km) and driving time (minutes) from `origin` to each destination.

    Args:
        origin:       (lat, lon) of the starting point.
        destinations: list of (lat, lon).
        http:         injectable HTTP client (tests).

    Returns:
        (distances_km, durations_min), aligned with `destinations`. None = no road route.
    """
    points = [origin, *destinations]
    km, minutes = matrix(points, [0], list(range(1, len(points))), http)
    return km[0], minutes[0]


def directions(origin: tuple[float, float], destination: tuple[float, float],
               http: httpx.Client | None = None, via: tuple[float, float] | None = None) -> tuple[dict, float, float]:
    """Driving route between two (lat, lon) points, through `via` if given (a station:
    the route with its detour, for the map).

    Returns (GeoJSON LineString geometry, route km, route minutes).
    """
    stops = [origin, via, destination] if via else [origin, destination]
    data = _post("/directions/driving-car/geojson", {
        "coordinates": [[lon, lat] for lat, lon in stops],   # ORS expects [lon, lat]
    }, http)
    feature = data["features"][0]
    summary = feature["properties"]["summary"]
    return feature["geometry"], summary["distance"] / 1000, summary["duration"] / 60