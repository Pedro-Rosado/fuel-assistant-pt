"""Thin OpenRouteService client (ADR-002): road distances and times.

Only what the tools need: one matrix call (one origin -> many destinations).
The API key goes in the Authorization header. Coordinates are [lon, lat].
"""

from __future__ import annotations

import httpx

from agent import config


class OrsError(RuntimeError):
    """OpenRouteService is not configured, refused the request, or failed."""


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
    if not config.ORS_API_KEY:
        raise OrsError("ORS_API_KEY is not set")

    points = [origin, *destinations]
    body = {
        "locations": [[lon, lat] for lat, lon in points],   # ORS expects [lon, lat]
        "sources": [0],
        "destinations": list(range(1, len(points))),
        "metrics": ["distance", "duration"],
        "units": "km",
    }
    owns_client = http is None
    http = http or httpx.Client()
    try:
        response = http.post(
            f"{config.ORS_BASE_URL}/matrix/driving-car",
            json=body,
            headers={"Authorization": config.ORS_API_KEY},
            timeout=20.0,
        )
    except httpx.TransportError as exc:
        raise OrsError(f"OpenRouteService unreachable: {exc}") from exc
    finally:
        if owns_client:
            http.close()

    if response.status_code == 429:
        raise OrsError("OpenRouteService daily or per-minute quota exceeded")
    if response.status_code >= 400:
        raise OrsError(f"OpenRouteService HTTP {response.status_code}: {response.text[:200]}")

    data = response.json()
    distances = data["distances"][0]
    durations = [None if s is None else s / 60 for s in data["durations"][0]]   # seconds -> min
    return distances, durations