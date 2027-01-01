"""How many solved examples of MBPP fit in the context, for several limits in characters.

Uses the token rule checked in T18-contas-sem-modelo.txt, plus 40 tokens for the chat template.

    PYTHONPATH=src python -B docs/evidence/T18-limite-dos-exemplos.py
"""

import re
from pathlib import Path

import mollm_bench.mbpp as mbpp
from mollm_bench.finqa import DIALECT, load_finqa
from mollm_bench.pipeline import build_prompt
from mollm_bench.retrieval import chunk_paragraphs

RAW, ANSWER, TEMPLATE = Path("data/raw"), 1024, 40
PIECE = re.compile(r"[A-Za-z]+|\d|[^\sA-Za-z\d]|\n|[ \t]{2,}")


def tokens(text):
    return TEMPLATE + sum(-(-len(p) // 4) if p.isalpha() and p.isascii() else 1 if p.isascii()
                          else len(p.encode()) // 2 + 1 for p in PIECE.findall(text))


def longest(item, speech):
    return max(
        tokens(build_prompt(item.payload["question"],
                            chunk_paragraphs(item.payload["paragraphs"], size), variant, True,
                            speech))
        for size in (256, 1024) for variant in ("few_shot_3", "cot"))


numbered = mbpp.read_examples(RAW / "mbpp/mbpp.jsonl")
speech = mbpp.dialect(numbered)
fewest = tokens(build_prompt("", (), "few_shot_3", True, speech))
print(f"few_shot_3 alone: {fewest} tokens")
for limit in (8000, 5000, 4000, 3000, 2500, 2000):
    mbpp.POOL_CHARACTERS = limit
    items = [i for p in ("validation", "test")
             for i in mbpp.load_mbpp(RAW / "mbpp/sanitized-mbpp.json", numbered, p)]
    sizes = sorted(longest(i, speech) + ANSWER for i in items)
    held = sorted(len(i.payload["paragraphs"]) for i in items)
    print(f"{limit} characters: examples {held[0]} to {held[-1]}, median {held[len(held) // 2]}; "
          f"longest with the answer {sizes[-1]}; over 4096: {sum(s > 4096 for s in sizes)}, "
          f"over 8192: {sum(s > 8192 for s in sizes)}, of {len(sizes)}")
for part in ("dev", "test"):
    items = load_finqa(RAW / f"finqa/{part}.json")
    sizes = [longest(i, DIALECT) + ANSWER for i in items]
    print(f"FinQA {part}: longest {max(sizes)}; over 4096: {sum(s > 4096 for s in sizes)}, "
          f"over 8192: {sum(s > 8192 for s in sizes)}, of {len(sizes)}")
