from datetime import UTC, datetime, timedelta

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from planner import views
from planner.clients.errors import NoRouteError, UpstreamError, WeatherNeeded


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()


def payload(**overrides):
    departure = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    body = {
        "origin": {"lat": 32.7, "lon": -96.8},
        "destination": {"lat": 31.5, "lon": -97.1},
        "departure": departure,
        "load_lb": 30000,
        "interval_miles": 25,
    }
    return {**body, **overrides}


def test_health():
    assert APIClient().get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"interval_miles": 12},
        {"load_lb": -1},
        {"load_lb": 200000},
        {"origin": {"lat": 120, "lon": 0}},
        {"departure": "2026-12-06T10:00:00"},
        {"departure": "soon"},
        {"destination": {"lat": 32.7, "lon": -96.8}},
    ],
)
def test_rejects_bad_input_with_a_message(overrides):
    response = APIClient().post("/api/plan", payload(**overrides), format="json")
    assert response.status_code == 400
    assert response.json()["error"]


@pytest.mark.parametrize("error,status", [(NoRouteError("none"), 422), (UpstreamError("down"), 502)])
def test_service_errors_become_clear_responses(monkeypatch, error, status):
    def boom(*args, **kwargs):
        raise error

    monkeypatch.setattr(views, "build_plan", boom)
    response = APIClient().post("/api/plan", payload(), format="json")
    assert response.status_code == status
    assert response.json() == {"error": str(error)}


def test_identical_requests_are_served_from_cache(monkeypatch):
    calls = []
    monkeypatch.setattr(views, "build_plan", lambda *a, **k: calls.append(1) or {"ok": True})
    body = payload()
    APIClient().post("/api/plan", body, format="json")
    APIClient().post("/api/plan", body, format="json")
    assert len(calls) == 1


def test_short_geocode_queries_return_nothing_without_calling_out():
    assert APIClient().get("/api/geocode?q=ab").json() == {"places": []}


def test_a_refused_forecast_asks_the_browser_to_fetch_it(monkeypatch):
    def refused(*args, **kwargs):
        raise WeatherNeeded(["https://api.open-meteo.com/v1/forecast?x=1"])

    monkeypatch.setattr(views, "build_plan", refused)
    response = APIClient().post("/api/plan", payload(), format="json")
    assert response.status_code == 409
    assert response.json()["weather_urls"] == ["https://api.open-meteo.com/v1/forecast?x=1"]
    assert response.json()["error"]


def test_plans_built_from_browser_weather_are_never_shared_through_the_cache(monkeypatch):
    used = []
    monkeypatch.setattr(views, "build_plan", lambda trip, router, weather: used.append(type(weather)) or {"ok": True})
    body = payload()
    relayed = {**body, "weather": [{"url": "https://api.open-meteo.com/v1/forecast?x=1", "body": []}]}
    APIClient().post("/api/plan", relayed, format="json")
    APIClient().post("/api/plan", body, format="json")
    assert used == [views.BrowserForecast, views.WeatherClient]
