"""Polyline decoding and positions/ETAs along a route."""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.7613
Point = tuple[float, float]  # (latitude, longitude)


def haversine_miles(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))


def decode_polyline(encoded: str, precision: int = 6) -> tuple[Point, ...]:
    values: list[int] = []
    current = shift = 0
    for char in encoded:
        chunk = ord(char) - 63
        current |= (chunk & 0x1F) << shift
        shift += 5
        if chunk < 0x20:
            values.append(~(current >> 1) if current & 1 else current >> 1)
            current = shift = 0
    factor = 10**precision
    points: list[Point] = []
    lat = lon = 0
    for d_lat, d_lon in zip(values[::2], values[1::2]):
        lat, lon = lat + d_lat, lon + d_lon
        points.append((lat / factor, lon / factor))
    return tuple(points)


def _interpolate(x: float, xs: Sequence[float], ys: Sequence[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    ratio = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[i - 1] + ratio * (ys[i] - ys[i - 1])


@dataclass(frozen=True)
class RoutePath:
    """A route polyline with cumulative miles and seconds at every vertex."""

    points: tuple[Point, ...]
    miles: tuple[float, ...]
    seconds: tuple[float, ...]
    lats: tuple[float, ...]
    lons: tuple[float, ...]

    @classmethod
    def build(
        cls,
        points: Sequence[Point],
        time_anchors: Sequence[tuple[int, float]],
        total_miles: float,
    ) -> "RoutePath":
        """`time_anchors` are (vertex index, seconds since departure) pairs from the router."""
        raw = [0.0]
        for a, b in zip(points, points[1:]):
            raw.append(raw[-1] + haversine_miles(a, b))
        scale = total_miles / raw[-1] if raw[-1] else 0.0
        miles = tuple(m * scale for m in raw)
        anchor_miles = [miles[i] for i, _ in time_anchors]
        anchor_seconds = [s for _, s in time_anchors]
        seconds = tuple(_interpolate(m, anchor_miles, anchor_seconds) for m in miles)
        lats, lons = zip(*points)
        return cls(tuple(points), miles, seconds, lats, lons)

    @property
    def length_miles(self) -> float:
        return self.miles[-1]

    def point_at(self, mile: float) -> Point:
        return _interpolate(mile, self.miles, self.lats), _interpolate(mile, self.miles, self.lons)

    def seconds_at(self, mile: float) -> float:
        return _interpolate(mile, self.miles, self.seconds)
