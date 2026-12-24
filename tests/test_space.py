"""Tests for the search space: domains, conditional activity, canonical form."""

import pytest

from mollm_bench.space import SEARCH_SPACE_V1, InactiveValue, OffGrid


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


def test_floating_point_noise_does_not_create_a_new_point():
    """0.1 * 3 and 0.3 are the same measured temperature."""
    a = base_config(temperature=0.1 * 3)
    b = base_config(temperature=0.3)

    assert SEARCH_SPACE_V1.canonical_key(a) == SEARCH_SPACE_V1.canonical_key(b)


def test_a_temperature_off_the_declared_grid_is_rejected():
    """Projecting onto the nearest measured point is a service of its own, not a silent default."""
    with pytest.raises(OffGrid, match="temperature"):
        SEARCH_SPACE_V1.canonical(base_config(temperature=0.47))


def test_a_bool_does_not_pass_as_a_temperature():
    with pytest.raises(ValueError, match="temperature"):
        SEARCH_SPACE_V1.validate(base_config(temperature=True))


def test_the_inactive_marker_is_refused_in_a_slot_that_is_active():
    config = base_config(retriever="dense", top_k=InactiveValue)

    with pytest.raises(ValueError, match="top_k"):
        SEARCH_SPACE_V1.validate(config)


def test_the_inactive_marker_is_accepted_where_the_parameter_cannot_act():
    config = base_config(
        retriever="none", top_k=InactiveValue, chunk_size=InactiveValue, reranker=InactiveValue
    )

    SEARCH_SPACE_V1.validate(config)


def test_canonical_is_idempotent():
    once = SEARCH_SPACE_V1.canonical(base_config(retriever="none", temperature=0.1 * 3))
    twice = SEARCH_SPACE_V1.canonical(once)

    assert once == twice


def test_the_space_names_its_version_so_a_release_can_be_refused():
    assert SEARCH_SPACE_V1.version == "v1"


def test_a_space_can_be_built_for_the_models_a_release_really_measured():
    """The model names of a release are the provider's own; the suite cannot know them upfront."""
    from mollm_bench.space import search_space

    space = search_space(("gemini-x-flash", "gemini-x-pro"))

    assert space.parameter("model").domain == ("gemini-x-flash", "gemini-x-pro")
    assert [p.name for p in space.parameters] == [p.name for p in SEARCH_SPACE_V1.parameters]


def test_a_model_outside_the_declared_set_is_refused():
    from mollm_bench.space import search_space

    space = search_space(("gemini-x-flash",))

    with pytest.raises(ValueError):
        space.validate(base_config(model="model-a-small"))


def test_a_space_needs_at_least_one_model():
    from mollm_bench.space import search_space

    with pytest.raises(ValueError):
        search_space(())


def test_the_default_space_is_the_one_built_from_the_placeholder_models():
    from mollm_bench.space import MODELS_V1, search_space

    assert (
        search_space(MODELS_V1).parameter("model").domain
        == SEARCH_SPACE_V1.parameter("model").domain
    )


def test_a_description_names_what_acts_and_leaves_out_what_does_not():
    config = base_config(temperature=0.0, retriever="none")

    line = SEARCH_SPACE_V1.describe(config)

    assert line.startswith(f"{config['model']} / {config['prompt_variant']} / temperature=0.0")
    assert "none" in line and "max_steps=" in line
    assert not any(name in line for name in ("samples", "top_k", "chunk_size", "reranker"))


def test_two_points_never_share_a_description():
    points = [
        base_config(temperature=0.7, samples=samples, retriever="bm25", top_k=top_k)
        for samples in (1, 3, 5)
        for top_k in (1, 20)
    ]

    assert len({SEARCH_SPACE_V1.describe(point) for point in points}) == 6
