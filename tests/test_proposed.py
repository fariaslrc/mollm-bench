"""Tests for the proposed method: decomposition, inverse model, noise-aware re-evaluation.

Every piece is tested against a truth that is known before the test runs: a lattice whose size is
a binomial coefficient, a Tchebycheff value derived by hand, an inverse map that is exactly linear
and has to be recovered, and a synthetic world where one configuration is the answer.
"""

import math
import random

import pytest

from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.proposed import (
    InverseModel,
    ProposedMethod,
    SingularSystem,
    better,
    ideal_point,
    simplex_lattice,
    tchebycheff,
    wants_certainty,
)
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import Oracle, run
from tests.test_space import base_config


def measurement(error, latency=1.0, cost=12.0, failure=0.01, instability=0.02):
    return Measurement(
        error=error,
        cost_per_1k=cost,
        latency_p95=latency,
        instability=instability,
        failure_rate=failure,
    )


def world(table, scenario=None):
    """A measured world keyed by prompt variant and temperature, so points really differ."""
    records = {}
    for (variant, temperature), repetitions in table.items():
        config = base_config(prompt_variant=variant, temperature=temperature)
        records[SEARCH_SPACE_V1.canonical_key(config)] = list(repetitions)
    return TabularProblem(
        records=records,
        space=SEARCH_SPACE_V1,
        scenario=scenario or Scenario(name="test", max_latency_p95=5.0, max_failure_rate=0.05),
    )


VARIANTS = ("zero_shot", "few_shot_3", "cot", "cot_self_consistency")


def spread_world(best=("cot", 0.3)):
    """Eight configurations; one of them is better than every other on every objective."""
    table = {}
    for index, variant in enumerate(VARIANTS):
        for step, temperature in enumerate((0.3, 0.7)):
            error = 0.30 + 0.05 * index + 0.02 * step
            table[(variant, temperature)] = (measurement(error),)
    table[best] = (measurement(0.05, cost=1.0, latency=0.5, instability=0.001),)
    return world(table)


def test_the_lattice_has_as_many_weights_as_the_binomial_says():
    """For m objectives and H divisions the simplex lattice has C(H + m - 1, m - 1) points."""
    weights = simplex_lattice(objectives=4, divisions=3)

    assert len(weights) == math.comb(3 + 4 - 1, 4 - 1) == 20


def test_every_weight_sums_to_one():
    for weight in simplex_lattice(objectives=4, divisions=3):
        assert sum(weight) == pytest.approx(1.0)


def test_no_weight_is_repeated():
    weights = simplex_lattice(objectives=3, divisions=4)

    assert len(set(weights)) == len(weights)


def test_the_corners_of_the_simplex_are_in_the_lattice():
    """Each single-objective corner has to be there, or an extreme of the front is unreachable."""
    weights = set(simplex_lattice(objectives=3, divisions=4))

    assert (1.0, 0.0, 0.0) in weights
    assert (0.0, 0.0, 1.0) in weights


def test_a_lattice_of_one_objective_is_a_single_weight():
    assert simplex_lattice(objectives=1, divisions=5) == ((1.0,),)


def test_the_tchebycheff_value_is_the_largest_weighted_distance_to_the_ideal():
    """By hand: weights (0.5, 0.5), ideal (0, 0), point (2, 6) gives max(1, 3) = 3."""
    assert tchebycheff((2.0, 6.0), (0.5, 0.5), ideal=(0.0, 0.0)) == pytest.approx(3.0)


def test_a_zero_weight_does_not_silence_an_objective_completely():
    """A weight of zero would make an objective free, and its subproblem unbounded there.

    With the floor, two points that tie on the weighted objective are still told apart by the one
    whose weight is zero.
    """
    cheap = tchebycheff((0.0, 1.0), (1.0, 0.0), ideal=(0.0, 0.0))
    wasteful = tchebycheff((0.0, 100.0), (1.0, 0.0), ideal=(0.0, 0.0))

    assert 0.0 < cheap < wasteful


