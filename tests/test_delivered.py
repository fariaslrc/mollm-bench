"""What a run delivers: the front it announced, read against the reference, under the same limits.

Three small worlds whose answer is known before the test runs. In each, the noise either hides a
broken limit, or makes a legal point look broken, or changes which point deserves to be announced.
"""

import json

import pytest

from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.proposed import _Belief
from mollm_bench.report import METRICS, build_report
from mollm_bench.scenarios import check_scenario
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import promises, read_results, run, write_results
from tests.test_space import base_config

REFERENCE = (1.0, 1.0, 4.0, 1.0)
LIMIT = Scenario(name="limit", max_latency_p95=2.0)
VARIANTS = ("zero_shot", "few_shot_3", "cot", "cot_self_consistency")


def measured(error, latency=0.0, failure=0.0, cost=0.0):
    return Measurement(
        error=error,
        cost_per_1k=cost,
        latency_p95=latency,
        instability=0.0,
        failure_rate=failure,
    )


def world(*points, scenario=LIMIT):
    """One configuration per argument, each with the repetitions it is given."""
    return TabularProblem(
        records={
            SEARCH_SPACE_V1.canonical_key(base_config(prompt_variant=name)): list(repetitions)
            for name, repetitions in zip(VARIANTS, points, strict=False)
        },
        space=SEARCH_SPACE_V1,
        scenario=scenario,
    )


class Sweep:
    """Evaluates every configuration ``draws`` times and hands all of them back."""

    version = "1"

    def __init__(self, draws=1, name="sweep"):
        self.draws = draws
        self.name = name

    def search(self, oracle):
        for config in oracle.candidates:
            for _ in range(self.draws):
                oracle.evaluate(config)
        return oracle.candidates


def run_that_drew(problem, algorithm, budget, objective, values):
    """The first seed whose draws are exactly ``values`` on ``objective``, in any order."""
    for seed in range(1, 500):
        result = run(algorithm, problem, budget=budget, seed=seed)
        if sorted(one.objectives[objective] for one in result.history) == sorted(values):
            return result
    raise AssertionError(f"no seed drew {values}")


# --- 02: the limit applies to the mean, for the search as for the reference -----------------------


def test_a_search_that_saw_every_repetition_agrees_with_the_reference_on_the_limit():
    """Latencies 1 and 3 under a limit of 2: the mean is 2, which the limit allows."""
    problem = world([measured(0.25, latency=1.0), measured(0.25, latency=3.0)])

    result = run_that_drew(problem, Sweep(draws=2), 2, 2, [1.0, 3.0])

    assert problem.reference(problem.catalogue()[0]).feasible
    assert result.feasible_believed == 1
    assert result.believed == ((0.25, 0.0, 2.0, 0.0),)


@pytest.mark.parametrize(
    ("scenario", "low", "high"),
    [
        (Scenario("latency", max_latency_p95=2.0), {"latency": 1.0}, {"latency": 3.0}),
        (Scenario("failure", max_failure_rate=0.05), {"failure": 0.0}, {"failure": 0.1}),
        (Scenario("cost", max_cost_per_1k=1.0), {"cost": 0.5}, {"cost": 1.5}),
    ],
)
def test_the_proposed_method_judges_a_point_by_the_mean_of_its_draws(scenario, low, high):
    """The method keeps its own beliefs, so the rule has to hold there and in the runner."""
    good, bad = measured(0.1, **low), measured(0.1, **high)
    problem = world([good, bad], scenario=scenario)
    evaluation = problem.evaluate(problem.catalogue()[0], _Script(0))
    other = problem.evaluate(problem.catalogue()[0], _Script(1))

    first = _Belief(config={}, objectives=evaluation.objectives, margins=(evaluation.margins,))
    belief = first.updated(other.objectives, other.margins)

    assert evaluation.feasible and not other.feasible
    assert not any(belief.excesses)
    assert belief.draws == 2


class _Script:
    """A stand-in for the random stream that always picks the repetition it is told."""

    def __init__(self, index):
        self.index = index

    def randrange(self, _):
        return self.index


def test_a_limit_the_mean_breaks_is_still_broken_after_every_repetition():
    problem = world([measured(0.25, latency=1.0), measured(0.25, latency=5.0)])

    result = run_that_drew(problem, Sweep(draws=2), 2, 2, [1.0, 5.0])

    assert result.believed == ()
    assert result.infeasible_believed == 1


