"""Where to sample weather, and how many route miles each sample stands for."""

from dataclasses import dataclass

MIN_FINAL_GAP_MILES = 0.5


@dataclass(frozen=True)
class Sample:
    mile: float
    covers_miles: float


def sample_miles(length: float, interval: float) -> tuple[Sample, ...]:
    """Samples at 0, interval, 2*interval, ... and the destination.

    Each sample covers half the distance to each neighbour, so coverage sums to `length`.
    """
    if length <= 0 or interval <= 0:
        raise ValueError("length and interval must be positive")
    marks = [i * interval for i in range(int(length // interval) + 1)]
    if len(marks) > 1 and length - marks[-1] < MIN_FINAL_GAP_MILES:
        marks = marks[:-1]
    marks = [*marks, length]
    edges = [0.0, *((a + b) / 2 for a, b in zip(marks, marks[1:])), length]
    return tuple(Sample(m, edges[i + 1] - edges[i]) for i, m in enumerate(marks))
