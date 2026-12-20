"""Tests for the measurement loop, against a world whose numbers are known by hand."""

import pytest

from mollm_bench.collect import estimate_cost, measure, percentile_nearest_rank
from mollm_bench.task import Attempt, Item, ScriptedRunner
from tests.test_task import Arithmetic

# Seed 1 gets one of two items right, seed 2 gets both. Quality per seed: 0.5 and 1.0.
SCRIPT = {
    ("a", 1): Attempt(output="4", cost_usd=0.001, latency_s=1.0),
    ("b", 1): Attempt(output="7", cost_usd=0.001, latency_s=2.0),
    ("a", 2): Attempt(output="4", cost_usd=0.001, latency_s=3.0),
    ("b", 2): Attempt(output="6", cost_usd=0.001, latency_s=4.0),
}


def test_measure_recovers_the_numbers_derived_by_hand():
    measurement = measure(config={}, task=Arithmetic(), runner=ScriptedRunner(SCRIPT), seeds=(1, 2))

    assert measurement.error == pytest.approx(0.25), "1 - mean(0.5, 1.0)"
    assert measurement.instability == pytest.approx(0.25), "population std of (0.5, 1.0)"
    assert measurement.cost_per_1k == pytest.approx(1.0), "0.004 over 4 attempts, per thousand"
    assert measurement.latency_p95 == pytest.approx(4.0), "nearest rank over (1, 2, 3, 4)"
    assert measurement.failure_rate == 0.0


def test_a_single_seed_has_no_measurable_instability():
    measurement = measure(config={}, task=Arithmetic(), runner=ScriptedRunner(SCRIPT), seeds=(2,))

    assert measurement.instability == 0.0
    assert measurement.error == 0.0


def test_a_failed_attempt_scores_zero_and_enters_the_failure_rate():
    script = dict(SCRIPT)
    script[("b", 2)] = Attempt(output=None, cost_usd=0.001, latency_s=4.0, failed=True)

    measurement = measure(config={}, task=Arithmetic(), runner=ScriptedRunner(script), seeds=(1, 2))

    assert measurement.failure_rate == pytest.approx(0.25)
    assert measurement.error == pytest.approx(0.5), "a failure is not a free pass"


def test_measure_refuses_an_empty_set_of_seeds():
    with pytest.raises(ValueError, match="seed"):
        measure(config={}, task=Arithmetic(), runner=ScriptedRunner(SCRIPT), seeds=())


def test_the_percentile_is_the_nearest_rank_and_is_documented_as_such():
    assert percentile_nearest_rank([1.0, 2.0, 3.0, 4.0], 0.95) == 4.0
    assert percentile_nearest_rank([1.0], 0.95) == 1.0
    assert percentile_nearest_rank([5.0, 1.0, 3.0], 0.5) == 3.0


def test_the_cost_estimate_is_known_before_a_cent_is_spent():
    """Nobody starts a collection without seeing the bill first."""
    estimate = estimate_cost(
        configurations=10, items=50, seeds=3, repetitions=4, cost_per_attempt=0.002
    )

    assert estimate.attempts == 10 * 50 * 3 * 4
    assert estimate.usd == pytest.approx(10 * 50 * 3 * 4 * 0.002)


def test_an_exhausted_budget_stops_the_measurement_too():
    """The same stop signal, one layer up: measure must not turn it into a zero score."""
    from mollm_bench.providers import BudgetExhausted

    class Broke:
        def run(self, config, item, seed):
            raise BudgetExhausted("limit reached")

    with pytest.raises(BudgetExhausted):
        measure(config={}, task=Arithmetic(), runner=Broke(), seeds=(1,))
