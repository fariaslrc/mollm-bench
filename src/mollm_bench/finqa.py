"""The FinQA adapter: a calculation over one page of a financial report.

Each item carries its own page, the text before the table, the table and the text after it, so
retrieval is real and local, as in the first task.

The score is not the official one. That one runs a program and asks for equality at the fifth
decimal place; these pipelines answer with a number, which is right within one per cent of the
reference. The rule was written before any model answered: ``docs/adr/0054-finqa-e-mbpp.md``.

No dataset file is vendored here. Point :func:`load_finqa` at ``dev.json`` or ``test.json``.
"""

from __future__ import annotations

import json
import math
import random
import re
import string
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mollm_bench.pipeline import Dialect
from mollm_bench.task import Item

#: How far from the reference a number may be, as a share of the reference.
RELATIVE_TOLERANCE = 0.01
#: The same when the reference is zero, where a share means nothing.
ZERO_TOLERANCE = 1e-5

_NUMBER = re.compile(r"-?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)")
_LEADING_SIGN = re.compile(r"^\s*[-\u2212\u2013]\s*(?=[\d.])")
_IN_PARENTHESES = re.compile(r"^\(([^()]*)\)\s*(%?)\.?$")
_PERCENT = re.compile(r"%|\bper\s?cent", flags=re.IGNORECASE)
_WORDS = ("yes", "no")

_ANSWER_LINE = (
    "a line of the form 'Answer: <your answer>', where the answer is only one number, or yes or "
    "no if that was asked for, never a full sentence or a formula. Give the number in the unit "
    "the passages use, with a minus sign if it is negative, a % sign if it is a percentage, and "
    "at least two decimal places if it is not exact."
)
FINQA_DIALECT_EXAMPLES = (
    (
        "Revenue was $ 120 million in 2019 and $ 150 million in 2020. "
        "What was the percentage change in revenue?",
        "25.00%",
    ),
    (
        "Operating costs were $ 84.5 million and depreciation was $ 12.3 million. "
        "What was the total, in millions?",
        "96.8",
    ),
    (
        "Net income was $ 40 million in 2018 and $ 35 million in 2019. "
        "Was net income greater in 2019 than in 2018?",
        "no",
    ),
)


@dataclass(frozen=True)
class Number:
    """A number as it was written: ``12.5%`` is the value 12.5 with ``percent`` set."""

    value: float
    percent: bool


def read_number(text: str) -> Number | None:
    """The one number an answer gives, or ``None`` when it gives none or more than one.

    What follows the last ``=`` is the answer. Choosing among several numbers would be answering
    for the model, so that is not done.
    """
    given = text.rsplit("=", 1)[-1].replace("$", "").strip()
    percent = bool(_PERCENT.search(given))
    inside = _IN_PARENTHESES.match(given)
    if inside:
        given = inside.group(1)
    given = _LEADING_SIGN.sub("-", given)
    # A hyphen between two characters joins them, as in "2018-2019": it is not a sign.
    given = re.sub(r"(?<=\w)-(?=\d)", " ", given)
    values = {float(found.replace(",", "")) for found in _NUMBER.findall(given)}
    if len(values) != 1:
        return None
    value = values.pop()
    if not math.isfinite(value):
        return None
    return Number(value=-abs(value) if inside else value, percent=percent)


def read_word(text: str) -> str | None:
    """``yes`` or ``no`` when that is the whole answer."""
    word = text.lower().translate(str.maketrans("", "", string.punctuation)).strip()
    return word if word in _WORDS else None


def is_readable(text: str) -> bool:
    """Whether an answer has the form that was asked for, right or wrong."""
    return read_word(text) is not None or read_number(text) is not None


def _close(value: float, reference: float) -> bool:
    if reference == 0:
        return abs(value) <= ZERO_TOLERANCE
    # The last term only absorbs the rounding of the binary arithmetic at the border.
    return abs(value - reference) <= abs(reference) * (RELATIVE_TOLERANCE + 1e-12)


