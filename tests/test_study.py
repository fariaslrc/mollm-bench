"""Tests for the study runner: a budget that is enforced, a truth that stays hidden, a seed that
reproduces everything.

The runner is where RQ2 becomes measurable. The algorithm reports the front it believes in, built
from the draws it saw; the runner re-evaluates exactly those configurations against the reference
truth. The difference between the two is the whole point of the suite.
"""

import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from mollm_bench.imcmoead import IMCMOEAD
from mollm_bench.metrics import hypervolume
from mollm_bench.problem import Measurement, Scenario, TabularProblem, UnknownConfiguration
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import (
    BudgetSpent,
    Oracle,
    RandomSearch,
    ReducedGrid,
    RunResult,
    check_run,
    deliveries,
    read_results,
    run,
    run_study,
    write_results,
)
from tests.test_space import base_config


def measurement(error, latency=1.0, cost=12.0, failure=0.01):
    return Measurement(
        error=error,
        cost_per_1k=cost,
        latency_p95=latency,
        instability=0.02,
        failure_rate=failure,
    )


def build_problem(table=None, scenario=None):
    """A small measured world. Each configuration carries two repetitions with a known mean."""
    table = table or {
        "cot": (measurement(0.10), measurement(0.50)),
        "zero_shot": (measurement(0.30), measurement(0.30)),
        "few_shot_3": (measurement(0.40), measurement(0.60)),
        "cot_self_consistency": (measurement(0.20), measurement(0.20)),
    }
    records = {}
    for variant, repetitions in table.items():
        config = base_config(prompt_variant=variant)
        records[SEARCH_SPACE_V1.canonical_key(config)] = list(repetitions)
    return TabularProblem(
        records=records,
        space=SEARCH_SPACE_V1,
        scenario=scenario or Scenario(name="test", max_latency_p95=5.0, max_failure_rate=0.05),
    )


class Fixed:
    """An algorithm that evaluates a configuration it is told to, and believes in what it saw."""

    name = "fixed"
    version = "1"

    def __init__(self, picks=1, believe=None):
        self.picks = picks
        self.believe = believe

    def search(self, oracle):
        seen = [oracle.evaluate(config) for config in oracle.candidates[: self.picks]]
        assert seen
        return self.believe if self.believe is not None else oracle.candidates[: self.picks]


def test_the_problem_lists_the_configurations_it_measured():
    """The search happens over the measured set; the suite does not interpolate."""
    problem = build_problem()

    catalogue = problem.catalogue()

    assert len(catalogue) == 4
    assert all(problem.repetitions(config) for config in catalogue)


def test_an_oracle_refuses_an_evaluation_past_the_budget():
    problem = build_problem()
    oracle = Oracle(problem, budget=2, rng=random.Random(1))

    oracle.evaluate(oracle.candidates[0])
    oracle.evaluate(oracle.candidates[1])

    with pytest.raises(BudgetSpent):
        oracle.evaluate(oracle.candidates[2])


def test_the_oracle_counts_what_was_spent_and_what_is_left():
    problem = build_problem()
    oracle = Oracle(problem, budget=3, rng=random.Random(1))

    oracle.evaluate(oracle.candidates[0])

    assert oracle.spent == 1
    assert oracle.remaining == 2


def test_the_oracle_does_not_expose_the_reference_truth():
    """An algorithm that could read the mean would answer RQ2 by assuming its conclusion."""
    oracle = Oracle(build_problem(), budget=1, rng=random.Random(1))

    assert not hasattr(oracle, "reference")
    assert not hasattr(oracle, "problem")


def test_an_unmeasured_configuration_is_an_error_not_a_silent_skip():
    """Well formed and never measured is a fact about the suite, not a bug in the caller."""
    oracle = Oracle(build_problem(), budget=5, rng=random.Random(1))

    with pytest.raises(UnknownConfiguration):
        oracle.evaluate(base_config(prompt_variant="cot", temperature=0.1))


def test_a_configuration_outside_the_space_is_a_bug_in_the_algorithm():
    oracle = Oracle(build_problem(), budget=5, rng=random.Random(1))

    with pytest.raises(ValueError):
        oracle.evaluate(base_config(model="model-does-not-exist"))


