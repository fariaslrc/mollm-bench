"""Talking to a provider, under a budget, with retries.

Three small pieces that compose, each testable on its own:

- :class:`HTTPGenerator` speaks the chat-completions shape most providers accept, over the standard
  library, so the suite keeps no runtime dependency.
- :class:`BudgetCap` stops the collection when spending reaches a ceiling.
- :class:`Retrying` absorbs the hiccups a long collection will certainly meet.

The credential is read from an environment variable at call time and never stored on the instance,
never logged and never put in a representation. The repository holds no key, and the harness never
asks for one: whoever runs the collection exports it themselves.

The reasoning is in ``docs/adr/0007-gerador-teto-de-gasto-e-repeticao.md``.
"""

from __future__ import annotations

import http.client
import json
import math
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from mollm_bench.task import Attempt, ProviderCall

DEFAULT_TIMEOUT_S = 180.0
"""How long to wait for a reply, in seconds.

The ensaio measured single calls at 27 s, 34 s, 50 s, 70 s and 95 s against a free tier: a
reasoning model spends most of its time before the first token. A ceiling below those numbers
does not measure the model, it measures our patience.
"""

DEFAULT_MAX_OUTPUT_TOKENS = 1024
"""How long a reply may be, in tokens.

A model can fall into repeating itself and never stop. In experiment T04 every such reply was
already repeating before 470 pieces, and all normal replies but one of 640 had at most 520. A
provider that counts hidden reasoning inside this limit needs a higher one. See
``docs/adr/0032-limite-de-tokens-por-resposta.md``.
"""


class ProviderError(RuntimeError):
    """A call that failed in a way a retry might fix, or a reply that cannot be read.

    ``waits_on_the_clock`` says which wait a retry uses: the provider's clock (a fixed, long
    wait) or ours (a doubling wait from one second). ``retry_is_pointless`` says there is no wait
    worth making at all, because nothing on the provider's side will change.
    """

    waits_on_the_clock = False
    retry_is_pointless = False


class ProviderUnavailable(ProviderError):
    """No reply came, for a reason that says nothing about the model.

    A quota window, a load spike and a ceiling of our own are all facts about the harness and the
    provider's state, not about the pipeline being measured. The distinction is load-bearing:
    recorded as a failed attempt, any of them would enter the release as failure rate (f4) and
    could push a configuration outside the availability constraint (g2), measuring an outage or
    our own impatience instead of a pipeline.
    """


class RateLimited(ProviderUnavailable):
    """The provider refused for quota, not for content.

    Worth waiting out, and worth waiting longer than an ordinary hiccup: a free tier answers a
    429 on a clock, not on a retry.
    """

    waits_on_the_clock = True


class Overloaded(ProviderUnavailable):
    """The provider refused because the model is under demand (HTTP 503).

    Seen on the first real contact of the suite, against a free tier: "This model is currently
    experiencing high demand." Nothing about the configuration caused it, and nothing about the
    configuration fixes it.
    """

    waits_on_the_clock = True


class Timedout(ProviderUnavailable):
    """We stopped waiting before the reply came.

    Not the provider's clock: waiting thirty seconds before trying again buys nothing. And not a
    failure of the model either, which may have been about to answer. A timeout that survives
    every attempt says the ceiling is too low for this model, and the operator raises it with
    ``--timeout``.
    """


class Disconnected(ProviderUnavailable):
    """The connection never opened, or dropped before the whole reply came.

    A server that restarts or a network that fails says nothing about the model. The wait is the
    long one, because neither comes back in a second. See
    ``docs/adr/0034-conexao-derrubada-nao-e-falha-do-modelo.md``.
    """

    waits_on_the_clock = True


