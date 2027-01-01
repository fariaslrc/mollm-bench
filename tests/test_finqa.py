"""Tests for the FinQA adapter. Every page here is invented: no dataset file is vendored."""

import json

import pytest

from mollm_bench.finqa import (
    DIALECT,
    FinQA,
    Number,
    grade,
    is_readable,
    load_finqa,
    read_number,
    same_answer,
    table_lines,
    why_excluded,
)
from mollm_bench.pipeline import PipelineRunner, ScriptedGenerator, build_prompt
from tests.test_pipeline import config

CHANGE = "what was the percentage change in revenue?"
TOTAL = "what was the total revenue, in millions?"


def record(number=0, **qa):
    return {
        "id": f"page-{number}",
        "pre_text": ["revenue grew in 2020 .", "costs were flat ."],
        "post_text": ["see note 4 ."],
        "table": [["", "2020", "2019"], ["revenue", "$ 150", "$ 120"], ["costs", "80", "80"]],
        "qa": {"question": CHANGE, "answer": "25%", "exe_ans": 0.25, **qa},
    }


@pytest.mark.parametrize(
    "text, value, percent",
    [
        ("12.5%", 12.5, True),
        ("12.5 percent", 12.5, True),
        ("$ 1,234.5 million", 1234.5, False),
        ("$1,234,567", 1234567, False),
        ("-5.2", -5.2, False),
        ("- 5.2", -5.2, False),
        ("-$5.2", -5.2, False),
        ("$-5.2", -5.2, False),
        ("\u22125.2%", -5.2, True),
        ("(5.2)", -5.2, False),
        ("(5.2%)", -5.2, True),
        ("$ (5.2)%", -5.2, True),
        (".5", 0.5, False),
        ("12.", 12, False),
        ("(150 - 120) / 120 = 0.25", 0.25, False),
        ("25% (25%)", 25, True),
    ],
)
def test_a_number_is_read_as_it_is_written(text, value, percent):
    assert read_number(text) == Number(value, percent)


@pytest.mark.parametrize("text", ["", "yes", "unknown", "5 or 6", "2018-2019", "from 120 to 150"])
def test_an_answer_without_one_number_is_not_read(text):
    """Picking one of several would be answering for the model."""
    assert read_number(text) is None


@pytest.mark.parametrize(
    "question, output, reference, expected",
    [
        (CHANGE, "12.46%", 0.12464, 1),
        (CHANGE, "0.12464", 0.12464, 1),
        (CHANGE, "12.46", 0.12464, 1),
        (CHANGE, "12.46%", 12.464, 1),
        (CHANGE, "12%", 0.12464, 0),
        (CHANGE, "-12.46%", 0.12464, 0),
        (CHANGE, "12.46%", -0.12464, 0),
        (TOTAL, "101", 100.0, 1),
        (TOTAL, "99", 100.0, 1),
        (TOTAL, "101.1", 100.0, 0),
        (TOTAL, "-101", -100.0, 1),
        (TOTAL, "10000", 100.0, 0),
        (TOTAL, "100000000", 100.0, 0),
        (TOTAL, "0", 0.0, 1),
        (TOTAL, "0.001", 0.0, 0),
        (TOTAL, "about 99 or 100", 100.0, 0),
        (TOTAL, "yes", 1.0, 0),
        ("was it greater?", "Yes.", "yes", 1),
        ("was it greater?", "no", "yes", 0),
        ("was it greater?", "yes, by 5", "yes", 0),
        ("was it greater?", "1", "yes", 0),
    ],
)
def test_the_score_follows_the_rule_written_before_the_data(question, output, reference, expected):
    assert grade(question, output, reference) == expected


def test_a_hundredth_is_only_accepted_when_a_percentage_is_in_play():
    assert grade(TOTAL, "25", 0.25) == 0
    assert grade(TOTAL, "25%", 0.25) == 1
    assert grade(CHANGE, "25", 0.25) == 1


def test_samples_vote_by_value_and_not_by_spelling():
    assert same_answer("25%") == same_answer("25.00 %") == same_answer("0.25")
    assert same_answer("25%") != same_answer("-25%")
    assert same_answer("Yes.") == same_answer("yes")
    assert same_answer("not  known") == same_answer("Not known")

    generator = ScriptedGenerator(["Answer: 30%", "Answer: 25%", "Answer: 0.25"])
    item = load_item()
    attempt = PipelineRunner(generator, dialect=DIALECT).run(config(samples=3), item, seed=1)
    assert attempt.output == "25%"


def load_item():
    from mollm_bench.finqa import _reference
    from mollm_bench.task import Item

    page = record()
    paragraphs = (("Table", table_lines(page["table"])),)
    return Item("p", {"question": CHANGE, "paragraphs": paragraphs}, _reference(page))


def test_readable_is_about_the_form_and_not_about_being_right():
    assert is_readable("no") and is_readable("999%")
    assert not is_readable("it cannot be computed")


def test_a_row_carries_the_names_of_its_columns():
    assert table_lines(record()["table"]) == (
        "revenue | 2020: $ 150 | 2019: $ 120",
        "costs | 2020: 80 | 2019: 80",
    )


def test_an_odd_table_still_gives_lines():
    assert table_lines([]) == ()
    assert table_lines([["only", "", "row"]]) == ("only row",)
    assert table_lines([["", "2020"], ["assets"], ["cash", "", "7"]]) == ("assets", "cash | 7")


@pytest.mark.parametrize(
    "qa, reason",
    [
        ({}, None),
        ({"answer": ""}, None),
        ({"answer": "yes", "exe_ans": "yes"}, None),
        ({"answer": "31%"}, "disagree"),
        ({"exe_ans": "n/a"}, "neither"),
        ({"exe_ans": None}, "neither"),
        ({"exe_ans": float("nan")}, "neither"),
    ],
)
def test_a_question_is_left_out_by_its_own_data(qa, reason):
    found = why_excluded(record(**qa))

    assert found is None if reason is None else reason in found


def test_loading_keeps_the_page_in_three_parts_and_leaves_out_what_disagrees(tmp_path):
    path = tmp_path / "dev.json"
    path.write_text(json.dumps([record(1), record(2, answer="31%")]), encoding="utf-8")

    (item,) = load_finqa(path)

    assert item.id == "page-1" and item.reference == 0.25
    titles = [title for title, _ in item.payload["paragraphs"]]
    assert titles == ["Text before the table", "Table", "Text after the table"]
    assert FinQA((item,)).score(item, "25.1%") == 1.0


def test_a_sample_is_the_same_under_the_same_seed(tmp_path):
    path = tmp_path / "dev.json"
    path.write_text(json.dumps([record(n) for n in range(20)]), encoding="utf-8")

    assert load_finqa(path, 5, seed=3) == load_finqa(path, 5, seed=3)
    assert load_finqa(path, 5, seed=3) != load_finqa(path, 5, seed=4)
    with pytest.raises(ValueError, match="between 1 and 20"):
        load_finqa(path, 21)


def test_a_task_without_items_is_refused():
    with pytest.raises(ValueError, match="at least one item"):
        FinQA(())


def test_the_prompt_asks_for_a_number_and_its_examples_obey_it():
    prompt = build_prompt(CHANGE, (), "few_shot_3", dialect=DIALECT)

    assert "only one number" in prompt and "% sign" in prompt
    assert all(is_readable(answer) for _, answer in DIALECT.examples)
