"""Route options: Valhalla truck routing, with via-point detours and a long-haul fallback."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from math import cos, radians, sqrt
from typing import Any

from planner.clients.errors import NoRouteError, UpstreamError
from planner.clients.http import request_json
from planner.domain.geo import Point, RoutePath, decode_polyline, haversine_miles

VALHALLA_URL = "https://valhalla1.openstreetmap.de/route"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"
VALHALLA_TOO_LONG = 154
METERS_PER_MILE = 1609.344
MILES_PER_DEGREE = 69.0

WANTED_ROUTES = 3
DETOUR_FRACTION = 0.15
DETOUR_MIN_MILES, DETOUR_MAX_MILES = 8.0, 80.0
DETOUR_MAX_STRETCH = 1.5
DUPLICATE_WITHIN_MILES = 2.0
DUPLICATE_PROBES = 20
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Route:
    path: RoutePath
    distance_miles: float
    duration_s: float
    profile: str  # "truck", or "car" when the truck router cannot serve the trip


class _TooLong(Exception):
    pass


def is_near_duplicate(candidate: Route, other: Route) -> bool:
    """True when every probe point on `candidate` lies close to `other`."""
    length = candidate.path.length_miles
    probes = (candidate.path.point_at(length * i / DUPLICATE_PROBES) for i in range(1, DUPLICATE_PROBES))
    dense = [other.path.point_at(m) for m in range(0, int(other.path.length_miles) + 1)]
    return all(min(haversine_miles(p, q) for q in dense) <= DUPLICATE_WITHIN_MILES for p in probes)


def _detour_points(route: Route) -> tuple[Point, Point]:
    """Two points either side of the route's midpoint, at right angles to its direction."""
    start, end = route.path.points[0], route.path.points[-1]
    lat, lon = route.path.point_at(route.distance_miles / 2)
    lon_scale = cos(radians(lat))
    north, east = end[0] - start[0], (end[1] - start[1]) * lon_scale
    norm = sqrt(north**2 + east**2) or 1.0
    offset = min(max(route.distance_miles * DETOUR_FRACTION, DETOUR_MIN_MILES), DETOUR_MAX_MILES)
    d_lat = east / norm * offset / MILES_PER_DEGREE
    d_lon = -north / norm * offset / MILES_PER_DEGREE / lon_scale
    return (lat + d_lat, lon + d_lon), (lat - d_lat, lon - d_lon)


def _parse_valhalla(trip: dict) -> Route:
    points: list[Point] = []
    anchors: list[tuple[int, float]] = [(0, 0.0)]
    elapsed = 0.0
    for leg in trip["legs"]:
        offset = len(points)
        points.extend(decode_polyline(leg["shape"]))
        for maneuver in leg["maneuvers"]:
            elapsed += maneuver["time"]
            anchors.append((offset + maneuver["end_shape_index"], elapsed))
    miles, seconds = trip["summary"]["length"], trip["summary"]["time"]
    return Route(RoutePath.build(points, anchors, miles), miles, seconds, "truck")


def _parse_osrm(route: dict) -> Route:
    points = decode_polyline(route["geometry"])
    anchors, elapsed, index = [(0, 0.0)], 0.0, 0
    for leg in route["legs"]:
        for duration in leg["annotation"]["duration"]:
            elapsed, index = elapsed + duration, index + 1
            anchors.append((min(index, len(points) - 1), elapsed))
    miles = route["distance"] / METERS_PER_MILE
    return Route(RoutePath.build(points, anchors, miles), miles, route["duration"], "car")


class Router:
    def __init__(self, session: Any) -> None:
        self._session = session

    def truck_routes(self, origin: Point, destination: Point, via: Point | None = None) -> list[Route]:
        stops = [{"lat": origin[0], "lon": origin[1]}, {"lat": destination[0], "lon": destination[1]}]
        if via:
            stops.insert(1, {"lat": via[0], "lon": via[1], "type": "through"})
        body = {"locations": stops, "costing": "truck", "units": "miles", "alternates": 0 if via else 2}
        status, data = request_json(self._session, "routing", "POST", VALHALLA_URL, json=body)
        if status >= 400:
            if data.get("error_code") == VALHALLA_TOO_LONG:
                raise _TooLong
            raise NoRouteError("No truck route was found between those points.")
        trips = [data["trip"], *(a["trip"] for a in data.get("alternates", []))]
        return [_parse_valhalla(trip) for trip in trips]

    def car_routes(self, origin: Point, destination: Point, via: Point | None = None) -> list[Route]:
        stops = [p for p in (origin, via, destination) if p]
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in stops)
        params = {
            "overview": "full",
            "geometries": "polyline6",
            "annotations": "duration",
            "alternatives": "false" if via else "3",
        }
        status, data = request_json(self._session, "routing", "GET", OSRM_URL + coords, params=params)
        if status >= 400 or data.get("code") != "Ok":
            raise NoRouteError("No driving route was found between those points.")
        return [_parse_osrm(route) for route in data["routes"]]

    def options(self, origin: Point, destination: Point) -> list[Route]:
        """Up to three distinct routes; fewer if no sensible third option exists."""
        try:
            fetch = self.truck_routes
            routes = fetch(origin, destination)
        except _TooLong:
            fetch = self.car_routes
            routes = fetch(origin, destination)
        distinct = self._distinct([], routes)
        if len(distinct) < WANTED_ROUTES:
            distinct = self._distinct(distinct, self._detours(fetch, origin, destination, distinct[0]))
        return distinct[:WANTED_ROUTES]

    def _detours(self, fetch: Any, origin: Point, destination: Point, primary: Route) -> list[Route]:
        def attempt(via: Point) -> list[Route]:
            try:
                return fetch(origin, destination, via)
            except (_TooLong, NoRouteError, UpstreamError) as error:
                logger.info("detour via %s skipped: %r", via, error)
                return []

        with ThreadPoolExecutor(max_workers=2) as pool:
            found = [route for routes in pool.map(attempt, _detour_points(primary)) for route in routes]
        limit = primary.duration_s * DETOUR_MAX_STRETCH
        return sorted((r for r in found if r.duration_s <= limit), key=lambda r: r.duration_s)

    @staticmethod
    def _distinct(kept: list[Route], candidates: list[Route]) -> list[Route]:
        result = list(kept)
        for route in candidates:
            if not any(is_near_duplicate(route, other) for other in result):
                result = [*result, route]
        return result
