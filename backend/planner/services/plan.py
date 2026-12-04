"""Turns a trip request into scored routes, a recommendation and heatmap data."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Any

from planner.clients.routing import WANTED_ROUTES, Route
from planner.clients.weather import GRID_STEPS_DEGREES, cell_of, choose_grid
from planner.domain.checkpoints import sample_miles
from planner.domain.geo import Point
from planner.domain.ranking import RouteSummary, rank, summarize
from planner.domain.risk import (
    RAIN_NO_TRAVEL_ABOVE_IN,
    SNOW_NO_TRAVEL_ABOVE_IN,
    WIND_NO_TRAVEL_MPH,
    RiskLevel,
    Weather,
    assess,
)
from planner.services.corridor import corridor_points

HEATMAP_HOURS = 48
FORECAST_HORIZON = timedelta(days=15)
PAST_TOLERANCE = timedelta(hours=1)
GEOMETRY_SPACING_MILES = 0.3
HEAT_FLOOR_GUST_MPH = 15.0  # ordinary breeze adds no heat
HOUR = timedelta(hours=1)
ROUTE_IDS = "ABC"
MILES_PER_DEGREE = 69


class TripTooLate(Exception):
    """The departure or arrival falls outside the available forecast."""


@dataclass(frozen=True)
class _Forecast:
    start: datetime
    grid: float
    series: dict

    def at(self, point: Point, moment: datetime) -> Weather:
        """Hourly precipitation and gusts describe the preceding hour, so read the next mark."""
        return self.series[cell_of(point, self.grid)][ceil((moment - self.start) / HOUR)]


@dataclass(frozen=True)
class TripRequest:
    origin: Point
    destination: Point
    departure: datetime  # timezone-aware
    load_lb: float
    interval_miles: int


def _iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _check_window(departure: datetime, longest: timedelta, now: datetime) -> None:
    if departure < now - PAST_TOLERANCE:
        raise TripTooLate("Departure is in the past. Choose a current or future time.")
    if departure + max(longest, HEATMAP_HOURS * HOUR) > now + FORECAST_HORIZON:
        raise TripTooLate("That trip runs past the forecast range. Choose a departure within the next 12 days.")


def _geometry(route: Route) -> list[list[float]]:
    kept = [route.path.points[0]]
    last_mile = 0.0
    for point, mile in zip(route.path.points, route.path.miles):
        if mile - last_mile >= GEOMETRY_SPACING_MILES:
            kept, last_mile = [*kept, point], mile
    kept = [*kept, route.path.points[-1]]
    return [[round(lon, 5), round(lat, 5)] for lat, lon in kept]


def _checkpoint(route: Route, sample: Any, request: TripRequest, forecast: _Forecast) -> tuple[RiskLevel, dict]:
    lat, lon = route.path.point_at(sample.mile)
    eta = request.departure + timedelta(seconds=route.path.seconds_at(sample.mile))
    weather = forecast.at((lat, lon), eta)
    result = assess(weather, request.load_lb)
    return result.level, {
        "mile": round(sample.mile, 1),
        "covers_miles": round(sample.covers_miles, 2),
        "lat": round(lat, 5),
        "lon": round(lon, 5),
        "eta": _iso(eta),
        "level": int(result.level),
        "drivers": list(result.drivers),
        "load_rule": result.load_rule,
        "wind_mph": round(weather.wind_mph, 1),
        "gust_mph": round(weather.gust_mph, 1),
        "rain_in": round(weather.rain_in, 3),
        "snow_in": round(weather.snow_in, 2),
    }


def _score(route: Route, samples: Sequence, request: TripRequest, forecast: _Forecast) -> tuple[RouteSummary, dict]:
    scored = [_checkpoint(route, s, request, forecast) for s in samples]
    summary = summarize([(level, s.covers_miles) for (level, _), s in zip(scored, samples)], route.duration_s)
    return summary, {
        "profile": route.profile,
        "distance_miles": round(route.distance_miles, 1),
        "duration_s": round(route.duration_s),
        "arrival": _iso(request.departure + timedelta(seconds=route.duration_s)),
        "miles_by_level": [round(m, 2) for m in summary.miles_by_level],
        "average_risk": round(summary.average_risk, 3),
        "max_level": max(int(level) for level, _ in scored),
        "checkpoints": [checkpoint for _, checkpoint in scored],
        "geometry": _geometry(route),
    }


def _intensity(weather: Weather) -> float:
    """Continuous 0-1 hazard for the heatmap; 1 means a No Travel threshold is reached."""
    wind = (weather.gust_mph - HEAT_FLOOR_GUST_MPH) / (WIND_NO_TRAVEL_MPH - HEAT_FLOOR_GUST_MPH)
    ratios = (wind, weather.rain_in / RAIN_NO_TRAVEL_ABOVE_IN, weather.snow_in / SNOW_NO_TRAVEL_ABOVE_IN)
    return round(min(max(0.0, *ratios), 1.0), 3)


def _heatmap(points: Sequence[Point], request: TripRequest, forecast: _Forecast) -> dict:
    moments = [request.departure + h * HOUR for h in range(HEATMAP_HOURS + 1)]
    rows = []
    for lat, lon in points:
        hours = [forecast.at((lat, lon), moment) for moment in moments]
        rows.append(
            {
                "lat": lat,
                "lon": lon,
                "intensity": [_intensity(w) for w in hours],
                "level": [int(assess(w, request.load_lb).level) for w in hours],
            }
        )
    return {"start": _iso(request.departure.astimezone(UTC)), "points": rows}


def _warnings(routes: Sequence[Route], summaries: Sequence[RouteSummary], grid: float) -> list[str]:
    warnings = []
    if grid > GRID_STEPS_DEGREES[0]:
        miles = round(grid * MILES_PER_DEGREE)
        warnings.append(
            f"Long trip: weather resolution is reduced to about {miles} miles "
            "to stay within the free forecast service's limits."
        )
    if all(s.no_travel_miles > 0 for s in summaries):
        warnings.append("Every route has No Travel conditions. Delay the departure if you can.")
    if any(r.profile == "car" for r in routes):
        warnings.append(
            "This trip exceeds the free truck router's distance limit, so these routes are "
            "not truck-specific. Check height, weight and road restrictions."
        )
    if len(routes) < WANTED_ROUTES:
        warnings.append(f"Only {len(routes)} distinct route(s) could be found for this trip.")
    return warnings


def build_plan(request: TripRequest, router: Any, weather: Any, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    _check_window(request.departure, timedelta(0), now)
    routes = router.options(request.origin, request.destination)
    longest = timedelta(seconds=max(r.duration_s for r in routes))
    _check_window(request.departure, longest, now)

    samples = [sample_miles(r.distance_miles, request.interval_miles) for r in routes]
    corridor = corridor_points(routes)
    wanted = [*corridor, *(r.path.point_at(s.mile) for r, group in zip(routes, samples) for s in group)]
    start = request.departure.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    end = start + (ceil((request.departure + max(longest, HEATMAP_HOURS * HOUR) - start) / HOUR)) * HOUR
    grid = choose_grid(wanted)
    forecast = _Forecast(start, grid, weather.hourly(wanted, start, end, grid))

    scored = [_score(r, group, request, forecast) for r, group in zip(routes, samples)]
    ranking = rank([summary for summary, _ in scored])
    ordered = [{"id": ROUTE_IDS[i], "rank": place + 1, **scored[i][1]} for place, i in enumerate(ranking.order)]
    return {
        "departure": _iso(request.departure.astimezone(UTC)),
        "recommended_id": ordered[0]["id"],
        "decided_by": ranking.decided_by,
        "warnings": _warnings(routes, [summary for summary, _ in scored], grid),
        "routes": ordered,
        "heatmap": _heatmap(corridor, request, forecast),
    }
