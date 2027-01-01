"""Apply the rule of ADR 0054 to the pilot of a new task, and say whether the task goes on.

    python -m scripts.pilot <graded release>

The limits were written before any model answered. A task that misses only the form of the answers
may have its prompt corrected once; any other miss rejects it. What is printed under "reported" does
not decide. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mollm_bench import finqa, mbpp  # noqa: E402
from mollm_bench.collect import ScoredAttempt, summarise  # noqa: E402
from mollm_bench.release import (  # noqa: E402
    check_attempts,
    load_attempts,
    read_configurations_of,
    read_manifest,
    refuse_ungraded,
    space_of,
)

MODELS = ("qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b")
PROMPTS = ("zero_shot", "cot")
TEMPERATURES = (0.0, 0.3, 0.7, 1.0)
SEEDS, REPETITIONS = (1, 2), 2

BEST = (0.20, 0.95)
SPREAD = 0.10
NOISE = 0.01
#: Attempts behind one error in the full collection: 50 questions and 2 seeds.
COLLECTION = 100
REALTIME_S, REALTIME_MODELS = 2.0, 2
FAILURES = 0.02
UNREADABLE = 0.10

READABLE: dict[str, Callable[[str], bool]] = {
    finqa.FinQA.name: finqa.is_readable,
    mbpp.MBPP.name: mbpp.is_readable,
}


def configurations(models: Sequence[str] = MODELS) -> list[dict[str, Any]]:
    """The thirty points of the pilot: retrieval at every temperature, and none at zero."""
    return [
        {
            "model": model,
            "prompt_variant": prompt,
            "temperature": temperature,
            "samples": 1,
            "retriever": retriever,
            "top_k": 5,
            "chunk_size": 512,
            "reranker": 0,
            "max_steps": 1,
        }
        for model in models
        for prompt in PROMPTS
        for retriever, temperature in (*(("bm25", t) for t in TEMPERATURES), ("none", 0.0))
    ]


#: A configuration, and the attempts of each of its repetitions.
Measured = Sequence[tuple[dict[str, Any], Sequence[Sequence[ScoredAttempt]]]]


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    found: str


def _score(repetitions: Sequence[Sequence[ScoredAttempt]]) -> float:
    return statistics.fmean(one.score or 0.0 for found in repetitions for one in found)


def noise(measured: Measured, model: str, temperature: float) -> float:
    """The rule of ADR 0042: how far apart two errors of the collection are expected to be."""
    variances = []
    for config, repetitions in measured:
        if (config["model"], config["temperature"], config["retriever"]) != (
            model,
            temperature,
            "bm25",
        ):
            continue
        draws: dict[str, list[float]] = defaultdict(list)
        for found in repetitions:
            for one in found:
                draws[one.item].append(one.score or 0.0)
        variances += [statistics.variance(scores) for scores in draws.values()]
    return math.sqrt(statistics.fmean(variances) / COLLECTION)


def _share(attempts: Sequence[ScoredAttempt], counted: Callable[[ScoredAttempt], bool]) -> float:
    return sum(map(counted, attempts)) / len(attempts) if attempts else 1.0


def checks(measured: Measured, readable: Callable[[str], bool]) -> tuple[Check, ...]:
    """Every line of the table of ADR 0054 that the attempts decide."""
    models = sorted({config["model"] for config, _ in measured})
    scores = [_score(repetitions) for _, repetitions in measured]
    best, worst = max(scores), min(scores)

    loudest = {m: max(noise(measured, m, t) for t in TEMPERATURES if t > 0) for m in models}
    fastest = {
        model: min(
            statistics.fmean(summarise(found).latency_p95 for found in repetitions)
            for config, repetitions in measured
            if config["model"] == model
        )
        for model in models
    }

    def attempts_of(model: str, prompt: str | None = None) -> list[ScoredAttempt]:
        return [
            one
            for config, repetitions in measured
            if config["model"] == model and prompt in (None, config["prompt_variant"])
            for found in repetitions
            for one in found
        ]

    failed = {
        m: _share(attempts_of(m, "zero_shot"), lambda one: one.attempt.failed) for m in models
    }
    odd = {
        m: _share(
            [one for one in attempts_of(m) if not one.attempt.failed],
            lambda one: not readable(str(one.attempt.output)),
        )
        for m in models
    }

    def each(values: dict[str, float], shape: str) -> str:
        return ", ".join(f"{model} {value:{shape}}" for model, value in values.items())

    return (
        Check("best score", BEST[0] <= best <= BEST[1], f"{best:.3f}"),
        # Rounded, so that 0.35 and 0.25 are ten points apart in binary arithmetic too.
        Check("best minus worst", round(best - worst, 9) >= SPREAD, f"{best - worst:.3f}"),
        Check("noise", min(loudest.values()) >= NOISE, each(loudest, ".4f")),
        Check(
            "realtime",
            sum(p95 <= REALTIME_S for p95 in fastest.values()) >= REALTIME_MODELS,
            each(fastest, ".2f") + " s",
        ),
        Check("failures of zero_shot", max(failed.values()) <= FAILURES, each(failed, ".1%")),
        Check("form", max(odd.values()) <= UNREADABLE, each(odd, ".1%")),
    )


def verdict(found: Sequence[Check]) -> str:
    missed = [check.name for check in found if not check.passed]
    if not missed:
        return "ACCEPTED: the task goes on to the full collection"
    if missed == ["form"]:
        return "FORM: the prompt may be corrected once, and the whole pilot runs again"
    return f"REJECTED by {', '.join(missed)}: the decision goes back to the author"


def read(release: Path) -> tuple[Measured, Callable[[str], bool]]:
    """The attempts of a pilot, refused unless it is whole, graded and the one that was planned."""
    manifest = read_manifest(release)
    refuse_ungraded(release, manifest)
    space = space_of(manifest)
    planned = {space.canonical_key(config) for config in configurations()}
    kept = read_configurations_of(release, space)
    if {space.canonical_key(config) for config, _ in kept} != planned:
        raise ValueError(f"{release} does not hold the thirty configurations of the pilot")
    if (tuple(manifest["seeds"]), manifest["repetitions"]) != (SEEDS, REPETITIONS):
        raise ValueError(f"{release} has other seeds or repetitions than the pilot")
    problems = check_attempts(release, space)
    if problems:
        raise ValueError(f"{release} does not add up: {problems[0]}")
    attempts = load_attempts(release, space)
    return [
        (config, [attempts[space.canonical_key(config), r + 1] for r in range(repetitions)])
        for config, repetitions in kept
    ], READABLE[manifest["task"]]


def report(measured: Measured) -> list[str]:
    """What is told and does not decide: each point, and what retrieval did."""
    lines = []
    for config, repetitions in measured:
        means = [summarise(found) for found in repetitions]
        calls = [call for found in repetitions for one in found for call in one.attempt.calls]
        longest = max(
            ((call.prompt_tokens or 0) + (call.output_tokens or 0) for call in calls), default=0
        )
        lines.append(
            f"{config['model']:12} {config['prompt_variant']:9} {config['retriever']:4} "
            f"t={config['temperature']:.1f}  score {_score(repetitions):.3f}  "
            f"p95 {statistics.fmean(m.latency_p95 for m in means):6.2f} s  "
            f"failures {statistics.fmean(m.failure_rate for m in means):.1%}  "
            f"longest call {longest} tokens"
        )
    seconds = sum(o.attempt.latency_s for _, reps in measured for found in reps for o in found)
    return [*lines, f"waiting for the models: {seconds / 3600:.1f} h"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("release", type=Path, nargs="?")
    parser.add_argument("--configurations", action="store_true", help="print the thirty points")
    given = parser.parse_args(argv)
    if given.configurations:
        print(json.dumps(configurations(), indent=1))
        return 0
    if given.release is None:
        parser.error("say which release to judge")
    measured, readable = read(given.release)
    found = checks(measured, readable)
    for check in found:
        print(f"{'yes' if check.passed else 'NO '} {check.name}: {check.found}")
    print(verdict(found))
    print("\nreported, and no part of the decision:")
    print("\n".join(report(measured)))
    return 0 if all(check.passed for check in found) else 1


if __name__ == "__main__":
    raise SystemExit(main())