def test_a_refused_evaluation_costs_no_budget():
    """An algorithm is not charged for a question the suite could not answer."""
    oracle = Oracle(build_problem(), budget=5, rng=random.Random(1))

    with pytest.raises(UnknownConfiguration):
        oracle.evaluate(base_config(prompt_variant="cot", temperature=0.1))

    assert oracle.spent == 0


def test_the_history_keeps_every_draw_in_order():
    problem = build_problem()
    oracle = Oracle(problem, budget=3, rng=random.Random(1))

    for config in oracle.candidates[:3]:
        oracle.evaluate(config)

    assert len(oracle.history) == 3
    assert all(len(observed.objectives) == 4 for observed in oracle.history)


def test_the_same_seed_reproduces_the_whole_run():
    problem = build_problem()

    first = run(RandomSearch(), problem, budget=6, seed=11)
    second = run(RandomSearch(), problem, budget=6, seed=11)

    assert first == second


def test_another_seed_gives_another_run():
    problem = build_problem()

    first = run(RandomSearch(), problem, budget=6, seed=11)
    second = run(RandomSearch(), problem, budget=6, seed=12)

    assert first.history != second.history


def test_a_run_records_the_algorithm_the_scenario_the_seed_and_the_budget():
    result = run(RandomSearch(), build_problem(), budget=4, seed=3)

    assert isinstance(result, RunResult)
    assert result.algorithm == "random_search"
    assert result.scenario == "test"
    assert result.seed == 3
    assert result.budget == 4
    assert result.evaluations <= 4


def test_the_believed_front_is_what_the_algorithm_saw_and_the_truth_front_is_the_mean():
    """The same configurations, two readings. Their difference is the belief error."""
    table = {
        "cot": (measurement(0.10), measurement(0.50)),
        "zero_shot": (measurement(0.45), measurement(0.45)),
    }
    problem = build_problem(table)
    lucky = [config for config in problem.catalogue() if config["prompt_variant"] == "cot"]

    result = run(Fixed(picks=2, believe=lucky), problem, budget=2, seed=1)

    assert len(result.believed) == 1
    assert len(result.truth) == 1
    assert result.truth[0][0] == pytest.approx(0.30), "the mean of the two repetitions"


def test_a_believed_configuration_that_was_never_evaluated_is_refused():
    """Believing costs budget. Otherwise an algorithm would believe in the whole catalogue."""
    problem = build_problem()
    never = [config for config in problem.catalogue() if config["prompt_variant"] == "few_shot_3"]

    with pytest.raises(ValueError):
        run(Fixed(picks=1, believe=never), problem, budget=2, seed=1)


def test_the_believed_front_keeps_only_what_the_scenario_allows():
    """A constrained study reports a feasible front; an infeasible point is not a result."""
    table = {
        "cot": (measurement(0.10, latency=9.0), measurement(0.10, latency=9.0)),
        "zero_shot": (measurement(0.40), measurement(0.40)),
    }
    problem = build_problem(table)

    result = run(Fixed(picks=2), problem, budget=2, seed=1)

    assert result.believed == ((0.40, 12.0, 1.0, 0.02),)
    assert result.infeasible_believed == 1


def test_a_run_where_nothing_is_feasible_still_returns_a_result():
    table = {"cot": (measurement(0.10, latency=9.0), measurement(0.10, latency=9.0))}
    problem = build_problem(table)

    result = run(Fixed(picks=1), problem, budget=2, seed=1)

    assert result.believed == ()
    assert result.truth == ()
    assert result.feasible_believed == 0


def test_the_belief_error_of_a_run_is_computable_from_what_it_records():
    """The record has to carry both fronts, or RQ2 cannot be answered after the fact."""
    problem = build_problem()
    result = run(RandomSearch(), problem, budget=8, seed=5)
    reference = (1.0, 100.0, 100.0, 1.0)

    believed = hypervolume(result.believed, reference)
    truth = hypervolume(result.truth, reference)

    assert believed - truth == pytest.approx(result.belief_error(reference))


def test_random_search_spends_its_whole_budget():
    result = run(RandomSearch(), build_problem(), budget=7, seed=2)

    assert result.evaluations == 7


