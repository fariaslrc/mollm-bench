"""Tests for the search space: domains, conditional activity, canonical form."""

import pytest

from mollm_bench.space import SEARCH_SPACE_V1, InactiveValue


def base_config(**overrides):
    config = {
        "model": SEARCH_SPACE_V1.parameter("model").domain[0],
        "prompt_variant": "cot",
        "temperature": 0.7,
        "samples": 3,
        "retriever": "dense",
        "top_k": 5,
        "chunk_size": 512,
        "reranker": 1,
        "max_steps": 4,
    }
    config.update(overrides)
    return config


def test_canonical_collapses_parameters_that_cannot_act():
    """Two configurations that differ only in inactive parameters are the same point."""
    a = base_config(retriever="none", top_k=5, chunk_size=512, reranker=1)
    b = base_config(retriever="none", top_k=20, chunk_size=256, reranker=0)

    assert SEARCH_SPACE_V1.canonical_key(a) == SEARCH_SPACE_V1.canonical_key(b)
    assert SEARCH_SPACE_V1.canonical(a)["top_k"] is InactiveValue


def test_samples_is_inactive_at_temperature_zero():
    a = base_config(temperature=0.0, samples=1)
    b = base_config(temperature=0.0, samples=5)

    assert SEARCH_SPACE_V1.canonical_key(a) == SEARCH_SPACE_V1.canonical_key(b)


def test_active_parameters_still_separate_configurations():
    """Collapsing must not erase real differences."""
    a = base_config(retriever="dense", top_k=5)
    b = base_config(retriever="dense", top_k=20)

    assert SEARCH_SPACE_V1.canonical_key(a) != SEARCH_SPACE_V1.canonical_key(b)


def test_validate_rejects_a_value_outside_the_domain():
    with pytest.raises(ValueError, match="top_k"):
        SEARCH_SPACE_V1.validate(base_config(top_k=7))


def test_validate_rejects_a_continuous_value_outside_the_bounds():
    with pytest.raises(ValueError, match="temperature"):
        SEARCH_SPACE_V1.validate(base_config(temperature=1.5))


def test_validate_rejects_a_missing_parameter():
    config = base_config()
    del config["reranker"]
    with pytest.raises(ValueError, match="reranker"):
        SEARCH_SPACE_V1.validate(config)


def test_canonical_key_is_hashable_and_independent_of_insertion_order():
    a = base_config()
    b = dict(reversed(list(base_config().items())))

    assert SEARCH_SPACE_V1.canonical_key(a) == SEARCH_SPACE_V1.canonical_key(b)
    assert len({SEARCH_SPACE_V1.canonical_key(a), SEARCH_SPACE_V1.canonical_key(b)}) == 1
