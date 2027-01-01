"""Tests for the collection command: the estimate, the confirmation, the resume, the ceiling."""

import json
from dataclasses import replace

import pytest

import mollm_bench
from mollm_bench.cli import (
    Plan,
    _parser,
    main,
    pilot_configurations,
    plan_from,
    run_collection,
)
from mollm_bench.providers import BudgetExhausted, Pricing
from mollm_bench.release import IncompatibleRelease, load_repetitions
from mollm_bench.space import SEARCH_SPACE_V1, search_space
from mollm_bench.task import Attempt
from tests.test_hotpotqa import RECORD


class AlwaysAnswers:
    """Stands in for a provider: always answers, always costs the same."""

    def __init__(self, cost_usd=0.001):
        self.calls = 0
        self._cost = cost_usd

    def generate(self, prompt, temperature, seed):
        self.calls += 1
        return Attempt(output="Answer: Arthur's Magazine", cost_usd=self._cost, latency_s=0.1)


def build_plan(tmp_path, **overrides):
    dataset = tmp_path / "hotpot.json"
    dataset.write_text(json.dumps([dict(RECORD, _id=f"q{n}") for n in range(4)]), encoding="utf-8")
    fields = dict(
        dataset=dataset,
        release=tmp_path / "release",
        models=("model-a-small", "model-a-medium"),
        prices={"model-a-small": (0.0005, 0.0015), "model-a-medium": (0.003, 0.015)},
        items=2,
        seeds=(1, 2),
        repetitions=2,
        budget_usd=10.0,
        base_url="https://provider.example/v1",
        api_key_env="MOLLM_TEST_KEY",
        metric="em",
        item_seed=7,
    )
    fields.update(overrides)
    return Plan(**fields)


def test_the_pilot_grid_is_small_and_has_no_repeated_point():
    configs = pilot_configurations(("model-a-small", "model-a-medium", "model-a-large"))

    keys = {SEARCH_SPACE_V1.canonical_key(config) for config in configs}
    assert len(configs) == 12
    assert len(keys) == 12, "two configurations must not collapse to the same measured point"


def test_the_grid_covers_both_sides_of_the_retrieval_switch():
    configs = pilot_configurations(("model-a-small",))

    assert {config["retriever"] for config in configs} == {"none", "bm25"}


def test_a_dry_run_spends_nothing_and_writes_nothing(tmp_path):
    plan = build_plan(tmp_path)
    provider = AlwaysAnswers()

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=False)

    assert provider.calls == 0
    assert not (plan.release / "records.jsonl").exists()
    assert summary.attempts_planned > 0
    assert summary.configurations_collected == 0


