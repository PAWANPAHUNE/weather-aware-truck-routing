from datetime import UTC, datetime, timedelta

import pytest

from planner.clients.routing import Route
from planner.clients.weather import cell_of
from planner.domain.geo import RoutePath
from planner.domain.risk import Weather
from planner.services.plan import HEATMAP_HOURS, TripRequest, TripTooLate, build_plan

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
CALM = Weather(5, 8, 0, 0)
STORM = Weather(30, 50, 0, 0)


def make_route(lat, hours=2.0):
    points = ((lat, -97.0), (lat, -96.0))
    miles = 58.0
    return Route(RoutePath.build(points, ((0, 0.0), (1, hours * 3600)), miles), miles, hours * 3600, "truck")


class StubRouter:
    def __init__(self, routes):
        self.routes = routes

    def options(self, origin, destination):
        return self.routes


class StubWeather:
    def __init__(self, at):
        self.at, self.windows = at, []

    def hourly(self, points, start, end, grid):
        self.windows.append((start, end))
        hours = int((end - start).total_seconds() // 3600) + 1
        return {cell_of(p, grid): tuple(self.at(p, start + timedelta(hours=h)) for h in range(hours)) for p in points}


def request(departure=NOW, load=35_000, interval=25):
    return TripRequest((32.0, -97.0), (32.0, -96.0), departure, load, interval)


def plan(routes, at=lambda p, t: CALM, **kwargs):
    return build_plan(request(**kwargs), StubRouter(routes), StubWeather(at), now=NOW)


def test_recommends_the_slower_route_when_the_fast_one_is_stormy():
    result = plan([make_route(32.0, 1.0), make_route(33.0, 3.0)], lambda p, t: STORM if p[0] < 32.5 else CALM)
    assert result["recommended_id"] == "B"
    assert result["decided_by"] == "No Travel miles"
    assert [r["id"] for r in result["routes"]] == ["B", "A"]


def test_weather_is_read_at_arrival_time_not_departure():
    def storm_after_two_hours(point, moment):
        return STORM if moment >= NOW + timedelta(hours=2) else CALM

    checkpoints = plan([make_route(32.0, 4.0)], storm_after_two_hours)["routes"][0]["checkpoints"]
    assert checkpoints[0]["level"] == 0
    assert checkpoints[-1]["level"] == 4
    assert checkpoints[-1]["eta"] == "2026-12-05T16:00:00Z"


def test_checkpoint_coverage_sums_to_route_length():
    route = plan([make_route(32.0)], interval=10)["routes"][0]
    assert sum(c["covers_miles"] for c in route["checkpoints"]) == pytest.approx(58.0, abs=0.1)
    assert sum(route["miles_by_level"]) == pytest.approx(58.0, abs=0.1)


def test_warns_when_every_route_has_no_travel_conditions():
    result = plan([make_route(32.0)], lambda p, t: STORM)
    assert any("No Travel" in w for w in result["warnings"])


def test_warns_about_car_routing_and_fewer_than_three_routes():
    car = make_route(32.0)
    result = plan([Route(car.path, car.distance_miles, car.duration_s, "car")])
    text = " ".join(result["warnings"])
    assert "not truck-specific" in text and "Only 1" in text


def test_heatmap_has_a_value_for_every_forecast_hour():
    heatmap = plan([make_route(32.0)])["heatmap"]
    assert heatmap["points"]
    assert all(len(p["intensity"]) == HEATMAP_HOURS + 1 for p in heatmap["points"])
    assert all(0 <= v <= 1 for p in heatmap["points"] for v in p["intensity"])


def test_heatmap_covers_a_corridor_wider_than_the_route():
    latitudes = {p["lat"] for p in plan([make_route(32.0)])["heatmap"]["points"]}
    assert max(latitudes) - min(latitudes) >= 0.5


@pytest.mark.parametrize("departure", [NOW - timedelta(hours=3), NOW + timedelta(days=14)])
def test_rejects_departures_outside_the_forecast(departure):
    with pytest.raises(TripTooLate):
        plan([make_route(32.0)], departure=departure)


def test_calm_wind_adds_no_heat_and_dangerous_gusts_saturate():
    calm = plan([make_route(32.0)], lambda p, t: Weather(5, 12, 0, 0))["heatmap"]["points"][0]
    wild = plan([make_route(32.0)], lambda p, t: Weather(30, 60, 0, 0))["heatmap"]["points"][0]
    assert calm["intensity"][0] == 0
    assert wild["intensity"][0] == 1


def test_long_trip_warns_that_weather_resolution_was_reduced():
    points = ((34.0, -118.0), (40.0, -74.0))
    long_route = Route(RoutePath.build(points, ((0, 0.0), (1, 40 * 3600)), 2800.0), 2800.0, 40 * 3600, "car")
    result = plan([long_route], interval=10)
    assert any("resolution" in w for w in result["warnings"])
