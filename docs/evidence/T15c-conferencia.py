"""Check the T08 collection against the dataset, without the suite: every score and every cost.

    python docs/evidence/T15c-conferencia.py PATH/hotpot_dev_distractor_v1.json

The gate recomputes the records from the attempts. It cannot recompute a score, because the
reference answers are in HotpotQA, which is not distributed here. This script does.
"""

import collections
import json
import lzma
import re
import string
import sys
from pathlib import Path

RELEASE = Path(__file__).resolve().parents[2] / "releases/hotpotqa-01"
PRICE = {"qwen2.5:3b": 1e-4, "qwen2.5:7b": 2e-4, "llama3.1:8b": 2e-4}  # US$ for 1,000 tokens


def words(text):
    kept = "".join(c for c in text.lower() if c not in string.punctuation)
    return re.sub(r"\b(a|an|the)\b", " ", kept).split()


def f1(answer, reference):
    """The F1 of the official HotpotQA evaluator, written again from its definition."""
    got, want = words(answer), words(reference)
    closed = {"yes", "no", "noanswer"}
    if got != want and (" ".join(got) in closed or " ".join(want) in closed):
        return 0.0
    same = sum((collections.Counter(got) & collections.Counter(want)).values())
    return 2 * same / (len(got) + len(want)) if same else 0.0


def main():
    questions = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    reference = {question["_id"]: question["answer"] for question in questions}
    rows = scores = costs = 0
    with lzma.open(RELEASE / "attempts.jsonl.xz", "rt", encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            rows += 1
            score = 0.0 if row["failed"] else f1(row["output"], reference[row["item"]])
            scores += abs(score - row["score"]) > 1e-9
            tokens = sum(
                (c["prompt_tokens"] or 0) + (c["output_tokens"] or 0) for c in row["calls"]
            )
            cost = tokens * PRICE[row["config"]["model"]] / 1000
            costs += abs(cost - row["cost_usd"]) > 1e-12
    print(f"{rows} attempts, {scores} scores differ, {costs} costs differ")


if __name__ == "__main__":
    main()
