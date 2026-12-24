"""The configurations a study measures: more than a run can read, and every one of them real."""

import hashlib
import json
from collections import Counter

import pytest

from mollm_bench.catalogue import main, read_configurations, study_catalogue
from mollm_bench.pipeline import build_prompt
from mollm_bench.retrieval import retrieve
from mollm_bench.space import search_space
from tests.test_pipeline import ITEM

MODELS = ("small", "medium", "large")
BUDGET = 200
"""Evaluations of one run, from ``docs/protocolo.md``."""


def catalogue(temperatures=(0.3, 0.7, 1.0), **overrides):
    return study_catalogue(MODELS, temperatures, **overrides)


def write(tmp_path, content):
    path = tmp_path / "configurations.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def behaviour(config):
    """What a configuration really does to one question: its prompts, and how it samples them."""
    payload = ITEM.payload
    found = retrieve(
        payload["paragraphs"],
        payload["question"],
        config["retriever"],
        config["top_k"],
        config["chunk_size"],
        config["reranker"],
    )
    can_search = config["retriever"] != "none" and config["max_steps"] > 1
    return build_prompt(payload["question"], found, config["prompt_variant"], can_search)


@pytest.mark.parametrize("temperatures", [(1.0,), (0.7, 1.0), (0.3, 0.7, 1.0)])
def test_no_run_can_read_more_than_half_of_the_catalogue(temperatures):
    space = search_space(MODELS)
    configs = catalogue(temperatures)

    assert len({space.canonical_key(config) for config in configs}) == len(configs)
    assert len(configs) >= 2 * BUDGET


def test_every_model_gets_the_same_pipelines_and_is_measured_in_one_stretch():
    configs = catalogue()
    pipelines = {
        model: [
            {name: value for name, value in config.items() if name != "model"}
            for config in configs
            if config["model"] == model
        ]
        for model in MODELS
    }

    assert pipelines["small"] == pipelines["medium"] == pipelines["large"]
    assert [config["model"] for config in configs] == sorted(
        (config["model"] for config in configs), key=MODELS.index
    ), "a local server swaps models slowly"


def test_the_temperatures_are_zero_and_the_ones_asked_for():
    assert {config["temperature"] for config in catalogue((0.7,))} == {0.0, 0.7}


def test_no_configuration_is_another_one_under_a_second_name():
    """Three pairs of labels run the same pipeline, and each would be a duplicate row."""
    for config in catalogue():
        assert config["prompt_variant"] != "cot_self_consistency", "it is cot, vote included"
        if config["retriever"] == "none":
            assert config["max_steps"] == 1, "without a retriever there is nothing to search again"
        if config["top_k"] == 1:
            assert config["reranker"] == 0, "one passage has no order"


def test_reranking_one_passage_changes_nothing():
    """The fact the rule above rests on."""
    one = dict(catalogue()[0], retriever="bm25", top_k=1, chunk_size=256, max_steps=2)

    assert behaviour(dict(one, reranker=0)) == behaviour(dict(one, reranker=1))


def test_only_retrievers_the_command_can_run_are_in_it():
    assert {config["retriever"] for config in catalogue()} == {"none", "bm25"}


def test_every_pipeline_without_retrieval_is_in_it():
    alone = [c for c in catalogue((0.3, 0.7)) if c["retriever"] == "none" and c["model"] == "small"]

    assert len(alone) == 3 * (1 + 2 * 3), "prompts x (zero + temperatures x samples)"


def test_every_value_of_every_parameter_gets_its_share():
    searching = [c for c in catalogue() if c["retriever"] == "bm25"]
    for name in ("prompt_variant", "temperature", "top_k", "chunk_size", "max_steps"):
        counts = Counter(config[name] for config in searching)
        assert max(counts.values()) <= 1.25 * min(counts.values()), (name, counts)
    sampled = Counter(config["samples"] for config in searching if config["temperature"] > 0)
    assert set(sampled) == {1, 3, 5}
    assert max(sampled.values()) <= 1.5 * min(sampled.values()), sampled


def test_the_catalogue_never_changes_by_accident():
    """A collection takes days and resumes: the same call has to ask for the same rows."""
    text = json.dumps(catalogue(), sort_keys=True)

    assert catalogue() == catalogue()
    assert hashlib.sha256(text.encode()).hexdigest()[:16] == "e68889b96f7320b1"


def test_another_seed_draws_other_pipelines():
    assert catalogue(seed=1) != catalogue(seed=2)


@pytest.mark.parametrize("temperatures", [(), (0.0, 0.7), (0.7, 0.7), (0.75,)])
def test_a_temperature_that_adds_nothing_is_refused(temperatures):
    with pytest.raises(ValueError, match="temperature"):
        catalogue(temperatures)


@pytest.mark.parametrize("per_model", [30, 5000])
def test_a_size_that_cannot_be_drawn_is_refused(per_model):
    with pytest.raises(ValueError, match="per model"):
        catalogue(per_model=per_model)


def test_what_is_written_is_what_is_read(tmp_path):
    path = tmp_path / "study.json"
    models = ["--models", *MODELS]

    assert main([*models, "--temperatures", "0.3", "0.7", "--out", str(path)]) == 0
    assert read_configurations(path, MODELS) == catalogue((0.3, 0.7))


def test_a_file_with_the_same_point_twice_is_refused(tmp_path):
    point = catalogue()[0]
    twin = dict(point, top_k=20)
    assert point["retriever"] == "none", "so top_k is a dead label"

    with pytest.raises(ValueError, match="twice"):
        read_configurations(write(tmp_path, [point, twin]), ("small",))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"retriever": "dense"}, "embedder"),
        ({"retriever": "hybrid"}, "embedder"),
        ({"model": "unknown"}, "model"),
        ({"temperature": 0.75}, "temperature"),
    ],
)
def test_a_file_the_command_cannot_run_is_refused_before_anything_is_paid(
    tmp_path, change, message
):
    path = write(tmp_path, [dict(catalogue()[0], **change)])

    with pytest.raises(ValueError, match=message):
        read_configurations(path, ("small",))


@pytest.mark.parametrize("content", [[], {}, ["zero_shot"]])
def test_a_file_without_configurations_is_refused(tmp_path, content):
    with pytest.raises(ValueError, match="configurations"):
        read_configurations(write(tmp_path, content), MODELS)


def test_a_model_nobody_measures_is_refused(tmp_path):
    """The manifest would say it was measured."""
    path = write(tmp_path, [catalogue()[0]])

    with pytest.raises(ValueError, match="medium"):
        read_configurations(path, ("small", "medium"))
