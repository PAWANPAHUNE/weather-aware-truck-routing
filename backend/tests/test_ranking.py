import pytest

from planner.domain.ranking import rank, summarize
from planner.domain.risk import RiskLevel as L


def route(pairs, duration):
    return summarize(pairs, duration)


def test_summary_weights_average_risk_by_miles():
    s = route([(L.LOW, 30), (L.SEVERE, 10)], 100)
    assert s.severe_miles == 10
    assert s.average_risk == pytest.approx(0.75)


def test_fewest_no_travel_miles_beats_everything():
    blocked = route([(L.NO_TRAVEL, 1), (L.LOW, 99)], 1)
    severe = route([(L.SEVERE, 100)], 999)
    assert rank([blocked, severe]).order == (1, 0)


@pytest.mark.parametrize(
    "winner,loser,tier",
    [
        (([(L.HIGH, 90)], 999), ([(L.SEVERE, 1), (L.LOW, 89)], 1), "Severe miles"),
        (([(L.MODERATE, 90)], 999), ([(L.HIGH, 1), (L.LOW, 89)], 1), "High miles"),
        (([(L.LOW, 90)], 999), ([(L.MODERATE, 30), (L.LOW, 60)], 1), "average risk"),
        (([(L.LOW, 90)], 10), ([(L.LOW, 80)], 11), "travel time"),
    ],
)
def test_priority_order_and_deciding_tier(winner, loser, tier):
    result = rank([route(*loser), route(*winner)])
    assert result.order == (1, 0)
    assert result.decided_by == tier


def test_float_noise_does_not_decide_a_tier():
    a = route([(L.SEVERE, 0.1), (L.SEVERE, 0.2)], 20)
    b = route([(L.SEVERE, 0.3)], 10)
    assert rank([a, b]).order == (1, 0)


def test_single_route_needs_no_tie_break():
    assert rank([route([(L.LOW, 1)], 1)]).decided_by is None


def test_rank_rejects_empty_input():
    with pytest.raises(ValueError):
        rank([])


def test_calm_extra_miles_cannot_buy_a_slower_route_the_recommendation():
    """Live Chicago-Dallas case: identical 25 Moderate miles, average risk 0.026 vs 0.025."""
    faster = route([(L.MODERATE, 25), (L.LOW, 936.6)], 14.9 * 3600)
    longer = route([(L.MODERATE, 25), (L.LOW, 991.5)], 16.1 * 3600)
    result = rank([longer, faster])
    assert result.order == (1, 0)
    assert result.decided_by == "travel time"
