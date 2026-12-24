"""Tests for the HotpotQA adapter: loading, normalization and the two metrics."""

import json

import pytest

from mollm_bench.hotpotqa import HotpotQA, exact_match, load_hotpot, normalize_answer, token_f1

# The shape of one distractor-setting record, written by hand. No dataset file is vendored here.
RECORD = {
    "_id": "5a7a0",
    "question": "Which magazine was started first, Arthur's Magazine or First for Women?",
    "answer": "Arthur's Magazine",
    "type": "comparison",
    "level": "medium",
    "supporting_facts": [["Arthur's Magazine", 0], ["First for Women", 0]],
    "context": [
        [
            "Arthur's Magazine",
            ["Arthur's Magazine was an American periodical.", "It began in 1844."],
        ],
        ["First for Women", ["First for Women is a woman's magazine.", "It was started in 1989."]],
        ["Noise", ["Something unrelated entirely."]],
    ],
}


def write_dataset(tmp_path, records):
    path = tmp_path / "hotpot_dev_distractor_v1.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


# What the official scorer answers for each pair: F1, then exact match. Produced by running
# hotpot_evaluate_v1.py from github.com/hotpotqa/hotpot at commit fa3a363.
OFFICIAL = [
    ("Yes, This Mortal Coil", "yes", 0.0, 0.0),
    ("yes", "yes", 1.0, 1.0),
    ("Yes.", "yes", 1.0, 1.0),
    ("no", "yes", 0.0, 0.0),
    ("yes", "yes sir", 0.0, 0.0),
    ("noanswer", "no answer", 0.0, 0.0),
    ("No, both are bands", "no", 0.0, 0.0),
    ("Arthurs Magazine", "Arthur's Magazine", 1.0, 1.0),
    ("The Arthur's Magazine!", "Arthur's Magazine", 1.0, 1.0),
    ("Magazine", "Arthur's Magazine", 2 / 3, 0.0),
    ("rock 'n' roll", "rock n roll", 1.0, 1.0),
    ("O'Brien", "OBrien", 1.0, 1.0),
    ("The A", "an", 0.0, 1.0),
    ("", "yes", 0.0, 0.0),
    ("Hernán Crespo’s team", "Hernán Crespo's team", 2 / 3, 0.0),
]


@pytest.mark.parametrize(("prediction", "reference", "f1", "em"), OFFICIAL)
def test_both_metrics_agree_with_the_official_scorer(prediction, reference, f1, em):
    assert token_f1(prediction, reference) == pytest.approx(f1)
    assert exact_match(prediction, reference) == em


def test_normalization_follows_the_published_convention():
    assert normalize_answer("  The Arthur's Magazine! ") == "arthurs magazine"
    assert normalize_answer("A Dog") == "dog"
    assert normalize_answer("yes") == "yes"


def test_exact_match_ignores_articles_case_and_punctuation():
    assert exact_match("the Arthur's Magazine", "Arthur's Magazine") == 1.0
    assert exact_match("First for Women", "Arthur's Magazine") == 0.0


def test_token_f1_rewards_partial_answers_without_rewarding_noise():
    assert token_f1("Arthur's Magazine", "Arthur's Magazine") == pytest.approx(1.0)
    assert token_f1("Magazine", "Arthur's Magazine") == pytest.approx(2 / 3)
    assert token_f1("completely different words here", "Arthur's Magazine") == 0.0


def test_an_empty_answer_scores_zero_rather_than_dividing_by_zero():
    assert token_f1("", "Arthur's Magazine") == 0.0
    assert exact_match("", "Arthur's Magazine") == 0.0


def test_loading_keeps_the_paragraphs_the_item_carries(tmp_path):
    path = write_dataset(tmp_path, [RECORD])

    items = load_hotpot(path)

    assert len(items) == 1
    assert items[0].id == "5a7a0"
    assert items[0].reference == "Arthur's Magazine"
    assert len(items[0].payload["paragraphs"]) == 3, "the distractors must come along"
    assert items[0].payload["question"].startswith("Which magazine")


def test_loading_a_sample_is_deterministic_under_a_seed(tmp_path):
    records = [dict(RECORD, _id=f"q{n}") for n in range(20)]
    path = write_dataset(tmp_path, records)

    first = [item.id for item in load_hotpot(path, limit=5, seed=3)]
    again = [item.id for item in load_hotpot(path, limit=5, seed=3)]
    other = [item.id for item in load_hotpot(path, limit=5, seed=4)]

    assert first == again
    assert first != other
    assert len(first) == 5


def test_a_limit_larger_than_the_dataset_is_refused(tmp_path):
    path = write_dataset(tmp_path, [RECORD])

    with pytest.raises(ValueError, match="limit"):
        load_hotpot(path, limit=10)


def test_the_task_scores_with_the_metric_it_was_built_with(tmp_path):
    items = load_hotpot(write_dataset(tmp_path, [RECORD]))

    strict = HotpotQA(items, metric="em")
    lenient = HotpotQA(items, metric="f1")

    assert strict.score(items[0], "Magazine") == 0.0
    assert lenient.score(items[0], "Magazine") == pytest.approx(2 / 3)
    assert strict.name == "hotpotqa-distractor-em"


def test_an_unknown_metric_is_refused(tmp_path):
    items = load_hotpot(write_dataset(tmp_path, [RECORD]))

    with pytest.raises(ValueError, match="metric"):
        HotpotQA(items, metric="bleu")


def test_the_smoke_dataset_shipped_with_the_repository_loads():
    """The run that proves the chain cannot fail on its own fixture."""
    from pathlib import Path

    from mollm_bench.hotpotqa import load_hotpot

    path = Path(__file__).resolve().parent.parent / "data" / "ensaio" / "itens-de-ensaio.json"
    items = load_hotpot(path)

    assert len(items) == 4
    for item in items:
        assert item.reference
        assert item.payload["question"]
        assert all(sentences for _, sentences in item.payload["paragraphs"])
