"""What a task is, and how a configuration is executed against it.

The suite measures configurations on tasks. A task owns its items and its scoring rule; a runner
owns the execution, including whatever provider it talks to. Keeping the two apart is what lets the
whole collection harness be tested offline, without a network call or a cent spent, through
:class:`ScriptedRunner`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class Item:
    """One evaluation example. ``reference`` is whatever the task's own scorer needs."""

    id: str
    payload: Any
    reference: Any = None


@dataclass(frozen=True)
class ProviderCall:
    """One reply of a provider, as it came: an attempt makes one per step and per sample.

    ``text`` is the whole reply, kept even when it was cut and therefore answers nothing.
    ``error`` says why there is no reply. Token counts are the ones the cost was computed from.
    """

    text: str | None = None
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float = 0.0
    latency_s: float = 0.0
    error: str | None = None


@dataclass(frozen=True)
class Attempt:
    """One execution of one configuration on one item, under one seed.

    ``failed`` marks a refusal, a provider error or a timeout. A failed attempt still costs money
    and still took time, so it carries both, and it scores zero rather than being dropped: dropping
    failures would let an unreliable configuration look good by answering less often.
    """

    output: str | None
    cost_usd: float
    latency_s: float
    failed: bool = False
    #: What the provider answered, in order. Empty when the generator does not say.
    calls: tuple[ProviderCall, ...] = ()

    def __post_init__(self) -> None:
        if self.failed and self.output is not None:
            raise ValueError("an attempt that failed cannot carry an output")
        if self.cost_usd < 0 or self.latency_s < 0:
            raise ValueError("cost and latency must not be negative")


@runtime_checkable
class Task(Protocol):
    """A named set of items with a scoring rule into ``[0, 1]``, where 1 is a perfect answer."""

    name: str
    items: Sequence[Item]

    def score(self, item: Item, output: str) -> float: ...


@runtime_checkable
class Runner(Protocol):
    """Executes one configuration on one item. The only place a provider is ever called."""

    def run(self, config: Mapping[str, Any], item: Item, seed: int) -> Attempt: ...


class ScriptedRunner:
    """An offline runner that replays attempts keyed by ``(item id, seed)``.

    It refuses an unscripted call instead of inventing one, so a test that forgets a case fails
    loudly rather than measuring something nobody wrote down.
    """

    def __init__(self, script: Mapping[tuple[str, int], Attempt]) -> None:
        self._script = dict(script)

    def run(self, config: Mapping[str, Any], item: Item, seed: int) -> Attempt:
        try:
            return self._script[(item.id, seed)]
        except KeyError:
            raise KeyError(f"no scripted attempt for item {item.id!r} under seed {seed}") from None