def test_a_confirmed_run_collects_every_configuration_once(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",))
    provider = AlwaysAnswers()

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert summary.configurations_collected == 4, "one model, four points of the grid"
    assert provider.calls == 4 * 2 * 2 * 2, "points x repetitions x seeds x items"
    assert (plan.release / "manifest.json").exists()


def test_a_second_run_resumes_and_pays_for_nothing_already_measured(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",))
    first = AlwaysAnswers()
    run_collection(plan, generator_for=lambda model: first, confirmed=True)

    second = AlwaysAnswers()
    summary = run_collection(plan, generator_for=lambda model: second, confirmed=True)

    assert second.calls == 0
    assert summary.configurations_collected == 0
    assert summary.configurations_skipped == 4


def test_the_manifest_freezes_the_prices_of_the_plan(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",))

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    manifest = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["prices_usd"]["model-a-small"] == pytest.approx(0.0005)
    assert manifest["task"].startswith("hotpotqa")


def test_an_exhausted_budget_stops_the_collection_and_keeps_what_was_paid_for(tmp_path):
    """The ceiling ends the run cleanly; configurations already written stay written."""
    # One configuration costs 8 attempts: 2 repetitions x 2 seeds x 2 items.
    plan = build_plan(tmp_path, models=("model-a-small",), budget_usd=0.15)
    provider = AlwaysAnswers(cost_usd=0.01)

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert summary.stopped_by_budget
    assert summary.configurations_collected == 1, "the first finished, the second was cut short"
    assert (plan.release / "records.jsonl").exists()


def test_a_configuration_cut_in_half_is_never_a_record(tmp_path):
    """A record must hold all of its repetitions, or R would vary between configurations."""
    # One repetition costs 4 attempts: 2 seeds x 2 items. The second one is cut short.
    plan = build_plan(tmp_path, models=("model-a-small",), budget_usd=0.05)
    provider = AlwaysAnswers(cost_usd=0.01)

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert summary.stopped_by_budget
    assert summary.configurations_collected == 0
    assert summary.spent_usd > 0, "the attempts that ran were still paid for"
    assert not (plan.release / "records.jsonl").exists()


def cut_after_one_repetition(tmp_path):
    """A plan stopped by its budget with one of two repetitions of the first point measured."""
    plan = build_plan(tmp_path, models=("model-a-small",), budget_usd=0.05)
    run_collection(plan, generator_for=lambda model: AlwaysAnswers(cost_usd=0.01), confirmed=True)
    return replace(plan, budget_usd=10.0)


def test_a_finished_repetition_survives_the_interruption(tmp_path):
    plan = cut_after_one_repetition(tmp_path)
    provider = AlwaysAnswers(cost_usd=0.02)

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert provider.calls == 28, "4 points x 8 attempts, minus the 4 already paid for"
    assert summary.configurations_collected == 4
    lines = (plan.release / "records.jsonl").read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])["measurements"]
    assert [round(m["cost_per_1k"], 6) for m in first] == [10.0, 20.0], "one from each day"
    assert {len(json.loads(line)["measurements"]) for line in lines} == {2}


def test_an_unfinished_configuration_is_invisible_to_the_analysis(tmp_path):
    plan = cut_after_one_repetition(tmp_path)

    assert load_repetitions(plan.release, search_space(plan.models)) == ()


def test_a_kept_repetition_is_protected_from_other_conditions(tmp_path):
    """No record exists yet, but a paid repetition does, and it was measured with ``em``."""
    plan = cut_after_one_repetition(tmp_path)

    with pytest.raises(IncompatibleRelease, match="task"):
        run_collection(
            replace(plan, metric="f1"), generator_for=lambda model: AlwaysAnswers(), confirmed=True
        )


def test_the_command_says_what_it_is_reusing(tmp_path):
    plan = cut_after_one_repetition(tmp_path)
    said = []

    run_collection(
        plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True, printer=said.append
    )

    assert any("1 of 2 repetitions already measured" in line for line in said)


def test_a_crash_between_the_last_repetition_and_the_record_costs_nothing(tmp_path, monkeypatch):
    plan = build_plan(tmp_path, models=("model-a-small",))

    def crash(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("mollm_bench.cli.append_record", crash)
        with pytest.raises(KeyboardInterrupt):
            run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)
    provider = AlwaysAnswers()

    summary = run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert summary.configurations_collected == 4
    assert provider.calls == 24, "the first point was already whole"


def test_a_finished_collection_leaves_only_the_release(tmp_path):
    plan = collected_release(tmp_path)

    assert sorted(path.name for path in plan.release.iterdir()) == [
        "attempts.jsonl",
        "manifest.json",
        "records.jsonl",
    ]


def test_the_command_refuses_to_spend_without_an_explicit_yes(tmp_path, capsys):
    plan = build_plan(tmp_path)
    code = main(
        [
            "--dataset",
            str(plan.dataset),
            "--release",
            str(plan.release),
            "--models",
            "model-a-small",
            "--price",
            "model-a-small=0.0005,0.0015",
            "--budget",
            "5",
        ],
        generator_for=lambda model: AlwaysAnswers(),
    )

    output = capsys.readouterr().out
    assert code == 0
    assert "--yes" in output, "the dry run says how to really start"
    assert "USD" in output, "the estimate is printed before anything is spent"
    assert not (plan.release / "records.jsonl").exists()


def test_an_unpriced_model_is_refused_before_any_call(tmp_path):
    plan = build_plan(tmp_path, prices={"model-a-small": (0.0005, 0.0015)})

    with pytest.raises(ValueError, match="model-a-medium"):
        run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)


