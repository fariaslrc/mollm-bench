"""The full collection again, now with the speeds of T07: how long, whom low_budget leaves out.

An estimate. The time of a call is a line on its prompt and reply tokens, fitted per model on the
calls of T07 and checked on T06, which the fit never saw. The prompts are the real ones over the 50
questions; the longest is about twice the longest of T07, so that part is an extrapolation.

T07 allowed two steps, and the catalogue goes to eight. The estimate is given twice: as if no
attempt went past two calls, and as if each new call were as likely as the second one was.

    python docs/evidence/T15b-tempo-medido.py data/raw/hotpot_dev_distractor_v1.json
"""

import functools
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mollm_bench.catalogue import study_catalogue  # noqa: E402
from mollm_bench.hotpotqa import load_hotpot  # noqa: E402
from mollm_bench.pipeline import build_prompt  # noqa: E402
from mollm_bench.providers import Pricing  # noqa: E402
from mollm_bench.retrieval import retrieve  # noqa: E402

SIZES = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
TEMPERATURES = (0.3, 0.7, 1.0)


def attempts(release):
    text = (ROOT / "releases" / release / "attempts.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def line_through(rows):
    """Least squares of seconds on (1, prompt tokens, reply tokens), by the normal equations."""
    size = 3
    grid = [
        [sum(x[i] * x[j] for x, _ in rows) for j in range(size)] + [sum(x[i] * y for x, y in rows)]
        for i in range(size)
    ]
    for i in range(size):
        for k in range(size):
            if k != i:
                ratio = grid[k][i] / grid[i][i]
                grid[k] = [a - ratio * b for a, b in zip(grid[k], grid[i], strict=True)]
    return [grid[i][size] / grid[i][i] for i in range(size)]


def seconds(line, prompt, reply):
    return line[0] + line[1] * prompt + line[2] * reply


def main(dataset):
    new, old = attempts("local-02"), attempts("local-01")
    lines = {}
    for model in SIZES:
        mine = [row for row in new if row["config"]["model"] == model]
        lines[model] = line_through(
            [
                ((1, call["prompt_tokens"], call["output_tokens"]), call["latency_s"])
                for row in mine
                for call in row["calls"]
            ]
        )
    for name, rows in (("T07, where it was fitted", new), ("T06, never seen by the fit", old)):
        for model in SIZES:
            mine = [row for row in rows if row["config"]["model"] == model]
            guess = sum(
                seconds(lines[model], call["prompt_tokens"], call["output_tokens"])
                for row in mine
                for call in row["calls"]
            )
            real = sum(row["latency_s"] for row in mine)
            print(f"{name}: {model:12} predicted {guess:5.0f} s, measured {real:5.0f} s")

    # Reply tokens and calls per sample: T07 with search, T06 without, which T07 did not run.
    replies = {}
    for row in new + [row for row in old if row["config"]["retriever"] == "none"]:
        config = row["config"]
        temperature = config["temperature"] if config["retriever"] == "bm25" else None
        key = config["model"], config["prompt_variant"] == "cot", temperature
        replies.setdefault(key, []).append(row["calls"])

    items = load_hotpot(dataset, limit=50, seed=1)

    @functools.cache
    def characters(prompt_variant, retriever, top_k, chunk_size, reranker, offered):
        return statistics.fmean(
            len(
                build_prompt(
                    item.payload["question"],
                    retrieve(
                        item.payload["paragraphs"], item.payload["question"],
                        retriever, top_k, chunk_size, reranker,
                    ),
                    prompt_variant,
                    offered,
                )
            )
            for item in items
        )  # fmt: skip

    per_token = {}
    for model in SIZES:
        first = [
            row["calls"][0]["prompt_tokens"]
            for row in new
            if row["config"]["model"] == model and row["config"]["prompt_variant"] == "zero_shot"
        ]
        per_token[model] = characters("zero_shot", "bm25", 5, 512, 0, True) / statistics.fmean(
            first
        )

    configs = study_catalogue(tuple(SIZES), TEMPERATURES)
    print(f"\n{len(configs)} configurations, temperatures 0, 0.3, 0.7 and 1.0")
    for label, longest in (("two calls at most", 2), ("every step may be used", 8)):
        spent, costs = [], []
        for config in configs:
            model, searches = config["model"], config["retriever"] != "none"
            offered = searches and config["max_steps"] > 1
            temperature = config["temperature"] if searches else None
            kept = replies[model, config["prompt_variant"] == "cot", temperature]
            reply = statistics.fmean(call["output_tokens"] for calls in kept for call in calls)
            again = statistics.fmean(len(calls) for calls in kept) - 1
            steps = min(config["max_steps"], longest) if offered else 1
            times = sum(again**step for step in range(steps))
            size = characters(
                config["prompt_variant"], config["retriever"], config["top_k"],
                config["chunk_size"], config["reranker"], offered,
            )  # fmt: skip
            prompt = size / per_token[model]
            calls = config["samples"] * times
            spent.append(calls * seconds(lines[model], prompt, reply))
            costs.append(1000 * calls * Pricing.for_size(SIZES[model]).cost(prompt, reply))
        mean = statistics.fmean(spent)
        print(f"\n{label}: {mean:.2f} s per attempt on average")
        print(f"  above the USD 1.00 of low_budget: {sum(cost > 1.0 for cost in costs)}")
        for repetitions in (2, 3, 4, 5):
            total = len(configs) * len(items) * 2 * repetitions
            hours = total * mean / 3600
            print(f"  {repetitions} repetitions: {total} attempts, {hours / 24:.1f} days")


if __name__ == "__main__":
    main(sys.argv[1])