def test_every_reader_of_a_limit_gives_the_same_verdict_on_its_edge():
    """Means that land on the limit are where three spellings of one rule would disagree."""
    for step in range(1, 60):
        gap = step / 37.0
        repetitions = [measured(0.2, latency=2.0 - gap), measured(0.2, latency=2.0 + gap)]
        problem = world(repetitions)
        by_reference = problem.reference(problem.catalogue()[0]).feasible
        by_scenario = check_scenario(LIMIT, [repetitions]).feasible == 1
        seen = run_that_drew(problem, Sweep(draws=2), 2, 2, [2.0 - gap, 2.0 + gap])

        assert by_reference == by_scenario == (seen.feasible_believed == 1), gap


# --- 03: the front that is judged is the front that was announced ---------------------------------


def lucky_and_hidden():
    """The first point looks best and is not; the second looks dominated and is best."""
    return world([measured(0.2), measured(1.0)], [measured(0.4), measured(0.0)])


def test_a_point_the_run_did_not_announce_cannot_rescue_it():
    result = run_that_drew(lucky_and_hidden(), Sweep(), 2, 0, [0.2, 0.4])

    assert result.believed == ((0.2, 0.0, 0.0, 0.0),)
    assert result.truth == ((0.6, 0.0, 0.0, 0.0),), "the announced point, and only it"
    assert result.belief_error(REFERENCE) == pytest.approx(0.4 * 4.0)


def test_the_run_records_which_configurations_it_announced():
    problem = lucky_and_hidden()

    result = run_that_drew(problem, Sweep(), 2, 0, [0.2, 0.4])

    assert result.announced == (SEARCH_SPACE_V1.canonical_key(problem.catalogue()[0]),)


def test_two_configurations_that_look_equal_are_both_announced():
    """The points collapse into one on the front, and the configurations do not."""
    problem = world([measured(0.2), measured(0.2)], [measured(0.2), measured(0.2)])

    result = run(Sweep(), problem, budget=2, seed=1)

    assert len(result.believed) == 1
    assert len(result.announced) == 2


def test_a_configuration_handed_back_twice_is_announced_once():
    class Twice(Sweep):
        def search(self, oracle):
            return [*super().search(oracle)] * 2

    result = run(Twice(), world([measured(0.2)]), budget=1, seed=1)

    assert len(result.announced) == 1
    assert result.feasible_believed == 1


def test_the_announcement_survives_the_file(tmp_path):
    result = run_that_drew(lucky_and_hidden(), Sweep(), 2, 0, [0.2, 0.4])

    write_results(tmp_path / "runs.jsonl", [result])

    assert read_results(tmp_path / "runs.jsonl") == (result,)


def test_a_file_from_before_the_announcement_is_refused_with_the_reason(tmp_path):
    """Its fronts were built under the old rule, and nothing in the numbers would show it."""
    path = tmp_path / "runs.jsonl"
    write_results(path, [run(Sweep(), world([measured(0.2)]), budget=1, seed=1)])
    record = json.loads(path.read_text(encoding="utf-8"))
    del record["announced"]
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="ADR 0037"):
        read_results(path)


# --- 01: the ranking reads what was delivered -----------------------------------------------------


def cheap_and_legal():
    """A second row so that the table has a front: worse in error, and never announced here."""
    return [measured(0.5, latency=1.0)] * 2


class First(Sweep):
    """Announces the first configuration of the table and nothing else."""

    def search(self, oracle):
        oracle.evaluate(oracle.candidates[0])
        return oracle.candidates[:1]


def only_group(runs, *problems):
    (group,) = build_report(runs, problems).groups.values()
    return group


def test_an_announced_point_that_breaks_the_limit_delivers_nothing():
    """Latencies 1 and 5 under a limit of 2. One lucky draw announces an illegal point."""
    problem = world([measured(0.25, latency=1.0), measured(0.25, latency=5.0)], cheap_and_legal())
    broken = run_that_drew(problem, First(), 1, 2, [1.0])

    spreads = only_group([broken], problem).spreads

    assert spreads["hypervolume"]["sweep"].mean == 0.0
    assert spreads["feasibility"]["sweep"].mean == 0.0
    assert spreads["false_feasible"]["sweep"].mean == 1.0
    assert spreads["believed_hypervolume"]["sweep"].mean > 1.0


def test_the_optimist_does_not_outrank_the_method_that_delivers():
    """One sees 0.0 and delivers 0.5; the other sees and delivers 0.4."""

    class Second(Sweep):
        def search(self, oracle):
            oracle.evaluate(oracle.candidates[1])
            return oracle.candidates[1:]

    problem = world([measured(0.0), measured(1.0)], [measured(0.4), measured(0.4)])
    optimist = run_that_drew(problem, First(name="optimist"), 1, 0, [0.0])
    honest = run(Second(name="honest"), problem, budget=1, seed=optimist.seed)

    group = only_group([optimist, honest], problem)
    ranks = dict(zip(("honest", "optimist"), group.tests["hypervolume"].mean_ranks, strict=True))

    assert ranks == {"honest": 1.0, "optimist": 2.0}