def test_the_ideal_point_shifts_the_value():
    assert tchebycheff((2.0, 6.0), (0.5, 0.5), ideal=(2.0, 2.0)) == pytest.approx(2.0)


def test_a_feasible_point_beats_an_infeasible_one_however_good_its_objectives():
    assert better(value=10.0, violation=0.0, other_value=0.1, other_violation=0.5)


def test_between_two_infeasible_points_the_less_violating_one_wins():
    assert better(value=10.0, violation=0.1, other_value=0.1, other_violation=0.5)


def test_between_two_feasible_points_the_better_value_wins():
    assert better(value=0.1, violation=0.0, other_value=0.2, other_violation=0.0)
    assert not better(value=0.2, violation=0.0, other_value=0.1, other_violation=0.0)


def test_a_tie_does_not_replace_the_incumbent():
    """Replacing on a tie churns the population without improving it."""
    assert not better(value=0.2, violation=0.0, other_value=0.2, other_violation=0.0)


def test_the_inverse_model_recovers_a_map_that_is_exactly_linear():
    """Known truth: decision = 2 * f1 - f2 + 0.25, recovered from points that obey it."""
    objectives = [(0.1, 0.4), (0.5, 0.2), (0.9, 0.9), (0.3, 0.7), (0.7, 0.1)]
    decisions = [(2 * a - b + 0.25,) for a, b in objectives]
    model = InverseModel.fit(objectives, decisions, ridge=0.0)

    predicted = model.predict((0.6, 0.3))

    assert predicted[0] == pytest.approx(2 * 0.6 - 0.3 + 0.25, abs=1e-6)


def test_the_ridge_is_what_makes_repeated_points_fittable():
    """Neighbourhood points are often nearly collinear, which is when the system is singular.

    Without the ridge there is no single answer and the fit says so, rather than returning a
    number that looks like one.
    """
    objectives = [(0.5, 0.5)] * 4
    decisions = [(0.3,)] * 4

    with pytest.raises(SingularSystem):
        InverseModel.fit(objectives, decisions, ridge=0.0)

    model = InverseModel.fit(objectives, decisions, ridge=1e-6)

    assert model.predict((0.5, 0.5))[0] == pytest.approx(0.3, abs=1e-4)


def test_the_inverse_model_refuses_to_be_fitted_on_nothing():
    with pytest.raises(ValueError):
        InverseModel.fit([], [], ridge=1e-6)


def test_the_inverse_model_refuses_mismatched_rows():
    with pytest.raises(ValueError):
        InverseModel.fit([(0.1, 0.2)], [(0.3,), (0.4,)], ridge=1e-6)


def test_the_method_spends_its_whole_budget():
    result = run(ProposedMethod(), spread_world(), budget=24, seed=1)

    assert result.evaluations == 24


def test_the_same_seed_reproduces_the_method():
    problem = spread_world()

    assert run(ProposedMethod(), problem, budget=20, seed=7) == run(
        ProposedMethod(), problem, budget=20, seed=7
    )


def test_a_budget_smaller_than_the_population_still_returns_a_result():
    result = run(ProposedMethod(), spread_world(), budget=3, seed=1)

    assert result.evaluations == 3
    assert result.feasible_believed + result.infeasible_believed >= 1


def test_the_method_only_ever_evaluates_measured_configurations():
    problem = spread_world()
    measured = {SEARCH_SPACE_V1.canonical_key(config) for config in problem.catalogue()}

    result = run(ProposedMethod(), problem, budget=30, seed=3)

    assert {observed.key for observed in result.history} <= measured


def test_the_method_finds_the_point_that_dominates_everything():
    """A world with one answer. A method that cannot find it under a generous budget is broken."""
    problem = spread_world()
    best = SEARCH_SPACE_V1.canonical_key(base_config(prompt_variant="cot", temperature=0.3))

    for seed in (1, 2, 3):
        result = run(ProposedMethod(), problem, budget=40, seed=seed)
        assert best in {observed.key for observed in result.history}, f"seed {seed}"


