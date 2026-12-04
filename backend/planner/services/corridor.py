"""Heatmap sample cells covering a band either side of every route."""

from collections.abc import Sequence
from math import cos, radians

from planner.clients.routing import Route
from planner.domain.geo import Point

MIN_SPACING_MILES = 25.0
SAMPLES_PER_ROUTE = 20
LATERAL_OFFSET_MILES = 25.0
GRID_DEGREES = 0.4
MILES_PER_DEGREE = 69.0


def _snap(value: float) -> float:
    return round(round(value / GRID_DEGREES) * GRID_DEGREES, 2)


def corridor_points(routes: Sequence[Route]) -> tuple[Point, ...]:
    """Evenly gridded points, so heatmap density does not pile up where routes overlap."""
    cells: set[Point] = set()
    for route in routes:
        length = route.path.length_miles
        spacing = max(MIN_SPACING_MILES, length / SAMPLES_PER_ROUTE)
        for step in range(int(length // spacing) + 2):
            lat, lon = route.path.point_at(step * spacing)
            d_lat = LATERAL_OFFSET_MILES / MILES_PER_DEGREE
            d_lon = d_lat / cos(radians(lat))
            for dy, dx in ((0, 0), (d_lat, 0), (-d_lat, 0), (0, d_lon), (0, -d_lon)):
                cells.add((_snap(lat + dy), _snap(lon + dx)))
    return tuple(sorted(cells))
