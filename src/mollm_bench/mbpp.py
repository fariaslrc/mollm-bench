"""The MBPP adapter: write a short function that passes the tests of its problem.

Questions come from the version of the dataset verified by hand, and carry solved examples of the
training part to retrieve from. What one question may bring into the prompt is bounded, because a
prompt longer than the context of the model would be cut in silence. The bound assumes a context of
8,192 tokens: in 4,096 it does not fit.

Scoring needs the program to run, which never happens where the answers are collected: the task
takes a grader, and refuses to score without one. See ``docs/adr/0054-finqa-e-mbpp.md``.

No dataset file is vendored here. Point :func:`load_mbpp` at ``sanitized-mbpp.json`` and
``mbpp.jsonl``.
"""

from __future__ import annotations

import ast
import json
import random
import re
import warnings
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mollm_bench.pipeline import Dialect
from mollm_bench.retrieval import BM25, Chunk
from mollm_bench.task import Item

#: The published parts, by task number, both ends included.
PARTS = {"test": (11, 510), "validation": (511, 600)}
EXAMPLES = (601, 974)
#: The three examples of the prompt in the paper.
FEW_SHOT = (2, 3, 4)
#: What the solved examples of one question may add up to.
POOL_EXAMPLES = 20
POOL_CHARACTERS = 8_000

# Any language: an opening mark left unread would turn the closing one into an opening.
_BLOCK = re.compile(r"```[^\n`]*\n(.*?)(?:```|\Z)", flags=re.DOTALL)
_SEARCH_LINE = re.compile(r"^\W*SEARCH\s*:\s*(.+)$", flags=re.MULTILINE)

_CODE_LINE = (
    "one Python code block, between ```python and ```, that holds the whole function and the "
    "imports it needs, with no tests, no example of use and no text after it."
)


@dataclass(frozen=True)
class Reference:
    """What it takes to grade a program, and the solution the dataset gives."""

    tests: tuple[str, ...]
    imports: tuple[str, ...]
    solution: str


Grader = Callable[[str, Reference], bool]


def extract_program(text: str) -> str | None:
    """The last code block of a reply, or the whole reply when it has none."""
    blocks = [block for block in _BLOCK.findall(text or "") if block.strip()]
    program = blocks[-1] if blocks else (text or "")
    return program.strip("\r\n") if program.strip() else None


def search_request(text: str) -> str | None:
    """The query a reply asked for, when it asked instead of answering.

    Only a line that starts with the word in capitals counts, and only without a code block:
    "binary search: ..." is how people write about programs.
    """
    if _BLOCK.search(text or ""):
        return None
    found = _SEARCH_LINE.search(text or "")
    return found.group(1).strip() if found else None


def _tree(program: str) -> ast.Module | None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(program)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None


def is_readable(program: str) -> bool:
    """Whether Python can parse an answer, right or wrong. Nothing is run."""
    return _tree(program) is not None


def same_program(program: str) -> Hashable:
    """What two samples must share to vote together: the program without comments or layout."""
    tree = _tree(program)
    if tree is None:
        return program
    try:
        return ast.dump(tree)
    except RecursionError:
        return program


def _lines(text: str) -> str:
    return text.replace("\r\n", "\n").strip("\n")


def _ask(description: str, tests: Sequence[str]) -> str:
    shown = "\n".join(tests)
    return f"{description.strip()}\nYour code should pass these tests:\n{shown}"


def _block(code: str) -> str:
    return f"```python\n{_lines(code)}\n```"


