"""Tests for the rule that accepts or rejects a new task. Every number here is invented."""

import json
import math
import runpy
from pathlib import Path

import pytest
from scripts import pilot
from scripts.pilot import MODELS, checks, configurations, noise, read, verdict

from mollm_bench.cli import run_collection
from mollm_bench.release import IncompatibleRelease
from mollm_bench.task import Attempt
from tests.test_cli import build_plan
from tests.test_finqa import record

ROOT = Path(__file__).resolve().parent.parent
ITEMS = 50


def measured(right=lambda config, draw, item: item < 25 - draw % 2, **changes):
    """A pilot where ``right`` says which answers are, and ``changes`` shape the attempts."""
    from mollm_bench.collect import ScoredAttempt

    latency = changes.get("latency", lambda config: 1.0)
    failed = changes.get("failed", lambda config, item: False)
    text = changes.get("text", lambda config, item: "1")
    found = []
    for config in configurations():
        repetitions = []
        for repetition in range(2):
            attempts = []
            for seed in range(2):
                for item in range(ITEMS):
                    lost = failed(config, item)
                    good = not lost and right(config, 2 * repetition + seed, item)
                    attempt = Attempt(
                        output=None if lost else text(config, item),
                        cost_usd=0.0,
                        latency_s=latency(config),
                        failed=lost,
                    )
                    attempts.append(ScoredAttempt(seed, str(item), float(good), attempt))
            repetitions.append(attempts)
        found.append((config, repetitions))
    return found


def apart(config, draw, item):
    """Retrieval gets half right, memory a fifth, and one question in fifty changes each draw."""
    if config["retriever"] == "none":
        return item < 10
    return item < 24 or (item < 29 and config["temperature"] > 0 and (draw + item) % 2)


def missed(attempts, readable=str.isdigit):
    return [check.name for check in checks(attempts, readable) if not check.passed]


def test_a_task_that_meets_every_line_is_accepted():
    found = checks(measured(apart), str.isdigit)

    assert [check.name for check in found if not check.passed] == []
    assert verdict(found).startswith("ACCEPTED")


@pytest.mark.parametrize(
    "share, passes", [(0.18, False), (0.20, True), (0.94, True), (0.96, False)]
)
def test_the_best_configuration_is_neither_lost_nor_perfect(share, passes):
    attempts = measured(lambda c, d, i: i < ITEMS * share - 0.01 if c["retriever"] == "bm25" else 0)

    assert ("best score" not in missed(attempts)) is passes


@pytest.mark.parametrize("worst, passes", [(20, True), (21, False)])
def test_configurations_must_be_ten_points_apart(worst, passes):
    attempts = measured(lambda c, d, i: i < (25 if c["retriever"] == "bm25" else worst))

    assert ("best minus worst" not in missed(attempts)) is passes


def test_noise_is_the_one_of_the_earlier_test():
    """One question in fifty that is right half of the time: variance 1/3 over four draws."""
    attempts = measured(lambda c, d, i: i == 0 and d % 2)

    assert noise(attempts, MODELS[0], 0.7) == pytest.approx(math.sqrt((1 / 3) / 50 / 100))


def test_one_model_without_noise_rejects_the_task():
    def quiet(config, draw, item):
        return apart(config, 0 if config["model"] == MODELS[1] else draw, item)

    assert missed(measured(quiet)) == ["noise"]


def test_noise_at_temperature_zero_does_not_count():
    def only_at_zero(config, draw, item):
        if config["retriever"] == "none":
            return item < 10
        return item < 24 or (config["temperature"] == 0 and item < 29 and draw % 2)

    assert missed(measured(only_at_zero)) == ["noise"]


@pytest.mark.parametrize("slow, passes", [(MODELS[:1], True), (MODELS[:2], False)])
def test_two_models_must_fit_in_realtime(slow, passes):
    attempts = measured(apart, latency=lambda c: 2.1 if c["model"] in slow else 2.0)

    assert ("realtime" not in missed(attempts)) is passes


@pytest.mark.parametrize(
    "lost, prompt, passes", [(1, "zero_shot", True), (2, "zero_shot", False), (9, "cot", True)]
)
def test_only_zero_shot_failures_decide(lost, prompt, passes):
    attempts = measured(
        apart,
        failed=lambda c, i: (
            c["model"] == MODELS[2] and c["prompt_variant"] == prompt and i >= ITEMS - lost
        ),
    )

    assert ("failures of zero_shot" not in missed(attempts)) is passes


@pytest.mark.parametrize("odd, passes", [(5, True), (6, False)])
def test_answers_out_of_form_allow_one_correction(odd, passes):
    attempts = measured(
        apart, text=lambda c, i: "?" if c["model"] == MODELS[0] and i >= ITEMS - odd else "1"
    )

    found = checks(attempts, str.isdigit)
    assert ("form" not in missed(attempts)) is passes
    assert verdict(found).startswith("ACCEPTED" if passes else "FORM")


def test_a_model_that_never_answers_has_no_readable_answer():
    attempts = measured(apart, failed=lambda c, i: c["model"] == MODELS[0])

    assert "form" in missed(attempts) and "failures of zero_shot" in missed(attempts)


def test_the_form_does_not_excuse_another_miss():
    found = checks(measured(lambda c, d, i: True, text=lambda c, i: "?"), str.isdigit)

    assert verdict(found).startswith("REJECTED by best score")


class Calculates:
    def generate(self, prompt, temperature, seed):
        right = seed % 2 or temperature == 0
        return Attempt(output=f"Answer: {25 if right else 3}%", cost_usd=0.001, latency_s=0.1)


def collected(tmp_path, **changes):
    plan = build_plan(
        tmp_path,
        task="finqa",
        models=MODELS,
        prices={model: (0.1, 0.1) for model in MODELS},
        budget_usd=1000.0,
        configurations=configurations(),
        **changes,
    )
    plan.dataset.write_text(json.dumps([record(n) for n in range(2)]), encoding="utf-8")
    run_collection(plan, generator_for=lambda model: Calculates(), confirmed=True)
    return plan.release


def test_a_collected_pilot_is_judged_from_its_files(tmp_path, capsys):
    release = collected(tmp_path)

    assert pilot.main([str(release)]) == 1
    told = capsys.readouterr().out
    assert "NO  best score: 1.000" in told and "REJECTED by best score" in told
    assert told.count("p95") == 30


def test_only_the_planned_pilot_is_judged(tmp_path):
    release = collected(tmp_path)
    records = release / "records.jsonl"
    records.write_text(records.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    with pytest.raises(ValueError, match="thirty configurations"):
        read(release)

    manifest = release / "manifest.json"
    stored = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps({**stored, "graded": False}), encoding="utf-8")
    with pytest.raises(IncompatibleRelease, match="not graded"):
        read(release)


def test_a_pilot_with_other_seeds_is_not_judged(tmp_path):
    with pytest.raises(ValueError, match="other seeds"):
        read(collected(tmp_path, seeds=(1, 3)))


def test_the_program_of_the_other_computer_asks_for_the_same_thirty():
    program = runpy.run_path(str(ROOT / "experiments/T09/pilotar.py"))

    assert program["configurations"]() == configurations()
    assert (program["SEEDS"], program["REPETITIONS"]) == (pilot.SEEDS, pilot.REPETITIONS)
