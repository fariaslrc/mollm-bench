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


def cut(message, prompt_tokens=100, completion_tokens=1024):
    return {
        "choices": [{"message": message, "finish_reason": "length"}],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
    }


def test_every_request_limits_the_length_of_the_reply(monkeypatch):
    transport = FakeTransport([reply(), reply()])

    build(transport, monkeypatch).generate("p", temperature=0.0, seed=1)
    build(transport, monkeypatch, max_output_tokens=300).generate("p", temperature=0.0, seed=1)

    assert [request["payload"].get("max_tokens") for request in transport.requests] == [1024, 300]


@pytest.mark.parametrize(
    "message",
    [
        {"content": "Answer: x\nAnswer: x\nAnswer: x"},
        {"content": None},
        {},  # a model that spent the whole limit thinking has no text to send
    ],
)
def test_a_reply_cut_by_the_limit_is_a_failed_attempt_that_was_paid_for(monkeypatch, message):
    """The model did not finish. It is its own failure, and trying again would only pay twice."""
    transport = FakeTransport([cut(message), reply()])

    attempt = Retrying(build(transport, monkeypatch), sleeper=lambda seconds: None).generate(
        "p", temperature=0.0, seed=1
    )

    assert attempt.failed
    assert attempt.output is None
    assert attempt.cost_usd == pytest.approx(PRICING.cost(100, 1024))
    assert len(transport.requests) == 1


def test_a_cut_reply_counts_against_the_budget(monkeypatch):
    capped = BudgetCap(build(FakeTransport([cut({"content": "x"})]), monkeypatch), limit_usd=1.0)

    capped.generate("p", temperature=0.0, seed=1)

    assert capped.spent == pytest.approx(PRICING.cost(100, 1024))


def test_a_limit_that_allows_no_reply_is_refused(monkeypatch):
    with pytest.raises(ValueError, match="max_output_tokens"):
        build(FakeTransport([]), monkeypatch, max_output_tokens=0)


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


def test_a_429_becomes_a_rate_limit_error_not_a_plain_failure(monkeypatch):
    """A quota refusal is worth waiting out; an ordinary error is not worth waiting as long."""
    from mollm_bench.providers import RateLimited

    transport = FakeTransport([RateLimited("429 from the provider")])

    with pytest.raises(RateLimited):
        build(transport, monkeypatch).generate("p", temperature=0.0, seed=1)


def test_a_rate_limit_waits_longer_than_an_ordinary_failure():
    from mollm_bench.providers import RateLimited

    class Limited:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            if self.calls == 1:
                raise RateLimited("slow down")
            return Attempt(output="Answer: ok", cost_usd=0.0, latency_s=0.1)

    sleeps = []
    Retrying(
        Limited(), attempts=2, base_wait_s=1.0, rate_limit_wait_s=30.0, sleeper=sleeps.append
    ).generate("p", 0.0, 1)

    assert sleeps == [30.0]


def test_the_seed_can_be_left_out_for_an_endpoint_that_rejects_it(monkeypatch):
    transport = FakeTransport([reply()])

    build(transport, monkeypatch, send_seed=False).generate("p", temperature=0.0, seed=9)

    assert "seed" not in transport.requests[0]["payload"]


def test_the_rate_limiter_spaces_calls_to_the_allowed_pace():
    from mollm_bench.providers import RateLimiter

    class Clock:
        now = 0.0

        def __call__(self):
            return Clock.now

    def sleeper(seconds):
        Clock.now += seconds

    inner = AlwaysCheap()
    limited = RateLimiter(inner, per_minute=5, clock=Clock(), sleeper=sleeper)

    for _ in range(3):
        limited.generate("p", 0.0, 1)

    assert inner.calls == 3
    assert Clock.now == pytest.approx(24.0), "two waits of twelve seconds at five per minute"


def test_the_rate_limiter_does_not_wait_before_the_first_call():
    from mollm_bench.providers import RateLimiter

    sleeps = []
    inner = AlwaysCheap()
    RateLimiter(inner, per_minute=5, clock=lambda: 0.0, sleeper=sleeps.append).generate("p", 0.0, 1)

    assert sleeps == []


def test_a_pace_of_zero_or_less_is_refused():
    from mollm_bench.providers import RateLimiter

    with pytest.raises(ValueError, match="per_minute"):
        RateLimiter(AlwaysCheap(), per_minute=0)


