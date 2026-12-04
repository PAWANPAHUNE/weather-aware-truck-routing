import pytest

from planner.domain.risk import RiskLevel as L
from planner.domain.risk import Weather, assess, rain_level, snow_level, wind_level


@pytest.mark.parametrize(
    "mph,level",
    [
        (0, L.LOW),
        (24.9, L.LOW),
        (25, L.MODERATE),
        (34.5, L.MODERATE),
        (35, L.HIGH),
        (45, L.SEVERE),
        (54.9, L.SEVERE),
        (55, L.NO_TRAVEL),
    ],
)
def test_wind_bands(mph, level):
    assert wind_level(mph) == level


@pytest.mark.parametrize(
    "inches,level",
    [(0.09, L.LOW), (0.10, L.MODERATE), (0.25, L.HIGH), (0.50, L.SEVERE), (1.00, L.SEVERE), (1.01, L.NO_TRAVEL)],
)
def test_rain_bands(inches, level):
    assert rain_level(inches) == level


@pytest.mark.parametrize(
    "inches,level",
    [(0.49, L.LOW), (0.5, L.MODERATE), (1.0, L.HIGH), (2.0, L.SEVERE), (3.0, L.SEVERE), (3.01, L.NO_TRAVEL)],
)
def test_snow_bands(inches, level):
    assert snow_level(inches) == level


@pytest.mark.parametrize(
    "gust,load,level",
    [
        (55, 0, L.NO_TRAVEL),
        (50, 30_000, L.SEVERE),
        (50, 30_001, L.NO_TRAVEL),
        (40, 40_000, L.HIGH),
        (40, 40_001, L.SEVERE),
        (30, 80_000, L.MODERATE),
    ],
)
def test_load_rules_only_raise_the_wind_level(gust, load, level):
    assert assess(Weather(wind_mph=0, gust_mph=gust, rain_in=0, snow_in=0), load).level == level


def test_worst_condition_wins_and_is_named():
    result = assess(Weather(wind_mph=5, gust_mph=26, rain_in=0.6, snow_in=0), 10_000)
    assert result.level == L.SEVERE
    assert result.drivers == ("rain",)


def test_load_rule_is_explained():
    result = assess(Weather(wind_mph=20, gust_mph=48, rain_in=0, snow_in=0), 35_000)
    assert "30,000" in result.load_rule


def test_classification_uses_gusts_not_sustained_wind():
    assert assess(Weather(wind_mph=10, gust_mph=36, rain_in=0, snow_in=0), 0).level == L.HIGH


def test_calm_weather_has_no_drivers():
    assert assess(Weather(1, 2, 0, 0), 0).drivers == ()