def test_a_budget_exhausted_before_the_first_record_is_still_reported(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",), budget_usd=0.001)

    class Expensive:
        def generate(self, prompt, temperature, seed):
            raise BudgetExhausted("limit reached")

    summary = run_collection(plan, generator_for=lambda model: Expensive(), confirmed=True)

    assert summary.stopped_by_budget
    assert summary.configurations_collected == 0


def test_the_plan_can_pace_itself_and_drop_the_seed(tmp_path):
    plan = build_plan(
        tmp_path, models=("model-a-small",), per_minute=5.0, send_seed=False, price_basis="list"
    )

    assert plan.per_minute == 5.0
    assert plan.send_seed is False
    assert plan.price_basis == "list"


def test_the_price_basis_of_the_plan_reaches_the_manifest(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",), price_basis="list")

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    manifest = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["price_basis"] == "list"


def test_the_manifest_names_the_version_of_the_suite_that_measured_it(tmp_path):
    """The prompt belongs to the version, so a stale number here misattributes a release."""
    plan = build_plan(tmp_path, models=("model-a-small",))

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    manifest = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["suite_version"] == mollm_bench.__version__


def test_a_free_tier_daily_quota_is_compared_against_the_plan(tmp_path, capsys):
    """The dry run must say when a daily cap makes the plan take days."""
    plan = build_plan(tmp_path, models=("model-a-small",), daily_quota=20)

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=False)

    output = capsys.readouterr().out
    assert "day" in output.lower()


def test_a_finished_collection_reports_what_each_scenario_does_to_it(tmp_path, capsys):
    """The check is automatic: a release that constrains nothing says so when it is collected."""
    plan = build_plan(tmp_path, models=("model-a-small",))

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    output = capsys.readouterr().out
    for name in ("realtime", "batch", "low_budget"):
        assert f"scenario {name}" in output
    assert "feasible" in output


def test_a_dry_run_reports_no_scenario_because_nothing_was_measured(tmp_path, capsys):
    plan = build_plan(tmp_path, models=("model-a-small",))

    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=False)

    assert "scenario" not in capsys.readouterr().out


def test_a_degenerate_scenario_is_warned_about_and_does_not_stop_the_collection(tmp_path, capsys):
    """A pilot of four points may well constrain nothing. That is a warning, not a failure."""
    plan = build_plan(tmp_path, models=("model-a-small",))

    summary = run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    assert summary.configurations_collected > 0
    assert "warning" in capsys.readouterr().out


def test_a_collection_that_wrote_nothing_is_not_reported_on(tmp_path, capsys):
    """A scenario report over an empty release would be a sentence about nothing."""
    plan = build_plan(tmp_path, models=("model-a-small",), budget_usd=0.001)

    class Expensive:
        def generate(self, prompt, temperature, seed):
            raise BudgetExhausted("limit reached")

    run_collection(plan, generator_for=lambda model: Expensive(), confirmed=True)

    assert "scenario" not in capsys.readouterr().out


def test_a_collection_measures_the_models_it_was_given_not_a_placeholder_set(tmp_path):
    """The provider's model names are the search space's model domain, declared per release."""
    plan = build_plan(
        tmp_path,
        models=("gemini-x-flash",),
        prices={"gemini-x-flash": (0.0001, 0.0004)},
    )

    summary = run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    manifest = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))
    assert summary.configurations_collected > 0
    assert manifest["models"] == ["gemini-x-flash"]


def test_a_release_is_reloaded_with_the_space_of_the_models_it_declares(tmp_path):
    from mollm_bench.release import load_repetitions, read_manifest, space_of

    plan = build_plan(
        tmp_path,
        models=("gemini-x-flash",),
        prices={"gemini-x-flash": (0.0001, 0.0004)},
    )
    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    space = space_of(read_manifest(plan.release))

    assert len(load_repetitions(plan.release, space)) > 0


