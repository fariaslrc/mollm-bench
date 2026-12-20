"""Tests for the provider generator, the budget cap and the retry wrapper.

No network and no key: the transport is injected, and the credential is read from an environment
variable the test sets itself.
"""

import pytest

from mollm_bench.providers import (
    BudgetCap,
    BudgetExhausted,
    HTTPGenerator,
    MissingCredential,
    Pricing,
    ProviderError,
    Retrying,
)
from mollm_bench.task import Attempt

PRICING = Pricing(input_per_1k=0.003, output_per_1k=0.015)
KEY_VAR = "MOLLM_TEST_KEY"


def reply(content="Answer: Arthur's Magazine", prompt_tokens=1000, completion_tokens=200):
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
    }


class FakeTransport:
    """Records what would have gone over the wire and replays prepared responses."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.requests = []

    def __call__(self, url, payload, headers, timeout):
        self.requests.append({"url": url, "payload": payload, "headers": headers})
        response = self._responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


def build(transport, monkeypatch, **overrides):
    monkeypatch.setenv(KEY_VAR, "sk-not-a-real-key")
    settings = dict(
        base_url="https://provider.example/v1",
        model="model-a-small",
        api_key_env=KEY_VAR,
        pricing=PRICING,
        transport=transport,
    )
    settings.update(overrides)
    return HTTPGenerator(**settings)


def test_the_cost_comes_from_the_usage_the_provider_reported():
    assert PRICING.cost(prompt_tokens=1000, completion_tokens=200) == pytest.approx(0.006)


def test_a_generation_carries_the_text_and_the_priced_usage(monkeypatch):
    transport = FakeTransport([reply()])

    attempt = build(transport, monkeypatch).generate("the prompt", temperature=0.7, seed=5)

    assert attempt.output == "Answer: Arthur's Magazine"
    assert attempt.cost_usd == pytest.approx(0.006)
    assert attempt.latency_s >= 0
    assert not attempt.failed


def test_the_request_carries_the_model_the_temperature_and_the_seed(monkeypatch):
    transport = FakeTransport([reply()])

    build(transport, monkeypatch).generate("the prompt", temperature=0.3, seed=11)

    payload = transport.requests[0]["payload"]
    assert payload["model"] == "model-a-small"
    assert payload["temperature"] == pytest.approx(0.3)
    assert payload["seed"] == 11
    assert payload["messages"][0]["content"] == "the prompt"


def test_a_missing_credential_is_named_without_being_guessed(monkeypatch):
    monkeypatch.delenv(KEY_VAR, raising=False)
    generator = HTTPGenerator(
        base_url="https://provider.example/v1",
        model="m",
        api_key_env=KEY_VAR,
        pricing=PRICING,
        transport=FakeTransport([reply()]),
    )

    with pytest.raises(MissingCredential, match=KEY_VAR):
        generator.generate("the prompt", temperature=0.0, seed=1)


def test_the_credential_never_shows_up_in_the_representation(monkeypatch):
    generator = build(FakeTransport([reply()]), monkeypatch)

    assert "sk-not-a-real-key" not in repr(generator)
    assert KEY_VAR in repr(generator), "the variable is named, its value is not"


def test_a_malformed_response_is_a_provider_error_not_a_silent_empty_answer(monkeypatch):
    transport = FakeTransport([{"choices": []}])

    with pytest.raises(ProviderError):
        build(transport, monkeypatch).generate("the prompt", temperature=0.0, seed=1)


def test_a_response_without_usage_is_refused_rather_than_priced_at_zero(monkeypatch):
    """A free-looking call would quietly understate f2 for every configuration that hit it."""
    transport = FakeTransport([{"choices": [{"message": {"content": "hi"}}]}])

    with pytest.raises(ProviderError, match="usage"):
        build(transport, monkeypatch).generate("the prompt", temperature=0.0, seed=1)


def test_the_budget_cap_lets_spending_through_until_the_limit(monkeypatch):
    inner = build(FakeTransport([reply(), reply()]), monkeypatch)
    capped = BudgetCap(inner, limit_usd=0.02)

    capped.generate("one", temperature=0.0, seed=1)
    capped.generate("two", temperature=0.0, seed=2)

    assert capped.spent == pytest.approx(0.012)


def test_the_budget_cap_stops_the_collection_when_the_limit_is_reached(monkeypatch):
    inner = build(FakeTransport([reply(), reply()]), monkeypatch)
    capped = BudgetCap(inner, limit_usd=0.01)

    capped.generate("one", temperature=0.0, seed=1)

    with pytest.raises(BudgetExhausted, match="0.01"):
        capped.generate("two", temperature=0.0, seed=2)


def test_the_budget_cap_counts_what_was_already_spent_before_refusing(monkeypatch):
    inner = build(FakeTransport([reply()]), monkeypatch)
    capped = BudgetCap(inner, limit_usd=0.001)

    with pytest.raises(BudgetExhausted):
        capped.generate("one", temperature=0.0, seed=1)

    assert capped.spent == pytest.approx(0.006), "the call happened and was paid for"


class Flaky:
    """Fails transiently a fixed number of times, then succeeds."""

    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def generate(self, prompt, temperature, seed):
        self.calls += 1
        if self.calls <= self.failures:
            raise ProviderError("temporarily unavailable")
        return Attempt(output="Answer: ok", cost_usd=0.001, latency_s=0.1)


def test_a_transient_failure_is_retried_and_then_succeeds():
    flaky = Flaky(failures=2)
    sleeps = []

    attempt = Retrying(flaky, attempts=3, sleeper=sleeps.append).generate("p", 0.0, 1)

    assert attempt.output == "Answer: ok"
    assert flaky.calls == 3
    assert sleeps == [1.0, 2.0], "the wait doubles between attempts"


def test_retries_run_out_and_the_attempt_is_reported_as_failed():
    flaky = Flaky(failures=99)

    attempt = Retrying(flaky, attempts=2, sleeper=lambda _: None).generate("p", 0.0, 1)

    assert attempt.failed
    assert attempt.output is None
    assert flaky.calls == 2


def test_an_exhausted_budget_is_never_retried():
    """A stop signal is not a hiccup; retrying it would spend past the limit."""

    class Broke:
        calls = 0

        def generate(self, prompt, temperature, seed):
            Broke.calls += 1
            raise BudgetExhausted("limit reached")

    with pytest.raises(BudgetExhausted):
        Retrying(Broke(), attempts=3, sleeper=lambda _: None).generate("p", 0.0, 1)

    assert Broke.calls == 1


def test_one_ledger_holds_the_budget_across_several_models(monkeypatch):
    """A collection spans models; a per-model cap would multiply the ceiling by the model count."""
    from mollm_bench.providers import Ledger

    ledger = Ledger()
    first = BudgetCap(build(FakeTransport([reply()]), monkeypatch), limit_usd=0.02, ledger=ledger)
    second = BudgetCap(build(FakeTransport([reply()]), monkeypatch), limit_usd=0.02, ledger=ledger)

    first.generate("one", temperature=0.0, seed=1)
    second.generate("two", temperature=0.0, seed=1)

    assert ledger.spent == pytest.approx(0.012)
    assert first.spent == second.spent == pytest.approx(0.012)


def test_spending_on_one_model_closes_the_budget_for_the_others(monkeypatch):
    """Without the shared ledger the second cap would start from zero and spend the limit again."""
    from mollm_bench.providers import Ledger

    ledger = Ledger()
    first = BudgetCap(build(FakeTransport([reply()]), monkeypatch), limit_usd=0.01, ledger=ledger)
    second = BudgetCap(build(FakeTransport([reply()]), monkeypatch), limit_usd=0.01, ledger=ledger)

    first.generate("one", temperature=0.0, seed=1)

    with pytest.raises(BudgetExhausted):
        second.generate("two", temperature=0.0, seed=1)
