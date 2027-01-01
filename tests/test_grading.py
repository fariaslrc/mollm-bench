"""Tests for the grader of programs. Every program here was written by hand."""

import json
import os
import re
import time
from dataclasses import replace
from pathlib import Path

import pytest

from mollm_bench.cli import run_collection
from mollm_bench.grading import (
    PERMISSION,
    NotIsolated,
    apply_verdicts,
    main,
    passes,
    read_verdicts,
    ungraded_programs,
)
from mollm_bench.release import (
    IncompatibleRelease,
    check_attempts,
    load_attempts,
    load_release,
    load_repetitions,
    read_manifest,
    space_of,
)
from mollm_bench.scenarios import scenario
from mollm_bench.task import Attempt
from tests.test_cli import build_plan
from tests.test_mbpp import checked, full

TESTS = ("assert add(1, 2) == 3", "assert add(0, 0) == 0", "assert add(-1, 1) == 0")
RIGHT = "def add(a, b):\n    return a + b"


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setenv(PERMISSION, "1")


@pytest.mark.parametrize("value", [None, "", "0", "yes"])
def test_nothing_runs_where_nobody_said_it_is_isolated(monkeypatch, tmp_path, value):
    if value is None:
        monkeypatch.delenv(PERMISSION)
    else:
        monkeypatch.setenv(PERMISSION, value)
    touched = tmp_path / "touched"

    with pytest.raises(NotIsolated):
        passes(f"open({str(touched)!r}, 'w')", TESTS)
    assert not touched.exists()


@pytest.mark.parametrize(
    "program",
    [
        RIGHT,
        f"from __future__ import annotations\n{RIGHT}",
        f"{RIGHT}\nprint('done')",
        f"{RIGHT}\nif __name__ == '__main__':\n    raise SystemExit(input())",
        f"{RIGHT}\nopen = print = None",
    ],
    ids=["plain", "future", "prints", "demonstration", "hides builtins"],
)
def test_a_right_program_passes(program):
    assert passes(program, TESTS)


@pytest.mark.parametrize(
    "program",
    [
        "def add(a, b):\n    return a - b",
        "def add(a, b):\n    return 3",
        "def other(a, b):\n    return a + b",
        "def add(a, b) return a + b",
        "",
        "raise SystemExit(0)",
        "import os\nos._exit(0)",
        "open('proof', 'w').write('passed')\nraise SystemExit(0)",
        f"{RIGHT}\n'''",
        f"{RIGHT}\nif False:",
        "def add(a, b):\n    return '\ud800'",
    ],
    ids=[
        "wrong",
        "one test of three",
        "other name",
        "syntax",
        "empty",
        "exits with success",
        "exits at once",
        "forges the proof",
        "swallows the tests in a string",
        "hides the tests in a branch",
        "surrogate",
    ],
)
def test_a_wrong_program_does_not(program):
    assert not passes(program, TESTS)


def test_a_program_that_never_ends_is_stopped():
    started = time.monotonic()

    assert not passes("while True:\n    pass", TESTS, timeout_s=1)
    assert time.monotonic() - started < 8


def test_the_program_does_not_see_the_environment(monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "secret")
    assert "SOME_API_KEY" in os.environ

    assert passes("import os", ["assert 'SOME_API_KEY' not in os.environ"])


def test_the_order_of_a_set_is_the_same_in_every_run():
    program = "def order():\n    return ''.join({'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'})"
    seen = [
        order
        for order in _orders()
        if passes(program, [f"assert order() == {order!r}"]) and passes(program, ["assert order()"])
    ]
    assert len(seen) == 1


def _orders():
    """The order a hash seed of zero gives, asked of Python itself, and its reverse."""
    import subprocess
    import sys

    code = "print(''.join({'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'}))"
    env = {**os.environ, "PYTHONHASHSEED": "0"}
    found = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    order = found.stdout.strip()
    return order, order[::-1]


def test_the_imports_of_the_tests_are_there():
    assert passes("x = 4.0", ["assert math.sqrt(x) == 2"], imports=["import math"])


def test_a_problem_without_tests_is_refused():
    with pytest.raises(ValueError, match="without tests"):
        passes(RIGHT, [])


WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "grading.yml"


