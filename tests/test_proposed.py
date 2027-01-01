"""Tests for the proposed method: decomposition, inverse model, noise-aware re-evaluation.

Every piece is tested against a truth that is known before the test runs: a lattice whose size is
a binomial coefficient, a Tchebycheff value derived by hand, an inverse map that is exactly linear
and has to be recovered, and a synthetic world where one configuration is the answer.
"""

import math
import os
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from mollm_bench import proposed
from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.proposed import (
    InverseModel,
    ProposedMethod,
    SingularSystem,
    _Belief,
    _is_leader,
    _Memory,
    _Scale,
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


# --- where the budget goes, and in which units the search thinks (ADR 0044) -----------------------


def wide_world(units=(1.0, 1.0, 1.0, 1.0), max_latency=4.0, max_cost=20.0):
    """Sixty configurations with trade-offs, three draws each, under two limits that bite.

    ``units`` multiplies the objectives and their limits, which is all that changes when a price
    is written in cents or a latency in milliseconds.
    """
    rng = random.Random(44)
    records = {}
    for index, variant in enumerate(VARIANTS[:3]):
        for temperature in (0.3, 0.7):
            for top_k in (1, 3, 5, 10, 20):
                for reranker in (0, 1):
                    quality = 0.2 + 0.1 * index + 0.1 * math.log1p(top_k) + 0.03 * reranker
                    config = base_config(
                        prompt_variant=variant,
                        temperature=temperature,
                        top_k=top_k,
                        reranker=reranker,
                    )
                    records[SEARCH_SPACE_V1.canonical_key(config)] = [
                        measurement(
                            error=(1.0 - quality + rng.gauss(0.0, 0.02)) * units[0],
                            cost=(1.0 + 4.0 * index) * (1.0 + 0.25 * top_k) * units[1],
                            latency=(1.0 + index + 0.1 * top_k) * rng.uniform(0.8, 1.2) * units[2],
                            instability=rng.uniform(0.0, 0.1) * temperature * units[3],
                        )
                        for _ in range(3)
                    ]
    return TabularProblem(
        records=records,
        space=SEARCH_SPACE_V1,
        scenario=Scenario(
            "wide", max_latency_p95=max_latency * units[2], max_cost_per_1k=max_cost * units[1]
        ),
    )


def readings(problem, budget, seed, **options):
    """How many times a run read each configuration."""
    result = run(ProposedMethod(**options), problem, budget=budget, seed=seed)
    assert result.evaluations == budget
    return Counter(observed.key for observed in result.history)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_without_re_evaluation_every_reading_is_of_a_new_configuration(seed):
    """Or the ablation re-evaluates by accident, and isolates nothing."""
    counts = readings(wide_world(), budget=50, seed=seed, reevaluate=False)

    assert len(counts) == 50


@pytest.mark.parametrize("cap", [2, 3])
def test_nothing_is_read_past_the_cap_while_something_is_unread(cap):
    """A proposal that lands on a known point is a reading the rule never asked for."""
    counts = [readings(wide_world(), budget=50, seed=seed, max_draws=cap) for seed in (1, 2, 3)]

    assert [max(count.values()) for count in counts] == [cap] * 3


def test_a_table_that_was_read_whole_is_read_again_evenly():
    """Eight configurations and twenty four readings: nothing is new, so nobody is favoured."""
    counts = readings(spread_world(), budget=24, seed=1, reevaluate=False)

    assert sorted(counts.values()) == [3] * 8


UNITS = {
    "error": (2.0**-10, 1.0, 1.0, 1.0),
    "cost": (1.0, 2.0**10, 1.0, 1.0),
    "latency": (1.0, 1.0, 2.0**10, 1.0),
    "instability": (1.0, 1.0, 1.0, 2.0**10),
    "all at once": (2.0**-3, 2.0**12, 2.0**-9, 2.0**5),
}

LIMITS = {
    "many are legal": {},
    "one is legal": {"max_latency": 1.0, "max_cost": 1.3},
    "none is legal": {"max_latency": 0.5, "max_cost": 1.0},
}


@pytest.mark.parametrize("limits", LIMITS.values(), ids=LIMITS)
@pytest.mark.parametrize("units", UNITS.values(), ids=UNITS)
def test_the_unit_of_an_objective_changes_no_choice(units, limits):
    """Dollars or cents, seconds or milliseconds: the same run, reading by reading.

    Powers of two, so that the arithmetic is exact and the comparison needs no tolerance.
    """
    for seed in (1, 2, 3):
        paths = [
            [
                observed.key
                for observed in run(
                    ProposedMethod(), wide_world(units=scale, **limits), budget=50, seed=seed
                ).history
            ]
            for scale in ((1.0, 1.0, 1.0, 1.0), units)
        ]
        assert paths[0] == paths[1], f"seed {seed}"


def belief(*objectives, broken=(-1.0, -1.0, -1.0)):
    return _Belief(config={}, objectives=objectives, margins=(broken,))


def test_the_scale_runs_from_the_best_to_the_worst_of_the_believed_front():
    """By hand. The front is the first two; the third is dominated and the last is illegal.

    Error and cost vary on the front. Latency and instability do not, so they take the range of
    what is legal.
    """
    scale = _Scale.of(
        [
            belief(0.25, 4.0, 1.0, 0.5),
            belief(0.75, 2.0, 1.0, 0.5),
            belief(1.00, 9.0, 3.0, 0.75),
            belief(0.00, 0.0, 9.0, 0.0, broken=(5.0, -1.0, -1.0)),
        ]
    )

    assert scale.low == (0.25, 2.0, 1.0, 0.5)
    assert scale.widths == (0.5, 2.0, 2.0, 0.25)
    assert scale.place((0.5, 3.0, 2.0, 1.0)) == (0.5, 0.5, 0.5, 2.0)


def test_a_single_legal_point_borrows_the_range_of_everything_measured():
    """Its own range is zero, and dividing by 1 instead would let the unit back in."""
    scale = _Scale.of(
        [
            belief(0.5, 8.0, 2.0, 0.0),
            belief(0.25, 4.0, 6.0, 0.0, broken=(1.0, -1.0, -1.0)),
            belief(0.75, 2.0, 4.0, 0.0, broken=(2.0, -1.0, -1.0)),
        ]
    )

    assert scale.low == (0.5, 8.0, 2.0, 0.0)
    assert scale.widths[:3] == (0.5, 6.0, 4.0)
    assert scale.place((0.5, 8.0, 2.0, 0.0)) == (0.0, 0.0, 0.0, 0.0)


def test_before_anything_is_legal_the_scale_comes_from_everything():
    scale = _Scale.of(
        [
            belief(0.25, 4.0, 6.0, 0.0, broken=(1.0, -1.0, -1.0)),
            belief(0.75, 2.0, 4.0, 0.0, broken=(2.0, -1.0, -1.0)),
        ]
    )

    assert scale.low == (0.25, 2.0, 4.0, 0.0)
    assert scale.widths[:3] == (0.5, 2.0, 2.0)


def test_a_broken_limit_is_a_share_of_the_worst_break_of_that_limit():
    """By hand: half of the worst latency plus the whole of the worst cost, whatever the units."""
    seconds = belief(0.5, 1.0, 1.0, 0.0, broken=(4.0, -1.0, 0.25))
    worst = belief(0.5, 1.0, 1.0, 0.0, broken=(8.0, -1.0, 0.125))
    legal = belief(0.5, 1.0, 1.0, 0.0)
    scale = _Scale.of([seconds, worst, legal])

    assert scale.violation(seconds.excesses) == 1.5
    assert scale.violation(worst.excesses) == 1.5
    assert scale.violation(legal.excesses) == 0.0


def test_the_scale_follows_what_the_run_learns():
    """One reading at a time, the best known is at zero and the front fits inside one."""
    problem = wide_world()
    oracle = Oracle(problem, budget=30, rng=random.Random(1))
    memory = _Memory(oracle)

    for key in map(problem.space.canonical_key, oracle.candidates[:30]):
        memory.read(key)
        legal = [known for known, one in memory.beliefs.items() if not any(one.excesses)]
        places = [memory.place(known) for known in legal]
        assert not places or [min(column) for column in zip(*places, strict=True)] == [0.0] * 4


def test_a_second_reading_is_averaged_with_the_first():
    oracle = Oracle(wide_world(), budget=2, rng=random.Random(2))
    memory = _Memory(oracle)
    key = oracle.space.canonical_key(oracle.candidates[0])

    memory.read(key)
    memory.read(key)

    first, second = (seen.objectives for seen in oracle.history)
    assert first != second, "the two draws have to differ, or an average proves nothing"
    assert memory.beliefs[key].objectives == pytest.approx(
        [(a + b) / 2 for a, b in zip(first, second, strict=True)]
    )


def spied(monkeypatch, target, name, watch):
    """Let ``watch`` see every call to ``target.name`` without changing what it returns."""
    real = getattr(target, name)

    def call(*args, **options):
        watch(*args, **options)
        return real(*args, **options)

    monkeypatch.setattr(target, name, call)


def test_only_a_leader_is_offered_a_second_reading(monkeypatch):
    """The rule that names the method. Most incumbents do not lead, and get no second look."""
    offered = Counter()
    spied(monkeypatch, proposed, "wants_certainty", lambda leading, *_: offered.update([leading]))

    run(ProposedMethod(), wide_world(), budget=50, seed=1)

    assert offered[True] > 0
    assert offered[False] > 0


def test_a_leader_is_the_best_of_its_neighbourhood_for_its_own_weight():
    """By hand: cheap and wrong leads where cost weighs, and dear and right where error does."""
    oracle = Oracle(spread_world(), budget=2, rng=random.Random(1))
    memory = _Memory(oracle)
    cheap, right = map(oracle.space.canonical_key, oracle.candidates[:2])
    memory.beliefs = {cheap: belief(0.75, 1.0, 1.0, 0.0), right: belief(0.25, 3.0, 1.0, 0.0)}
    memory._scale = _Scale.of(memory.beliefs.values())

    assert _is_leader(cheap, [right, cheap], (0.0, 1.0, 0.0, 0.0), memory)
    assert not _is_leader(right, [cheap], (0.0, 1.0, 0.0, 0.0), memory)
    assert _is_leader(right, [cheap], (1.0, 0.0, 0.0, 0.0), memory)
    assert _is_leader(cheap, [cheap, cheap], (1.0, 0.0, 0.0, 0.0), memory), "a tie leads"


def test_two_configurations_are_always_compared_under_one_weight(monkeypatch):
    class Weighed(float):
        weight = None

    judged = _Memory.judged

    def judge(self, key, weight):
        distance, broken = judged(self, key, weight)
        distance = Weighed(distance)
        distance.weight = weight
        return distance, broken

    pairs = []
    monkeypatch.setattr(_Memory, "judged", judge)
    spied(monkeypatch, proposed, "better", lambda a, _, b, __: pairs.append((a.weight, b.weight)))

    run(ProposedMethod(), wide_world(), budget=50, seed=1)

    assert len({one for one, _ in pairs}) == 20, "every subproblem should have compared something"
    assert all(one == other for one, other in pairs)


def test_the_inverse_model_learns_each_neighbour_once_and_aims_within_the_step(monkeypatch):
    """The target moves from the ideal by at most the step, in proportion to each weight."""
    taught, targets = [], []
    spied(monkeypatch, InverseModel, "predict", lambda _, target: targets.append(tuple(target)))
    fit = InverseModel.fit
    monkeypatch.setattr(
        InverseModel, "fit", lambda rows, points, ridge: taught.append(points) or fit(rows, points)
    )

    run(ProposedMethod(step=0.15), wide_world(), budget=50, seed=1)

    assert targets
    assert all(len(set(points)) == len(points) for points in taught)
    assert all(0.0 <= value <= 0.15 for target in targets for value in target)
    assert any(value > 0.1 for target in targets for value in target)
    assert all(sum(target) <= 0.15 for target in targets), "weights sum to one"


def test_a_run_says_which_version_of_the_method_made_it():
    """Runs of the versions before met other noise, and must never pass for these."""
    assert run(ProposedMethod(), spread_world(), budget=8, seed=1).version == "3"


SAME_SEED_ELSEWHERE = """
from mollm_bench import proposed
from mollm_bench.study import run
from tests.test_proposed import wide_world

taught = []
fit = proposed.InverseModel.fit.__func__
proposed.InverseModel.fit = classmethod(
    lambda cls, *args, **options: taught.append(args) or fit(cls, *args, **options)
)
run(proposed.ProposedMethod(), wide_world(), budget=50, seed=1)
print(len(taught), taught)
"""


def test_the_same_seed_teaches_the_same_models_in_another_process():
    """Python orders a set of strings differently in each process, and a sum feels the order."""
    root = Path(__file__).resolve().parents[1]
    printed = {
        subprocess.run(
            [sys.executable, "-c", SAME_SEED_ELSEWHERE],
            cwd=root,
            env={
                **os.environ,
                "PYTHONHASHSEED": str(hash_seed),
                "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root)]),
            },
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for hash_seed in (1, 2, 3)
    }

    assert len(printed) == 1
    assert int(printed.pop().split()[0]) > 0, "no model was taught, so nothing was compared"
