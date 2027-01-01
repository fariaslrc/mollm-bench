"""The report: every table and every figure of the paper, out of one function.

The promise in ``docs/protocolo.md`` is that no number of the paper is typed by hand. These tests
hold the end of that promise. The worlds are small and really searched, so that what the report
says can be worked out by hand: a method that always finds the best row, one that never does.
"""

import math
import xml.etree.ElementTree as ElementTree
from dataclasses import replace

import pytest
from scripts.comparison import METHODS

from mollm_bench.problem import Measurement, TabularProblem
from mollm_bench.release import append_record, space_of, write_manifest
from mollm_bench.report import (
    METRICS,
    PLANNED_METHODS,
    Report,
    build_report,
    main,
    write_report,
)
from mollm_bench.scenarios import scenario as published
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import run, write_results
from mollm_bench.yardstick import REFERENCE_NAME, write_yardsticks
from tests.test_release import manifest
from tests.test_space import base_config

VARIANTS = ("zero_shot", "few_shot_3", "cot")


def level(value, instability=None):
    """A row as bad as ``value`` on every objective."""
    return Measurement(value, value, value, value if instability is None else instability, 0.0)


#: The first row beats the second everywhere, and nobody searches the third.
ROWS = ([level(0.1)], [level(0.4)], [level(0.5)])


def world(rows=ROWS, scenario="batch", task="qa"):
    return TabularProblem(
        records={
            SEARCH_SPACE_V1.canonical_key(base_config(prompt_variant=name)): row
            for name, row in zip(VARIANTS, rows, strict=False)
        },
        space=SEARCH_SPACE_V1,
        scenario=published(scenario),
        task=task,
    )


class Picks:
    """Evaluates the rows it is told, in order, and announces all of them."""

    version = "1"

    def __init__(self, name, *rows):
        self.name, self.rows = name, rows

    def search(self, oracle):
        chosen = [oracle.candidates[row] for row in self.rows]
        for config in chosen:
            oracle.evaluate(config)
        return chosen


WINNER, LOSER = Picks("winner", 0), Picks("loser", 1)


def study(problems, algorithms=(WINNER, LOSER), seeds=4, budget=2):
    return [
        run(algorithm, problem, budget=budget, seed=seed)
        for problem in problems
        for algorithm in algorithms
        for seed in range(1, seeds + 1)
    ]


def report_on(*problems, **design):
    problems = problems or (world(),)
    return build_report(study(problems, **design), problems)


def test_the_report_names_every_metric_the_protocol_asks_for():
    assert set(METRICS) == {
        "hypervolume",
        "igd_plus",
        "igd_plus_under_noise",
        "belief_error",
        "belief_error_without_instability",
        "feasibility",
        "believed_hypervolume",
        "false_feasible",
    }


# --- one test per task and scenario, corrected together -------------------------------------------


def test_every_task_and_scenario_is_tested_alone():
    """Four seeds are four blocks, however many scenarios and tasks they were run on."""
    report = report_on(world(), world(scenario="low_budget"), world(task="code"))

    assert list(report.groups) == [("code", "batch"), ("qa", "batch"), ("qa", "low_budget")]
    for group in report.groups.values():
        assert group.tests["hypervolume"].blocks == 4
        assert group.tests["hypervolume"].mean_ranks == (2.0, 1.0), "loser, winner"


def test_a_scenario_where_the_order_is_reversed_is_not_averaged_away():
    """Pooled, one win each would cancel and the study would say there is no difference."""
    reversed_rows = ([level(0.4)], [level(0.1)], [level(0.5)])
    report = report_on(world(), world(reversed_rows, scenario="low_budget"), seeds=10)

    ranks = [group.tests["hypervolume"].mean_ranks for group in report.groups.values()]

    assert ranks == [(2.0, 1.0), (1.0, 2.0)]
    assert all(group.rejected for group in report.groups.values())


