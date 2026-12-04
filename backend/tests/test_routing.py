import pytest
import requests

from planner.clients.errors import NoRouteError, UpstreamError
from planner.clients.routing import Router, is_near_duplicate
from tests.fakes import FakeResponse, FakeSession, fixture

DALLAS, WACO = (32.7767, -96.797), (31.5493, -97.1467)
TOO_LONG = FakeResponse({"error_code": 154, "error": "exceeds max distance"}, 400)


def valhalla_ok(*_):
    return FakeResponse(fixture("valhalla_short.json"))


def test_parses_truck_routes_with_etas():
    routes = Router(FakeSession(valhalla_ok)).truck_routes(DALLAS, WACO)
    assert len(routes) == 2
    first = routes[0]
    assert first.profile == "truck"
    assert first.path.length_miles == pytest.approx(first.distance_miles, rel=0.001)
    assert first.path.seconds_at(first.distance_miles) == pytest.approx(first.duration_s, rel=0.01)


def test_asks_for_detours_when_fewer_than_three_routes():
    session = FakeSession(valhalla_ok)
    Router(session).options(DALLAS, WACO)
    vias = [c for c in session.calls if len(c[2]["json"]["locations"]) == 3]
    assert vias


def test_identical_detours_are_not_counted_as_new_options():
    routes = Router(FakeSession(valhalla_ok)).options(DALLAS, WACO)
    assert len(routes) == 2


def test_a_route_is_a_duplicate_of_itself_but_not_of_a_different_one():
    a, b = Router(FakeSession(valhalla_ok)).truck_routes(DALLAS, WACO)
    assert is_near_duplicate(a, a)
    assert not is_near_duplicate(a, b)


def test_long_trips_fall_back_to_car_routing_and_say_so():
    def handler(method, url, kwargs):
        return TOO_LONG if "valhalla" in url else FakeResponse(fixture("osrm_short.json"))

    routes = Router(FakeSession(handler)).options(DALLAS, WACO)
    assert routes and all(r.profile == "car" for r in routes)
    assert routes[0].path.seconds_at(routes[0].distance_miles) == pytest.approx(routes[0].duration_s, rel=0.01)


def test_unroutable_points_raise_no_route():
    response = FakeResponse({"error_code": 171, "error": "No suitable edges"}, 400)
    with pytest.raises(NoRouteError):
        Router(FakeSession(lambda *_: response)).options(DALLAS, WACO)


@pytest.mark.parametrize("failure", [requests.ConnectionError("down"), FakeResponse("<html>", 502)])
def test_provider_outage_is_reported(failure):
    with pytest.raises(UpstreamError):
        Router(FakeSession(lambda *_: failure)).options(DALLAS, WACO)
