"""Every attempt a collection pays for is kept, so a defect in the scoring can be repaired later."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from mollm_bench.cli import run_collection
from mollm_bench.hotpotqa import token_f1
from mollm_bench.pipeline import PipelineRunner, ScriptedGenerator
from mollm_bench.providers import HTTPGenerator, Pricing, ProviderError, Retrying
from mollm_bench.release import IncompatibleRelease
from mollm_bench.space import search_space
from mollm_bench.task import Attempt, ProviderCall
from tests.test_cli import AlwaysAnswers, build_plan
from tests.test_pipeline import ITEM, config

ROOT = Path(__file__).resolve().parents[1]
KEY = "sk-not-a-real-key"


class Wire:
    """A provider at the HTTP level: a good answer, a cut one, a request to search, an error."""

    def __init__(self):
        self.requests = 0

    def __call__(self, url, payload, headers, timeout):
        self.requests += 1
        kind = self.requests % 4
        if kind == 3 and "SEARCH:" in payload["messages"][0]["content"]:
            text, finish = "SEARCH: Arthur", "stop"
        elif kind == 2:
            text, finish = "again and again and", "length"
        elif kind == 0:
            raise ProviderError("provider answered 500")
        else:
            text, finish = "Reasoning: it is older.\nAnswer: The Arthurs Magazine", "stop"
        return {
            "choices": [{"message": {"content": text}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 7},
        }


def collect(tmp_path, monkeypatch, **overrides):
    """One model, 4 configurations, 2 repetitions, 2 seeds, 2 items: 32 attempts."""
    monkeypatch.setenv("MOLLM_TEST_KEY", KEY)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    plan = build_plan(tmp_path, models=("model-a-small",), **overrides)
    wire = Wire()

    def generator(model):
        return HTTPGenerator(
            base_url=plan.base_url,
            model=model,
            api_key_env=plan.api_key_env,
            pricing=Pricing(0.001, 0.002),
            transport=wire,
        )

    run_collection(plan, generator_for=generator, confirmed=True)
    return plan


def lines(plan):
    text = (plan.release / "attempts.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def rewrite(plan, rows):
    (plan.release / "attempts.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


def problems(plan):
    from mollm_bench.release import check_attempts

    return check_attempts(plan.release, search_space(plan.models))


def test_every_attempt_of_a_collection_is_kept(tmp_path, monkeypatch):
    rows = lines(collect(tmp_path, monkeypatch))

    keys = {
        (json.dumps(r["config"], sort_keys=True), r["repetition"], r["seed"], r["item"])
        for r in rows
    }
    assert len(rows) == len(keys) == 4 * 2 * 2 * 2
    assert {r["repetition"] for r in rows} == {1, 2}


def test_an_attempt_keeps_the_whole_reply_and_not_only_the_extracted_answer(tmp_path, monkeypatch):
    first = lines(collect(tmp_path, monkeypatch))[0]

    assert first["output"] == "The Arthurs Magazine"
    assert first["failed"] is False
    (call,) = first["calls"]
    assert call["text"].startswith("Reasoning: it is older.")
    assert (call["finish_reason"], call["prompt_tokens"], call["output_tokens"]) == ("stop", 100, 7)
    assert call["error"] is None


def test_a_cut_reply_is_a_failure_whose_text_is_kept(tmp_path, monkeypatch):
    cut = lines(collect(tmp_path, monkeypatch))[1]

    assert cut["failed"] and cut["output"] is None and cut["score"] == 0.0
    assert cut["calls"][-1]["text"] == "again and again and"
    assert cut["calls"][-1]["finish_reason"] == "length"


def test_an_attempt_keeps_the_calls_of_every_step_and_every_sample():
    def call(text):
        return Attempt(output=text, cost_usd=0.001, latency_s=0.1, calls=(ProviderCall(text=text),))

    texts = ["SEARCH: Arthur", "Answer: x", "Answer: x", "Answer: y"]
    generator = ScriptedGenerator([call(text) for text in texts])

    attempt = PipelineRunner(generator).run(config(samples=3, max_steps=2), ITEM, seed=1)

    assert attempt.output == "x"
    assert [one.text for one in attempt.calls] == texts


def test_a_call_without_a_reply_says_why():
    class Down:
        def generate(self, prompt, temperature, seed):
            raise ProviderError("provider answered 500")

    retrying = Retrying(Down(), attempts=2, sleeper=lambda seconds: None)
    reported = PipelineRunner(retrying).run(config(), ITEM, seed=1)
    unforeseen = PipelineRunner(ScriptedGenerator([RuntimeError(KEY)])).run(config(), ITEM, seed=1)

    assert [one.error for one in reported.calls] == ["provider answered 500"]
    assert [one.error for one in unforeseen.calls] == ["RuntimeError"], "never its message"


def test_a_reply_with_odd_characters_does_not_break_the_file(tmp_path):
    """A lone surrogate cannot be written as UTF-8, and it would cost a paid repetition."""

    class Odd:
        def generate(self, prompt, temperature, seed):
            text = "Answer: Arthur\u2028\ud83d"
            return Attempt(text, cost_usd=0.001, latency_s=0.1, calls=(ProviderCall(text=text),))

    plan = build_plan(tmp_path, models=("model-a-small",))
    run_collection(plan, generator_for=lambda model: Odd(), confirmed=True)

    assert lines(plan)[0]["calls"][0]["text"] == "Answer: Arthur\u2028\ud83d"
    assert problems(plan) == ()


def test_the_key_is_never_in_the_release(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)

    for file in plan.release.iterdir():
        assert KEY not in file.read_text(encoding="utf-8"), file.name


def test_the_kept_answers_can_be_scored_again_under_another_rule(tmp_path, monkeypatch):
    """What the pilot could not do when its F1 turned out to differ from the official one."""
    rows = lines(collect(tmp_path, monkeypatch, metric="em"))

    answered = [r for r in rows if not r["failed"]]
    assert answered
    assert all(token_f1(r["output"], "Arthur's Magazine") == 1.0 for r in answered)


def test_the_published_numbers_follow_from_the_attempts(tmp_path, monkeypatch):
    assert problems(collect(tmp_path, monkeypatch)) == ()


def test_an_edited_score_is_noticed(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    rows = lines(plan)
    rows[0]["score"] = 0.5
    rewrite(plan, rows)

    assert any("error" in problem for problem in problems(plan))


def test_a_missing_attempt_is_noticed(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    rewrite(plan, lines(plan)[1:])

    assert any("attempts" in problem for problem in problems(plan))


def test_a_release_of_this_schema_without_attempts_is_noticed(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    (plan.release / "attempts.jsonl").unlink()

    assert len(problems(plan)) == 8, "every repetition of every configuration"


def test_attempts_without_a_record_are_noticed(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    records = (plan.release / "records.jsonl").read_text(encoding="utf-8").splitlines()
    (plan.release / "records.jsonl").write_text("\n".join(records[1:]) + "\n", encoding="utf-8")

    assert any("no record" in problem for problem in problems(plan))


def test_a_release_from_before_the_attempts_says_so(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    path = plan.release / "manifest.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(dict(stored, schema_version=4)), encoding="utf-8")

    with pytest.raises(IncompatibleRelease, match="attempts"):
        problems(plan)


def test_an_unreadable_attempt_is_an_error_and_not_a_gap(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    with (plan.release / "attempts.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"config": {}\n')

    with pytest.raises(IncompatibleRelease, match="attempts.jsonl line 33"):
        problems(plan)


def test_a_crash_between_the_attempts_and_the_repetition_leaves_no_duplicate(tmp_path, monkeypatch):
    """The repetition runs again, and the attempts of its last run are the ones that count."""
    plan = build_plan(tmp_path, models=("model-a-small",))

    def crash(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("mollm_bench.cli.append_repetition", crash)
        with pytest.raises(KeyboardInterrupt):
            run_collection(plan, generator_for=lambda model: AlwaysAnswers(0.01), confirmed=True)
    assert len(lines(plan)) == 4, "paid for, and kept"

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(0.02), confirmed=True)

    assert problems(plan) == ()


def test_attempts_alone_already_bind_the_release_to_its_conditions(tmp_path, monkeypatch):
    plan = build_plan(tmp_path, models=("model-a-small",))

    def crash(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("mollm_bench.cli.append_repetition", crash)
        with pytest.raises(KeyboardInterrupt):
            run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    other = build_plan(tmp_path, models=("model-a-small",), metric="f1")
    with pytest.raises(IncompatibleRelease, match="task"):
        run_collection(other, generator_for=lambda model: AlwaysAnswers(), confirmed=True)


def check_root(tmp_path, plan):
    """The published-numbers command, over a copy of the repository holding this release."""
    root = tmp_path / "root"
    for name in ("experiments", "docs/evidence", "docs/adr", "docs/piloto.md", "paper"):
        source, target = ROOT / name, root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if source.is_dir() else shutil.copy)(source, target)
    ignore = shutil.ignore_patterns("piloto")
    shutil.copytree(ROOT / "releases", root / "releases", ignore=ignore)
    shutil.copytree(plan.release, root / "releases/novo")
    return subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/experiments.py"),
            "check",
            "--root",
            str(root),
            "--quick",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_the_gate_recomputes_a_published_release(tmp_path, monkeypatch):
    done = check_root(tmp_path, collect(tmp_path, monkeypatch))

    assert done.returncode == 0, done.stdout + done.stderr
    assert "OK release novo: its numbers follow from its attempts" in done.stdout


def test_the_gate_refuses_a_release_whose_attempts_were_edited(tmp_path, monkeypatch):
    plan = collect(tmp_path, monkeypatch)
    rewrite(plan, [dict(row, cost_usd=0.0) for row in lines(plan)])

    done = check_root(tmp_path, plan)

    assert done.returncode == 1
    assert "DIFFERS release novo" in done.stdout


def test_a_repetition_that_reused_the_seeds_of_another_is_noticed(tmp_path, monkeypatch):
    """The manifest says how far apart the seeds of two repetitions are, and the check reads it."""
    plan = collect(tmp_path, monkeypatch)
    rows = lines(plan)
    assert {row["seed"] for row in rows if row["repetition"] == 2} == {100_001, 100_002}
    for row in rows:
        row["seed"] %= 100_000
    rewrite(plan, rows)

    assert len(problems(plan)) == 4, "the second repetition of every configuration"


def test_a_release_from_before_the_own_seeds_is_still_checked(tmp_path, monkeypatch):
    """Schema 5 kept no step, because every repetition used the seeds of the first."""
    plan = collect(tmp_path, monkeypatch)
    rows = lines(plan)
    for row in rows:
        row["seed"] %= 100_000
    rewrite(plan, rows)
    path = plan.release / "manifest.json"
    stored = dict(json.loads(path.read_text(encoding="utf-8")), schema_version=5)
    del stored["seed_step"]
    path.write_text(json.dumps(stored), encoding="utf-8")

    assert problems(plan) == ()