def test_an_unavailable_provider_stops_the_collection_and_keeps_what_was_paid_for(
    tmp_path, monkeypatch
):
    """503 ended the first real contact. The collection stops; it does not record an outage.

    Carrying on would write every remaining configuration as a model that answers nothing, and
    the records already written stay valid because the collection resumes.
    """
    import time as _time

    from mollm_bench.providers import Overloaded

    monkeypatch.setattr(_time, "sleep", lambda seconds: None)

    class RefusesAfterAWhile:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            if self.calls > 8:
                raise Overloaded("provider answered 503: the model is under high demand")
            return Attempt(output="Answer: Arthur's Magazine", cost_usd=0.001, latency_s=0.1)

    plan = build_plan(tmp_path, models=("model-a-small",))
    lines = []

    summary = run_collection(
        plan,
        generator_for=lambda model: RefusesAfterAWhile(),
        confirmed=True,
        printer=lines.append,
    )

    assert summary.stopped_by_provider
    assert not summary.stopped_by_budget, "the money was never the reason"
    assert summary.configurations_collected == 1, "the first finished before the refusal"
    assert any("503" in line for line in lines)


def test_a_refused_credential_stops_the_collection_before_the_first_record(tmp_path, monkeypatch):
    """A key swapped mid-run, or revoked, must not fill the release with failed models.

    Nothing is collected and the line names the variable to fix, which is the whole of what the
    operator can do about it.
    """
    import time as _time

    from mollm_bench.providers import CredentialRejected

    monkeypatch.setattr(_time, "sleep", lambda seconds: None)

    class Refuses:
        def generate(self, prompt, temperature, seed):
            raise CredentialRejected(
                "provider answered 401: the credential was refused; check GEMINI_API_KEY"
            )

    plan = build_plan(tmp_path, models=("model-a-small",))
    lines = []

    summary = run_collection(
        plan, generator_for=lambda model: Refuses(), confirmed=True, printer=lines.append
    )

    assert summary.stopped_by_provider
    assert summary.configurations_collected == 0
    assert any("401" in line and "GEMINI_API_KEY" in line for line in lines)


def test_the_patience_of_the_collection_comes_from_the_command_line():
    """A model that thinks for a minute needs a ceiling above a minute, and the operator sets it."""
    from mollm_bench.cli import _parser, plan_from
    from mollm_bench.providers import DEFAULT_TIMEOUT_S

    base = [
        "--dataset",
        "d.json",
        "--release",
        "r",
        "--models",
        "m",
        "--price",
        "m=0.0,0.0",
        "--budget",
        "1.0",
    ]

    assert plan_from(_parser().parse_args(base)).timeout_s == DEFAULT_TIMEOUT_S
    assert plan_from(_parser().parse_args([*base, "--timeout", "300"])).timeout_s == 300.0


def test_the_generator_the_command_builds_carries_the_patience_of_the_plan(tmp_path):
    """Nothing is measured by a ceiling the plan did not choose."""
    from mollm_bench.cli import generator_from

    plan = build_plan(tmp_path, models=("model-a-small",), timeout_s=300.0)

    generator = generator_from(plan, "model-a-small")

    assert generator.timeout == 300.0
    assert generator.model == "model-a-small"


def test_the_limit_of_the_reply_goes_from_the_command_line_to_the_generator():
    from mollm_bench.cli import _parser, generator_from, plan_from
    from mollm_bench.providers import DEFAULT_MAX_OUTPUT_TOKENS

    base = ["--dataset", "d.json", "--release", "r", "--models", "m"]
    base += ["--price", "m=0.0,0.0", "--budget", "1.0"]

    for extra, limit in (
        ([], DEFAULT_MAX_OUTPUT_TOKENS),
        (["--max-output-tokens", "4096"], 4096),
    ):
        plan = plan_from(_parser().parse_args([*base, *extra]))
        assert generator_from(plan, "m").max_output_tokens == limit


def test_the_manifest_records_the_limit_of_the_reply(tmp_path):
    plan = collected_release(tmp_path, max_output_tokens=2048)

    stored = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))

    assert stored["max_output_tokens"] == 2048


