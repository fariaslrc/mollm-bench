"""Tests for the MBPP adapter. Every problem here is invented: no dataset file is vendored."""

import json

import pytest

from mollm_bench.grading import PERMISSION, passes
from mollm_bench.mbpp import (
    MBPP,
    POOL_CHARACTERS,
    POOL_EXAMPLES,
    dialect,
    extract_program,
    failing_solutions,
    is_readable,
    load_mbpp,
    read_examples,
    same_program,
    search_request,
)
from mollm_bench.pipeline import PROMPT_VARIANTS, PipelineRunner, ScriptedGenerator, build_prompt
from tests.test_pipeline import config

ADD = "def add(a, b):\n    return a + b"


def full(number, text="Write a function to add two numbers.", code=ADD):
    tests = ["assert add(1, 2) == 3", "assert add(0, 0) == 0", "assert add(2, 2) == 4"]
    return {"task_id": number, "text": text, "code": code, "test_list": tests}


def checked(number, code=ADD, prompt="Write a function to add two numbers."):
    one = full(number, code=code)
    return {
        "task_id": number,
        "prompt": prompt,
        "code": code,
        "test_imports": ["import math"],
        "test_list": one["test_list"],
    }


@pytest.fixture
def files(tmp_path):
    def write(questions, examples):
        (tmp_path / "q.json").write_text(json.dumps(questions), encoding="utf-8")
        lines = "\n".join(json.dumps(one) for one in examples) + "\n"
        (tmp_path / "e.jsonl").write_text(lines, encoding="utf-8")
        return tmp_path / "q.json", read_examples(tmp_path / "e.jsonl")

    return write


@pytest.mark.parametrize(
    "reply, program",
    [
        (f"```python\n{ADD}\n```", ADD),
        (f"Reasoning: easy.\n```py\n{ADD}\n```\nDone.", ADD),
        (f"```\n{ADD}\n```", ADD),
        (f"```python\nx = 1\n```\nor\n```python\n{ADD}\n```", ADD),
        (f"```python\n{ADD}", ADD),
        (f"```python\r\n{ADD}\r\n```", ADD),
        (f"```text\n1 2\n```\nso\n```python\n{ADD}\n```", ADD),
        (ADD, ADD),
        ("```python\n\n```", "```python\n\n```"),
        ("   ", None),
        ("", None),
    ],
)
def test_the_last_block_is_the_answer(reply, program):
    assert extract_program(reply) == program


def test_the_indentation_of_the_first_line_is_kept():
    """Stripping it would turn a program that does not parse into one that does."""
    assert extract_program("```python\n    x = 1\n```") == "    x = 1"


@pytest.mark.parametrize(
    "reply, query",
    [
        ("SEARCH: sum of digits", "sum of digits"),
        ("**SEARCH: sum of digits", "sum of digits"),
        ("Reasoning: I need more.\nSEARCH: sum of digits", "sum of digits"),
        ("This is binary search: split the list", None),
        ("Search: split the list", None),
        (f"```python\n# SEARCH: here\n{ADD}\n```", None),
        ("", None),
    ],
)
def test_writing_about_searching_is_not_asking_for_a_search(reply, query):
    assert search_request(reply) == query


def test_programs_vote_together_when_only_layout_and_comments_differ():
    assert same_program(ADD) == same_program("def add(a, b):  # sums\n\n  return (a + b)\n")
    assert same_program(ADD) != same_program("def add(a, b):\n    return b + a")
    assert same_program("def (") == "def ("


def test_what_python_cannot_parse_is_not_readable():
    assert is_readable(ADD)
    assert not is_readable("def add(a, b) return")
    assert not is_readable("x = 1\0")


def test_a_question_shows_its_tests_and_searches_only_by_its_description(files):
    questions, examples = files([checked(11)], [full(2), full(3), full(4), full(601)])

    (item,) = load_mbpp(questions, examples)

    assert "assert add(1, 2) == 3" in item.payload["question"]
    assert item.payload["query"] == "Write a function to add two numbers."
    assert [title for title, _ in item.payload["paragraphs"]] == ["Solved example 601"]
    assert item.reference.imports == ("import math",)


def test_only_the_training_part_is_ever_retrieved(files):
    numbers = (2, 3, 4, 11, 510, 511, 600, 601, 974)
    questions, examples = files([checked(11)], [full(n) for n in numbers])

    (item,) = load_mbpp(questions, examples)

    titles = {title for title, _ in item.payload["paragraphs"]}
    assert titles == {"Solved example 601", "Solved example 974"}