@pytest.mark.parametrize(("seeds", "rejected"), [(7, False), (8, True)])
def test_the_main_test_pays_for_the_nine_the_study_planned(seeds, rejected):
    """One winner in every block gives a statistic of N and a tail of erfc(sqrt(N / 2)).

    Uncorrected, both would pass at 5%. Nine times the tail is 0.073 for seven seeds and 0.042 for
    eight, although this report holds a single test.
    """
    (group,) = report_on(seeds=seeds).groups.values()
    tail = math.erfc(math.sqrt(seeds / 2))

    assert group.tests["hypervolume"].p_value == pytest.approx(tail, rel=1e-10)
    assert group.adjusted_p_value == pytest.approx(9 * tail, rel=1e-10)
    assert group.rejected is rejected


def test_the_critical_difference_exists_only_where_the_corrected_test_rejects():
    """Two treatments and eight blocks: 1.960 * sqrt(2 * 3 / (6 * 8))."""
    (weak,) = report_on(seeds=7).groups.values()
    strong_report = report_on(seeds=8)
    (strong,) = strong_report.groups.values()

    assert weak.critical_difference is None
    assert strong.critical_difference == pytest.approx(1.960 / math.sqrt(8))
    assert "qa-batch-critical-difference-hypervolume.svg" in strong_report.figures
    assert "critical-difference" not in " ".join(report_on(seeds=7).figures)


def test_a_secondary_metric_never_gets_a_critical_difference():
    figures = report_on(seeds=31).figures

    assert [name for name in figures if "critical-difference" in name] == [
        "qa-batch-critical-difference-hypervolume.svg"
    ]


def test_a_method_missing_from_one_scenario_is_refused_by_name():
    problems = (world(), world(scenario="low_budget"))
    runs = study(problems[:1]) + study(problems[1:], algorithms=(WINNER,))

    with pytest.raises(ValueError, match="'low_budget'.*'loser'"):
        build_report(runs, problems)


def test_runs_with_different_budgets_are_not_compared():
    problem = world()
    runs = study([problem], algorithms=(WINNER,)) + study([problem], algorithms=(LOSER,), budget=3)

    with pytest.raises(ValueError, match="budget"):
        build_report(runs, [problem])


# --- the yardstick --------------------------------------------------------------------------------


def test_the_hypervolume_is_the_share_of_what_the_table_allows():
    """The best row is the whole front. The other lies beyond a reference of 0.1 + 0.04."""
    (group,) = report_on().groups.values()

    assert group.spreads["hypervolume"]["winner"].mean == 1.0
    assert group.spreads["hypervolume"]["loser"].mean == 0.0
    assert group.yardstick.reference == pytest.approx((0.14,) * 4)


def test_the_yardstick_does_not_depend_on_who_was_compared():
    """The best front any method found would change with the list of methods."""
    (both,) = report_on().groups.values()
    (alone,) = report_on(algorithms=(LOSER,)).groups.values()

    assert alone.yardstick == both.yardstick
    assert alone.spreads["igd_plus"]["loser"] == both.spreads["igd_plus"]["loser"]
    assert alone.spreads["igd_plus"]["loser"].mean > 0, "not even the best one found is perfect"


def test_the_distance_is_measured_in_the_unit_of_the_yardstick():
    """0.3 worse on each of four objectives whose step is 0.04: sqrt(4 * 7.5 ** 2) = 15."""
    (group,) = report_on().groups.values()

    assert group.spreads["igd_plus"]["loser"].mean == pytest.approx(15.0)
    assert group.spreads["igd_plus"]["winner"].mean == 0.0


def test_runs_of_another_table_are_refused():
    better = world(([level(0.05)], [level(0.4)], [level(0.5)]))

    with pytest.raises(ValueError, match="not made on this table"):
        build_report(study([world()]), [better])


def test_runs_without_their_table_are_refused_by_name():
    with pytest.raises(ValueError, match="'code'.*'batch'"):
        build_report(study([world(task="code")]), [world()])


def test_two_tables_for_one_scenario_are_refused():
    with pytest.raises(ValueError, match="two tables"):
        build_report(study([world()]), [world(), world()])


# --- what noise does ------------------------------------------------------------------------------


def lucky(problem, algorithm, drawn):
    """The first seed whose only draw has this error."""
    for seed in range(1, 200):
        result = run(algorithm, problem, budget=1, seed=seed)
        if result.history[0].objectives[0] == drawn:
            return result
    raise AssertionError(f"no seed drew {drawn}")