def collected_release(tmp_path, **overrides):
    """A release with every configuration of a one-model plan already measured."""
    plan = build_plan(tmp_path, models=("model-a-small",), **overrides)
    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)
    return plan


@pytest.mark.parametrize(
    ("changed", "names"),
    [
        ({"suite_version": "9.9.9"}, "suite_version"),
        ({"metric": "f1"}, "task"),
        ({"seeds": (1, 2, 3)}, "seeds"),
        ({"repetitions": 5}, "repetitions"),
        ({"items": 3}, "item_ids"),
        ({"item_seed": 3}, "item_ids"),
        ({"prices": {"model-a-small": (0.0010, 0.0015)}}, "prices_usd"),
        ({"prices": {"model-a-small": (0.0005, 0.0030)}}, "output_prices_usd"),
        ({"price_basis": "list"}, "price_basis"),
        ({"max_output_tokens": 2048}, "max_output_tokens"),
        ({"models": ("model-a-small", "model-a-medium")}, "models"),
    ],
)
def test_a_release_measured_under_other_conditions_is_not_resumed(tmp_path, changed, names):
    """Appending would put two experiments in one file, and nothing later could tell them apart."""
    plan = collected_release(tmp_path)
    before = {path.name: path.read_bytes() for path in plan.release.iterdir()}
    provider = AlwaysAnswers()

    with pytest.raises(IncompatibleRelease, match=rf"\b{names}\b"):
        run_collection(
            replace(plan, **changed), generator_for=lambda model: provider, confirmed=True
        )

    assert provider.calls == 0, "refused before anything is paid for"
    assert {path.name: path.read_bytes() for path in plan.release.iterdir()} == before


def test_what_does_not_change_the_measurement_does_not_block_the_resume(tmp_path):
    plan = collected_release(tmp_path)

    summary = run_collection(
        replace(plan, notes="second day", budget_usd=1.0, seeds=(2, 1), per_minute=600.0),
        generator_for=lambda model: AlwaysAnswers(),
        confirmed=True,
    )

    assert summary.configurations_skipped == 4


def test_the_order_of_the_models_does_not_block_the_resume(tmp_path):
    plan = build_plan(tmp_path)
    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    summary = run_collection(
        replace(plan, models=tuple(reversed(plan.models))),
        generator_for=lambda model: AlwaysAnswers(),
        confirmed=True,
    )

    assert summary.configurations_skipped == 8


def test_an_older_release_is_not_resumed_with_seeds_of_its_own(tmp_path):
    """Its repetitions share their seeds, and the new ones would not."""
    plan = collected_release(tmp_path)
    path = plan.release / "manifest.json"
    stored = dict(json.loads(path.read_text(encoding="utf-8")), schema_version=5)
    del stored["seed_step"]
    path.write_text(json.dumps(stored), encoding="utf-8")
    provider = AlwaysAnswers()

    with pytest.raises(IncompatibleRelease, match="seed_step"):
        run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert provider.calls == 0


def test_a_release_resumes_and_says_what_it_could_not_check(tmp_path):
    """Whoever wrote it left out which items it measured: a difference there is only announced."""
    plan = collected_release(tmp_path)
    path = plan.release / "manifest.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    del stored["item_ids"], stored["output_prices_usd"]
    path.write_text(json.dumps(stored), encoding="utf-8")
    said = []

    summary = run_collection(
        plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True, printer=said.append
    )

    assert summary.configurations_skipped == 4
    warning = next(line for line in said if line.startswith("warning:"))
    assert "item_ids" in warning and "output_prices_usd" in warning


def test_records_without_a_manifest_are_not_adopted(tmp_path):
    """A manifest written now would claim to describe numbers nobody knows the origin of."""
    plan = collected_release(tmp_path)
    (plan.release / "manifest.json").unlink()

    with pytest.raises(IncompatibleRelease, match="manifest"):
        run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    assert not (plan.release / "manifest.json").exists()


