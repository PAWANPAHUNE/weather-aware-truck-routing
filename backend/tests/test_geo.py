import json
from pathlib import Path

import pytest

from planner.domain.geo import RoutePath, decode_polyline, haversine_miles

FIXTURES = Path(__file__).parent / "fixtures"


def test_decodes_valhalla_shape_at_precision_six():
    trip = json.loads((FIXTURES / "valhalla_short.json").read_text())["trip"]
    points = decode_polyline(trip["legs"][0]["shape"])
    length = sum(haversine_miles(a, b) for a, b in zip(points, points[1:]))
    assert length == pytest.approx(trip["summary"]["length"], rel=0.01)
    assert points[0] == pytest.approx((32.7767, -96.797), abs=0.01)


def test_position_is_interpolated_along_the_path():
    path = RoutePath.build(((0.0, 0.0), (0.0, 1.0)), ((0, 0.0), (1, 3600.0)), total_miles=60.0)
    assert path.point_at(30.0) == pytest.approx((0.0, 0.5))
    assert path.seconds_at(30.0) == pytest.approx(1800.0)


def test_eta_follows_segment_speed_not_trip_average():
    path = RoutePath.build(
        ((0.0, 0.0), (0.0, 1.0), (0.0, 2.0)),
        ((0, 0.0), (1, 600.0), (2, 4200.0)),
        total_miles=100.0,
    )
    assert path.seconds_at(50.0) == pytest.approx(600.0)
    assert path.seconds_at(75.0) == pytest.approx(2400.0)


def test_distances_are_clamped_to_the_route():
    path = RoutePath.build(((0.0, 0.0), (0.0, 1.0)), ((0, 0.0), (1, 10.0)), total_miles=60.0)
    assert path.point_at(999) == pytest.approx((0.0, 1.0))
    assert path.seconds_at(-5) == 0.0