@pytest.mark.parametrize(
    "guard",
    [
        "--network none",
        "--read-only",
        "--cap-drop ALL",
        "--security-opt no-new-privileges",
        "--user 65534:65534",
        "--pids-limit",
        "--memory ",
        "persist-credentials: false",
        "contents: read",
        "sha256sum -c",
    ],
)
def test_the_container_keeps_every_guard(guard):
    assert guard in WORKFLOW.read_text(encoding="utf-8")


def test_nothing_of_the_workflow_moves_or_carries_a_secret():
    text = WORKFLOW.read_text(encoding="utf-8")

    actions = re.findall(r"uses: (\S+)", text)
    assert actions and all(re.search(r"@[0-9a-f]{40}$", action) for action in actions)
    assert re.search(r"IMAGE: python:\S+@sha256:[0-9a-f]{64}\n", text)
    assert "secrets." not in text and "github.token" not in text.lower()
    assert text.count(PERMISSION) == 1


def test_no_other_workflow_gives_the_permission():
    others = [path for path in WORKFLOW.parent.glob("*.yml") if path != WORKFLOW]

    assert others
    assert not [path.name for path in others if PERMISSION in path.read_text(encoding="utf-8")]


class Writes:
    """A provider that is right two times in three."""

    def __init__(self):
        self.calls = 0

    def generate(self, prompt, temperature, seed):
        self.calls += 1
        sign = "+" if self.calls % 3 else "-"
        text = f"```python\ndef add(a, b):\n    return a {sign} b\n```"
        return Attempt(output=text, cost_usd=0.001, latency_s=0.5)


@pytest.fixture
def pending(tmp_path):
    """A collection of MBPP as it leaves the computer that asked: with answers and no grades."""
    questions, examples = tmp_path / "q.json", tmp_path / "e.jsonl"
    questions.write_text(json.dumps([checked(511), checked(512)]), encoding="utf-8")
    lines = [json.dumps(full(number)) for number in (2, 3, 4, 601)]
    examples.write_text("\n".join(lines), encoding="utf-8")
    plan = build_plan(
        tmp_path,
        dataset=questions,
        examples=examples,
        task="mbpp",
        part="validation",
        models=("model-a-small",),
        context_length=8192,
    )
    run_collection(plan, generator_for=lambda model: Writes(), confirmed=True)
    return plan


def grade(plan, tmp_path, *shards):
    paths = []
    for shard in shards:
        lines = []
        arguments = ["run", str(plan.release), "--questions", str(plan.dataset), "--shard", shard]
        assert main(arguments, printer=lines.append) == 0
        paths.append(tmp_path / f"verdicts-{shard[0]}.jsonl")
        paths[-1].write_text("\n".join(lines) + "\n", encoding="utf-8")
    return paths


def test_a_release_without_grades_is_refused_by_every_reader(pending):
    manifest = read_manifest(pending.release)
    space = space_of(manifest)

    assert manifest["graded"] is False and manifest["context_length"] == 8192
    with pytest.raises(IncompatibleRelease, match="not graded yet"):
        load_repetitions(pending.release, space)
    with pytest.raises(IncompatibleRelease, match="not graded yet"):
        load_release(pending.release, space, scenario("batch"))


def test_an_interrupted_collection_without_grades_resumes(pending):
    provider = Writes()

    summary = run_collection(pending, generator_for=lambda model: provider, confirmed=True)

    assert provider.calls == 0 and summary.configurations_skipped == 4


def test_grading_later_gives_what_grading_at_once_would(pending, tmp_path):
    out = tmp_path / "graded"
    before = (pending.release / "attempts.jsonl").read_bytes()

    paths = grade(pending, tmp_path, "0/2", "1/2")
    assert main(["apply", str(pending.release), *map(str, paths), "--out", str(out)]) == 0

    manifest = read_manifest(out)
    space = space_of(manifest)
    assert manifest["graded"] is True and "2 runs" in manifest["graded_with"]
    assert check_attempts(out, space) == ()
    found = load_repetitions(out, space)
    for (_, _), attempts in load_attempts(out, space).items():
        for one in attempts:
            assert one.score == (1.0 if "a + b" in one.attempt.output else 0.0)
    errors = [measurement.error for repetitions in found for measurement in repetitions]
    assert len(errors) == 8 and sum(errors) / len(errors) == pytest.approx(10 / 32)
    assert (pending.release / "attempts.jsonl").read_bytes() == before