def test_a_release_without_a_single_record_takes_the_new_conditions(tmp_path):
    """Stopped before the first record, there is nothing to mix with."""

    class Refuses:
        def generate(self, prompt, temperature, seed):
            raise BudgetExhausted("nothing left")

    plan = build_plan(tmp_path, models=("model-a-small",))
    run_collection(plan, generator_for=lambda model: Refuses(), confirmed=True)

    run_collection(
        replace(plan, metric="f1"), generator_for=lambda model: AlwaysAnswers(), confirmed=True
    )

    manifest = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["task"] == "hotpotqa-distractor-f1"


def test_the_command_reports_the_refusal_instead_of_a_traceback(tmp_path, capsys):
    plan = collected_release(tmp_path)
    arguments = ["--dataset", str(plan.dataset), "--release", str(plan.release), "--yes"]
    arguments += ["--models", "model-a-small", "--price", "model-a-small=0.0005,0.0015"]
    arguments += ["--items", "2", "--seeds", "1", "2", "--repetitions", "2", "--budget", "1"]

    code = main([*arguments, "--metric", "f1"], generator_for=lambda model: AlwaysAnswers())

    assert code == 2
    assert "task" in capsys.readouterr().err


# --- the price of a model that runs on one's own machine -----------------------------------------


@pytest.mark.parametrize(
    ("billions", "per_million"),
    [(0.5, 0.10), (3.99, 0.10), (4.0, 0.20), (8.0, 0.20), (16.0, 0.20), (16.1, 0.90)],
)
def test_the_price_of_a_model_follows_the_published_tier_of_its_size(billions, per_million):
    """A thousand runs of 900 tokens in and 100 out are a million tokens: the tier itself."""
    price = Pricing.for_size(billions)

    assert 1000 * price.cost(900, 100) == pytest.approx(per_million, rel=1e-12)


@pytest.mark.parametrize("billions", [0.0, -3.0, float("nan"), float("inf")])
def test_a_size_that_is_not_a_size_is_refused(billions):
    with pytest.raises(ValueError, match="parameters"):
        Pricing.for_size(billions)


def local_arguments(*extra):
    base = ["--dataset", "d.json", "--release", "r", "--models", "small:3b", "large:8b"]
    return [*base, "--budget", "1.0", *extra]


def test_the_command_prices_a_local_model_by_its_size():
    sizes = ("--model-size", "small:3b=3.09", "--model-size", "large:8b=8.03")

    plan = plan_from(_parser().parse_args(local_arguments(*sizes)))

    assert plan.price_basis == "size"
    assert plan.prices["small:3b"] == pytest.approx((0.0001, 0.0001))
    assert plan.prices["large:8b"] == pytest.approx((0.0002, 0.0002))


@pytest.mark.parametrize(
    "extra", [("--price", "large:8b=0.001,0.001"), ("--price-basis", "billed")]
)
def test_a_price_by_size_is_not_mixed_with_another_kind(extra):
    """The table would add dollars charged to dollars computed, and say only one of them."""
    with pytest.raises(ValueError, match="--model-size"):
        plan_from(_parser().parse_args(local_arguments("--model-size", "small:3b=3.09", *extra)))


def test_a_price_without_a_size_keeps_its_basis():
    prices = ("--price", "small:3b=0.001,0.002", "--price", "large:8b=0.001,0.002")

    assert plan_from(_parser().parse_args(local_arguments(*prices))).price_basis == "billed"
    listed = plan_from(_parser().parse_args(local_arguments(*prices, "--price-basis", "list")))
    assert listed.price_basis == "list"


def test_the_manifest_says_that_the_price_came_from_the_size(tmp_path):
    plan = collected_release(tmp_path, price_basis="size")

    stored = json.loads((plan.release / "manifest.json").read_text(encoding="utf-8"))

    assert stored["price_basis"] == "size"


