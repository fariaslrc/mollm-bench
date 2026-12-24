"""Tests for the release format: a suite that another machine can load a year from now."""

import json

import pytest

from mollm_bench.problem import Measurement, Scenario
from mollm_bench.release import (
    SCHEMA_VERSION,
    IncompatibleRelease,
    Manifest,
    already_collected,
    append_record,
    check_resume,
    load_release,
    load_repetitions,
    write_manifest,
)
from mollm_bench.space import SEARCH_SPACE_V1
from tests.test_space import base_config

LOW = Measurement(error=0.10, cost_per_1k=12.0, latency_p95=1.0, instability=0.02, failure_rate=0.0)
HIGH = Measurement(
    error=0.50, cost_per_1k=12.0, latency_p95=1.0, instability=0.02, failure_rate=0.0
)


def manifest(**overrides):
    fields = dict(
        suite_version="0.1.0",
        task="arithmetic",
        space_version="v1",
        repetitions=2,
        seeds=(1, 2, 3),
        models=("model-a-small",),
        prices_usd={"model-a-small": 0.001},
        collected_at="2026-12-20",
        notes="fixture",
    )
    fields.update(overrides)
    return Manifest(**fields)


def seeded_release(tmp_path):
    write_manifest(tmp_path, manifest())
    append_record(tmp_path, base_config(), [LOW, HIGH])
    return tmp_path


def test_a_release_round_trips_into_a_problem(tmp_path):
    seeded_release(tmp_path)

    problem = load_release(tmp_path, space=SEARCH_SPACE_V1, scenario=Scenario(name="test"))

    assert problem.repetitions(base_config()) == (LOW, HIGH)
    assert problem.reference(base_config()).objectives[0] == pytest.approx(0.30)
    assert problem.task == "arithmetic", "the analysis separates tasks, so the name has to travel"


def test_the_manifest_records_the_prices_of_the_day(tmp_path):
    """Prices move. The analysis must read what was true at collection time, not today."""
    seeded_release(tmp_path)

    stored = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))

    assert stored["prices_usd"] == {"model-a-small": 0.001}
    assert stored["collected_at"] == "2026-12-20"
    assert stored["schema_version"] == SCHEMA_VERSION


def test_a_release_from_an_unknown_schema_is_refused(tmp_path):
    seeded_release(tmp_path)
    path = tmp_path / "manifest.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    stored["schema_version"] = SCHEMA_VERSION + 1
    path.write_text(json.dumps(stored), encoding="utf-8")

    with pytest.raises(IncompatibleRelease, match="schema"):
        load_release(tmp_path, space=SEARCH_SPACE_V1, scenario=Scenario(name="test"))


def test_a_release_measured_against_another_space_is_refused(tmp_path):
    write_manifest(tmp_path, manifest(space_version="v2"))
    append_record(tmp_path, base_config(), [LOW])

    with pytest.raises(IncompatibleRelease, match="space"):
        load_release(tmp_path, space=SEARCH_SPACE_V1, scenario=Scenario(name="test"))


def test_collection_resumes_instead_of_paying_twice(tmp_path):
    seeded_release(tmp_path)

    done = already_collected(tmp_path, space=SEARCH_SPACE_V1)

    assert SEARCH_SPACE_V1.canonical_key(base_config()) in done
    assert len(done) == 1


def test_appending_the_same_configuration_twice_is_refused(tmp_path):
    seeded_release(tmp_path)

    with pytest.raises(ValueError, match="already"):
        append_record(tmp_path, base_config(), [LOW], space=SEARCH_SPACE_V1)


def test_a_manifest_without_its_prices_is_refused(tmp_path):
    with pytest.raises(ValueError, match="prices"):
        write_manifest(tmp_path, manifest(prices_usd={}))


def test_the_manifest_says_whether_the_prices_were_billed_or_listed(tmp_path):
    """On a free tier nothing is billed, so a price is a list price and must say so."""
    write_manifest(tmp_path, manifest(price_basis="list"))

    stored = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))

    assert stored["price_basis"] == "list"


def test_the_price_basis_defaults_to_billed(tmp_path):
    write_manifest(tmp_path, manifest())

    assert (
        json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["price_basis"]
        == "billed"
    )


def test_an_unknown_price_basis_is_refused(tmp_path):
    with pytest.raises(ValueError, match="price_basis"):
        write_manifest(tmp_path, manifest(price_basis="guessed"))


def test_the_repetitions_of_a_release_are_loadable_as_a_set(tmp_path):
    """A report about the scenarios is about the whole set, not about one configuration."""
    seeded_release(tmp_path)

    groups = load_repetitions(tmp_path, SEARCH_SPACE_V1)

    assert groups == ((LOW, HIGH),)


def test_loading_the_repetitions_refuses_another_search_space(tmp_path):
    write_manifest(tmp_path, manifest(space_version="v0"))
    append_record(tmp_path, base_config(), [LOW])

    with pytest.raises(IncompatibleRelease):
        load_repetitions(tmp_path, SEARCH_SPACE_V1)


def test_a_release_with_shared_seeds_is_not_resumed_with_own_seeds(tmp_path):
    """Half of the repetitions would carry noise and the other half would not."""
    write_manifest(tmp_path, manifest())
    append_record(tmp_path, base_config(), [LOW, HIGH])

    with pytest.raises(IncompatibleRelease, match="seed_step was 0, now 100000"):
        check_resume(tmp_path, manifest(seed_step=100_000))