class AlwaysCheap:
    def __init__(self):
        self.calls = 0

    def generate(self, prompt, temperature, seed):
        self.calls += 1
        return Attempt(output="Answer: ok", cost_usd=0.0, latency_s=0.1)


def test_a_503_becomes_an_overload_error_not_a_plain_failure(monkeypatch):
    """The first real contact answered 503: the model was busy, not wrong.

    Left in the generic path, the refusal would be recorded as a failed attempt and would land
    in f4 and in g2 as if the model had failed to answer.
    """
    import urllib.error
    import urllib.request

    from mollm_bench.providers import Overloaded, _urllib_transport

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 503, "Service Unavailable", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", refuse)

    with pytest.raises(Overloaded):
        _urllib_transport("https://provider.example/v1/chat/completions", {}, {}, 10.0)


def test_an_overloaded_provider_waits_as_long_as_a_rate_limited_one():
    """Two seconds is nothing against a load spike; both refusals are about the provider's clock."""
    from mollm_bench.providers import Overloaded

    class Busy:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            if self.calls == 1:
                raise Overloaded("provider answered 503")
            return Attempt(output="Answer: ok", cost_usd=0.0, latency_s=0.1)

    sleeps = []
    Retrying(
        Busy(), attempts=2, base_wait_s=1.0, rate_limit_wait_s=30.0, sleeper=sleeps.append
    ).generate("p", 0.0, 1)

    assert sleeps == [30.0]


def test_a_refusal_that_outlives_the_retries_is_not_recorded_as_a_failed_model():
    """The provider's own state never becomes the model's failure rate.

    Returning a failed attempt here would inflate f4 and could push a configuration outside g2
    for something the model never did.
    """
    from mollm_bench.providers import Overloaded, RateLimited

    class Refuses:
        def __init__(self, error):
            self._error = error

        def generate(self, prompt, temperature, seed):
            raise self._error

    for error in (Overloaded("503"), RateLimited("429")):
        with pytest.raises(type(error)):
            Retrying(Refuses(error), attempts=2, sleeper=lambda _: None).generate("p", 0.0, 1)


def test_an_ordinary_provider_error_is_still_reported_as_a_failed_attempt():
    """A reply the suite cannot read is this attempt's failure, and the study records it."""

    class Broken:
        def generate(self, prompt, temperature, seed):
            raise ProviderError("reply has no readable content")

    attempt = Retrying(Broken(), attempts=2, sleeper=lambda _: None).generate("p", 0.0, 1)

    assert attempt.failed


def test_a_read_timeout_becomes_a_provider_error_not_a_bare_exception(monkeypatch):
    """The ensaio measured this: a read timeout escaped the hierarchy entirely.

    Outside ProviderError it is never retried, and the agent loop records it as a model that
    failed to answer, which is the client's patience wearing the model's failure rate.
    """
    import urllib.request

    from mollm_bench.providers import Timedout, _urllib_transport

    def too_slow(request, timeout):
        raise TimeoutError("The read operation timed out")

    monkeypatch.setattr(urllib.request, "urlopen", too_slow)

    with pytest.raises(Timedout):
        _urllib_transport("https://provider.example/v1/chat/completions", {}, {}, 10.0)


def test_a_timeout_waits_the_doubling_wait_not_the_clock_wait():
    """Nothing about a timeout is on the provider's clock: waiting thirty seconds buys nothing."""
    from mollm_bench.providers import Timedout

    class Slow:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            if self.calls == 1:
                raise Timedout("provider took longer than 60.0s to answer")
            return Attempt(output="Answer: ok", cost_usd=0.0, latency_s=0.1)

    sleeps = []
    Retrying(
        Slow(), attempts=2, base_wait_s=1.0, rate_limit_wait_s=30.0, sleeper=sleeps.append
    ).generate("p", 0.0, 1)

    assert sleeps == [1.0]


def test_a_timeout_that_outlives_the_retries_is_not_a_failed_model_either():
    """It says the ceiling is too low for this model, which is a fact about the harness."""
    from mollm_bench.providers import Timedout

    class Slow:
        def generate(self, prompt, temperature, seed):
            raise Timedout("provider took longer than 60.0s to answer")

    with pytest.raises(Timedout):
        Retrying(Slow(), attempts=2, sleeper=lambda _: None).generate("p", 0.0, 1)