def test_a_model_that_costs_nothing_is_announced_before_the_collection(tmp_path, capsys):
    """Zero is a price nobody can trade against: the cost objective would say nothing."""
    free = build_plan(tmp_path, prices={"model-a-small": (0.0, 0.0), "model-a-medium": (0.1, 0.1)})

    run_collection(free, generator_for=lambda model: AlwaysAnswers(), confirmed=False)
    warned = capsys.readouterr().out
    run_collection(
        build_plan(tmp_path), generator_for=lambda model: AlwaysAnswers(), confirmed=False
    )

    assert "warning: model-a-small costs nothing" in warned
    assert "costs nothing" not in capsys.readouterr().out


class RemembersSeeds:
    """Answers always, and keeps the seed and the temperature of every call."""

    def __init__(self, stop_after=None):
        self.seeds = []
        self._stop_after = stop_after

    def generate(self, prompt, temperature, seed):
        if self._stop_after is not None and len(self.seeds) >= self._stop_after:
            raise BudgetExhausted("enough")
        self.seeds.append(seed)
        return Attempt(output="Answer: Arthur's Magazine", cost_usd=0.001, latency_s=0.1)


def sampled(**overrides):
    point = dict(pilot_configurations(("model-a-small",))[0], temperature=0.7, samples=5)
    return dict(point, **overrides)


def test_every_repetition_asks_with_seeds_of_its_own(tmp_path):
    """With shared seeds, a repetition is the same draw again, and shows no noise at all."""
    plan = build_plan(tmp_path, models=("model-a-small",), repetitions=3)
    provider = RemembersSeeds()

    run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    first = provider.seeds[:12]
    assert (
        first == [1, 1, 2, 2, 100_001, 100_001, 100_002, 100_002, 200_001, 200_001] + [200_002] * 2
    )


def test_a_resumed_repetition_asks_with_the_seeds_it_would_have_had(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",))
    run_collection(plan, generator_for=lambda model: RemembersSeeds(stop_after=5), confirmed=True)
    second = RemembersSeeds()

    run_collection(plan, generator_for=lambda model: second, confirmed=True)

    assert second.seeds[:4] == [100_001, 100_001, 100_002, 100_002]


def test_no_two_samples_of_a_configuration_share_a_seed(tmp_path):
    plan = build_plan(
        tmp_path, models=("model-a-small",), items=1, repetitions=3, configurations=(sampled(),)
    )
    provider = RemembersSeeds()

    run_collection(plan, generator_for=lambda model: provider, confirmed=True)

    assert len(provider.seeds) == 3 * 2 * 5
    assert len(set(provider.seeds)) == len(provider.seeds)


@pytest.mark.parametrize("seeds", [(1, 1), (1, 1001), (-1, 2)])
def test_seeds_that_would_meet_are_refused(tmp_path, seeds):
    """Sample n adds 1000n to the seed, so 1 and 1001 would be the same draw."""
    provider = RemembersSeeds()

    with pytest.raises(ValueError, match="seeds"):
        run_collection(
            build_plan(tmp_path, seeds=seeds), generator_for=lambda model: provider, confirmed=True
        )

    assert provider.seeds == []


def test_the_configurations_given_are_the_ones_collected(tmp_path):
    given = (sampled(), sampled(retriever="bm25", samples=3))
    plan = build_plan(tmp_path, models=("model-a-small",), configurations=given)

    summary = run_collection(plan, generator_for=lambda model: RemembersSeeds(), confirmed=True)

    text = (plan.release / "records.jsonl").read_text(encoding="utf-8")
    assert summary.configurations_collected == 2
    assert [json.loads(line)["config"] for line in text.splitlines()] == list(given)


def test_the_estimate_counts_every_sample(tmp_path):
    """Five samples are five replies, and a bill that ignores them is wrong by a factor of five."""
    said = []
    one = build_plan(tmp_path, configurations=(sampled(samples=1),), models=("model-a-small",))
    five = replace(one, configurations=(sampled(samples=5),), daily_quota=20)

    cheap = run_collection(one, generator_for=None, confirmed=False, printer=said.append)
    dear = run_collection(five, generator_for=None, confirmed=False, printer=said.append)

    assert dear.attempts_planned == cheap.attempts_planned == 8
    assert dear.estimated_usd == pytest.approx(5 * cheap.estimated_usd)
    assert any("at least 40 replies" in line for line in said)
    assert any("needs 2 day(s)" in line for line in said), "40 replies at 20 a day"


def test_progress_tells_two_sampled_configurations_apart(tmp_path):
    said = []
    plan = build_plan(
        tmp_path, models=("model-a-small",), configurations=(sampled(), sampled(samples=3))
    )

    run_collection(
        plan, generator_for=lambda model: RemembersSeeds(), confirmed=True, printer=said.append
    )

    collected = [line for line in said if line.startswith("collected model")]
    assert len(set(collected)) == 2
    assert "temperature=0.7" in collected[0] and "samples=5" in collected[0]


def test_the_command_reads_the_configurations_from_a_file(tmp_path, capsys):
    plan = build_plan(tmp_path)
    path = tmp_path / "points.json"
    path.write_text(json.dumps([sampled()]), encoding="utf-8")

    code = main(
        ["--dataset", str(plan.dataset), "--release", str(plan.release), "--budget", "1"]
        + ["--models", "model-a-small", "--price", "model-a-small=0.0005,0.0015"]
        + ["--configurations", str(path), "--items", "2"]
    )

    assert code == 0
    assert "1 configurations, 12 attempts" in capsys.readouterr().out


def test_samples_at_temperature_zero_are_one_reply_in_the_estimate(tmp_path):
    """Nothing is drawn there, so the pipeline asks once whatever ``samples`` says."""
    said = []
    plan = build_plan(
        tmp_path, models=("model-a-small",), configurations=(sampled(temperature=0.0),)
    )

    run_collection(plan, generator_for=None, confirmed=False, printer=said.append)

    assert any("at least 8 replies" in line for line in said)


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"task": "other"}, "unknown task"),
        ({"task": "mbpp"}, "needs --examples"),
        ({"task": "finqa", "excluded": ("11",)}, "belong to mbpp"),
        ({"context_length": 1024}, "no room for a prompt"),
    ],
)
def test_a_plan_whose_task_cannot_be_built_is_refused_even_in_a_dry_run(tmp_path, changes, reason):
    plan = build_plan(tmp_path, **changes)

    with pytest.raises(ValueError, match=reason):
        run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=False)