class CredentialRejected(ProviderUnavailable):
    """The provider refused the credential itself: HTTP 401 or 403.

    A key that is wrong, revoked, restricted to another project or whose API is not enabled says
    nothing about the pipeline being measured. Left in the generic path it was retried three
    times and then written into the release as a model that answers nothing, which is the same
    defect ADR 0017 fixed for 503 and 429, in the same family of errors.

    Unlike the others, waiting does not help: a wrong key is wrong a minute later, and the only
    thing a retry buys is three calls of somebody's quota. See
    ``docs/adr/0022-credencial-recusada-nao-e-falha-do-modelo.md``.
    """

    retry_is_pointless = True


class MissingCredential(RuntimeError):
    """The environment variable holding the key is not set."""


class BudgetExhausted(RuntimeError):
    """The spending ceiling was reached.

    This is a stop signal for the whole collection, not a failed attempt: it must travel up
    untouched, which is why neither the retry wrapper nor the pipeline catches it.
    """


#: What Fireworks AI charges for an open model by its size, in USD per million tokens, input and
#: output alike. Read on 2026-12-24 at https://docs.fireworks.ai/serverless/pricing. Changing a
#: number here changes the cost objective: it needs a new version of the suite. The reasoning is in
#: docs/adr/0040-custo-do-modelo-local.md.
UNDER_4B_USD = 0.10
FROM_4B_TO_16B_USD = 0.20
OVER_16B_USD = 0.90


@dataclass(frozen=True)
class Pricing:
    """Prices in USD per thousand tokens, as published on the day of the collection."""

    input_per_1k: float
    output_per_1k: float

    def cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (
            prompt_tokens / 1000 * self.input_per_1k + completion_tokens / 1000 * self.output_per_1k
        )

    @classmethod
    def for_size(cls, billions: float) -> Pricing:
        """The price of a dense open model that runs locally, from its billions of parameters.

        Nothing is charged for it, and a cost of zero would erase an objective. This is what the
        same number of tokens would cost from a provider that prices by size.
        """
        if not (math.isfinite(billions) and billions > 0):
            raise ValueError(f"a model has a positive count of parameters, got {billions!r}")
        if billions < 4:
            per_million = UNDER_4B_USD
        elif billions <= 16:
            per_million = FROM_4B_TO_16B_USD
        else:
            per_million = OVER_16B_USD
        return cls(input_per_1k=per_million / 1000, output_per_1k=per_million / 1000)


def billable_tokens(usage: Mapping[str, Any]) -> tuple[int, int]:
    """What the provider will bill for a reply: (prompt tokens, output tokens).

    A reasoning model spends tokens thinking before it answers. Those tokens are billed at the
    output price and do not appear in ``completion_tokens``; the ensaio measured a reply with
    76 + 8 reported and 202 in the total, so two thirds of the bill were invisible. Pricing from
    the reported pair alone understates f2 on exactly the models the study most wants to compare.

    The rule, in order: an explicit count of reasoning tokens if the endpoint gives one, else
    what the total implies, else the reported pair. The reported pair is a floor, never a
    ceiling: a total smaller than its own parts says the provider is confused, not that the
    reply was cheaper.
    """
    prompt = int(usage["prompt_tokens"])
    completion = int(usage["completion_tokens"])

    details = usage.get("completion_tokens_details") or {}
    reasoning = details.get("reasoning_tokens")
    if reasoning is not None:
        return prompt, completion + int(reasoning)

    total = usage.get("total_tokens")
    if total is None:
        return prompt, completion
    return prompt, max(completion, int(total) - prompt)


def _urllib_transport(
    url: str, payload: Mapping[str, Any], headers: Mapping[str, str], timeout: float
) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise RateLimited("provider answered 429: quota or pace exceeded") from error
        if error.code == 503:
            raise Overloaded("provider answered 503: the model is under demand") from error
        if error.code in (401, 403):
            raise CredentialRejected(
                f"provider answered {error.code}: the credential was refused"
            ) from error
        raise ProviderError(f"provider answered {error.code}") from error
    except urllib.error.URLError as error:
        # A connect timeout arrives wrapped here; a read timeout does not, and used to escape the
        # hierarchy entirely. See docs/evidence/T04e-falhas-diagnostico.txt.
        if isinstance(error.reason, TimeoutError):
            raise Timedout(f"provider took longer than {timeout}s to answer") from error
        raise Disconnected(f"provider unreachable: {error.reason}") from error
    except TimeoutError as error:
        raise Timedout(f"provider took longer than {timeout}s to answer") from error
    except (OSError, http.client.HTTPException) as error:
        # After the request is sent, urllib lets a dropped connection through as it is.
        raise Disconnected(f"the connection dropped before the reply ended: {error!r}") from error
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError as error:
        raise ProviderError(f"reply is not readable JSON: {error}") from error