def test_what_a_method_believes_is_described_and_never_ranked():
    assert not METRICS["believed_hypervolume"].ranked
    assert not METRICS["false_feasible"].ranked
    assert METRICS["hypervolume"].ranked


def test_a_run_that_announced_nothing_has_no_share_of_broken_promises():
    """Zero would praise it for promising nothing."""
    problem = world([measured(0.25, latency=9.0)], cheap_and_legal())

    spreads = only_group([run(First(), problem, budget=1, seed=1)], problem).spreads

    assert "sweep" not in spreads["false_feasible"]
    assert spreads["feasibility"]["sweep"].mean == 0.0


def test_the_effect_size_covers_only_what_has_a_better_side():
    """An A12 of a signed error, or of a belief, would read optimism as a win."""
    problem = world([measured(0.2)])
    runs = [run(Sweep(name=name), problem, budget=1, seed=1) for name in ("a", "b")]

    pair = only_group(runs, problem).effect_sizes[("a", "b")]

    assert set(pair) == {"hypervolume", "igd_plus", "igd_plus_under_noise", "feasibility"}


# --- what whoever picks by the announcement gets --------------------------------------------------


def misread():
    """Two rows of the true front, (0.3, 0.2) and (0.2, 0.4) in error and cost.

    One draw in two shows the first with an error of 0.5.
    """
    return world(
        [measured(0.1, cost=0.2), measured(0.5, cost=0.2)],
        [measured(0.2, cost=0.4)],
    )


def test_a_promise_is_the_mean_of_the_draws_next_to_what_the_reference_says():
    problem = misread()
    result = run_that_drew(problem, Sweep(), 2, 0, (0.5, 0.2))

    first, second = promises(result, problem)

    assert first == (pytest.approx((0.5, 0.2, 0.0, 0.0)), pytest.approx((0.3, 0.2, 0.0, 0.0)))
    assert second == (pytest.approx((0.2, 0.4, 0.0, 0.0)), pytest.approx((0.2, 0.4, 0.0, 0.0)))


def test_a_promise_that_breaks_a_limit_has_no_truth_to_give():
    """One lucky draw of two hides a latency whose mean, 3, is over the limit of 2."""
    problem = world([measured(0.1, latency=1.0), measured(0.1, latency=5.0)])
    result = run_that_drew(problem, Sweep(), 1, 2, (1.0,))

    assert promises(result, problem) == ((pytest.approx((0.1, 0.0, 1.0, 0.0)), None),)


def test_the_report_charges_for_the_pick_that_the_noise_misled():
    """Both rows are delivered, so IGD+ is zero. The misread one is announced too far to be picked.

    Whoever wants the first row is sent to the second, which costs 0.2 more on a scale 0.22 wide.
    The other user gets what they wanted, and the mean halves the loss.
    """
    problem = misread()
    result = run_that_drew(problem, Sweep(), 2, 0, (0.5, 0.2))

    spreads = only_group([result], problem).spreads

    assert spreads["igd_plus"]["sweep"].mean == pytest.approx(0.0)
    assert spreads["igd_plus_under_noise"]["sweep"].mean == pytest.approx(0.5 * 0.2 / 0.22)


def test_a_promise_read_twice_is_the_mean_of_both_draws():
    """0.1 and 0.5, in either order, promise 0.3. The last draw alone would promise one of them."""
    problem = world([measured(0.1), measured(0.5)])
    result = run_that_drew(problem, Sweep(draws=2), 2, 0, (0.1, 0.5))

    ((promised, _),) = promises(result, problem)

    assert promised[0] == pytest.approx(0.3)


def test_the_user_is_charged_the_truth_and_not_the_promise():
    """Only the first row is announced, with an error of 0.5 that is 0.3 in truth.

    One user wanted it and loses nothing. The other wanted an error of 0.2 and gets 0.3, on a scale
    0.11 wide. Charged by the promise, both would seem to lose more.
    """
    problem = misread()
    result = run_that_drew(problem, First(), 1, 0, (0.5,))

    spreads = only_group([result], problem).spreads

    assert spreads["igd_plus_under_noise"]["sweep"].mean == pytest.approx(0.5 * 0.1 / 0.11)