def test_each_part_has_its_own_problems(files):
    numbers = (10, 11, 510, 511, 600, 601)
    questions, examples = files([checked(n) for n in numbers], [full(601)])

    assert [item.id for item in load_mbpp(questions, examples, "test")] == ["11", "510"]
    assert [item.id for item in load_mbpp(questions, examples, "validation")] == ["511", "600"]
    with pytest.raises(ValueError, match="unknown part"):
        load_mbpp(questions, examples, "train")


def test_the_examples_of_a_question_are_bounded(files):
    many = [full(n) for n in range(601, 701)]
    long = [full(n, code=ADD + "\n# " + "x" * 3000) for n in range(601, 701)]

    questions, examples = files([checked(11)], many)
    (item,) = load_mbpp(questions, examples)
    assert len(item.payload["paragraphs"]) == POOL_EXAMPLES

    questions, examples = files([checked(11)], long)
    (item,) = load_mbpp(questions, examples)
    size = sum(len(t) + len(" ".join(parts)) for t, parts in item.payload["paragraphs"])
    assert 0 < size <= POOL_CHARACTERS


def test_an_example_too_long_gives_its_place_to_the_next(files):
    long = full(601, code=ADD + "\n# " + "x" * POOL_CHARACTERS)
    questions, examples = files([checked(11)], [long, full(602)])

    (item,) = load_mbpp(questions, examples)

    assert [title for title, _ in item.payload["paragraphs"]] == ["Solved example 602"]


def test_a_sample_is_the_same_under_the_same_seed_and_leaves_out_the_excluded(files):
    questions, examples = files([checked(n) for n in range(11, 31)], [full(601)])

    assert load_mbpp(questions, examples, limit=5) == load_mbpp(questions, examples, limit=5)
    assert len(load_mbpp(questions, examples, excluded=["11", "12"])) == 18
    with pytest.raises(ValueError, match="between 1 and 19"):
        load_mbpp(questions, examples, limit=20, excluded=["11"])


def test_every_variant_asks_for_one_block_and_few_shot_shows_the_examples_of_the_paper(files):
    _, examples = files([], [full(2, "Two."), full(3, "Three."), full(4, "Four."), full(601)])
    speech = dialect(examples)

    for variant in PROMPT_VARIANTS:
        assert "one Python code block" in build_prompt("Q", (), variant, dialect=speech)
    prompt = build_prompt("Q", (), "few_shot_3", dialect=speech)
    assert [name in prompt for name in ("Two.", "Three.", "Four.")] == [True] * 3
    assert "passage" not in prompt.lower()


def test_a_whole_attempt_keeps_the_lines_of_the_program(files):
    questions, examples = files([checked(11)], [full(n) for n in (2, 3, 4, 601)])
    (item,) = load_mbpp(questions, examples)
    generator = ScriptedGenerator(["SEARCH: add numbers", f"```python\n{ADD}\n```"])

    attempt = PipelineRunner(generator, dialect=dialect(examples)).run(
        config(max_steps=2), item, seed=1
    )

    assert attempt.output == ADD
    assert f"```python\n{ADD}\n```" in generator.calls[0].prompt


def test_samples_of_one_program_outvote_another_in_a_whole_attempt(files):
    questions, examples = files([checked(11)], [full(n) for n in (2, 3, 4, 601)])
    (item,) = load_mbpp(questions, examples)
    other = "def add(a, b):\n    return a - b"
    replies = [f"```python\n{code}\n```" for code in (other, ADD, f"# Sums.\n{ADD}")]

    attempt = PipelineRunner(ScriptedGenerator(replies), dialect=dialect(examples)).run(
        config(samples=3), item, seed=1
    )

    assert attempt.output == ADD


def test_the_task_is_scored_by_running_the_tests(files, monkeypatch):
    monkeypatch.setenv(PERMISSION, "1")
    questions, examples = files([checked(11), checked(12, "def add(a, b): pass")], [full(601)])
    items = load_mbpp(questions, examples)

    def grader(program, reference):
        return passes(program, reference.tests, reference.imports)

    task = MBPP(items, dialect=None, grader=grader)

    assert task.score(items[0], ADD) == 1.0
    assert task.score(items[0], "def add(a, b):\n    return 3") == 0.0
    assert failing_solutions(items, grader) == ("12",)


def test_a_solution_that_passes_only_sometimes_is_left_out(files):
    questions, examples = files([checked(11)], [full(601)])
    answers = iter([True, False])

    assert failing_solutions(
        load_mbpp(questions, examples), lambda program, reference: next(answers)
    ) == ("11",)


def test_without_a_grader_the_task_refuses_to_score(files):
    questions, examples = files([checked(11)], [full(601)])
    task = MBPP(load_mbpp(questions, examples), dialect=None)

    with pytest.raises(RuntimeError, match="after the collection"):
        task.score(task.items[0], ADD)
    with pytest.raises(ValueError, match="at least one item"):
        MBPP((), dialect=None)