def test_random_search_reads_the_whole_table_before_it_repeats():
    """Drawn with replacement, it would waste a fifth of the budget and be an easier rival."""
    for seed in range(1, 6):
        once = run(RandomSearch(), build_problem(), budget=4, seed=seed)
        twice = run(RandomSearch(), build_problem(), budget=8, seed=seed)

        assert len({one.key for one in once.history}) == 4
        assert sorted(Counter(one.key for one in twice.history).values()) == [2, 2, 2, 2]


def test_random_search_still_reaches_every_configuration_first():
    first = {run(RandomSearch(), build_problem(), 1, seed).history[0].key for seed in range(1, 40)}

    assert len(first) == 4


def test_the_least_read_are_the_unread_while_there_are_any():
    """By hand, four configurations: one leaves at each reading, until all are back together."""
    oracle = Oracle(build_problem(), budget=6, rng=random.Random(1))
    first, second, third, fourth = oracle.candidates
    assert oracle.least_read() == (first, second, third, fourth)

    oracle.evaluate(third)
    assert oracle.least_read() == (first, second, fourth)
    oracle.evaluate(third)
    oracle.evaluate(first)
    assert oracle.least_read() == (second, fourth)
    oracle.evaluate(second)
    oracle.evaluate(fourth)
    assert oracle.least_read() == (first, second, fourth), "the third was read twice"


def test_a_refused_reading_does_not_count_as_one():
    problem = build_problem()
    oracle = Oracle(problem, budget=1, rng=random.Random(1))
    with pytest.raises(UnknownConfiguration):
        oracle.evaluate(base_config(model=SEARCH_SPACE_V1.parameter("model").domain[-1]))

    assert oracle.least_read() == oracle.candidates


@pytest.mark.parametrize("name", ["random_search", "im_c_moead"])
def test_a_run_made_under_the_common_rule_says_so(name):
    """Runs from before it read points twice by accident, and must never pass for these."""
    algorithm = {"random_search": RandomSearch, "im_c_moead": IMCMOEAD}[name]()

    assert (algorithm.name, algorithm.version[0]) == (name, "2")


def test_the_reduced_grid_visits_the_same_points_whatever_the_seed():
    """A deterministic reference has to be deterministic, or it is just another random run.

    What the seed may change is the noise it is served, never which configurations it visits.
    """
    problem = build_problem()

    first = run(ReducedGrid(), problem, budget=3, seed=1)
    second = run(ReducedGrid(), problem, budget=3, seed=99)

    assert [observed.key for observed in first.history] == [
        observed.key for observed in second.history
    ]


def test_the_reduced_grid_never_repeats_a_configuration():
    result = run(ReducedGrid(), build_problem(), budget=4, seed=1)

    assert len({observed.key for observed in result.history}) == 4


def test_an_algorithm_that_stops_early_keeps_the_budget_it_did_not_spend():
    result = run(Fixed(picks=1), build_problem(), budget=10, seed=1)

    assert result.evaluations == 1


def test_a_study_runs_every_algorithm_on_every_seed():
    problem = build_problem()

    results = run_study(
        algorithms=(RandomSearch(), ReducedGrid()),
        problems={"test": problem},
        budget=4,
        seeds=(1, 2, 3),
    )

    assert len(results) == 2 * 3
    assert {result.algorithm for result in results} == {"random_search", "reduced_grid"}
    assert {result.seed for result in results} == {1, 2, 3}


def test_a_study_is_reproducible_as_a_whole():
    problem = build_problem()
    arguments = dict(
        algorithms=(RandomSearch(),), problems={"test": problem}, budget=4, seeds=(1, 2)
    )

    assert run_study(**arguments) == run_study(**arguments)


def test_results_round_trip_through_a_file(tmp_path):
    results = run_study(
        algorithms=(RandomSearch(),), problems={"test": build_problem()}, budget=4, seeds=(1,)
    )
    path = tmp_path / "results.jsonl"

    write_results(path, results)

    assert read_results(path) == results


