from datetime import UTC, datetime

import pytest

from planner.clients.errors import UpstreamError, UpstreamRateLimited
from planner.clients.http import request_json
from planner.clients.weather import CACHE_SECONDS, LOCATION_BUDGET, WeatherClient, cell_of, choose_grid
from tests.fakes import FakeResponse, FakeSession, fixture

START = datetime(2026, 12, 5, 6, tzinfo=UTC)
END = datetime(2026, 12, 5, 12, tzinfo=UTC)


def one_location(*_):
    return FakeResponse(fixture("openmeteo.json")[0])


def test_adds_showers_to_rain():
    body = fixture("openmeteo.json")[0]
    body["hourly"]["rain"][0], body["hourly"]["showers"][0] = 0.2, 0.1
    series = WeatherClient(FakeSession(lambda *_: FakeResponse(body)), cache={}).hourly([(32.8, -96.8)], START, END)
    assert series[cell_of((32.8, -96.8), 0.1)][0].rain_in == pytest.approx(0.3)


def test_nearby_points_share_one_lookup_and_results_are_cached():
    session = FakeSession(one_location)
    client = WeatherClient(session, cache={})
    client.hourly([(32.81, -96.81), (32.79, -96.79)], START, END)
    client.hourly([(32.8, -96.8)], START, END)
    assert len(session.calls) == 1


def test_requests_utc_gusts_in_imperial_units():
    session = FakeSession(one_location)
    WeatherClient(session, cache={}).hourly([(32.8, -96.8)], START, END)
    params = session.calls[0][2]["params"]
    assert params["timezone"] == "UTC"
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"
    assert "wind_gusts_10m" in params["hourly"]
    assert params["start_hour"] == "2026-12-05T06:00"


def test_large_requests_are_split_into_chunks():
    def handler(method, url, kwargs):
        count = len(kwargs["params"]["latitude"].split(","))
        return FakeResponse([fixture("openmeteo.json")[0]] * count)

    session = FakeSession(handler)
    WeatherClient(session, cache={}).hourly([(30 + i * 0.2, -97.0) for i in range(150)], START, END)
    assert len(session.calls) == 2


def test_missing_forecast_values_are_an_error_not_calm_weather():
    body = fixture("openmeteo.json")[0]
    body["hourly"]["wind_gusts_10m"][2] = None
    with pytest.raises(UpstreamError):
        WeatherClient(FakeSession(lambda *_: FakeResponse(body)), cache={}).hourly([(32.8, -96.8)], START, END)


def test_rate_limit_is_reported():
    response = FakeResponse({"error": True, "reason": "limit"}, 429)
    with pytest.raises(UpstreamError, match="rate limit"):
        WeatherClient(FakeSession(lambda *_: response), cache={}).hourly([(32.8, -96.8)], START, END)


def test_grid_stays_fine_when_the_trip_is_small():
    assert choose_grid([(32.0, -97.0 + i * 0.2) for i in range(50)]) == 0.1


def test_grid_coarsens_until_a_cross_country_plan_fits_the_budget():
    # three 2,800 mile routes sampled every 10 miles
    points = [(34 + lane, -118 + i * 0.158) for lane in (0.0, 1.5, 3.0) for i in range(281)]
    grid = choose_grid(points)
    assert grid > 0.1
    assert len({cell_of(p, grid) for p in points}) <= LOCATION_BUDGET


def test_cached_forecasts_expire():
    now = [0.0]
    session = FakeSession(one_location)
    client = WeatherClient(session, cache={}, clock=lambda: now[0])
    client.hourly([(32.8, -96.8)], START, END)
    now[0] = CACHE_SECONDS - 1
    client.hourly([(32.8, -96.8)], START, END)
    now[0] = CACHE_SECONDS + 1
    client.hourly([(32.8, -96.8)], START, END)
    assert len(session.calls) == 2


def test_rate_limit_message_carries_the_providers_reason():
    body = {"error": True, "reason": "Daily API request limit exceeded. Please try again tomorrow."}
    with pytest.raises(UpstreamRateLimited, match="Daily API request limit exceeded"):
        request_json(FakeSession(lambda *_: FakeResponse(body, 429)), "weather", "GET", "https://example.test")


def test_rate_limit_without_a_readable_body_is_still_a_rate_limit():
    with pytest.raises(UpstreamRateLimited, match="rate limit"):
        request_json(FakeSession(lambda *_: FakeResponse("<html>", 429)), "weather", "GET", "https://example.test")
