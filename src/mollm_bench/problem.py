"""The tabular problem: stored repetitions, reproducible noise, hard constraints.

Collection measures each canonical configuration ``R`` times and keeps every repetition. An
evaluation draws one of them; it never returns their mean. The mean exists as the reference truth
for the analysis and is reachable only through :meth:`TabularProblem.reference`, never through the
interface an algorithm uses during the search.

The reasoning is in ``docs/adr/0001-benchmark-tabular-com-repeticoes.md``.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from mollm_bench.space import InactiveValue, SearchSpace


class UnknownConfiguration(LookupError):
    """Raised for a configuration the suite has not measured.

    The suite does not interpolate. A point outside the collected set is an error, so that a study
    cannot silently compare algorithms on invented values.

    Two failures are distinct on purpose. A configuration that breaks the space itself (an unknown
    parameter, a value outside its domain, a continuous value off the grid) raises ``ValueError``;
    a well-formed configuration that was simply never measured raises this one. The first is a bug
    in the caller, the second is a fact about the suite.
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

    def __post_init__(self) -> None:
        for name in ("error", "cost_per_1k", "latency_p95", "instability", "failure_rate"):
            value = float(getattr(self, name))
            if math.isnan(value) or math.isinf(value):
                raise ValueError(f"{name} must be finite, got {value!r}")
            if value < 0:
                raise ValueError(f"{name} must not be negative, got {value!r}")
        for name in ("error", "failure_rate"):
            if float(getattr(self, name)) > 1:
                raise ValueError(f"{name} is a rate in [0, 1], got {getattr(self, name)!r}")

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

    def margins(self, measurement: Measurement) -> tuple[float, float, float]:
        """Value minus limit, in the order ``g1``, ``g2``, ``g3``. Positive breaks the limit.

        The sign is kept because the limit applies to the mean (ADR 0037). Cutting a margin at
        zero before averaging would call a configuration infeasible as soon as one draw broke the
        limit, however far below it the others were. A limit that does not apply is always zero.
        """
        return (
            _margin(measurement.latency_p95, self.max_latency_p95),
            _margin(measurement.failure_rate, self.max_failure_rate),
            _margin(measurement.cost_per_1k, self.max_cost_per_1k),
        )

    def violations(self, measurements: Sequence[Measurement]) -> tuple[float, float, float]:
        """How far the mean of ``measurements`` breaks each limit, zero when it does not."""
        return excesses(mean_margins([self.margins(one) for one in measurements]))


def _margin(value: float, limit: float | None) -> float:
    if limit is None:
        return 0.0
    return float(value) - float(limit)


def mean_margins(margins: Sequence[Sequence[float]]) -> tuple[float, float, float]:
    """The mean of signed margins, limit by limit.

    Whoever judges feasibility goes through here: the reference, the scenario check, the runner
    and the proposed method. The sum is exact, so the order of the draws cannot move a point that
    sits on the limit.
    """
    if not margins:
        raise ValueError("a mean needs at least one repetition")
    first, second, third = (
        math.fsum(column) / len(margins) for column in zip(*margins, strict=True)
    )
    return (first, second, third)


def excesses(margins: Sequence[float]) -> tuple[float, float, float]:
    """What is left of each margin above its limit. To be applied after the mean, never before."""
    first, second, third = (max(0.0, float(margin)) for margin in margins)
    return (first, second, third)


