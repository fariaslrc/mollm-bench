"""Prompt assembly, answer extraction, voting and the agent loop.

This is where ``prompt_variant``, ``samples`` and ``max_steps`` stop being labels and become
behaviour. The only thing this module does not own is the provider call: it asks a
:class:`Generator` for text and knows nothing about who produces it, which is what keeps the whole
pipeline testable offline through :class:`ScriptedGenerator`.

Cost and latency accumulate across every generation of one attempt, including the ones that led
nowhere. An attempt that ran out of steps still spent money and still took time.

What is asked for, how a reply is read and when two answers are the same belong to the task, in a
:class:`Dialect`. The one here, :data:`QUESTIONS`, is the one of the first task, and its wording is
part of what that release measured.

A generator that *raises* is different from one that *reports* a failure. A reply that came back
marked as failed carries the usage the provider charged, and that cost is kept. An exception
carries no usage at all, so nothing is attributed to it: inventing a number there would put a
guess inside the cost objective.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from mollm_bench.hotpotqa import normalize_answer
from mollm_bench.providers import BudgetExhausted, ProviderUnavailable
from mollm_bench.retrieval import Chunk, retrieve
from mollm_bench.task import Attempt, Item, ProviderCall

#: Distance between the seeds of two samples of one attempt.
SAMPLE_SEED_STEP = 1000

PROMPT_VARIANTS = ("zero_shot", "few_shot_3", "cot", "cot_self_consistency")

_ANSWER_MARKER = re.compile(r"answer\s*:\s*(.+)", flags=re.IGNORECASE)
_SEARCH_MARKER = re.compile(r"search\s*:\s*(.+)", flags=re.IGNORECASE)

_ANSWER_LINE = (
    "a line of the form 'Answer: <your answer>', where the answer is only the name, "
    "date, number, short phrase, or yes or no that was asked for, never a full sentence."
)
#: The brevity belongs to the answer line, never to the reasoning before it: see ADR 0029.
_FORMAT = f"Reply with {_ANSWER_LINE}"
#: The reasoning gets a line of its own because a bare "think step by step" was ignored: ADR 0030.
_REASONED_FORMAT = (
    "First write a line that starts with 'Reasoning:' and works through the question step by "
    f"step, in two to four sentences. Then finish with {_ANSWER_LINE}"
)
_FROM_PASSAGES = "Answer the question using the passages above."
_FROM_MEMORY = "Answer the question from what you already know."
_OFFER_SEARCH = (
    "If a passage you still need is missing, reply instead with 'SEARCH: <what to look up>'."
)

#: Fixed, versioned examples. They are part of what a release measured, so they never vary by run.
FEW_SHOT_EXAMPLES: tuple[tuple[str, str], ...] = (
    ("Who wrote the novel Persuasion?", "Jane Austen"),
    ("In which year did the Berlin Wall fall?", "1989"),
    ("What is the capital of Australia?", "Canberra"),
)


@dataclass(frozen=True)
class Call:
    """One request handed to a generator. Recorded so a test can check what was asked."""

    prompt: str
    temperature: float
    seed: int


class Generator(Protocol):
    """The only thing in the suite that talks to a provider."""

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt: ...


class ScriptedGenerator:
    """Replays prepared replies in order; an exception in the script is raised when reached.

    Running out of script is an error rather than a silent empty reply, so a test that forgets a
    step fails loudly.
    """

    def __init__(
        self, replies: Sequence[Any], cost_usd: float = 0.0, latency_s: float = 0.0
    ) -> None:
        self._replies = list(replies)
        self._cost = cost_usd
        self._latency = latency_s
        self.calls: list[Call] = []

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        self.calls.append(Call(prompt=prompt, temperature=temperature, seed=seed))
        if not self._replies:
            raise AssertionError("the scripted generator ran out of replies")
        reply = self._replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, Attempt):
            return reply
        return Attempt(output=reply, cost_usd=self._cost, latency_s=self._latency)


def extract_answer(text: str) -> str | None:
    """The text after the last ``Answer:`` marker, or the last non-empty line as a fallback."""
    if not text or not text.strip():
        return None
    matches = _ANSWER_MARKER.findall(text)
    if matches:
        return matches[-1].strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else None


def search_request(text: str) -> str | None:
    """The query a reply asked for, when it asked for one instead of answering.

    A model may put the request behind the answer marker, as in ``Answer: SEARCH: ...``. That is
    still a request: read as an answer, it would be scored.
    """
    answers = _ANSWER_MARKER.findall(text or "")
    if answers:
        match = _SEARCH_MARKER.match(answers[-1].strip())
    else:
        match = _SEARCH_MARKER.search(text or "")
    return match.group(1).strip() if match else None


@dataclass(frozen=True)
class Dialect:
    """How one task is asked, how a reply to it is read, and when two answers are the same."""

    #: The instruction with something retrieved, or still to be retrieved, and without.
    from_passages: str = _FROM_PASSAGES
    from_memory: str = _FROM_MEMORY
    #: What a reply must look like, without and with reasoning before it.
    reply_format: str = _FORMAT
    reasoned_format: str = _REASONED_FORMAT
    offer_search: str = _OFFER_SEARCH
    passages_label: str = "Passages:"
    no_passages: str = "Passages: no passages were retrieved for this question."
    examples: tuple[tuple[str, str], ...] = FEW_SHOT_EXAMPLES
    read_answer: Callable[[str], str | None] = extract_answer
    read_search: Callable[[str], str | None] = search_request
    #: Two samples vote together when this gives the same value for both.
    vote_key: Callable[[str], Hashable] = normalize_answer


#: The dialect of the first task.
QUESTIONS = Dialect()


def build_prompt(
    question: str,
    passages: Sequence[Chunk],
    variant: str,
    can_search: bool = True,
    dialect: Dialect = QUESTIONS,
) -> str:
    """Assemble the prompt for one variant.

    ``cot`` and ``cot_self_consistency`` share the prompt on purpose: what separates them is the
    aggregation over samples, not the wording. Keeping them identical is what lets the study
    attribute any difference between the two to voting alone.

    ``can_search`` says whether a ``SEARCH:`` request would still be served: the retriever is on,
    a step is left to use what it finds, and the last search brought something new.
    """
    if variant not in PROMPT_VARIANTS:
        raise ValueError(
            f"unknown prompt variant {variant!r}; choose one of {list(PROMPT_VARIANTS)}"
        )

    blocks: list[str] = []
    if variant == "few_shot_3":
        for example_question, example_answer in dialect.examples:
            blocks.append(f"Question: {example_question}\nAnswer: {example_answer}")

    if passages:
        rendered = "\n".join(f"[{chunk.title}] {chunk.text}" for chunk in passages)
        blocks.append(f"{dialect.passages_label}\n{rendered}")
    else:
        blocks.append(dialect.no_passages)

    reasons = variant in ("cot", "cot_self_consistency")
    instruction = [
        dialect.from_passages if passages or can_search else dialect.from_memory,
        dialect.reasoned_format if reasons else dialect.reply_format,
    ]
    if can_search:
        instruction.append(dialect.offer_search)
    blocks.append(" ".join(instruction))
    blocks.append(f"Question: {question}")
    return "\n\n".join(blocks)


def sample_seed(seed: int, samples: int, sample: int) -> int:
    """The seed of one sample, counted from 0, of an attempt that takes ``samples`` of them.

    Rows of the table that differ only in how many samples they take must not share draws, or
    their noise would move together. Each count gets a stretch of its own: one sample asks with
    the seed itself, three with steps 3 to 5, five with steps 10 to 14.
    """
    return seed + (samples * (samples - 1) // 2 + sample) * SAMPLE_SEED_STEP


def majority_vote(answers: Sequence[str], key: Callable[[str], Hashable] = normalize_answer) -> str:
    """The most frequent answer, compared by ``key``, ties going to the first seen.

    Voting on raw strings would split ``The Arthur's Magazine`` from ``arthur's magazine`` and
    hand the election to a minority.
    """
    if not answers:
        raise ValueError("a vote needs at least one answer")
    counts = Counter(key(answer) for answer in answers)
    best = max(counts.values())
    for answer in answers:
        if counts[key(answer)] == best:
            return answer
    raise AssertionError("unreachable")


class PipelineRunner:
    """Runs one configuration on one item, from retrieval to a single answer."""

    def __init__(
        self, generator: Generator, embedder: Any = None, dialect: Dialect = QUESTIONS
    ) -> None:
        self._generator = generator
        self._embedder = embedder
        self._dialect = dialect

    def run(self, config: Mapping[str, Any], item: Item, seed: int) -> Attempt:
        temperature = float(config["temperature"])
        samples = int(config["samples"]) if temperature > 0 else 1

        answers: list[str] = []
        calls: list[ProviderCall] = []
        cost = 0.0
        latency = 0.0
        for sample in range(samples):
            outcome = self._one_pass(config, item, seed=sample_seed(seed, samples, sample))
            cost += outcome.cost_usd
            latency += outcome.latency_s
            calls.extend(outcome.calls)
            if outcome.output is not None:
                answers.append(outcome.output)

        answer = majority_vote(answers, self._dialect.vote_key) if answers else None
        return Attempt(
            output=answer,
            cost_usd=cost,
            latency_s=latency,
            failed=answer is None,
            calls=tuple(calls),
        )

    def _one_pass(self, config: Mapping[str, Any], item: Item, seed: int) -> Attempt:
        """One agent loop: retrieve, generate, follow a search request, up to ``max_steps``.

        A search that brings nothing new makes the next step the last one. The prompt would be the
        same, with the same seed, and would ask for the same search until the steps ran out.
        """
        question = item.payload["question"]
        paragraphs = item.payload["paragraphs"]
        # What to look for first, when the question carries more than that.
        query = item.payload.get("query", question)
        passages: list[Chunk] = []
        calls: list[ProviderCall] = []
        cost = 0.0
        latency = 0.0

        def ended(answer: str | None) -> Attempt:
            return Attempt(
                output=answer,
                cost_usd=cost,
                latency_s=latency,
                failed=answer is None,
                calls=tuple(calls),
            )

        steps = int(config["max_steps"])
        for step in range(steps):
            found = retrieve(
                paragraphs,
                query,
                retriever=config["retriever"],
                top_k=int(config["top_k"]) if config["retriever"] != "none" else 1,
                chunk_size=int(config["chunk_size"]) if config["retriever"] != "none" else 512,
                reranker=bool(config["reranker"]) if config["retriever"] != "none" else False,
                embedder=self._embedder,
            )
            new = [chunk for chunk in found if chunk not in passages]
            passages.extend(dict.fromkeys(new))
            offered = (
                config["retriever"] != "none" and step < steps - 1 and (step == 0 or bool(new))
            )

            prompt = build_prompt(
                question,
                tuple(passages),
                variant=config["prompt_variant"],
                can_search=offered,
                dialect=self._dialect,
            )
            try:
                reply = self._generator.generate(
                    prompt, temperature=float(config["temperature"]), seed=seed
                )
            except (AssertionError, BudgetExhausted, ProviderUnavailable):
                # None of the three is a provider failure. A broken harness swallowed here would
                # let a test pass for the wrong reason; a spending ceiling swallowed here would
                # let the collection keep calling the provider while every attempt silently
                # failed; a provider that refuses to serve would be written into the release as
                # a model that answers nothing.
                raise
            except Exception as error:
                # The name only: the message of an unforeseen error may hold anything.
                calls.append(ProviderCall(error=type(error).__name__))
                return ended(None)

            cost += reply.cost_usd
            latency += reply.latency_s
            calls.extend(reply.calls)
            if reply.failed or reply.output is None:
                return ended(None)

            follow_up = self._dialect.read_search(reply.output)
            if follow_up is None:
                return ended(self._dialect.read_answer(reply.output))
            if not offered:
                return ended(None)
            query = follow_up

        return ended(None)