@pytest.fixture
def raw_server():
    """A real socket that sends the bytes it is given and hangs up, counting the calls."""
    import socket
    import threading

    listener = socket.create_server(("127.0.0.1", 0))
    state = {"calls": 0, "sends": b"", "url": f"http://127.0.0.1:{listener.getsockname()[1]}"}

    def serve():
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            with connection:
                state["calls"] += 1
                received = b""
                while b"\r\n\r\n" not in received:
                    received += connection.recv(65536)
                headers, _, body = received.partition(b"\r\n\r\n")
                length = int(headers.lower().split(b"content-length:")[1].split(b"\r\n")[0])
                while len(body) < length:
                    body += connection.recv(65536)
                connection.sendall(state["sends"])

    threading.Thread(target=serve, daemon=True).start()
    yield state
    listener.close()


@pytest.mark.parametrize(
    "sends",
    [
        b"",
        b'HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n{"choices": [',
    ],
    ids=["before the reply", "in the middle of the reply"],
)
def test_a_dropped_connection_stops_the_collection_and_is_not_a_failed_model(
    raw_server, monkeypatch, sends
):
    """Seen while testing T05: one drop was written down as a model that answered nothing."""
    from mollm_bench.pipeline import PipelineRunner
    from mollm_bench.providers import Disconnected
    from mollm_bench.task import Item

    raw_server["sends"] = sends
    config = dict(prompt_variant="zero_shot", temperature=0.0, samples=1, retriever="none")
    item = Item(id="q", payload={"question": "Q?", "paragraphs": []}, reference="x")
    sleeps = []
    generator = build(None, monkeypatch, base_url=raw_server["url"], timeout=10.0)

    with pytest.raises(Disconnected):
        PipelineRunner(Retrying(generator, sleeper=sleeps.append)).run(
            {**config, "max_steps": 1}, item, seed=1
        )

    assert raw_server["calls"] == 3
    assert sleeps == [30.0, 30.0], "a server that restarts needs more than a second"


def test_a_server_that_cannot_be_reached_is_not_a_failed_model(monkeypatch):
    """Without a network, every attempt of the collection would become a failure."""
    import urllib.error
    import urllib.request

    from mollm_bench.providers import Disconnected, _urllib_transport

    def offline(request, timeout):
        raise urllib.error.URLError(ConnectionRefusedError("refused"))

    monkeypatch.setattr(urllib.request, "urlopen", offline)

    with pytest.raises(Disconnected, match="refused"):
        _urllib_transport("https://provider.example/v1/chat/completions", {}, {}, 10.0)


def test_a_whole_reply_that_is_not_json_is_tried_again_and_then_fails(raw_server, monkeypatch):
    """The provider did answer, and nobody can read it: that is the attempt's own failure."""
    raw_server["sends"] = b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\noops"
    generator = build(None, monkeypatch, base_url=raw_server["url"], timeout=10.0)

    attempt = Retrying(generator, attempts=2, sleeper=lambda _: None).generate("p", 0.0, 1)

    assert attempt.failed
    assert raw_server["calls"] == 2


def test_the_patience_is_above_the_latencies_the_ensaio_measured():
    """The ensaio saw 27s, 34s, 50s, 70s and 95s.

    A 60s ceiling measured the client, not the model.
    """
    from mollm_bench.providers import DEFAULT_TIMEOUT_S

    assert DEFAULT_TIMEOUT_S >= 120.0


def test_the_generator_waits_as_long_as_it_was_told(monkeypatch):
    seen = {}

    def transport(url, payload, headers, timeout):
        seen["timeout"] = timeout
        return reply()

    build(transport, monkeypatch, timeout=300.0).generate("p", temperature=0.0, seed=1)

    assert seen["timeout"] == 300.0


def test_the_tokens_a_reasoning_model_hides_are_still_paid_for():
    """Measured in the ensaio: 76 + 8 reported, 202 in the total. The 118 missing are reasoning.

    They are billed at the output price and are invisible in ``completion_tokens``. Priced from
    the reported pair alone, f2 understates the cost of every reasoning model, which is half of
    the trade-off the whole study is about.
    """
    from mollm_bench.providers import billable_tokens

    assert billable_tokens({"prompt_tokens": 76, "completion_tokens": 8, "total_tokens": 202}) == (
        76,
        126,
    )


