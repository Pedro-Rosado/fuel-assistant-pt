"""Lines for the map (ADR-007): a road route has thousands of points, a map needs a few hundred.

OpenRouteService returns a 600 km route with some 10 000 points. Sent as they are, three
of them would weigh more than the rest of the page. Douglas-Peucker keeps the points that
shape the line and drops the ones in between; the tolerance doubles until the line fits.
"""

from __future__ import annotations

import math

MAX_POINTS = 1000             # per line: follows the roads when zoomed on a detour, ~18 KB of JSON
START_TOLERANCE_DEG = 0.0001  # ~10 m: the smallest tolerance tried, for short routes
SIZE_TO_TOLERANCE = 12000     # a 600 km route (~5 degrees) starts at ~0.0004 degrees, ~40 m


def _douglas_peucker(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """The points to keep: the ends, and every point further than `tolerance` from the
    straight line between the points kept around it. Iterative (no recursion limit)."""
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (y1, x1), (y2, x2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        worst, index = 0.0, None
        for i in range(first + 1, last):
            y, x = points[i]
            # distance from the point to the chord (or to its start, if the chord is a point)
            d = abs(dy * (x - x1) - dx * (y - y1)) / norm if norm else math.hypot(x - x1, y - y1)
            if d > worst:
                worst, index = d, i
        if index is not None and worst > tolerance:
            keep[index] = True
            stack += [(first, index), (index, last)]
    return [p for p, k in zip(points, keep) if k]


def simplify(coordinates: list[list[float]], max_points: int = MAX_POINTS) -> list[tuple[float, float]]:
    """GeoJSON coordinates ([lon, lat], ...) -> at most `max_points` (lat, lon) points, as
    Leaflet draws them, rounded to 5 decimals (about 1 m)."""
    points: list[tuple[float, float]] = []
    for lon, lat, *_ in coordinates:
        point = (round(lat, 5), round(lon, 5))
        if not points or point != points[-1]:             # repeated points add nothing
            points.append(point)
    if len(points) <= 2:
        return points
    # Start near the tolerance the line will need (its size / SIZE_TO_TOLERANCE): a long
    # route then fits in one or two passes instead of five (0.4 s -> 0.05 s for 600 km).
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    size = math.hypot(max(lats) - min(lats), max(lons) - min(lons))
    tolerance = max(START_TOLERANCE_DEG, size / SIZE_TO_TOLERANCE)
    while True:
        kept = _douglas_peucker(_radial(points, tolerance), tolerance)
        if len(kept) <= max_points:
            return kept
        tolerance *= 2


def _radial(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Drop the points closer than `tolerance` to the last point kept: a cheap first pass
    that leaves Douglas-Peucker far fewer points to look at. The ends are always kept."""
    kept = [points[0]]
    for point in points[1:-1]:
        if math.hypot(point[0] - kept[-1][0], point[1] - kept[-1][1]) > tolerance:
            kept.append(point)
    kept.append(points[-1])
    return kept