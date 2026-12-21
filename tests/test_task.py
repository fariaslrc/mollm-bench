"""Tests for the task interface and the offline scripted runner."""

import pytest

from mollm_bench.task import Attempt, Item, ScriptedRunner, Task


def items():
    return (
        Item(id="a", payload="2 + 2", reference="4"),
        Item(id="b", payload="3 + 3", reference="6"),
    )


class Arithmetic(Task):
    name = "arithmetic"

    def __init__(self):
        self.items = items()

    def score(self, item, output):
        return 1.0 if output == item.reference else 0.0


def test_a_task_scores_in_the_unit_interval():
    task = Arithmetic()

    assert task.score(task.items[0], "4") == 1.0
    assert task.score(task.items[0], "5") == 0.0


def test_the_scripted_runner_is_offline_and_exact():
    """The harness must be testable without a network call or a cent spent."""
    runner = ScriptedRunner({("a", 1): Attempt(output="4", cost_usd=0.001, latency_s=1.0)})

    attempt = runner.run(config={}, item=items()[0], seed=1)

    assert attempt.output == "4"
    assert not attempt.failed


def test_the_scripted_runner_refuses_an_unscripted_call():
    runner = ScriptedRunner({})

    with pytest.raises(KeyError):
        runner.run(config={}, item=items()[0], seed=1)


def test_a_failed_attempt_carries_no_output():
    attempt = Attempt(output=None, cost_usd=0.0005, latency_s=0.3, failed=True)

    assert attempt.failed
    assert attempt.output is None


def test_an_attempt_that_failed_cannot_claim_an_output():
    with pytest.raises(ValueError, match="failed"):
        Attempt(output="4", cost_usd=0.001, latency_s=1.0, failed=True)