def test_finqa_is_collected_with_its_own_wording_and_score(tmp_path):
    from tests.test_finqa import record

    class Calculates(AlwaysAnswers):
        def generate(self, prompt, temperature, seed):
            assert "only one number" in prompt
            return Attempt(output="Answer: 25.0%", cost_usd=0.001, latency_s=0.1)

    dataset = tmp_path / "dev.json"
    dataset.write_text(json.dumps([record(n) for n in range(3)]), encoding="utf-8")
    plan = build_plan(tmp_path, task="finqa", models=("model-a-small",))
    plan = replace(plan, dataset=dataset)

    run_collection(plan, generator_for=lambda model: Calculates(), confirmed=True)

    found = load_repetitions(plan.release, search_space(plan.models))
    assert {m.error for repetitions in found for m in repetitions} == {0.0}


def test_the_context_is_recorded_and_binds_the_resume(tmp_path):
    plan = build_plan(tmp_path, models=("model-a-small",), context_length=8192)
    run_collection(plan, generator_for=lambda model: AlwaysAnswers(), confirmed=True)

    with pytest.raises(IncompatibleRelease, match="context_length was 8192, now 4096"):
        run_collection(
            replace(plan, context_length=4096),
            generator_for=lambda model: AlwaysAnswers(),
            confirmed=True,
        )


def test_the_command_line_describes_an_mbpp_collection():
    words = "--dataset q.json --release r --models m --price m=1,1 --budget 0 --task mbpp"
    words += " --examples e.jsonl --part validation --exclude 511 512 --context-length 8192"

    plan = plan_from(_parser().parse_args(words.split()))

    assert (plan.task, plan.part, plan.excluded) == ("mbpp", "validation", ("511", "512"))
    assert plan.examples.name == "e.jsonl" and plan.context_length == 8192
