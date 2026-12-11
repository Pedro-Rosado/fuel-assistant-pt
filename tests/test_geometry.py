"""Lines for the map (agent/tools/geometry.py): pure, no network."""

import math

from agent.tools.geometry import simplify


def test_lon_lat_becomes_lat_lon_and_the_ends_are_kept():
    line = simplify([[-8.83, 41.69], [-8.5, 40.0], [-7.93, 37.02]])
    assert line[0] == (41.69, -8.83) and line[-1] == (37.02, -7.93)


def test_a_straight_line_needs_only_its_ends():
    points = [[-8.6 + i / 1000, 41.0] for i in range(500)]
    assert simplify(points) == [(41.0, -8.6), (41.0, round(-8.6 + 499 / 1000, 5))]


def test_repeated_points_are_dropped():
    assert simplify([[-8.6, 41.0], [-8.6, 41.0], [-8.5, 41.1]]) == [(41.0, -8.6), (41.1, -8.5)]


def test_a_long_winding_route_fits_the_limit_and_keeps_its_shape():
    # 600 km of road with 2 km bends, as OpenRouteService returns it: 15 000 points
    points = [[-8.83 + i * 0.9 / 15000 + 0.02 * math.sin(i / 200), 41.69 - i * 4.67 / 15000]
              for i in range(15000)]
    line = simplify(points, max_points=400)
    assert 50 < len(line) <= 400                       # the bends are kept, the noise between them is not
    first, last = points[0], points[-1]
    assert line[0] == (round(first[1], 5), round(first[0], 5))
    assert line[-1] == (round(last[1], 5), round(last[0], 5))