def read_examples(path: Path) -> dict[int, dict[str, Any]]:
    """Every problem of ``mbpp.jsonl``, by number."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    return {int(record["task_id"]): record for record in records}


def dialect(examples: dict[int, dict[str, Any]]) -> Dialect:
    """How a programming problem is asked, with the fixed examples of the paper."""
    return Dialect(
        from_passages="Write the Python function using the solved examples above if they help.",
        from_memory="Write the Python function from what you already know.",
        reply_format=f"Reply with {_CODE_LINE}",
        reasoned_format=(
            "First write a line that starts with 'Reasoning:' and works through the problem step "
            f"by step, in two to four sentences. Then finish with {_CODE_LINE}"
        ),
        offer_search=(
            "If a solved example you still need is missing, reply instead with "
            "'SEARCH: <what to look up>'."
        ),
        passages_label="Solved examples:",
        no_passages="Solved examples: none were retrieved for this question.",
        examples=tuple(
            (
                _ask(examples[number]["text"], examples[number]["test_list"]),
                _block(examples[number]["code"]),
            )
            for number in FEW_SHOT
        ),
        read_answer=extract_program,
        read_search=search_request,
        vote_key=same_program,
    )


Solved = tuple[str, tuple[str, str, str]]


def _solved(examples: dict[int, dict[str, Any]]) -> tuple[Solved, ...]:
    first, last = EXAMPLES
    return tuple(
        (
            f"Solved example {number}",
            (
                record["text"].strip(),
                _block(record["code"]),
                "Tests:\n" + "\n".join(record["test_list"]),
            ),
        )
        for number, record in sorted(examples.items())
        if first <= number <= last
    )


def _pool(description: str, ranking: BM25, solved: Sequence[Solved]) -> tuple[Solved, ...]:
    """The most similar examples that fit, in the order of their similarity."""
    by_title = dict(solved)
    chosen: list[Solved] = []
    room = POOL_CHARACTERS
    for chunk in ranking.rank(description, top_k=max(1, len(solved))):
        size = len(chunk.title) + len(chunk.text)
        if size <= room:
            chosen.append((chunk.title, by_title[chunk.title]))
            room -= size
        if len(chosen) == POOL_EXAMPLES:
            break
    return tuple(chosen)


def load_mbpp(
    questions: Path,
    examples: dict[int, dict[str, Any]],
    part: str = "test",
    limit: int | None = None,
    seed: int = 0,
    excluded: Iterable[str] = (),
) -> tuple[Item, ...]:
    """The problems of one part, without the ``excluded`` ones, optionally a sample of them.

    ``excluded`` holds the problems whose own solution fails: :func:`failing_solutions` finds them.
    """
    if part not in PARTS:
        raise ValueError(f"unknown part {part!r}; choose one of {sorted(PARTS)}")
    first, last = PARTS[part]
    left_out = set(excluded)
    records = [
        record
        for record in json.loads(Path(questions).read_text(encoding="utf-8"))
        if first <= int(record["task_id"]) <= last and str(record["task_id"]) not in left_out
    ]
    if limit is not None:
        if not 1 <= limit <= len(records):
            raise ValueError(f"limit must be between 1 and {len(records)}, got {limit}")
        records = random.Random(seed).sample(records, limit)

    solved = _solved(examples)
    ranking = BM25([Chunk(title, " ".join(parts)) for title, parts in solved])
    return tuple(
        Item(
            id=str(record["task_id"]),
            payload={
                "question": _ask(record["prompt"], record["test_list"]),
                "query": record["prompt"].strip(),
                "paragraphs": _pool(record["prompt"], ranking, solved),
            },
            reference=_reference(record),
        )
        for record in records
    )


def read_references(questions: Path) -> dict[str, Reference]:
    """What grades each problem of ``sanitized-mbpp.json``, by its number as text."""
    records = json.loads(Path(questions).read_text(encoding="utf-8"))
    return {str(record["task_id"]): _reference(record) for record in records}


def _reference(record: dict[str, Any]) -> Reference:
    return Reference(
        tests=tuple(record["test_list"]),
        imports=tuple(record.get("test_imports") or ()),
        solution=_lines(record["code"]),
    )


def failing_solutions(items: Sequence[Item], grader: Grader, runs: int = 2) -> tuple[str, ...]:
    """The problems whose own solution does not pass its tests in every run."""
    return tuple(
        item.id
        for item in items
        if not all([grader(item.reference.solution, item.reference) for _ in range(runs)])
    )


class MBPP:
    """A set of MBPP problems, each passed or not."""

    name = "mbpp-sanitized-all-tests"

    def __init__(
        self, items: Sequence[Item], dialect: Dialect, grader: Grader | None = None
    ) -> None:
        if not items:
            raise ValueError("a task needs at least one item")
        self.items = tuple(items)
        self.dialect = dialect
        self._grader = grader

    @property
    def graded(self) -> bool:
        """Whether answers are scored as they come, which needs code to run here."""
        return self._grader is not None

    def score(self, item: Item, output: Any) -> float:
        if self._grader is None:
            raise RuntimeError("this task is graded after the collection, where code may run")
        return 1.0 if self._grader(str(output), item.reference) else 0.0
