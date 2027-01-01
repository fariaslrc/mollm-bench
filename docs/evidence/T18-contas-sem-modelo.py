"""The two checks ADR 0054 asks of FinQA and MBPP before any model is called.

Distinct rows: how many of the 432 configurations send a first prompt, or generation parameters, no
other one sends. Context: the longest prompt any configuration could build, with everything an item
carries retrieved. There is no tokenizer here, so tokens are overestimated by a rule that is first
checked against the counts the provider gave in the first collection.

    PYTHONPATH=src python -B docs/evidence/T18-contas-sem-modelo.py
"""

import hashlib
import json
import lzma
import random
import re
from collections import Counter
from pathlib import Path

from mollm_bench.finqa import DIALECT, load_finqa, why_excluded
from mollm_bench.hotpotqa import load_hotpot
from mollm_bench.mbpp import dialect, load_mbpp, read_examples
from mollm_bench.pipeline import PROMPT_VARIANTS, QUESTIONS, build_prompt
from mollm_bench.retrieval import chunk_paragraphs, retrieve

RAW = Path("data/raw")
ANSWER, CONTEXT = 1024, 4096
PIECE = re.compile(r"[A-Za-z]+|\d|[^\sA-Za-z\d]|\n|[ \t]{2,}")


def tokens(text):
    """Above the real count: one per digit and mark, one per four letters begun."""
    return sum(-(-len(p) // 4) if p[0].isalpha() and p.isascii() else len(p.encode()) // 2 + 1
               if not p.isascii() else 1 for p in PIECE.findall(text))


def prompt_of(item, config, speech):
    question = item.payload["question"]
    found = retrieve(
        item.payload["paragraphs"], item.payload.get("query", question), config["retriever"],
        config["top_k"], config["chunk_size"], bool(config["reranker"]),
    )
    offered = config["retriever"] != "none" and config["max_steps"] > 1
    return build_prompt(question, found, config["prompt_variant"], offered, speech)


with open("releases/hotpotqa-01/records.jsonl", encoding="utf-8") as lines:
    CONFIGS = [json.loads(line)["config"] for line in lines]

hotpot = load_hotpot(RAW / "hotpot_dev_distractor_v1.json")
by_id = {item.id: item for item in hotpot}
with open("releases/hotpotqa-01/manifest.json", encoding="utf-8") as file:
    first = [by_id[i] for i in json.load(file)["item_ids"]]
numbered = read_examples(RAW / "mbpp/mbpp.jsonl")
checked = RAW / "mbpp/sanitized-mbpp.json"
code = dialect(numbered)

print("== sizes")
for part in ("dev", "test"):
    with open(RAW / f"finqa/{part}.json", encoding="utf-8") as file:
        records = json.load(file)
    print(f"FinQA {part}: {len(records)}", dict(Counter(why_excluded(r) or "in" for r in records)))
for part in ("validation", "test"):
    items = load_mbpp(checked, numbered, part)
    print(f"MBPP {part}: {len(items)}; tests per problem",
          dict(sorted(Counter(len(i.reference.tests) for i in items).items())))

print("== the token rule against the provider, first task")
worst = {}
rebuilt = {}
with lzma.open("releases/hotpotqa-01/attempts.jsonl.xz", "rt", encoding="utf-8") as lines:
    for line in lines:
        one = json.loads(line)
        if one["repetition"] != 1 or one["seed"] != 1 or not one["calls"]:
            continue
        real = one["calls"][0]["prompt_tokens"]
        if not real:
            continue
        c = one["config"]
        key = (one["item"], *(c[k] for k in ("prompt_variant", "retriever", "top_k", "chunk_size",
                                             "reranker")), c["max_steps"] > 1)
        if key not in rebuilt:
            rebuilt[key] = tokens(prompt_of(by_id[one["item"]], c, QUESTIONS))
        worst.setdefault(c["model"], []).append(rebuilt[key] / real)
for model, ratios in worst.items():
    ratios.sort()
    print(f"{model}: estimate over real, smallest {ratios[0]:.2f}, median "
          f"{ratios[len(ratios) // 2]:.2f}, in {len(ratios)} prompts")

TASKS = {
    "HotpotQA, as collected": (first, QUESTIONS),
    "FinQA validation": (load_finqa(RAW / "finqa/dev.json"), DIALECT),
    "FinQA test": (load_finqa(RAW / "finqa/test.json"), DIALECT),
    "MBPP validation": (load_mbpp(checked, numbered, "validation"), code),
    "MBPP test": (load_mbpp(checked, numbered, "test"), code),
}
print("== longest possible prompt")
for name, (items, speech) in TASKS.items():
    sizes = []
    for item in items:
        for size in (256, 512, 1024):
            everything = chunk_paragraphs(item.payload["paragraphs"], size)
            for variant in PROMPT_VARIANTS[:3]:
                text = build_prompt(item.payload["question"], everything, variant, True, speech)
                sizes.append((tokens(text), item.id))
    longest = max(sizes)
    over = {i for n, i in sizes if n + ANSWER > CONTEXT}
    print(f"{name}: at most {longest[0]} tokens ({longest[1]}); {len(over)} of {len(items)} items "
          f"could pass {CONTEXT} with the answer")

print("== distinct rows of 432, over samples of 50 questions")
MODELS = sorted({c["model"] for c in CONFIGS})
ONE = [c for c in CONFIGS if c["model"] == MODELS[0]]
for name, (items, speech) in TASKS.items():
    if "validation" in name:
        continue
    pool = items if len(items) <= 300 else random.Random(0).sample(items, 300)
    seen = {}
    prints = []
    for c in ONE:
        key = tuple(c[k] for k in ("prompt_variant", "retriever", "top_k", "chunk_size",
                                   "reranker")) + (c["max_steps"] > 1,)
        if key not in seen:
            seen[key] = [hashlib.md5(prompt_of(i, c, speech).encode()).digest() for i in pool]
        prints.append((c["temperature"], c["samples"], seen[key]))
    counts = []
    for seed in range(20):
        chosen = random.Random(seed).sample(range(len(pool)), min(50, len(pool)))
        rows = {(t, s, tuple(h[i] for i in chosen)) for t, s, h in prints}
        counts.append(len(rows) * len(MODELS))
    print(f"{name}: from {min(counts)} to {max(counts)} in 20 samples")