def test_a_written_result_is_plain_json_a_reviewer_can_read(tmp_path):
    results = run_study(
        algorithms=(RandomSearch(),), problems={"test": build_problem()}, budget=4, seeds=(1,)
    )
    path = tmp_path / "results.jsonl"

    write_results(path, results)
    record = json.loads(path.read_text(encoding="utf-8").splitlines()[0])

    assert record["algorithm"] == "random_search"
    assert record["version"]
    assert record["scenario"] == "test"


def test_two_algorithms_on_the_same_seed_meet_the_same_noise():
    """Common random numbers: the draw depends on the order of the evaluations, not on who asked.

    Without this, half the difference between two methods on one seed would be the luck of the
    draw, and a paired comparison between them would not be legitimate.
    """
    problem = build_problem()

    one = run(Fixed(picks=3), problem, budget=3, seed=4)
    other = run(ReducedGrid(), problem, budget=3, seed=4)

    assert [observed.objectives for observed in one.history] == [
        observed.objectives for observed in other.history
    ]


def test_the_algorithm_stream_is_not_the_noise_stream():
    """A change in how an algorithm samples must not change the noise it is served."""
    problem = build_problem()
    oracle = Oracle(problem, budget=2, rng=random.Random(4))

    oracle.rng.random()
    oracle.rng.random()
    first = oracle.evaluate(oracle.candidates[0]).objectives

    untouched = Oracle(problem, budget=2, rng=random.Random(4))

    assert untouched.evaluate(untouched.candidates[0]).objectives == first


def test_a_budget_below_one_is_refused():
    with pytest.raises(ValueError):
        Oracle(build_problem(), budget=0, rng=random.Random(1))


class Repeats:
    """An algorithm that spends its budget re-evaluating the same configuration."""

    name = "repeats"
    version = "1"

    def __init__(self, times):
        self.times = times

    def search(self, oracle):
        config = oracle.candidates[0]
        for _ in range(self.times):
            oracle.evaluate(config)
        return [config]


def test_the_belief_about_a_point_is_the_mean_of_the_draws_the_algorithm_saw():
    """Re-evaluating has to buy a better belief, or noise-aware search would be invisible."""
    table = {"cot": (measurement(0.10), measurement(0.50))}
    problem = build_problem(table)

    result = run(Repeats(times=2), problem, budget=2, seed=4)

    assert [observed.objectives[0] for observed in result.history] == [0.10, 0.50], (
        "seed 4 draws one of each, which is what makes the mean different from either draw"
    )
    assert result.believed[0][0] == pytest.approx(0.30), "the mean of its own two draws"


def test_one_draw_of_each_point_is_believed_as_drawn():
    table = {"cot": (measurement(0.10), measurement(0.10))}
    problem = build_problem(table)

    result = run(Repeats(times=1), problem, budget=1, seed=1)

    assert result.believed[0][0] == pytest.approx(0.10)


def test_a_dominated_point_does_not_enter_the_believed_front():
    """The front is the trade-offs, not everything the algorithm liked."""
    table = {
        "cot": (measurement(0.10, cost=1.0), measurement(0.10, cost=1.0)),
        "zero_shot": (measurement(0.40, cost=5.0), measurement(0.40, cost=5.0)),
    }
    problem = build_problem(table)

    result = run(Fixed(picks=2), problem, budget=2, seed=1)

    assert result.believed == ((0.10, 1.0, 1.0, 0.02),)
    assert result.feasible_believed == 2, "both were believed; only one is on the front"


# --- the task, and what the run would have delivered on the way -----------------------------------


def named(problem, task):
    return TabularProblem(
        records={
            problem.space.canonical_key(config): problem.repetitions(config)
            for config in problem.catalogue()
        },
        space=problem.space,
        scenario=problem.scenario,
        task=task,
    )


def test_a_run_says_which_task_it_searched_and_the_file_keeps_it(tmp_path):
    result = run(RandomSearch(), named(build_problem(), "code"), budget=4, seed=1)

    write_results(tmp_path / "runs.jsonl", [result])

    assert result.task == "code"
    assert read_results(tmp_path / "runs.jsonl") == (result,)