def test_the_belief_error_is_reported_with_its_sign():
    """The front that was announced looked better than it is, so the error is positive."""
    problem = world(([level(0.1), level(0.3)], [level(0.4)], [level(0.5)]))
    (group,) = build_report([lucky(problem, WINNER, 0.1)], [problem]).groups.values()
    (other,) = build_report([lucky(problem, WINNER, 0.3)], [problem]).groups.values()

    assert group.spreads["belief_error"]["winner"].mean > 0
    assert other.spreads["belief_error"]["winner"].mean < 0


def test_optimism_that_lives_only_in_the_instability_disappears_without_it():
    """The two repetitions agree on all a user pays for and differ in how steady they look."""
    problem = world(([level(0.1, 0.0), level(0.1, 0.2)], [level(0.4)], [level(0.5)]))
    results = (run(WINNER, problem, budget=1, seed=seed) for seed in range(1, 200))
    result = next(one for one in results if one.history[0].objectives[3] == 0.0)

    (group,) = build_report([result], [problem]).groups.values()

    assert group.spreads["belief_error"]["winner"].mean > 0.5
    assert group.spreads["belief_error_without_instability"]["winner"].mean == 0.0


def test_optimism_about_the_error_survives_without_the_instability():
    problem = world(([level(0.1, 0.1), level(0.3, 0.1)], [level(0.4)], [level(0.5)]))

    (group,) = build_report([lucky(problem, WINNER, 0.1)], [problem]).groups.values()

    assert group.spreads["belief_error_without_instability"]["winner"].mean > 0


def test_the_belief_error_is_never_ranked_because_its_sign_has_no_order():
    """Positive is optimism and negative is an unlucky draw; neither is better than the other."""
    report = report_on()
    (group,) = report.groups.values()

    assert not {"belief_error", "belief_error_without_instability"} & set(group.tests)
    assert "belief_error" in group.spreads


# --- the budget to the target ---------------------------------------------------------------------


def test_the_budget_to_the_target_counts_arrivals_apart_from_time():
    """One finds the best row at its second evaluation, and one never does."""
    slow = Picks("slow", 1, 0)
    (group,) = report_on(algorithms=(slow, LOSER), seeds=3).groups.values()

    assert group.arrivals["slow"] == (2, 2, 2)
    assert group.arrivals["loser"] == (None, None, None)


def test_half_of_the_front_is_not_an_arrival():
    """Each end of this front is worth 0.088 of 0.168, and only together are they the target."""
    ends = ([Measurement(0.2, 3.0, 1.0, 0.1, 0.0)], [Measurement(0.6, 1.0, 1.0, 0.1, 0.0)])
    problem = world((*ends, [Measurement(0.7, 3.0, 2.0, 0.2, 0.0)]))

    report = report_on(problem, algorithms=(Picks("both", 0, 1), Picks("one", 0)), seeds=1)
    (group,) = report.groups.values()

    assert group.spreads["hypervolume"]["one"].mean == pytest.approx(0.088 / 0.168)
    assert group.arrivals == {"both": (2,), "one": (None,)}


def test_a_run_that_never_arrived_weighs_on_the_median_as_later_than_any():
    """Two arrive at 1 and three never do. The median of the five is beyond the budget, not 1."""
    problem = world()
    runs = study([problem], algorithms=(replace_name(WINNER, "mixed"),), seeds=2)
    runs += [
        replace(one, seed=one.seed + 2)
        for one in study([problem], algorithms=(replace_name(LOSER, "mixed"),), seeds=3)
    ]

    tables = build_report(runs, [problem]).tables

    assert "| mixed | 2 de 5 | mais de 2 |" in tables


def replace_name(algorithm, name):
    return Picks(name, *algorithm.rows)


# --- what the report writes -----------------------------------------------------------------------


def test_the_effect_size_of_the_winner_against_the_loser_is_total():
    (group,) = report_on().groups.values()

    assert group.effect_size("winner", "loser", "hypervolume") == 1.0
    assert group.effect_size("loser", "winner", "hypervolume") == 0.0


