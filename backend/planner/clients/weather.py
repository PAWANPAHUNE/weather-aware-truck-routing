"""Hourly forecasts from Open-Meteo, deduplicated to a grid, batched and cached."""

import math
import time
from collections.abc import Callable, Iterable, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from planner.clients.errors import InvalidForecast, UpstreamError, UpstreamRateLimited, WeatherNeeded
from planner.clients.http import request_json
from planner.domain.geo import Point
from planner.domain.risk import Weather

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")
GRID_STEPS_DEGREES = (0.1, 0.2, 0.3, 0.5, 0.75, 1.0)  # 0.1 degrees is about 7 miles
LOCATION_BUDGET = 330  # Open-Meteo counts every location against its per-minute limit
CHUNK_SIZE = 100
PARALLEL_CHUNKS = 4
CACHE_LIMIT = 5_000
CACHE_SECONDS = 1_800  # forecasts are revised through the day
HOUR_FORMAT = "%Y-%m-%dT%H:00"
MAX_PLAUSIBLE_VALUE = 1_000  # mph or inches in an hour; anything above is not a forecast

Cell = tuple[float, float]


def cell_of(point: Point, grid: float) -> Cell:
    return tuple(round(round(value / grid) * grid, 2) for value in point)


def choose_grid(points: Iterable[Point]) -> float:
    """The finest grid whose distinct cells fit the location budget."""
    points = tuple(points)
    fits = (g for g in GRID_STEPS_DEGREES if len({cell_of(p, g) for p in points}) <= LOCATION_BUDGET)
    return next(fits, GRID_STEPS_DEGREES[-1])


def _parse(location: dict) -> tuple[Weather, ...]:
    hourly = location["hourly"]
    columns = [hourly[name] for name in FIELDS]
    if any(value is None for column in columns for value in column):
        raise UpstreamError("The weather forecast is incomplete for this time window.")
    return tuple(Weather(wind, gust, rain + showers, snow) for wind, gust, rain, showers, snow in zip(*columns))


def _window(start: datetime, end: datetime) -> tuple[str, str]:
    return start.strftime(HOUR_FORMAT), end.strftime(HOUR_FORMAT)


def _chunks(cells: list[Cell]) -> list[list[Cell]]:
    return [cells[i : i + CHUNK_SIZE] for i in range(0, len(cells), CHUNK_SIZE)]


def _params(cells: list[Cell], window: tuple[str, str]) -> dict[str, str]:
    return {
        "latitude": ",".join(str(c[0]) for c in cells),
        "longitude": ",".join(str(c[1]) for c in cells),
        "hourly": ",".join(FIELDS),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "UTC",
        "start_hour": window[0],
        "end_hour": window[1],
    }


def _forecast_url(cells: list[Cell], window: tuple[str, str]) -> str:
    return f"{FORECAST_URL}?{urlencode(_params(cells, window))}"


def _by_cell(body: Any, cells: list[Cell]) -> dict[Cell, tuple[Weather, ...]]:
    locations = body if isinstance(body, list) else [body]
    if len(locations) != len(cells):
        raise UpstreamError("The weather service returned an incomplete response.")
    return {cell: _parse(location) for cell, location in zip(cells, locations)}


class WeatherClient:
    def __init__(self, session: Any, cache: MutableMapping, clock: Callable[[], float] = time.monotonic) -> None:
        self._session = session
        self._cache = cache
        self._clock = clock

    def hourly(
        self, points: Iterable[Point], start: datetime, end: datetime, grid: float = GRID_STEPS_DEGREES[0]
    ) -> dict[Cell, tuple[Weather, ...]]:
        """Series for each point's grid cell, one entry per hour from start to end (UTC)."""
        window = _window(start, end)
        cells = sorted({cell_of(p, grid) for p in points})
        now = self._clock()
        # .get, not [], because another request thread may clear the shared cache at any time
        entries = {c: self._cache.get((c, window)) for c in cells}
        found = {c: entry[1] for c, entry in entries.items() if entry and now - entry[0] < CACHE_SECONDS}
        missing = [c for c in cells if c not in found]
        try:
            with ThreadPoolExecutor(max_workers=PARALLEL_CHUNKS) as pool:
                for result in pool.map(lambda chunk: self._fetch(chunk, window), _chunks(missing)):
                    found.update(result)
        except UpstreamRateLimited as error:
            raise WeatherNeeded([_forecast_url(chunk, window) for chunk in _chunks(cells)]) from error
        if len(self._cache) > CACHE_LIMIT:
            self._cache.clear()
        self._cache.update({(c, window): (now, found[c]) for c in missing})
        return found

    def _fetch(self, cells: list[Cell], window: tuple[str, str]) -> dict[Cell, tuple[Weather, ...]]:
        params = _params(cells, window)
        status, body = request_json(self._session, "weather", "GET", FORECAST_URL, params=params)
        if status >= 400:
            raise UpstreamError("The weather service rejected the request for this time window.")
        return _by_cell(body, cells)


def _hours(start: datetime, end: datetime) -> list[str]:
    count = int((end - start) / timedelta(hours=1)) + 1
    return [(start + timedelta(hours=h)).strftime(HOUR_FORMAT) for h in range(count)]


def _is_plausible(value: Any) -> bool:
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    return is_number and math.isfinite(value) and 0 <= value <= MAX_PLAUSIBLE_VALUE


def _check_location(location: Any, hours: list[str]) -> None:
    hourly = location["hourly"]
    columns = [hourly[name] for name in FIELDS]
    complete = hourly["time"] == hours and all(len(c) == len(hours) for c in columns)
    if not complete or not all(_is_plausible(v) for column in columns for v in column):
        raise InvalidForecast("The forecast sent by the browser doesn't match this trip.")


class BrowserForecast:
    """Forecasts the visitor's browser fetched. Untrusted, so checked and never put in a shared cache."""

    def __init__(self, bodies: dict[str, Any]) -> None:
        self._bodies = bodies

    def hourly(
        self, points: Iterable[Point], start: datetime, end: datetime, grid: float = GRID_STEPS_DEGREES[0]
    ) -> dict[Cell, tuple[Weather, ...]]:
        window = _window(start, end)
        chunks = _chunks(sorted({cell_of(p, grid) for p in points}))
        urls = [_forecast_url(chunk, window) for chunk in chunks]
        if any(url not in self._bodies for url in urls):
            raise WeatherNeeded(urls)
        hours = _hours(start, end)
        found: dict[Cell, tuple[Weather, ...]] = {}
        for url, chunk in zip(urls, chunks):
            found.update(self._checked(self._bodies[url], chunk, hours))
        return found

    @staticmethod
    def _checked(body: Any, cells: list[Cell], hours: list[str]) -> dict[Cell, tuple[Weather, ...]]:
        try:
            for location in body if isinstance(body, list) else [body]:
                _check_location(location, hours)
            return _by_cell(body, cells)
        except InvalidForecast:
            raise
        except (KeyError, TypeError, UpstreamError) as error:
            raise InvalidForecast("The forecast sent by the browser doesn't match this trip.") from error
