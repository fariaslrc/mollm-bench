"""The HotpotQA adapter, distractor setting.

Each item carries its own candidate paragraphs, so retrieval is real and local: no Wikipedia index
to build, and the retrieval parameters of the search space stay active instead of collapsing. The
questions are multi-hop, which is what makes ``max_steps`` mean something.

No dataset file is vendored here. Point :func:`load_hotpot` at the official distractor JSON you
downloaded yourself; the loader only reads its shape.

Scoring gives the numbers of the official script, ``hotpot_evaluate_v1.py``: answers are normalized,
then compared by exact match or by token F1. The metric is a property of the task instance, because
a suite measured under one metric cannot be compared against a suite measured under the other.
"""

from __future__ import annotations

import json
import random
import re
import string
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mollm_bench.task import Item

_ARTICLES = re.compile(r"\b(a|an|the)\b", flags=re.UNICODE)
_PUNCTUATION = str.maketrans("", "", string.punctuation)

#: Answers that are right or wrong as a whole: the official script gives them no partial F1.
_WHOLE_ANSWERS = frozenset({"yes", "no", "noanswer"})


def normalize_answer(text: str) -> str:
    """Lowercase, drop articles and punctuation, collapse whitespace.

    The ASCII apostrophe is punctuation too, as in the official script: ``Arthur's`` becomes
    ``arthurs``. The typographic one is not, there or here.
    """
    lowered = text.lower()
    without_punctuation = lowered.translate(_PUNCTUATION)
    without_articles = _ARTICLES.sub(" ", without_punctuation)
    return " ".join(without_articles.split())


def exact_match(prediction: str, reference: str) -> float:
    return 1.0 if normalize_answer(prediction) == normalize_answer(reference) else 0.0


def token_f1(prediction: str, reference: str) -> float:
    """Token overlap F1 over normalized answers.

    When either side is just ``yes``, ``no`` or ``noanswer``, anything but the same answer scores
    zero: "Yes, both are bands" earns nothing against "yes".

    An empty answer scores zero through the overlap check: with no tokens there is no overlap, so
    neither division below is ever reached with a zero denominator.
    """
    predicted, expected = normalize_answer(prediction), normalize_answer(reference)
    if predicted != expected and not _WHOLE_ANSWERS.isdisjoint((predicted, expected)):
        return 0.0
    predicted_tokens, reference_tokens = predicted.split(), expected.split()
    overlap = sum((Counter(predicted_tokens) & Counter(reference_tokens)).values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(predicted_tokens)
    recall = overlap / len(reference_tokens)
    return 2 * precision * recall / (precision + recall)


_METRICS = {"em": exact_match, "f1": token_f1}


def load_hotpot(path: Path, limit: int | None = None, seed: int = 0) -> tuple[Item, ...]:
    """Read the distractor JSON into items, optionally sampling ``limit`` of them.

    Sampling is deterministic under ``seed`` and the chosen subset belongs in the release manifest:
    a number measured on 50 questions is not a number measured on the whole set.
    """
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if limit is not None:
        if limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")
        if limit > len(records):
            raise ValueError(
                f"limit of {limit} exceeds the {len(records)} records in {Path(path).name}"
            )
        records = random.Random(seed).sample(records, limit)

    return tuple(
        Item(
            id=str(record["_id"]),
            payload={
                "question": record["question"],
                "paragraphs": tuple(
                    (title, tuple(sentences)) for title, sentences in record["context"]
                ),
            },
            reference=record["answer"],
        )
        for record in records
    )


class HotpotQA:
    """A set of HotpotQA items scored by one fixed metric."""

    def __init__(self, items: Sequence[Item], metric: str = "em") -> None:
        if metric not in _METRICS:
            raise ValueError(f"unknown metric {metric!r}; choose one of {sorted(_METRICS)}")
        if not items:
            raise ValueError("a task needs at least one item")
        self.items = tuple(items)
        self.metric = metric
        self.name = f"hotpotqa-distractor-{metric}"

    def score(self, item: Item, output: Any) -> float:
        return _METRICS[self.metric](str(output), str(item.reference))
