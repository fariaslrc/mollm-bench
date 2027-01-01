"""The program that runs the comparison: complete, resumable, and silent about performance."""

from pathlib import Path

import pytest
from scripts import comparison
from scripts.comparison import METHODS, Job, collect, jobs, main, pending

RELEASE = Path(__file__).resolve().parent.parent / "releases" / "local-01"
FREE = ("random_search", "reduced_grid")


def call(out, action="run", *more):
    return main(
        [action, str(RELEASE), "--out", str(out), "--methods", *FREE]
        + ["--scenarios", "batch", "--budgets", "5", "--seeds", "1", "2", *more]
    )


def test_the_study_is_ten_methods_three_scenarios_two_budgets_and_31_seeds():
    assert len(METHODS) == 10
    assert len(jobs()) == len(set(jobs())) == 10 * 3 * 2 * 31
    assert {job.seed for job in jobs()} == set(range(1, 32))


def test_every_method_signs_its_runs_with_the_name_it_is_listed_under():
    assert {name: make().name for name, make in METHODS.items()} == {name: name for name in METHODS}


def test_a_run_says_how_far_it_went_and_never_how_well(tmp_path, capsys):
    assert call(tmp_path) == 0

    said = capsys.readouterr().out
    assert said.splitlines() == ["0 of 4 runs already there", "0 runs missing, 0 failed"]


def test_a_second_call_runs_only_what_is_missing(tmp_path, monkeypatch):
    call(tmp_path)
    wanted = jobs(FREE, ("batch",), (5,), (1, 2))
    lost = wanted[2]
    lost.file(tmp_path).unlink()

    assert pending(tmp_path, wanted) == [lost]
    kept = wanted[0].file(tmp_path).stat().st_mtime_ns
    call(tmp_path)
    assert pending(tmp_path, wanted) == []
    assert wanted[0].file(tmp_path).stat().st_mtime_ns == kept


def test_joining_refuses_while_a_run_is_missing(tmp_path):
    call(tmp_path)
    Job("random_search", "batch", 5, 2).file(tmp_path).unlink()

    with pytest.raises(SystemExit, match="1 runs missing"):
        call(tmp_path, "collect")


def test_joining_refuses_a_file_that_holds_another_run(tmp_path):
    call(tmp_path)
    one, two = jobs(FREE, ("batch",), (5,), (1, 2))[:2]
    one.file(tmp_path).write_bytes(two.file(tmp_path).read_bytes())

    with pytest.raises(SystemExit, match="holds"):
        collect(tmp_path, [one, two])


def test_joining_writes_every_run_in_the_same_order(tmp_path):
    call(tmp_path)

    assert call(tmp_path, "collect") == 0
    results = comparison.read_results(tmp_path / "runs-5.jsonl")
    assert [(one.algorithm, one.seed) for one in results] == [
        (name, seed) for name in FREE for seed in (1, 2)
    ]


def test_a_run_that_breaks_is_named_and_the_command_fails(tmp_path, capsys):
    status = main(
        ["run", str(tmp_path / "nothing"), "--out", str(tmp_path), "--methods", "random_search"]
        + ["--scenarios", "batch", "--budgets", "5", "--seeds", "1"]
    )

    assert status == 1
    assert "FAILED ('random_search', 'batch', 5, 1)" in capsys.readouterr().out


def test_runs_of_another_version_of_the_suite_are_never_joined(tmp_path):
    """A folder that is resumed after the rules changed would mix two studies in one table."""
    assert call(tmp_path) == 0
    (old,) = tmp_path.rglob("random_search-01.json")
    old.write_text(old.read_text(encoding="utf-8").replace(comparison.__version__, "0.13.0"))

    with pytest.raises(SystemExit, match="random_search-01.json.*0.13.0"):
        call(tmp_path, "collect")
