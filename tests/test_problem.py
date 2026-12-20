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


def test_evaluate_ignores_differences_in_parameters_that_cannot_act():
    """The collapse must hold at the problem interface, not only in the space."""
    problem, config = build_problem()
    without_retrieval = dict(config, retriever="none", top_k=20, chunk_size=256, reranker=0)
    stored = {SEARCH_SPACE_V1.canonical_key(without_retrieval): [LOW]}
    problem = TabularProblem(
        records=stored,
        space=SEARCH_SPACE_V1,
        scenario=Scenario(name="test", max_latency_p95=5.0, max_failure_rate=0.05),
    )
    other_spelling = dict(without_retrieval, top_k=1, chunk_size=1024, reranker=1)

    assert problem.evaluate(other_spelling, random.Random(1)).objectives[0] == 0.10


def test_reference_averages_every_objective_and_the_constraints_on_the_mean():
    cheap_fast = Measurement(error=0.2, cost_per_1k=10.0, latency_p95=1.0, instability=0.00,
                             failure_rate=0.00)
    dear_slow = Measurement(error=0.4, cost_per_1k=20.0, latency_p95=3.0, instability=0.10,
                            failure_rate=0.02)
    problem, config = build_problem(measurements=(cheap_fast, dear_slow))

    reference = problem.reference(config)

    assert reference.objectives == pytest.approx((0.3, 15.0, 2.0, 0.05))
    assert reference.feasible


def test_a_problem_with_no_measured_configuration_is_rejected():
    with pytest.raises(ValueError, match="at least one"):
        TabularProblem(records={}, space=SEARCH_SPACE_V1, scenario=Scenario(name="test"))


def test_a_configuration_with_no_repetition_is_rejected():
    key = SEARCH_SPACE_V1.canonical_key(base_config())

    with pytest.raises(ValueError, match="repetition"):
        TabularProblem(records={key: []}, space=SEARCH_SPACE_V1, scenario=Scenario(name="test"))


def test_a_hand_built_key_is_rejected_instead_of_being_unreachable():
    """tuple(config.values()) looks like a key and would never match."""
    wrong = tuple(base_config().values())[:3]

    with pytest.raises(ValueError, match="canonical_key"):
        TabularProblem(records={wrong: [LOW]}, space=SEARCH_SPACE_V1, scenario=Scenario(name="t"))


def test_from_measurements_builds_the_keys_itself():
    problem = TabularProblem.from_measurements(
        measurements={tuple(base_config().items()): [LOW]},
        space=SEARCH_SPACE_V1,
        scenario=Scenario(name="test", max_latency_p95=5.0, max_failure_rate=0.05),
    )

    assert problem.evaluate(base_config(), random.Random(1)).objectives[0] == 0.10


def test_a_measurement_that_is_not_finite_is_rejected():
    with pytest.raises(ValueError, match="finite"):
        Measurement(error=float("nan"), cost_per_1k=1.0, latency_p95=1.0, instability=0.0,
                    failure_rate=0.0)


def test_a_negative_measurement_is_rejected():
    with pytest.raises(ValueError, match="negative"):
        Measurement(error=0.1, cost_per_1k=-1.0, latency_p95=1.0, instability=0.0,
                    failure_rate=0.0)