def test_equal_programs_of_one_problem_run_once(pending):
    assert len(ungraded_programs(pending.release)) == 4, "two programs for each of two problems"


def test_a_compressed_release_is_graded_too(pending):
    import lzma

    plain = pending.release / "attempts.jsonl"
    expected = ungraded_programs(pending.release)
    with lzma.open(pending.release / "attempts.jsonl.xz", "wb") as packed:
        packed.write(plain.read_bytes())
    plain.unlink()

    assert ungraded_programs(pending.release) == expected


def test_a_missing_shard_is_noticed(pending, tmp_path, capsys):
    (first,) = grade(pending, tmp_path, "0/1")
    header, *lines = first.read_text(encoding="utf-8").splitlines()
    first.write_text("\n".join([header, *lines[1:]]), encoding="utf-8")

    arguments = ["apply", str(pending.release), str(first), "--out", str(tmp_path / "out")]
    assert main(arguments) == 2
    assert "1 of 4 programs have no grade" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def line(passed, program="p"):
    return json.dumps({"item": "11", "program": program, "passed": passed})


def verdict_files(tmp_path, *files):
    for number, (grader, *lines) in enumerate(files):
        path = tmp_path / f"v{number}.jsonl"
        path.write_text("\n".join([json.dumps({"grader": grader}), *lines]), encoding="utf-8")
        yield path


@pytest.mark.parametrize(
    "files, reason",
    [
        ([("A", line([True, False]))], "same grade every time"),
        ([("A", line([True, True])), ("A", line([False, False]))], "same grade every time"),
        ([("A", line([True, True])), ("B", line([True, True], "q"))], "different graders"),
    ],
)
def test_verdicts_that_do_not_agree_are_refused(tmp_path, files, reason):
    with pytest.raises(IncompatibleRelease, match=reason):
        read_verdicts(verdict_files(tmp_path, *files))


def test_only_a_whole_ungraded_release_is_graded(pending, tmp_path):
    paths = grade(pending, tmp_path, "0/1")
    out = tmp_path / "graded"
    (pending.release / "partial.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(IncompatibleRelease, match="not finished"):
        apply_verdicts(pending.release, paths, out)
    (pending.release / "partial.jsonl").unlink()

    apply_verdicts(pending.release, paths, out)
    with pytest.raises(IncompatibleRelease, match="already exists"):
        apply_verdicts(pending.release, paths, out)
    with pytest.raises(IncompatibleRelease, match="already graded"):
        apply_verdicts(out, paths, tmp_path / "again")

    attempts = pending.release / "attempts.jsonl"
    attempts.write_text(attempts.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    with pytest.raises(IncompatibleRelease, match="does not add up"):
        apply_verdicts(pending.release, paths, tmp_path / "other")


def test_the_solutions_of_the_dataset_are_run_the_same_way(pending):
    lines = []

    assert main(["references", "--questions", str(pending.dataset)], printer=lines.append) == 0

    found = [json.loads(one) for one in lines[1:]]
    assert {one["item"]: one["passed"] for one in found} == {"511": [True] * 2, "512": [True] * 2}


@pytest.mark.parametrize("text", ["", "1", "2/2", "-1/2", "a/b"])
def test_a_shard_that_does_not_exist_is_refused(text, capsys):
    with pytest.raises(SystemExit):
        main(["references", "--questions", "q.json", f"--shard={text}"])
    assert "--shard" in capsys.readouterr().err


def test_a_failed_attempt_is_wrong_at_once_and_is_never_run(pending, tmp_path):
    """There is no program to grade, and waiting for one would leave the release without an end."""

    class NeverAnswers:
        def generate(self, prompt, temperature, seed):
            return Attempt(output=None, cost_usd=0.001, latency_s=0.5, failed=True)

    plan = replace(pending, release=tmp_path / "silent")
    run_collection(plan, generator_for=lambda model: NeverAnswers(), confirmed=True)

    space = space_of(read_manifest(plan.release))
    scores = {one.score for found in load_attempts(plan.release, space).values() for one in found}
    assert scores == {0.0}
    assert ungraded_programs(plan.release) == {}