def test_the_effect_size_is_oriented_so_that_above_a_half_always_favours_the_first():
    """IGD+ is minimised: the winner has the smaller value and must still score above a half."""
    (group,) = report_on().groups.values()

    assert group.spreads["igd_plus"]["winner"].mean < group.spreads["igd_plus"]["loser"].mean
    assert group.effect_size("winner", "loser", "igd_plus") == 1.0


def test_a_run_with_no_feasible_solution_counts_as_zero_not_as_a_missing_run():
    """Three seconds do not fit ``realtime``: the run announces nothing, and delivers nothing."""
    slow = Measurement(0.1, 0.1, 3.0, 0.1, 0.0)
    problem = world(([slow], [level(0.4)], [level(0.5)]), scenario="realtime")

    (group,) = report_on(problem).groups.values()

    assert group.spreads["feasibility"]["winner"].mean == 0.0
    assert group.spreads["hypervolume"]["winner"].mean == 0.0
    assert group.tests["hypervolume"].blocks == 4


def test_a_metric_undefined_in_some_run_is_reported_but_never_ranked():
    """A run that delivered nothing has no front, so IGD+ has nothing to measure."""
    slow = Measurement(0.1, 0.1, 3.0, 0.1, 0.0)
    problem = world(([slow], [level(0.4)], [level(0.5)]), scenario="realtime")

    report = report_on(problem)
    (group,) = report.groups.values()

    assert "igd_plus" not in group.tests
    assert "igd_plus_under_noise" in group.tests, "a broken promise is worth nothing, not a hole"
    assert "Sem teste de Friedman" in report.tables
    assert "hypervolume" in group.tests


def test_the_tables_carry_the_numbers_and_not_a_promise_of_them():
    tables = report_on(seeds=8).tables
    tail = math.erfc(2.0)

    assert "winner" in tables and "loser" in tables
    assert f"| qa | batch | 8 | 0 | 8.0000 | {tail:.4f} | {9 * tail:.4f} | rejeita |" in tables
    assert "0.1400, 0.1400, 0.1400, 0.1400" in tables, "the reference is printed"


def test_a_tiny_tail_is_not_written_as_zero():
    tables = report_on(seeds=31).tables

    assert "| 31.0000 | < 0.0001 | < 0.0001 | rejeita |" in tables
    assert "p de Holm < 0.0001." in tables
    assert "= <" not in tables
    assert "p de Holm = 0.0421." in report_on(seeds=8).tables


def test_the_tables_say_when_the_test_is_not_corrected():
    tables = report_on(seeds=8).tables

    assert "p sem correcao" in tables
    assert "nove testes" in tables


def test_the_report_says_how_many_blocks_could_not_tell_the_algorithms_apart():
    """Both algorithms deliver a feasible answer every time, so feasibility never separates them."""
    report = report_on()
    (group,) = report.groups.values()

    assert group.tests["feasibility"].tied_blocks == 4
    assert "4 blocos, 4 com todos empatados" in report.tables


def test_a_study_with_one_algorithm_is_summarised_but_not_compared():
    report = report_on(algorithms=(WINNER,), seeds=3)
    (group,) = report.groups.values()

    assert report.algorithms == ("winner",)
    assert group.tests == {}
    assert group.effect_sizes == {}
    assert group.adjusted_p_value is None and not group.rejected
    assert group.spreads["hypervolume"]["winner"].count == 3


def test_a_report_of_no_runs_at_all_is_refused():
    with pytest.raises(ValueError, match="at least one run"):
        build_report([], [world()])


def test_every_group_has_its_own_figures():
    figures = report_on(world(), world(scenario="low_budget")).figures

    assert "qa-batch-spread-hypervolume.svg" in figures
    assert "qa-low-budget-spread-hypervolume.svg" in figures
    assert "qa-low-budget-front.svg" in figures


def test_writing_the_report_leaves_files_a_reviewer_can_open(tmp_path):
    report = report_on(seeds=8)

    written = write_report(report, tmp_path)

    assert isinstance(report, Report)
    assert (tmp_path / "tables.md").exists()
    for path in written:
        if path.suffix == ".svg":
            ElementTree.fromstring(path.read_text(encoding="utf-8"))
    assert len(written) == len(report.figures) + 1