@dataclass(frozen=True)
class Evaluation:
    """What an algorithm sees. It carries no reference value, by design.

    ``margins`` are signed (see :meth:`Scenario.margins`): an algorithm that draws a configuration
    again has to average them before asking whether it is feasible.
    """

    objectives: tuple[float, float, float, float]
    margins: tuple[float, float, float]

    @property
    def constraint_violation(self) -> float:
        return sum(excesses(self.margins))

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
        task: str = "",
    ) -> None:
        if not records:
            raise ValueError("a problem needs at least one measured configuration")
        empty = [key for key, values in records.items() if len(values) == 0]
        if empty:
            raise ValueError(f"{len(empty)} configuration(s) carry no repetition")
        for key in records:
            _validate_key(key, space)
        self._records = {key: tuple(values) for key, values in records.items()}
        self._space = space
        self._scenario = scenario
        self._task = task
        self._evaluations = 0

    @classmethod
    def from_measurements(
        cls,
        measurements: Mapping[str, Any],
        space: SearchSpace,
        scenario: Scenario,
    ) -> TabularProblem:
        """Build from configurations rather than from keys.

        Keys are easy to get wrong by hand; this canonicalises them through ``space``, which is the
        only spelling ``evaluate`` will ever look up.
        """
        records: dict[tuple[Any, ...], Sequence[Measurement]] = {}
        for config, values in measurements.items():
            key = space.canonical_key(dict(config))
            if key in records:
                raise ValueError(f"two configurations collapse to the same canonical point: {key}")
            records[key] = values
        return cls(records=records, space=space, scenario=scenario)

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    @property
    def task(self) -> str:
        """What was measured. Algorithms are compared inside one task, never across them."""
        return self._task

    @property
    def space(self) -> SearchSpace:
        """The space the records were measured against.

        It is the only spelling of a point that matches a stored key.
        """
        return self._space

    @property
    def evaluations(self) -> int:
        """Budget spent so far, counted in evaluations, which is the unit the study reports."""
        return self._evaluations

    def catalogue(self) -> tuple[dict[str, Any], ...]:
        """Every configuration the suite measured, in a fixed order.

        The search happens over this set. The suite does not interpolate (ADR 0003), so an
        algorithm that sampled the declared space freely would spend its budget on points that
        were never measured. Order is the order of collection, so a run is reproducible.
        """
        names = [parameter.name for parameter in self._space.parameters]
        return tuple(dict(zip(names, key, strict=False)) for key in self._records)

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
            margins=self._scenario.margins(measurement),
        )

    def reference(self, config: Mapping[str, Any]) -> Evaluation:
        """The mean over every repetition. For the analysis only; never for the search.

        Using it inside an algorithm would answer RQ2 by assuming its conclusion.
        """
        measurements = self.repetitions(config)
        return Evaluation(
            objectives=mean_measurement(measurements).objectives,
            margins=mean_margins([self._scenario.margins(one) for one in measurements]),
        )


def mean_measurement(measurements: Sequence[Measurement]) -> Measurement:
    """The reference truth of one configuration: the mean, objective by objective.

    Feasibility is a property of the configuration too, and is read off :func:`mean_margins`.
    """
    values = tuple(measurements)
    if not values:
        raise ValueError("a mean needs at least one repetition")
    return Measurement(
        error=_mean(m.error for m in values),
        cost_per_1k=_mean(m.cost_per_1k for m in values),
        latency_p95=_mean(m.latency_p95 for m in values),
        instability=_mean(m.instability for m in values),
        failure_rate=_mean(m.failure_rate for m in values),
    )


def _validate_key(key: Any, space: SearchSpace) -> None:
    """Reject a key that ``canonical_key`` could never have produced.

    A key built by hand, for instance from ``tuple(config.values())``, is accepted silently by a
    plain dictionary and then never matches, so every evaluation would report "not measured".
    """
    if not isinstance(key, tuple) or len(key) != len(space.parameters):
        raise ValueError(
            f"record key must be a tuple of {len(space.parameters)} values as produced by "
            f"SearchSpace.canonical_key, got {key!r}"
        )
    for parameter, value in zip(space.parameters, key, strict=False):
        if value is InactiveValue:
            if parameter.active_when is None:
                raise ValueError(
                    f"{parameter.name} is always active and cannot be inactive in a key"
                )
            continue
        if not parameter.contains(value):
            raise ValueError(f"record key holds {value!r}, outside the domain of {parameter.name}")


def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values)