def test_a_file_that_does_not_say_the_task_is_refused_with_the_reason(tmp_path):
    path = tmp_path / "runs.jsonl"
    write_results(path, [run(RandomSearch(), build_problem(), budget=4, seed=1)])
    record = json.loads(path.read_text(encoding="utf-8"))
    del record["task"]
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="ADR 0043"):
        read_results(path)


@pytest.mark.parametrize("seed", range(1, 9))
def test_the_last_delivery_is_the_one_the_run_was_judged_by(seed):
    """Both methods announce whatever looks good in all they saw, so the two readings must meet."""
    problem = build_problem()
    for algorithm in (RandomSearch(), ReducedGrid()):
        result = run(algorithm, problem, budget=4, seed=seed)
        path = deliveries(result, problem)

        assert len(path) == result.evaluations
        assert set(path[-1]) == set(result.truth)


def test_a_lucky_draw_of_an_illegal_point_delivers_nothing_on_the_way():
    """Latencies 1 and 10 under a limit of 5: the mean is 5.5. The draw looked legal and was not."""
    table = {"cot": (measurement(0.1, latency=1.0), measurement(0.1, latency=10.0))}
    problem = build_problem(table)
    lucky = next(
        result
        for result in (run(Repeats(times=1), problem, budget=1, seed=s) for s in range(1, 50))
        if result.believed
    )

    assert deliveries(lucky, problem) == ((),)


def test_what_looks_illegal_is_not_delivered_even_when_it_is_legal():
    """Latencies 1 and 7 under a limit of 5: the mean of 4 is legal, and a draw of 7 hides it."""
    problem = build_problem({"cot": (measurement(0.1), measurement(0.1, latency=7.0))})
    unlucky = next(
        result
        for result in (run(Repeats(times=1), problem, budget=1, seed=s) for s in range(1, 50))
        if not result.believed
    )

    assert problem.reference(problem.catalogue()[0]).feasible
    assert deliveries(unlucky, problem) == ((),)


@pytest.mark.parametrize(("second", "worth", "after"), [(0.70, 0.40, 0.30), (0.40, 0.25, 0.25)])
def test_a_second_draw_withdraws_a_point_only_when_the_mean_says_so(second, worth, after):
    """0.10 beats 0.30 and is announced at once. A second draw of 0.70 takes its mean to 0.40,
    and it goes. One of 0.40 takes it to 0.25, and it stays although that draw alone would lose.
    """
    table = {
        "cot": (measurement(0.10), measurement(second)),
        "zero_shot": (measurement(0.30), measurement(0.30)),
    }
    problem = build_problem(table)
    cot, zero = problem.catalogue()

    class Script:
        name, version = "script", "1"

        def search(self, oracle):
            for config in (zero, cot, cot):
                oracle.evaluate(config)
            return [zero, cot]

    result = next(
        found
        for found in (run(Script(), problem, budget=3, seed=s) for s in range(1, 200))
        if [seen.objectives[0] for seen in found.history] == [0.30, 0.10, second]
    )
    errors = [[point[0] for point in front] for front in deliveries(result, problem)]

    assert errors == [[0.30], [pytest.approx(worth)], [pytest.approx(after)]]


def test_a_run_is_checked_against_the_table_it_says_it_searched():
    problem = build_problem()
    other = build_problem({"cot": (measurement(0.9), measurement(0.9))})
    result = run(ReducedGrid(), problem, budget=4, seed=1)

    check_run(result, problem)
    for table in (other, build_problem({"zero_shot": (measurement(0.9), measurement(0.9))})):
        with pytest.raises(ValueError, match="not made on this table"):
            check_run(result, table)


def test_a_table_that_changed_only_a_limit_is_another_table():
    problem = build_problem()
    tighter = build_problem(scenario=Scenario(name="test", max_latency_p95=0.5))
    result = run(ReducedGrid(), problem, budget=4, seed=1)

    with pytest.raises(ValueError, match="not made on this table"):
        check_run(result, tighter)


def test_a_count_of_broken_promises_that_does_not_follow_is_refused():
    result = run(ReducedGrid(), build_problem(), budget=4, seed=1)

    with pytest.raises(ValueError, match="not made on this table"):
        check_run(replace(result, false_feasible=1), build_problem())