def test_a_noisy_incumbent_is_re_evaluated_instead_of_trusted():
    """The point of the method: under noise, spending budget on certainty is a legitimate move."""
    table = {
        ("cot", 0.3): (measurement(0.05), measurement(0.95)),
        ("zero_shot", 0.3): (measurement(0.50),),
        ("few_shot_3", 0.3): (measurement(0.52),),
        ("cot_self_consistency", 0.3): (measurement(0.54),),
    }
    problem = world(table)

    result = run(ProposedMethod(), problem, budget=20, seed=5)
    counts = {}
    for observed in result.history:
        counts[observed.key] = counts.get(observed.key, 0) + 1

    assert max(counts.values()) > 1, "no configuration was ever re-evaluated"


def test_the_method_without_re_evaluation_never_spends_twice_on_one_point():
    """The ablation the protocol asks for: the same method with the rule switched off."""
    problem = spread_world()

    result = run(ProposedMethod(reevaluate=False), problem, budget=8, seed=5)
    keys = [observed.key for observed in result.history]

    assert len(set(keys)) == len(keys)


def test_the_two_variants_carry_different_names_in_the_result():
    """An ablation that reports under the same name as the method is unreadable in a table."""
    assert ProposedMethod().name != ProposedMethod(reevaluate=False).name


def test_the_method_reports_the_configurations_it_evaluated():
    problem = spread_world()

    result = run(ProposedMethod(), problem, budget=12, seed=2)

    assert result.feasible_believed + result.infeasible_believed == len(
        {observed.key for observed in result.history}
    )


def test_the_method_respects_an_oracle_that_is_already_spent():
    problem = spread_world()
    oracle = Oracle(problem, budget=1, rng=random.Random(1))
    oracle.evaluate(oracle.candidates[0])

    assert ProposedMethod().search(oracle) == []


def test_the_tchebycheff_refuses_widths_that_do_not_match():
    with pytest.raises(ValueError):
        tchebycheff((1.0, 2.0), (0.5,), ideal=(0.0, 0.0))


def test_a_lattice_needs_an_objective_and_a_division():
    with pytest.raises(ValueError):
        simplex_lattice(objectives=0, divisions=3)
    with pytest.raises(ValueError):
        simplex_lattice(objectives=3, divisions=0)


def test_the_ideal_point_is_the_running_best_of_each_objective():
    """By hand: two points, the ideal takes the lower value of each column."""
    assert ideal_point([(1.0, 5.0), (3.0, 2.0)]) == (1.0, 2.0)


def test_certainty_is_bought_only_for_a_leader_and_only_up_to_the_cap():
    assert wants_certainty(leading=True, draws=1, max_draws=2)
    assert not wants_certainty(leading=False, draws=1, max_draws=2)
    assert not wants_certainty(leading=True, draws=2, max_draws=2)


def test_the_two_variants_do_not_walk_the_same_path_on_the_same_seed():
    """The ablation has to change the run, or it is an ablation of nothing."""
    problem = spread_world()

    with_rule = run(ProposedMethod(), problem, budget=26, seed=3)
    without_rule = run(ProposedMethod(reevaluate=False), problem, budget=26, seed=3)

    assert [observed.key for observed in with_rule.history] != [
        observed.key for observed in without_rule.history
    ]


def test_the_seeding_does_not_pay_twice_for_a_point_it_already_measured():
    """Fewer measured points than subproblems is the normal case, so the seeding cycles.

    Paying for the second assignment would spend the whole budget before the search began. The
    rule has no other black-box signature than the path the run takes, which is what this checks:
    with the rule removed, the run that follows is a different one.
    """
    problem = spread_world()
    size = len(problem.catalogue())
    assert size < len(simplex_lattice(objectives=4, divisions=3)), "the seeding has to cycle"

    result = run(ProposedMethod(), problem, budget=size + 6, seed=1)

    assert len({observed.key for observed in result.history[:size]}) == size