# --- the command ----------------------------------------------------------------------------------


def files(tmp_path, reference=True):
    """A release with its reference, and the runs of two published scenarios over it."""
    path = tmp_path / "release"
    write_manifest(path, manifest(task="qa"))
    problem = world()
    for config in problem.catalogue():
        append_record(path, config, problem.repetitions(config))
    if reference:
        write_yardsticks(path)
    runs = tmp_path / "runs.jsonl"
    write_results(runs, study([world(), world(scenario="low_budget")]))
    return [str(runs), "--release", str(path), "--out", str(tmp_path / "out")]


def test_the_command_reads_the_runs_and_the_release_and_writes_the_report(tmp_path, capsys):
    arguments = files(tmp_path)

    assert space_of(manifest_of(tmp_path)).version == SEARCH_SPACE_V1.version
    assert main(arguments) == 0
    assert (tmp_path / "out" / "tables.md").exists()
    assert "qa-low-budget-front.svg" in capsys.readouterr().out


def manifest_of(tmp_path):
    from mollm_bench.release import read_manifest

    return read_manifest(tmp_path / "release")


def test_the_command_refuses_a_release_that_never_declared_its_reference(tmp_path, capsys):
    assert main(files(tmp_path, reference=False)) == 2

    assert REFERENCE_NAME in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def planned_study(**changes):
    """The ten methods on the thirty-one seeds, in a world where ``Spends`` always uses up 200."""
    design = {"algorithms": [Spends(name) for name in PLANNED_METHODS], "seeds": 31, "budget": 200}
    return report_on(**{**design, **changes})


class Spends:
    """Reads the first row until the budget is gone, and announces it."""

    version = "1"

    def __init__(self, name, left=0):
        self.name, self.left = name, left

    def search(self, oracle):
        while oracle.remaining > self.left:
            oracle.evaluate(oracle.candidates[0])
        return [oracle.candidates[0]]


def test_only_the_design_of_the_protocol_is_called_the_main_test():
    assert "## Teste principal" in planned_study().tables

    nine = [Spends(name) for name in PLANNED_METHODS[1:]]
    for changes in ({"budget": 50}, {"seeds": 30}, {"algorithms": nine}):
        tables = planned_study(**changes).tables
        assert "## Teste principal" not in tables, changes
        assert "fora do desenho" in tables, changes


def test_a_run_that_stopped_early_is_named_and_takes_the_report_out_of_the_design():
    """Two hundred evaluations against one hundred and ninety-nine is another comparison."""
    first, *rest = PLANNED_METHODS
    report = planned_study(algorithms=[Spends(first, left=1), *map(Spends, rest)])

    assert "## Teste principal" not in report.tables
    assert f"Pararam antes de gastar o orcamento: {first} (31 de 31)." in report.tables
    assert "Pararam antes" not in planned_study().tables


def test_the_methods_of_the_design_are_the_ones_the_comparison_runs():
    assert set(PLANNED_METHODS) == set(METHODS)
    assert list(PLANNED_METHODS) == sorted(PLANNED_METHODS)


def test_an_effect_size_is_not_taken_over_the_runs_that_survived():
    """One method delivers in half of its runs. Judged on those alone, its failures are free."""
    slow = Measurement(0.1, 0.1, 3.0, 0.1, 0.0)
    problem = world(([slow], [level(0.4)], [level(0.5)]), scenario="realtime")
    sometimes = Sometimes("sometimes")

    (group,) = report_on(problem, algorithms=(sometimes, LOSER)).groups.values()

    assert 0 < group.spreads["igd_plus"]["sometimes"].count < 4
    assert "igd_plus" not in group.effect_sizes["loser", "sometimes"]
    assert "hypervolume" in group.effect_sizes["loser", "sometimes"]


class Sometimes(Picks):
    """Picks the row that is never delivered on one seed, and a good one on the next."""

    def __init__(self, name):
        super().__init__(name)
        self.turn = 0

    def search(self, oracle):
        self.turn += 1
        self.rows = (self.turn % 2,)
        return super().search(oracle)


def test_the_tables_say_that_rejecting_names_no_pair():
    assert "So a diferenca critica diz quais" in report_on(seeds=31).tables