class HTTPGenerator:
    """A generator against a chat-completions endpoint."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key_env: str,
        pricing: Pricing,
        transport: Callable[..., dict] | None = None,
        timeout: float = DEFAULT_TIMEOUT_S,
        send_seed: bool = True,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        if max_output_tokens < 1:
            raise ValueError(f"max_output_tokens must be at least 1, got {max_output_tokens!r}")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key_env = api_key_env
        self.pricing = pricing
        self._transport = transport or _urllib_transport
        self.timeout = timeout
        self._send_seed = send_seed
        self.max_output_tokens = max_output_tokens

    def __repr__(self) -> str:
        """Names the variable that holds the credential, never its value."""
        return (
            f"HTTPGenerator(model={self.model!r}, base_url={self.base_url!r}, "
            f"api_key_env={self.api_key_env!r})"
        )

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        key = os.environ.get(self.api_key_env)
        if not key:
            raise MissingCredential(
                f"environment variable {self.api_key_env} is not set; export it before collecting"
            )

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": self.max_output_tokens,
        }
        if self._send_seed:
            # Not every endpoint accepts it, and one that rejects an unknown field would fail
            # every call. Leaving it out costs reproducibility of the provider's own sampling,
            # which the suite then records as noise rather than as a controlled variable.
            payload["seed"] = seed
        started = time.perf_counter()
        try:
            response = self._transport(
                f"{self.base_url}/chat/completions",
                payload,
                {"Authorization": f"Bearer {key}"},
                self.timeout,
            )
        except CredentialRejected as error:
            # The transport knows the status code; only the generator knows which variable holds
            # the key. An operator reading "401" at five in the morning needs the second half.
            raise CredentialRejected(f"{error}; check {self.api_key_env}") from error
        latency = time.perf_counter() - started

        try:
            choice = response["choices"][0]
            # Read first: a reply cut before its first visible word may carry no content at all.
            finish_reason = choice.get("finish_reason")
            cut = finish_reason == "length"
            content = None if cut else choice["message"]["content"]
            text = (choice.get("message") or {}).get("content")
        except (AttributeError, KeyError, IndexError, TypeError) as error:
            raise ProviderError(f"reply has no readable content: {error}") from error

        usage = response.get("usage")
        if not usage or "prompt_tokens" not in usage or "completion_tokens" not in usage:
            raise ProviderError(
                "reply carries no usage; pricing it at zero would understate the cost objective"
            )

        prompt_tokens, output_tokens = billable_tokens(usage)
        cost = self.pricing.cost(prompt_tokens, output_tokens)
        call = ProviderCall(
            text=text,
            finish_reason=finish_reason,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            latency_s=latency,
        )
        return Attempt(
            output=content,
            cost_usd=cost,
            latency_s=latency,
            # The model never finished: its own failure, already paid for, so nobody retries it.
            failed=cut,
            calls=(call,),
        )


class Ledger:
    """What a collection has spent so far, shared by every cap that consults it."""

    def __init__(self) -> None:
        self._spent = 0.0

    @property
    def spent(self) -> float:
        return self._spent

    def record(self, amount: float) -> None:
        self._spent += float(amount)


class BudgetCap:
    """Wraps a generator and refuses to go past a ceiling.

    The ceiling is checked *after* paying for the call that crossed it, because that money is
    already spent; what the cap prevents is the next one.

    Pass a shared :class:`Ledger` when a collection spans several models: one cap per model, each
    with its own ledger, would multiply the ceiling by the number of models.
    """

    def __init__(self, generator: Any, limit_usd: float, ledger: Ledger | None = None) -> None:
        if limit_usd <= 0:
            raise ValueError(f"the limit must be positive, got {limit_usd!r}")
        self._generator = generator
        self._limit = float(limit_usd)
        self._ledger = ledger if ledger is not None else Ledger()

    @property
    def spent(self) -> float:
        return self._ledger.spent

    @property
    def remaining(self) -> float:
        return max(0.0, self._limit - self._ledger.spent)

    def _stop_if_exhausted(self) -> None:
        if self._ledger.spent >= self._limit:
            raise BudgetExhausted(
                f"budget of USD {self._limit:.2f} reached; spent USD {self._ledger.spent:.4f}"
            )

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        self._stop_if_exhausted()
        attempt = self._generator.generate(prompt, temperature, seed)
        self._ledger.record(attempt.cost_usd)
        self._stop_if_exhausted()
        return attempt


class RateLimiter:
    """Keeps calls under a pace, by waiting instead of being refused.

    A free tier answers a 429 on a clock. Waiting before the call is cheaper than discovering the
    limit after it, and it keeps a long collection from turning every attempt into a failure.
    """

    def __init__(
        self,
        generator: Any,
        per_minute: float,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        if per_minute <= 0:
            raise ValueError(f"per_minute must be positive, got {per_minute!r}")
        self._generator = generator
        self._interval = 60.0 / float(per_minute)
        self._clock = clock
        # Resolved here, not at definition time, so a test can stand in for the clock.
        self._sleeper = time.sleep if sleeper is None else sleeper
        self._next_allowed: float | None = None

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        now = self._clock()
        if self._next_allowed is not None and now < self._next_allowed:
            self._sleeper(self._next_allowed - now)
        self._next_allowed = self._clock() + self._interval
        return self._generator.generate(prompt, temperature, seed)


class Retrying:
    """Retries transient provider errors with a doubling wait, then reports a failed attempt.

    A refusal to serve (:class:`ProviderUnavailable`: a quota window or a load spike) waits a
    fixed, longer time instead, because doubling from one second does not outlast either. And a
    refusal that survives every attempt is raised, not reported: it is the provider's state, and
    recording it as a failed attempt would charge the model for an outage.
    """

    def __init__(
        self,
        generator: Any,
        attempts: int = 3,
        base_wait_s: float = 1.0,
        rate_limit_wait_s: float = 30.0,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        if attempts < 1:
            raise ValueError(f"attempts must be at least 1, got {attempts}")
        self._generator = generator
        self._attempts = attempts
        self._base_wait = base_wait_s
        self._rate_limit_wait = rate_limit_wait_s
        # Resolved here, not at definition time, so a test can stand in for the clock.
        self._sleeper = time.sleep if sleeper is None else sleeper

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        cost = 0.0
        latency = 0.0
        for attempt_number in range(1, self._attempts + 1):
            try:
                return self._generator.generate(prompt, temperature, seed)
            # BudgetExhausted is deliberately not a ProviderError, so it passes through here
            # untouched. The hierarchy is what keeps a stop signal out of the retry path; the test
            # `test_an_exhausted_budget_is_never_retried` is what keeps the hierarchy honest.
            except ProviderError as error:
                if error.retry_is_pointless:
                    raise
                if attempt_number == self._attempts:
                    if isinstance(error, ProviderUnavailable):
                        raise
                    return Attempt(
                        output=None,
                        cost_usd=cost,
                        latency_s=latency,
                        failed=True,
                        calls=(ProviderCall(error=str(error)),),
                    )
                if error.waits_on_the_clock:
                    self._sleeper(self._rate_limit_wait)
                else:
                    self._sleeper(self._base_wait * 2 ** (attempt_number - 1))
        raise AssertionError("unreachable")
