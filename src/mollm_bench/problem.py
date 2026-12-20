"""The tabular problem: stored repetitions, reproducible noise, hard constraints.

Collection measures each canonical configuration ``R`` times and keeps every repetition. An
evaluation draws one of them; it never returns their mean. The mean exists as the reference truth
for the analysis and is reachable only through :meth:`TabularProblem.reference`, never through the
interface an algorithm uses during the search.

The reasoning is in ``docs/adr/0001-benchmark-tabular-com-repeticoes.md``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from mollm_bench.space import SearchSpace


class UnknownConfiguration(KeyError):
    """Raised for a configuration the suite has not measured.

    The suite does not interpolate. A point outside the collected set is an error, so that a study
    cannot silently compare algorithms on invented values.
    """


@dataclass(frozen=True)
class Measurement:
    """One full measurement of one configuration on one task.

    ``instability`` is the standard deviation of quality across the seeds inside this measurement,
    which is why a single repetition already carries all four objectives.
    """

    error: float
    cost_per_1k: float
    latency_p95: float
    instability: float
    failure_rate: float

    @property
    def objectives(self) -> tuple[float, float, float, float]:
        """The four minimization objectives, in the order fixed by ``docs/problema.md``."""
        return (self.error, self.cost_per_1k, self.latency_p95, self.instability)


@dataclass(frozen=True)
class Scenario:
    """A named set of hard limits. ``None`` means the limit does not apply."""

    name: str
    max_latency_p95: float | None = None
    max_failure_rate: float | None = None
    max_cost_per_1k: float | None = None

    def violations(self, measurement: Measurement) -> tuple[float, float, float]:
        """Per-constraint violation, zero when satisfied, in the order ``g1``, ``g2``, ``g3``."""
        return (
            _excess(measurement.latency_p95, self.max_latency_p95),
            _excess(measurement.failure_rate, self.max_failure_rate),
            _excess(measurement.cost_per_1k, self.max_cost_per_1k),
        )


def _excess(value: float, limit: float | None) -> float:
    if limit is None:
        return 0.0
    return max(0.0, float(value) - float(limit))


@dataclass(frozen=True)
class Evaluation:
    """What an algorithm sees. It carries no reference value, by design."""

    objectives: tuple[float, float, float, float]
    constraints: tuple[float, float, float]

    @property
    def constraint_violation(self) -> float:
        return sum(self.constraints)

    @property
    def feasible(self) -> bool:
        return self.constraint_violation == 0


class TabularProblem:
    """A measured task, served as a noisy, constrained, many-objective problem."""

    def __init__(
        self,
        records: Mapping[tuple[Any, ...], Sequence[Measurement]],
        space: SearchSpace,
        scenario: Scenario,
    ) -> None:
        empty = [key for key, values in records.items() if len(values) == 0]
        if empty:
            raise ValueError(f"{len(empty)} configuration(s) carry no repetition")
        self._records = {key: tuple(values) for key, values in records.items()}
        self._space = space
        self._scenario = scenario
        self._evaluations = 0

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    @property
    def evaluations(self) -> int:
        """Budget spent so far, counted in evaluations, which is the unit the study reports."""
        return self._evaluations

    def repetitions(self, config: Mapping[str, Any]) -> tuple[Measurement, ...]:
        key = self._space.canonical_key(config)
        try:
            return self._records[key]
        except KeyError:
            raise UnknownConfiguration(
                "configuration was not measured; the suite does not interpolate"
            ) from None

    def evaluate(self, config: Mapping[str, Any], rng: random.Random) -> Evaluation:
        """Draw one stored repetition. Same seed, same sequence, on any machine, without network."""
        measurements = self.repetitions(config)
        measurement = measurements[rng.randrange(len(measurements))]
        self._evaluations += 1
        return Evaluation(
            objectives=measurement.objectives,
            constraints=self._scenario.violations(measurement),
        )

    def reference(self, config: Mapping[str, Any]) -> Evaluation:
        """The mean over every repetition. For the analysis only; never for the search.

        Using it inside an algorithm would answer RQ2 by assuming its conclusion.
        """
        measurements = self.repetitions(config)
        mean = Measurement(
            error=_mean(m.error for m in measurements),
            cost_per_1k=_mean(m.cost_per_1k for m in measurements),
            latency_p95=_mean(m.latency_p95 for m in measurements),
            instability=_mean(m.instability for m in measurements),
            failure_rate=_mean(m.failure_rate for m in measurements),
        )
        return Evaluation(
            objectives=mean.objectives,
            constraints=self._scenario.violations(mean),
        )


def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values)
