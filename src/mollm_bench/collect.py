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
from mollm_bench.task import Attempt, Runner, Task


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


@dataclass(frozen=True)
class ScoredAttempt:
    """One attempt, with the question and the seed it answered and what it scored.

    ``score`` is ``None`` for an answer still to be graded, which happens when grading means
    running what the model wrote: see ``docs/adr/0054-finqa-e-mbpp.md``.
    """

    seed: int
    item: str
    score: float | None
    attempt: Attempt


#: Distance between the seeds of two repetitions of one configuration. It is far above what the
#: samples of an attempt add, so no two calls of a configuration ask one question with one seed.
SEED_STEP = 100_000


def seeds_of(seeds: Sequence[int], step: int, repetition: int) -> tuple[int, ...]:
    """The seeds one repetition asks with, counted from 1.

    With a step of zero every repetition repeats the draws of the first, and what they show is the
    machine and not the model: see ``docs/adr/0042-catalogo-e-ruido.md``.
    """
    return tuple(seed + (repetition - 1) * step for seed in seeds)


def attempt_all(
    config: Mapping[str, Any],
    task: Task,
    runner: Runner,
    seeds: Sequence[int],
) -> tuple[ScoredAttempt, ...]:
    """Run the configuration over every item, under every seed. A failed attempt scores zero.

    A task that cannot grade here says so with ``graded = False``, and its answers keep no score.
    """
    if not seeds:
        raise ValueError("a measurement needs at least one seed")
    if not task.items:
        raise ValueError("a measurement needs at least one item")
    graded = getattr(task, "graded", True)
    done = []
    for seed in seeds:
        for item in task.items:
            attempt = runner.run(config, item, seed)
            score: float | None = None
            if attempt.failed:
                score = 0.0
            elif graded:
                score = float(task.score(item, attempt.output))
            done.append(ScoredAttempt(seed=seed, item=item.id, score=score, attempt=attempt))
    return tuple(done)


def measure(
    config: Mapping[str, Any],
    task: Task,
    runner: Runner,
    seeds: Sequence[int],
) -> Measurement:
    """Run one full measurement and reduce it, for a caller that does not keep the attempts."""
    return summarise(attempt_all(config, task, runner, seeds))


def summarise(attempts: Sequence[ScoredAttempt]) -> Measurement:
    """Reduce the attempts of one measurement to the four objectives.

    - ``error`` is one minus the mean quality over the seeds.
    - ``instability`` is the population standard deviation of the per-seed quality; with a single
      seed it is zero, because nothing about variation was observed, and claiming otherwise would
      put an unmeasured number into an objective.
    - ``cost_per_1k`` is the mean cost per attempt, scaled to a thousand executions.
    - ``latency_p95`` is the nearest-rank 95th percentile over every attempt.
    - ``failure_rate`` is the fraction of attempts that failed; a failed attempt scores zero.

    An answer not graded yet counts as wrong. Nothing reads that number as a result: the manifest
    of such a release says it is not graded, and every reader of the analysis refuses it.
    """
    by_seed: dict[int, list[float]] = {}
    for one in attempts:
        by_seed.setdefault(one.seed, []).append(one.score or 0.0)
    per_seed_quality = [sum(scores) / len(scores) for scores in by_seed.values()]
    latencies = [one.attempt.latency_s for one in attempts]
    costs = [one.attempt.cost_usd for one in attempts]
    failures = sum(one.attempt.failed for one in attempts)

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
