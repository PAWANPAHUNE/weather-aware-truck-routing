import pytest

from planner.domain.checkpoints import sample_miles


def test_samples_every_interval_and_includes_destination():
    assert [c.mile for c in sample_miles(60, 25)] == [0, 25, 50, 60]


def test_each_checkpoint_covers_half_way_to_its_neighbours():
    covered = [c.covers_miles for c in sample_miles(60, 25)]
    assert covered == pytest.approx([12.5, 25, 17.5, 5])
    assert sum(covered) == pytest.approx(60)


def test_tiny_last_gap_does_not_duplicate_destination():
    assert [c.mile for c in sample_miles(50.0000001, 25)] == pytest.approx([0, 25, 50.0000001])


@pytest.mark.parametrize("length,interval", [(0, 25), (10, 0)])
def test_rejects_non_positive_inputs(length, interval):
    with pytest.raises(ValueError):
        sample_miles(length, interval)
