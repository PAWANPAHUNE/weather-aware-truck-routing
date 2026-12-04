"""Spotter's weather and load rules. Pure functions, no I/O.

Bands are half-open (a value on a shared edge goes to the higher level), except the top
rain and snow band, where the spec says "No Travel" only strictly above the limit.
Wind rules are applied to gusts.
"""

from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Lower bounds of Moderate, High and Severe.
WIND_BOUNDS_MPH = (25.0, 35.0, 45.0)
WIND_NO_TRAVEL_MPH = 55.0
RAIN_BOUNDS_IN = (0.10, 0.25, 0.50)
RAIN_NO_TRAVEL_ABOVE_IN = 1.00
SNOW_BOUNDS_IN = (0.5, 1.0, 2.0)
SNOW_NO_TRAVEL_ABOVE_IN = 3.0

NO_TRAVEL_LOAD_LB = 30_000
SEVERE_LOAD_LB = 40_000


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    gust_mph: float
    rain_in: float
    snow_in: float


@dataclass(frozen=True)
class Assessment:
    level: RiskLevel
    drivers: tuple[str, ...]
    load_rule: str | None


def _band(value: float, bounds: tuple[float, ...]) -> RiskLevel:
    return RiskLevel(sum(value >= bound for bound in bounds))


def wind_level(mph: float) -> RiskLevel:
    if mph >= WIND_NO_TRAVEL_MPH:
        return RiskLevel.NO_TRAVEL
    return _band(mph, WIND_BOUNDS_MPH)


def rain_level(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour > RAIN_NO_TRAVEL_ABOVE_IN:
        return RiskLevel.NO_TRAVEL
    return _band(inches_per_hour, RAIN_BOUNDS_IN)


def snow_level(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour > SNOW_NO_TRAVEL_ABOVE_IN:
        return RiskLevel.NO_TRAVEL
    return _band(inches_per_hour, SNOW_BOUNDS_IN)


def _load_adjusted_wind(mph: float, load_lb: float) -> tuple[RiskLevel, str | None]:
    base = wind_level(mph)
    if base == RiskLevel.SEVERE and load_lb > NO_TRAVEL_LOAD_LB:
        return RiskLevel.NO_TRAVEL, "Wind 45-54 mph with load over 30,000 lb: No Travel"
    if base == RiskLevel.HIGH and load_lb > SEVERE_LOAD_LB:
        return RiskLevel.SEVERE, "Wind 35-44 mph with load over 40,000 lb: Severe"
    return base, None


def assess(weather: Weather, load_lb: float) -> Assessment:
    wind, load_rule = _load_adjusted_wind(weather.gust_mph, load_lb)
    levels = {"wind": wind, "rain": rain_level(weather.rain_in), "snow": snow_level(weather.snow_in)}
    worst = max(levels.values())
    drivers = tuple(name for name, level in levels.items() if level == worst and worst > 0)
    return Assessment(worst, drivers, load_rule)