def test_a_reply_with_nothing_hidden_is_priced_exactly_as_reported():
    from mollm_bench.providers import billable_tokens

    assert billable_tokens(
        {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200}
    ) == (1000, 200)


def test_an_explicit_count_of_reasoning_tokens_is_believed_over_the_total():
    """Some endpoints report the reasoning tokens; a number given beats a number derived."""
    from mollm_bench.providers import billable_tokens

    assert billable_tokens(
        {
            "prompt_tokens": 76,
            "completion_tokens": 8,
            "total_tokens": 84,
            "completion_tokens_details": {"reasoning_tokens": 118},
        }
    ) == (76, 126)


def test_a_total_that_cannot_be_trusted_never_lowers_the_bill():
    """A total below the parts is nonsense; the reported pair is the floor, never the ceiling."""
    from mollm_bench.providers import billable_tokens

    assert billable_tokens(
        {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 10}
    ) == (1000, 200)


def test_a_reply_without_a_total_is_priced_on_what_it_did_report():
    from mollm_bench.providers import billable_tokens

    assert billable_tokens({"prompt_tokens": 1000, "completion_tokens": 200}) == (1000, 200)


def test_the_generator_charges_for_the_hidden_tokens(monkeypatch):
    """The end of the chain: what the attempt costs is what the provider will bill."""
    transport = FakeTransport(
        [
            {
                "choices": [{"message": {"content": "Answer: ok"}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1500},
            }
        ]
    )

    attempt = build(transport, monkeypatch).generate("p", temperature=0.0, seed=1)

    # 1000 prompt tokens and 500 output tokens, of which 300 were never reported as completion.
    assert attempt.cost_usd == pytest.approx(0.003 + 0.0075)


@pytest.mark.parametrize("code", [401, 403])
def test_a_refused_credential_is_not_a_failed_model(monkeypatch, code):
    """A key that is wrong, revoked or restricted says nothing about the pipeline being measured.

    Left in the generic path, it would be retried three times and then written into the release
    as a model that answers nothing, inflating f4 and pushing configurations outside g2.
    """
    import urllib.error
    import urllib.request

    from mollm_bench.providers import CredentialRejected, _urllib_transport

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "Forbidden", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", refuse)

    with pytest.raises(CredentialRejected):
        _urllib_transport("https://provider.example/v1/chat/completions", {}, {}, 10.0)


def test_a_refused_credential_is_never_retried():
    """Waiting thirty seconds does not fix a wrong key; it only spends the quota of the next one."""
    from mollm_bench.providers import CredentialRejected

    class Refuses:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            raise CredentialRejected("provider answered 401")

    generator = Refuses()
    sleeps = []

    with pytest.raises(CredentialRejected):
        Retrying(generator, attempts=3, sleeper=sleeps.append).generate("p", 0.0, 1)

    assert generator.calls == 1
    assert sleeps == []


def test_a_load_spike_is_still_retried_while_a_refused_credential_is_not():
    """The guard: only a pointless retry is skipped, not every refusal to serve."""
    from mollm_bench.providers import Overloaded

    class Busy:
        def __init__(self):
            self.calls = 0

        def generate(self, prompt, temperature, seed):
            self.calls += 1
            if self.calls == 1:
                raise Overloaded("provider answered 503")
            return Attempt(output="Answer: ok", cost_usd=0.0, latency_s=0.1)

    generator = Busy()
    Retrying(generator, attempts=3, sleeper=lambda _: None).generate("p", 0.0, 1)

    assert generator.calls == 2


def test_the_refusal_names_the_variable_the_operator_has_to_fix(monkeypatch):
    """At five in the morning, "401" alone does not say which key to replace."""
    from mollm_bench.providers import CredentialRejected, HTTPGenerator, Pricing

    monkeypatch.setenv("SOME_PROVIDER_KEY", "not-a-real-key")

    def refuse(url, payload, headers, timeout):
        raise CredentialRejected("provider answered 401: the credential was refused")

    generator = HTTPGenerator(
        base_url="https://provider.example/v1",
        model="m",
        api_key_env="SOME_PROVIDER_KEY",
        pricing=Pricing(0.0, 0.0),
        transport=refuse,
    )

    with pytest.raises(CredentialRejected, match="SOME_PROVIDER_KEY"):
        generator.generate("p", 0.0, 1)
