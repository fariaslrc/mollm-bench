"""Before the collection: what the catalogue would cost, how long it would take, whom it excludes.

An estimate, not a measurement. The prompts are the real ones, over the 50 questions of the
collection. The length of the replies, the seconds per reply and the searches per sample come from
the 480 attempts of T06, which ran at temperature zero. Run from the root of the repository:

    python experiments/T07/dimensionar.py hotpot_dev_distractor_v1.json
"""

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mollm_bench.catalogue import study_catalogue  # noqa: E402
from mollm_bench.hotpotqa import load_hotpot  # noqa: E402
from mollm_bench.pipeline import build_prompt  # noqa: E402
from mollm_bench.providers import Pricing  # noqa: E402
from mollm_bench.retrieval import retrieve  # noqa: E402

SIZES = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
CONTEXT = 4096  # what Ollama loaded in T06


def known():
    """Per model, reasoning or not, and retriever: tokens, seconds and replies per sample."""
    groups = {}
    text = (ROOT / "releases/local-01/attempts.jsonl").read_text(encoding="utf-8")
    for line in text.splitlines():
        row = json.loads(line)
        config = row["config"]
        key = config["model"], config["prompt_variant"] == "cot", config["retriever"]
        groups.setdefault(key, []).append(row)
    found = {}
    for key, rows in groups.items():
        calls = [call for row in rows for call in row["calls"]]
        found[key] = {
            "out": statistics.mean(call["output_tokens"] for call in calls),
            "seconds": sum(row["latency_s"] for row in rows) / len(calls),
            "replies": len(calls) / len(rows),
        }
    return found


def main(dataset):
    items = load_hotpot(dataset, limit=50, seed=1)
    short = {item.id: item for item in load_hotpot(dataset, limit=10, seed=1)}
    before = known()
    per_token = {}
    for model in SIZES:
        ratios = []
        text = (ROOT / "releases/local-01/attempts.jsonl").read_text(encoding="utf-8")
        for line in text.splitlines():
            row = json.loads(line)
            config = row["config"]
            if config["model"] == model and config["retriever"] == "bm25":
                payload = short[row["item"]].payload
                found = retrieve(payload["paragraphs"], payload["question"], "bm25", 5, 512)
                prompt = build_prompt(payload["question"], found, config["prompt_variant"], True)
                ratios.append(len(prompt) / row["calls"][0]["prompt_tokens"])
        per_token[model] = statistics.mean(ratios)

    lengths = {}

    def characters(config):
        key = tuple(config[name] for name in ("prompt_variant", "top_k", "chunk_size", "reranker"))
        key += (config["retriever"], config["max_steps"] > 1)
        if key not in lengths:
            lengths[key] = [
                len(
                    build_prompt(
                        item.payload["question"],
                        retrieve(
                            item.payload["paragraphs"], item.payload["question"],
                            config["retriever"], config["top_k"], config["chunk_size"],
                            config["reranker"],
                        ),
                        config["prompt_variant"],
                        config["retriever"] != "none" and config["max_steps"] > 1,
                    )
                )
                for item in items
            ]  # fmt: skip
        return lengths[key]

    longest = 0
    for temperatures in ((1.0,), (0.7, 1.0), (0.3, 0.7, 1.0)):
        configs = study_catalogue(tuple(SIZES), temperatures)
        costs, seconds = [], []
        for config in configs:
            model, samples = config["model"], config["samples"]
            past = before[model, config["prompt_variant"] == "cot", config["retriever"]]
            replies = past["replies"] if config["max_steps"] > 1 else 1.0
            size = characters(config)
            tokens = statistics.mean(size) / per_token[model]
            longest = max(longest, max(size) / per_token[model])
            one = Pricing.for_size(SIZES[model]).cost(tokens, past["out"])
            costs.append(1000 * samples * replies * one)
            seconds.append(samples * replies * past["seconds"])
        over = [config for config, cost in zip(configs, costs, strict=True) if cost > 1.0]
        print(f"\ntemperatures 0 and {', '.join(map(str, temperatures))}: {len(configs)} rows")
        print(f"  cost per thousand, USD: {min(costs):.3f} to {max(costs):.3f}")
        print(f"  above the USD 1.00 of low_budget: {len(over)} of {len(configs)}")
        for name in ("model", "samples", "prompt_variant", "top_k"):
            print(f"    by {name}: {dict(sorted(Counter(c[name] for c in over).items()))}")
        mean = statistics.mean(seconds)
        print(f"  seconds per attempt: mean {mean:.2f}, median {statistics.median(seconds):.2f}")
        for repetitions in (3, 5):
            attempts = len(configs) * 50 * 2 * repetitions
            hours = attempts * mean / 3600
            print(
                f"  50 questions x 2 seeds x {repetitions} repetitions: {attempts} attempts, "
                f"{hours:.0f} h ({hours / 24:.1f} days)"
            )
    print(f"\nlongest first prompt: about {longest:.0f} tokens, of a window of {CONTEXT}")


if __name__ == "__main__":
    main(sys.argv[1])
