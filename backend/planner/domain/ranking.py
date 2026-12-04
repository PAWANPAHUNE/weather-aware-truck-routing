"""Route recommendation: a strict tie-break order, compared one tier at a time."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from planner.domain.risk import RiskLevel

TIERS = ("No Travel miles", "Severe miles", "High miles", "average risk", "travel time")
FLOAT_DIGITS = 6  # hides float noise only
# Average risk (0-4) is compared in steps. Without this, a slower route could win simply
# because its extra calm miles dilute the same exposure.
AVERAGE_RISK_STEP = 0.1


@dataclass(frozen=True)
class RouteSummary:
    miles_by_level: tuple[float, ...]
    average_risk: float
    duration_s: float

    @property
    def high_miles(self) -> float:
        return self.miles_by_level[RiskLevel.HIGH]

    @property
    def severe_miles(self) -> float:
        return self.miles_by_level[RiskLevel.SEVERE]

    @property
    def no_travel_miles(self) -> float:
        return self.miles_by_level[RiskLevel.NO_TRAVEL]

    def key(self) -> tuple[float, ...]:
        average_step = round(self.average_risk / AVERAGE_RISK_STEP)
        values = (self.no_travel_miles, self.severe_miles, self.high_miles, average_step, self.duration_s)
        return tuple(round(v, FLOAT_DIGITS) for v in values)


@dataclass(frozen=True)
class Ranking:
    order: tuple[int, ...]  # route indexes, best first
    decided_by: str | None  # tier that separated the best two routes


def summarize(segments: Iterable[tuple[RiskLevel, float]], duration_s: float) -> RouteSummary:
    totals = [0.0] * len(RiskLevel)
    for level, miles in segments:
        totals[level] += miles
    distance = sum(totals)
    average = sum(level * totals[level] for level in RiskLevel) / distance if distance else 0.0
    return RouteSummary(tuple(totals), average, duration_s)


def rank(summaries: Sequence[RouteSummary]) -> Ranking:
    if not summaries:
        raise ValueError("no routes to rank")
    order = tuple(sorted(range(len(summaries)), key=lambda i: summaries[i].key()))
    if len(order) < 2:
        return Ranking(order, None)
    best, second = summaries[order[0]].key(), summaries[order[1]].key()
    decided = next((tier for tier, a, b in zip(TIERS, best, second) if a != b), None)
    return Ranking(order, decided)
