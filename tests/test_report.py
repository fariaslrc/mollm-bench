"""The report: every table and every figure of the paper, out of one function.

The promise in ``docs/protocolo.md`` is that no number of the paper is typed by hand. These tests
hold the end of that promise: given runs, the report must produce the numbers, and a case built so
that its p-value has a closed form shows the number is really computed.
"""

import math
import xml.etree.ElementTree as ElementTree

import pytest

from mollm_bench.report import METRICS, Report, build_report, main, write_report
from mollm_bench.study import RunResult

REFERENCE = (1.0, 1.0, 1.0, 1.0)


def _run(algorithm, scenario, seed, believed, truth=None, feasible=1):
    return RunResult(
        algorithm=algorithm,
        version="1",
        scenario=scenario,
        seed=seed,
        budget=8,
        evaluations=8,
        believed=tuple(believed),
        truth=tuple(truth if truth is not None else believed),
        feasible_believed=feasible,
        infeasible_believed=0,
        history=(),
        announced=(("point",),) if believed else (),
        false_feasible=0,
    )


def _two_algorithms(blocks=4):
    """``winner`` dominates ``loser`` in every block, by the same margin every time."""
    results = []
    for seed in range(1, blocks + 1):
        results.append(_run("winner", "batch", seed, [(0.1, 0.1, 0.1, 0.1)]))
        results.append(_run("loser", "batch", seed, [(0.5, 0.5, 0.5, 0.5)]))
    return results


def test_the_report_names_every_metric_the_protocol_asks_for():
    assert set(METRICS) == {
        "hypervolume",
        "igd_plus",
        "belief_error",
        "feasibility",
        "believed_hypervolume",
        "false_feasible",
    }


def test_a_consistent_winner_takes_the_first_mean_rank():
    report = build_report(_two_algorithms(), reference=REFERENCE)

    friedman = report.tests["hypervolume"]

    assert friedman.mean_ranks[report.algorithms.index("winner")] == 1.0
    assert friedman.mean_ranks[report.algorithms.index("loser")] == 2.0


def test_the_p_value_of_the_consistent_case_is_the_closed_form():
    """Two algorithms over four blocks, always in the same order: the statistic is N, df is 1."""
    report = build_report(_two_algorithms(blocks=4), reference=REFERENCE)

    friedman = report.tests["hypervolume"]

    assert friedman.statistic == pytest.approx(4.0, rel=1e-12)
    assert friedman.p_value == pytest.approx(math.erfc(math.sqrt(2.0)), rel=1e-10)


def test_the_effect_size_of_the_winner_against_the_loser_is_total():
    report = build_report(_two_algorithms(), reference=REFERENCE)

    assert report.effect_size("winner", "loser", "hypervolume") == 1.0
    assert report.effect_size("loser", "winner", "hypervolume") == 0.0


def test_the_belief_error_is_reported_with_its_sign():
    """The believed front is better than the truth, so the error is positive: optimism."""
    results = []
    for seed in (1, 2, 3):
        results.append(
            _run("optimist", "batch", seed, [(0.1, 0.1, 0.1, 0.1)], truth=[(0.4, 0.4, 0.4, 0.4)])
        )
        results.append(_run("honest", "batch", seed, [(0.3, 0.3, 0.3, 0.3)]))

    report = build_report(results, reference=REFERENCE)
    spread = report.spreads["belief_error"]["optimist"]

    assert spread.mean > 0
    assert report.spreads["belief_error"]["honest"].mean == pytest.approx(0.0)


def test_a_run_with_no_feasible_solution_counts_as_zero_not_as_a_missing_run():
    results = []
    for seed in (1, 2, 3):
        delivered = None if seed % 2 else []
        results.append(_run("sometimes", "batch", seed, [(0.1, 0.1, 0.1, 0.1)], truth=delivered))
        results.append(_run("always", "batch", seed, [(0.2, 0.2, 0.2, 0.2)]))

    report = build_report(results, reference=REFERENCE)

    assert report.spreads["feasibility"]["sometimes"].mean == pytest.approx(2.0 / 3.0)
    assert report.spreads["feasibility"]["always"].mean == 1.0


def test_the_reference_point_has_to_match_the_objectives():
    with pytest.raises(ValueError):
        build_report(_two_algorithms(), reference=(1.0, 1.0))


def test_the_report_refuses_a_reference_point_nobody_declared():
    """ADR 0010: the reference is chosen once and written into the release, never derived here."""
    with pytest.raises(ValueError):
        build_report(_two_algorithms(), reference=())


