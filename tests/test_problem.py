"""Tests for the tabular problem: stored repetitions, reproducible noise, constraints."""

import random

import pytest

from mollm_bench.problem import Measurement, Scenario, TabularProblem, UnknownConfiguration
from mollm_bench.space import SEARCH_SPACE_V1
from tests.test_space import base_config

# A synthetic world with a known truth: two repetitions, mean error 0.30.
LOW = Measurement(error=0.10, cost_per_1k=12.0, latency_p95=1.0, instability=0.02, failure_rate=0.01)
HIGH = Measurement(error=0.50, cost_per_1k=12.0, latency_p95=1.0, instability=0.02, failure_rate=0.01)

SLOW = Measurement(error=0.10, cost_per_1k=12.0, latency_p95=9.0, instability=0.02, failure_rate=0.01)


def build_problem(measurements=(LOW, HIGH), scenario=None):
    config = base_config()
    key = SEARCH_SPACE_V1.canonical_key(config)
    return (
        TabularProblem(
            records={key: list(measurements)},
            space=SEARCH_SPACE_V1,
            scenario=scenario or Scenario(name="test", max_latency_p95=5.0, max_failure_rate=0.05),
        ),
        config,
    )


def test_evaluate_returns_a_stored_repetition_and_never_their_mean():
    problem, config = build_problem()
    rng = random.Random(7)

    seen = {problem.evaluate(config, rng).objectives[0] for _ in range(200)}

    assert seen == {0.10, 0.50}, "the mean 0.30 must never be observable during the search"


def test_two_runs_with_the_same_seed_produce_the_same_sequence():
    problem, config = build_problem()

    def sequence(seed):
        rng = random.Random(seed)
        return [problem.evaluate(config, rng).objectives[0] for _ in range(25)]

    assert sequence(42) == sequence(42)
    assert sequence(42) != sequence(43)


def test_reference_is_the_mean_over_every_repetition():
    problem, config = build_problem()

    assert problem.reference(config).objectives[0] == pytest.approx(0.30)


def test_reference_is_not_reachable_through_evaluate():
    """The analysis truth must not leak into the search interface."""
    problem, config = build_problem()
    evaluation = problem.evaluate(config, random.Random(1))

    assert not hasattr(evaluation, "reference")


def test_an_unmeasured_configuration_is_an_error_not_an_interpolation():
    problem, config = build_problem()
    missing = dict(config, max_steps=8 if config["max_steps"] != 8 else 1)

    with pytest.raises(UnknownConfiguration):
        problem.evaluate(missing, random.Random(1))


def test_evaluation_count_tracks_the_budget_spent():
    problem, config = build_problem()
    rng = random.Random(5)

    for _ in range(4):
        problem.evaluate(config, rng)

    assert problem.evaluations == 4


def test_a_measurement_over_the_latency_limit_is_infeasible():
    problem, config = build_problem(measurements=(SLOW,))
    evaluation = problem.evaluate(config, random.Random(1))

    assert not evaluation.feasible
    assert evaluation.constraint_violation > 0


def test_a_measurement_inside_every_limit_is_feasible():
    problem, config = build_problem(measurements=(LOW,))
    evaluation = problem.evaluate(config, random.Random(1))

    assert evaluation.feasible
    assert evaluation.constraint_violation == 0
