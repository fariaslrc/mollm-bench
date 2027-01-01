"""Tests for the grader of programs. Every program here was written by hand."""

import os
import time

import pytest

from mollm_bench.grading import PERMISSION, NotIsolated, passes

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