def grade(question: str, output: str, reference: float | str) -> float:
    """1 when the answer is the reference, within the tolerance, and 0 otherwise."""
    if isinstance(reference, str):
        return 1.0 if read_word(output) == reference else 0.0
    number = read_number(output)
    if number is None:
        return 0.0
    readings = [number.value]
    if number.percent or _PERCENT.search(question):
        # The reference sometimes holds 0.125 and sometimes 12.5 for the same kind of question.
        readings.append(number.value / 100)
    return 1.0 if any(_close(value, reference) for value in readings) else 0.0


def same_answer(text: str) -> Hashable:
    """What two samples must share to vote together: the number, to four significant digits."""
    word = read_word(text)
    if word is not None:
        return word
    number = read_number(text)
    if number is None:
        return " ".join(text.lower().split())
    return float(f"{number.value / 100 if number.percent else number.value:.4g}")


DIALECT = Dialect(
    reply_format=f"Reply with {_ANSWER_LINE}",
    reasoned_format=(
        "First write a line that starts with 'Reasoning:' and works through the question step by "
        f"step, in two to four sentences. Then finish with {_ANSWER_LINE}"
    ),
    examples=FINQA_DIALECT_EXAMPLES,
    vote_key=same_answer,
)


def table_lines(table: Sequence[Sequence[str]]) -> tuple[str, ...]:
    """Each row as a line that still means something alone, with the names of its columns."""
    rows = [[str(cell).strip() for cell in row] for row in table]
    if len(rows) < 2:
        return tuple(" ".join(cell for cell in row if cell) for row in rows)
    header, *body = rows
    lines = []
    for row in body:
        cells = []
        for column, cell in enumerate(row[1:], start=1):
            name = header[column] if column < len(header) else ""
            if cell:
                cells.append(f"{name}: {cell}" if name else cell)
        lines.append(f"{row[0]} | {' | '.join(cells)}" if cells else row[0])
    return tuple(lines)


def _reference(record: dict[str, Any]) -> float | str | None:
    """The executed answer, or ``None`` for a question this task does not take."""
    gold = record["qa"].get("exe_ans")
    if isinstance(gold, str) and gold.strip().lower() in _WORDS:
        return gold.strip().lower()
    try:
        value = float(gold)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def why_excluded(record: dict[str, Any]) -> str | None:
    """Why a question stays out, from the data alone, or ``None`` when it is in."""
    reference = _reference(record)
    if reference is None:
        return "the reference is neither a number nor yes or no"
    written = str(record["qa"].get("answer") or "").strip()
    if written and not grade(record["qa"]["question"], written, reference):
        return "the written answer and the executed one disagree"
    return None


def load_finqa(path: Path, limit: int | None = None, seed: int = 0) -> tuple[Item, ...]:
    """The questions of one file that the task takes, optionally a sample of ``limit`` of them."""
    records = [
        record
        for record in json.loads(Path(path).read_text(encoding="utf-8"))
        if why_excluded(record) is None
    ]
    if limit is not None:
        if not 1 <= limit <= len(records):
            raise ValueError(f"limit must be between 1 and {len(records)}, got {limit}")
        records = random.Random(seed).sample(records, limit)
    return tuple(
        Item(
            id=str(record["id"]),
            payload={
                "question": record["qa"]["question"],
                "paragraphs": (
                    ("Text before the table", tuple(record["pre_text"])),
                    ("Table", table_lines(record["table"])),
                    ("Text after the table", tuple(record["post_text"])),
                ),
            },
            reference=_reference(record),
        )
        for record in records
    )


class FinQA:
    """A set of FinQA items, each right or wrong as a whole."""

    name = "finqa-within-1pct"
    dialect = DIALECT

    def __init__(self, items: Sequence[Item]) -> None:
        if not items:
            raise ValueError("a task needs at least one item")
        self.items = tuple(items)

    def score(self, item: Item, output: Any) -> float:
        return grade(item.payload["question"], str(output), item.reference)