def test_the_tables_carry_the_numbers_and_not_a_promise_of_them():
    report = build_report(_two_algorithms(), reference=REFERENCE)

    tables = report.tables

    assert "winner" in tables and "loser" in tables
    assert "Hipervolume" in tables
    assert "Friedman" in tables
    assert f"{math.erfc(math.sqrt(2.0)):.4f}" in tables


def test_the_report_draws_one_diagram_per_metric_that_can_be_ranked():
    report = build_report(_two_algorithms(), reference=REFERENCE)

    assert "critical-difference-hypervolume.svg" in report.figures
    assert "spread-hypervolume.svg" in report.figures
    assert "front-batch.svg" in report.figures


def test_writing_the_report_leaves_files_a_reviewer_can_open(tmp_path):
    report = build_report(_two_algorithms(), reference=REFERENCE)

    written = write_report(report, tmp_path)

    assert (tmp_path / "tables.md").exists()
    for path in written:
        if path.suffix == ".svg":
            ElementTree.fromstring(path.read_text(encoding="utf-8"))
    assert len(written) == len(report.figures) + 1


def test_the_command_reads_a_results_file_and_writes_the_report(tmp_path):
    from mollm_bench.study import write_results

    source = tmp_path / "results.jsonl"
    write_results(source, _two_algorithms())
    destination = tmp_path / "out"

    code = main([str(source), "--out", str(destination), "--reference", "1.0", "1.0", "1.0", "1.0"])

    assert code == 0
    assert (destination / "tables.md").exists()


def test_the_command_refuses_to_invent_a_reference_point(tmp_path):
    from mollm_bench.study import write_results

    source = tmp_path / "results.jsonl"
    write_results(source, _two_algorithms())

    with pytest.raises(SystemExit):
        main([str(source), "--out", str(tmp_path / "out")])


def test_a_report_is_a_report_whatever_else_it_holds():
    assert isinstance(build_report(_two_algorithms(), reference=REFERENCE), Report)


def test_a_metric_undefined_in_some_run_is_reported_but_never_ranked():
    """A run that believed in nothing has no front, so IGD+ has nothing to measure."""
    results = []
    for seed in (1, 2, 3):
        results.append(_run("winner", "batch", seed, [(0.1, 0.1, 0.1, 0.1)]))
        results.append(_run("empty", "batch", seed, [(0.5, 0.5, 0.5, 0.5)], truth=[], feasible=0))

    report = build_report(results, reference=REFERENCE)

    assert "igd_plus" not in report.tests
    assert "critical-difference-igd-plus.svg" not in report.figures
    assert "Sem teste de Friedman" in report.tables
    assert "hypervolume" in report.tests


def test_a_study_with_one_algorithm_is_summarised_but_not_compared():
    results = [_run("alone", "batch", seed, [(0.1, 0.1, 0.1, 0.1)]) for seed in (1, 2, 3)]

    report = build_report(results, reference=REFERENCE)

    assert report.algorithms == ("alone",)
    assert report.tests == {}
    assert report.effect_sizes == {}
    assert report.spreads["hypervolume"]["alone"].count == 3


def test_a_report_of_no_runs_at_all_is_refused():
    with pytest.raises(ValueError, match="at least one run"):
        build_report([], reference=REFERENCE)


def test_the_belief_error_is_never_ranked_because_its_sign_has_no_order():
    """Positive is optimism and negative is an unlucky draw; neither is better than the other."""
    report = build_report(_two_algorithms(), reference=REFERENCE)

    assert "belief_error" not in report.tests
    assert "critical-difference-belief-error.svg" not in report.figures
    assert "belief_error" in report.spreads


def test_the_refusal_of_a_missing_reference_says_where_it_belongs():
    """An empty reference is not a shape mismatch; it is a value that comes from the release."""
    with pytest.raises(ValueError, match="belongs to the release"):
        build_report(_two_algorithms(), reference=())


def test_the_effect_size_is_oriented_so_that_above_a_half_always_favours_the_first():
    """IGD+ is minimised: the winner has the smaller value and must still score above a half."""
    report = build_report(_two_algorithms(), reference=REFERENCE)

    assert report.spreads["igd_plus"]["winner"].mean < report.spreads["igd_plus"]["loser"].mean
    assert report.effect_size("winner", "loser", "igd_plus") == 1.0


def test_the_report_says_how_many_blocks_could_not_tell_the_algorithms_apart():
    """Both algorithms deliver a feasible answer every time, so feasibility never separates them."""
    report = build_report(_two_algorithms(blocks=4), reference=REFERENCE)

    assert report.tests["feasibility"].tied_blocks == 4
    assert "4 blocos, 4 com todos empatados." in report.tables
    assert "4 blocos, 0 com todos empatados." in report.tables
