"""The measurement loop: from a configuration to one :class:`~mollm_bench.problem.Measurement`.

A measurement runs the configuration over every item of the task, under ``k`` seeds. The four
objectives come out of that one pass, as defined in ``docs/problema.md``, section 2.1. Repeating
the whole measurement ``R`` times is what produces the repetitions the suite stores.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from mollm_bench.problem import Measurement
from mollm_bench.task import Runner, Task


def percentile_nearest_rank(values: Sequence[float], quantile: float) -> float:
    """The nearest-rank percentile, stated here so that no analysis has to guess the convention.

    With ``n`` sorted values, the result is the one at rank ``ceil(quantile * n)``, counted from 1.
    Nearest rank always returns an observed value, which matters for a latency that will be quoted
    in a service-level agreement.
    """
    if not values:
        raise ValueError("a percentile needs at least one value")
    if not 0 < quantile <= 1:
        raise ValueError(f"quantile must be in (0, 1], got {quantile!r}")
    ordered = sorted(values)
    rank = math.ceil(quantile * len(ordered))
    return ordered[rank - 1]


def measure(
    config: Mapping[str, Any],
    task: Task,
    runner: Runner,
    seeds: Sequence[int],
) -> Measurement:
    """Run one full measurement and reduce it to the four objectives.

    - ``error`` is one minus the mean quality over the seeds.
    - ``instability`` is the population standard deviation of the per-seed quality; with a single
      seed it is zero, because nothing about variation was observed, and claiming otherwise would
      put an unmeasured number into an objective.
    - ``cost_per_1k`` is the mean cost per attempt, scaled to a thousand executions.
    - ``latency_p95`` is the nearest-rank 95th percentile over every attempt.
    - ``failure_rate`` is the fraction of attempts that failed; a failed attempt scores zero.
    """
    if not seeds:
        raise ValueError("a measurement needs at least one seed")
    if not task.items:
        raise ValueError("a measurement needs at least one item")

    per_seed_quality: list[float] = []
    latencies: list[float] = []
    costs: list[float] = []
    failures = 0

    for seed in seeds:
        scores: list[float] = []
        for item in task.items:
            attempt = runner.run(config, item, seed)
            latencies.append(attempt.latency_s)
            costs.append(attempt.cost_usd)
            if attempt.failed:
                failures += 1
                scores.append(0.0)
            else:
                scores.append(float(task.score(item, attempt.output)))
        per_seed_quality.append(sum(scores) / len(scores))

    quality = sum(per_seed_quality) / len(per_seed_quality)
    return Measurement(
        error=1.0 - quality,
        cost_per_1k=(sum(costs) / len(costs)) * 1000,
        latency_p95=percentile_nearest_rank(latencies, 0.95),
        instability=_population_std(per_seed_quality),
        failure_rate=failures / len(latencies),
    )


def _population_std(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


@dataclass(frozen=True)
class CostEstimate:
    """What a collection will cost, in the two units that matter before it starts."""

    attempts: int
    usd: float

    def __str__(self) -> str:
        return f"{self.attempts} attempts, about USD {self.usd:.2f}"


def estimate_cost(
    configurations: int,
    items: int,
    seeds: int,
    repetitions: int,
    cost_per_attempt: float,
) -> CostEstimate:
    """The bill, before a cent is spent.

    Deliberately crude: one mean cost per attempt. A collection is aborted by an order of
    magnitude, not by a rounding error, and a precise estimate would need the very run it precedes.
    """
    for name, value in (
        ("configurations", configurations),
        ("items", items),
        ("seeds", seeds),
        ("repetitions", repetitions),
    ):
        if value < 1:
            raise ValueError(f"{name} must be at least 1, got {value}")
    attempts = configurations * items * seeds * repetitions
    return CostEstimate(attempts=attempts, usd=attempts * cost_per_attempt)
