"""Tests for prompt assembly, answer extraction, voting and the agent loop.

Everything here runs against a scripted generator: no provider, no key, no cost.
"""

import hashlib

import pytest

from mollm_bench.collect import SEED_STEP
from mollm_bench.pipeline import (
    PROMPT_VARIANTS,
    Dialect,
    PipelineRunner,
    ScriptedGenerator,
    build_prompt,
    extract_answer,
    majority_vote,
)
from mollm_bench.retrieval import Chunk
from mollm_bench.task import Attempt, Item

QUESTION = "Which magazine was started first?"
PASSAGES = (Chunk(title="Arthur", text="Arthur's Magazine began in 1844."),)
ITEM = Item(
    id="q1",
    payload={
        "question": QUESTION,
        "paragraphs": (
            ("Arthur", ("Arthur's Magazine began in 1844.",)),
            ("Women", ("First for Women was started in 1989.",)),
        ),
    },
    reference="Arthur's Magazine",
)


def config(**overrides):
    base = {
        "model": "model-a-small",
        "prompt_variant": "zero_shot",
        "temperature": 0.7,
        "samples": 1,
        "retriever": "bm25",
        "top_k": 2,
        "chunk_size": 512,
        "reranker": 0,
        "max_steps": 1,
    }
    base.update(overrides)
    return base


def test_the_prompt_carries_the_question_and_the_retrieved_passages():
    prompt = build_prompt(QUESTION, PASSAGES, variant="zero_shot")

    assert QUESTION in prompt
    assert "Arthur's Magazine began in 1844." in prompt
    assert "Arthur" in prompt, "the title travels with the passage"


def test_a_prompt_without_passages_says_so_instead_of_leaving_a_hole():
    prompt = build_prompt(QUESTION, (), variant="zero_shot")

    assert QUESTION in prompt
    assert "no passages" in prompt.lower()


def test_the_few_shot_variant_adds_examples_and_the_others_do_not():
    few_shot = build_prompt(QUESTION, PASSAGES, variant="few_shot_3")
    zero_shot = build_prompt(QUESTION, PASSAGES, variant="zero_shot")

    assert few_shot.count("Question:") == 4, "three examples plus the real question"
    assert zero_shot.count("Question:") == 1


def test_the_chain_of_thought_variants_ask_for_reasoning():
    for variant in ("cot", "cot_self_consistency"):
        assert "step by step" in build_prompt(QUESTION, PASSAGES, variant=variant).lower()


def test_the_two_chain_of_thought_variants_share_the_same_prompt():
    """What separates them is the vote over samples, not the wording."""
    assert build_prompt(QUESTION, PASSAGES, variant="cot") == build_prompt(
        QUESTION, PASSAGES, variant="cot_self_consistency"
    )


def test_every_declared_variant_builds_a_prompt():
    for variant in PROMPT_VARIANTS:
        assert build_prompt(QUESTION, PASSAGES, variant=variant)


def test_an_unknown_variant_is_refused():
    with pytest.raises(ValueError, match="variant"):
        build_prompt(QUESTION, PASSAGES, variant="telepathy")


def test_the_answer_is_what_follows_the_last_marker():
    text = "Answer: a wrong first guess.\nActually, let me reconsider.\nAnswer: Arthur's Magazine"

    assert extract_answer(text) == "Arthur's Magazine"


def test_a_reply_without_the_marker_falls_back_to_its_last_line():
    assert extract_answer("some reasoning\nArthur's Magazine") == "Arthur's Magazine"


def test_an_empty_reply_has_no_answer():
    assert extract_answer("   ") is None


def test_the_vote_takes_the_answer_most_often_given():
    assert majority_vote(["a", "b", "a"]) == "a"


def test_the_vote_compares_answers_after_normalization():
    """Raw strings would split one answer in two and hand the election to a minority."""
    answers = ["other", "The Arthur's Magazine", "arthur's magazine"]

    assert majority_vote(answers) == "The Arthur's Magazine"


def test_a_tie_keeps_the_answer_that_came_first():
    assert majority_vote(["a", "b"]) == "a"


def test_voting_on_nothing_is_an_error():
    with pytest.raises(ValueError, match="answer"):
        majority_vote([])


def test_the_runner_returns_the_single_answer_of_a_single_sample():
    generator = ScriptedGenerator(["Answer: Arthur's Magazine"], cost_usd=0.002, latency_s=0.5)

    attempt = PipelineRunner(generator).run(config(), ITEM, seed=1)

    assert attempt.output == "Arthur's Magazine"
    assert attempt.cost_usd == pytest.approx(0.002)
    assert attempt.latency_s == pytest.approx(0.5)
    assert not attempt.failed


def test_self_consistency_votes_and_pays_for_every_sample():
    generator = ScriptedGenerator(
        ["Answer: wrong", "Answer: Arthur's Magazine", "Answer: Arthur's Magazine"],
        cost_usd=0.002,
        latency_s=0.5,
    )

    attempt = PipelineRunner(generator).run(
        config(prompt_variant="cot_self_consistency", samples=3), ITEM, seed=1
    )

    assert attempt.output == "Arthur's Magazine"
    assert attempt.cost_usd == pytest.approx(0.006), "three samples cost three times"
    assert attempt.latency_s == pytest.approx(1.5)


def test_samples_are_ignored_where_the_space_says_they_cannot_act():
    """At temperature zero the space deactivates `samples`; the runner must agree."""
    generator = ScriptedGenerator(["Answer: Arthur's Magazine"], cost_usd=0.002, latency_s=0.5)

    attempt = PipelineRunner(generator).run(
        config(temperature=0.0, samples=5, prompt_variant="cot"), ITEM, seed=1
    )

    assert attempt.cost_usd == pytest.approx(0.002), "one generation, not five"
    assert not attempt.failed


def test_the_agent_follows_a_search_directive_within_its_budget_of_steps():
    generator = ScriptedGenerator(
        ["SEARCH: First for Women", "Answer: Arthur's Magazine"], cost_usd=0.002, latency_s=0.5
    )

    attempt = PipelineRunner(generator).run(config(max_steps=2), ITEM, seed=1)

    assert attempt.output == "Arthur's Magazine"
    assert attempt.cost_usd == pytest.approx(0.004), "two steps, two generations"


def test_an_agent_that_runs_out_of_steps_fails_and_still_pays():
    generator = ScriptedGenerator(["SEARCH: anything"], cost_usd=0.002, latency_s=0.5)

    attempt = PipelineRunner(generator).run(config(max_steps=1), ITEM, seed=1)

    assert attempt.failed
    assert attempt.output is None
    assert attempt.cost_usd == pytest.approx(0.002), "a failure is not free"


def test_a_search_is_only_offered_where_a_search_can_be_served():
    """With the retriever off, a search request returns nothing and burns every step."""
    generator = ScriptedGenerator(["Answer: Arthur's Magazine"])

    PipelineRunner(generator).run(config(retriever="none", max_steps=2), ITEM, seed=1)

    prompt = generator.calls[0].prompt
    assert "SEARCH" not in prompt
    assert "passages above" not in prompt, "there are none to use"
    assert "Answer: <your answer>" in prompt


def test_a_search_is_still_offered_when_the_retriever_is_on():
    generator = ScriptedGenerator(["Answer: Arthur's Magazine"])

    PipelineRunner(generator).run(config(retriever="bm25", max_steps=2), ITEM, seed=1)

    prompt = generator.calls[0].prompt
    assert "SEARCH: <what to look up>" in prompt
    assert "Answer: <your answer>" in prompt


def test_the_last_step_does_not_offer_a_search_it_cannot_follow():
    """A search asked for on the last step is never served: the attempt just fails."""
    generator = ScriptedGenerator(["SEARCH: First for Women", "Answer: Arthur's Magazine"])

    PipelineRunner(generator).run(config(max_steps=2), ITEM, seed=1)

    first, last = (call.prompt for call in generator.calls)
    assert "SEARCH: <what to look up>" in first
    assert "SEARCH" not in last
    assert "using the passages above" in last, "the passages are still there to be used"
    assert "Answer: <your answer>" in last


def test_a_single_step_never_offers_a_search():
    generator = ScriptedGenerator(["Answer: Arthur's Magazine"])

    PipelineRunner(generator).run(config(max_steps=1), ITEM, seed=1)

    assert "SEARCH" not in generator.calls[0].prompt


def test_a_search_that_brings_nothing_new_makes_the_next_step_the_last():
    """The same prompt with the same seed would ask for the same search until the steps ran out."""
    generator = ScriptedGenerator(["SEARCH: Arthur", "Answer: Arthur's Magazine"], cost_usd=0.002)

    attempt = PipelineRunner(generator).run(config(max_steps=8), ITEM, seed=1)

    first, last = (call.prompt for call in generator.calls)
    assert "SEARCH: <what to look up>" in first
    assert "SEARCH" not in last
    assert attempt.output == "Arthur's Magazine"


def test_a_search_that_brings_something_new_leaves_the_next_one_on_offer():
    generator = ScriptedGenerator(["SEARCH: Arthur 1844", "Answer: Arthur's Magazine"])

    PipelineRunner(generator).run(config(top_k=1, max_steps=8), ITEM, seed=1)

    first, second = (call.prompt for call in generator.calls)
    assert "1844" not in first and "1844" in second
    assert "SEARCH: <what to look up>" in second


def test_a_search_that_was_not_offered_ends_the_attempt_and_is_never_served():
    """Two replies are scripted: a third call would run out of script."""
    generator = ScriptedGenerator(["SEARCH: Arthur", "SEARCH: Arthur"], cost_usd=0.002)

    attempt = PipelineRunner(generator).run(config(max_steps=8), ITEM, seed=1)

    assert attempt.failed
    assert attempt.cost_usd == pytest.approx(0.004)


def test_no_two_calls_of_one_attempt_are_the_same():
    """A model that always asks for the same thing is the worst case."""
    generator = ScriptedGenerator(["SEARCH: Arthur"] * 40)

    PipelineRunner(generator).run(config(samples=5, max_steps=8), ITEM, seed=1)

    assert len(set(generator.calls)) == len(generator.calls) == 10


def test_attempts_with_more_samples_do_not_repeat_the_draws_of_those_with_fewer():
    """One, three and five samples are three rows of the table, and their noise is their own."""

    def seeds(samples):
        generator = ScriptedGenerator(["Answer: yes"] * samples)
        PipelineRunner(generator).run(config(samples=samples), ITEM, seed=1)
        return [call.seed for call in generator.calls]

    drawn = seeds(1) + seeds(3) + seeds(5)
    assert seeds(1) == [1], "a single sample asks with the seed of the attempt, as T07 did"
    assert len(set(drawn)) == 9
    assert max(drawn) < SEED_STEP, "or it would reach the seeds of the next repetition"


def test_every_prompt_asks_for_the_answer_and_not_for_a_sentence_around_it():
    # Token F1 charges a right answer for every extra word: "Yes, both Colocasia and Coronilla are
    # flowering plants." against "yes" scored 0.22 on a local model.
    for variant in PROMPT_VARIANTS:
        for passages in (PASSAGES, ()):
            for can_search in (True, False):
                prompt = build_prompt(QUESTION, passages, variant=variant, can_search=can_search)
                assert "never a full sentence" in prompt, (variant, bool(passages), can_search)


def test_the_brevity_is_asked_of_the_answer_line_and_not_of_the_reasoning():
    prompt = build_prompt(QUESTION, PASSAGES, variant="cot")
    asking = [part for part in prompt.split(". ") if "never a full sentence" in part]
    assert len(asking) == 1, "asked once, in the sentence that describes the answer line"
    sentence = asking[0]
    assert "Answer: <your answer>" in sentence
    assert "step by step" not in sentence


def test_a_chain_of_thought_prompt_asks_for_the_reasoning_to_be_written_first():
    # Told only to "think step by step" beside a request for a short answer, a 7B model wrote the
    # short answer and nothing else: about 200 output tokens became about 11.
    for variant in ("cot", "cot_self_consistency"):
        for passages in (PASSAGES, ()):
            for can_search in (True, False):
                prompt = build_prompt(QUESTION, passages, variant=variant, can_search=can_search)
                assert "'Reasoning:'" in prompt, (variant, bool(passages), can_search)
                assert prompt.index("'Reasoning:'") < prompt.index("'Answer: <your answer>'")


def test_only_the_chain_of_thought_variants_are_asked_for_reasoning():
    for variant in ("zero_shot", "few_shot_3"):
        prompt = build_prompt(QUESTION, PASSAGES, variant=variant)
        assert "reasoning" not in prompt.lower()
        assert "step by step" not in prompt.lower()


def test_the_reasoning_is_not_scored_as_part_of_the_answer():
    reply = "Reasoning: Arthur's Magazine began in 1844, before 1989.\nAnswer: Arthur's Magazine"

    assert extract_answer(reply) == "Arthur's Magazine"


def test_a_search_written_after_the_answer_marker_is_followed_not_scored():
    """A real model wrote this, and the request itself earned partial credit as an answer."""
    generator = ScriptedGenerator(["Answer: SEARCH: First for Women", "Answer: Arthur's Magazine"])

    attempt = PipelineRunner(generator).run(config(max_steps=2), ITEM, seed=1)

    assert attempt.output == "Arthur's Magazine"


def test_an_answer_that_merely_mentions_a_search_is_still_an_answer():
    generator = ScriptedGenerator(["SEARCH: not needed after all\nAnswer: Arthur's Magazine"])

    attempt = PipelineRunner(generator).run(config(max_steps=2), ITEM, seed=1)

    assert attempt.output == "Arthur's Magazine"


def test_a_generator_that_raises_cannot_have_its_cost_attributed():
    """An exception carries no usage, so the harness records only what it actually knows."""
    generator = ScriptedGenerator([RuntimeError("provider said no")], cost_usd=0.002, latency_s=0.5)

    attempt = PipelineRunner(generator).run(config(), ITEM, seed=1)

    assert attempt.failed
    assert attempt.cost_usd == 0.0


def test_a_reported_failure_keeps_the_cost_the_provider_charged():
    """A refusal that came back as a reply did cost money, and must not be free in f2."""
    generator = ScriptedGenerator(
        [Attempt(output=None, cost_usd=0.002, latency_s=0.5, failed=True)]
    )

    attempt = PipelineRunner(generator).run(config(), ITEM, seed=1)

    assert attempt.failed
    assert attempt.cost_usd == pytest.approx(0.002)
    assert attempt.latency_s == pytest.approx(0.5)


def test_the_seed_reaches_the_generator():
    generator = ScriptedGenerator(["Answer: x"], cost_usd=0.0, latency_s=0.0)

    PipelineRunner(generator).run(config(), ITEM, seed=17)

    assert generator.calls[0].seed == 17
    assert generator.calls[0].temperature == pytest.approx(0.7)


def test_an_exhausted_budget_stops_the_run_instead_of_becoming_a_failed_attempt():
    """Composition check: a stop signal must travel through the pipeline untouched.

    Recorded as a failure instead, the collection would keep calling the provider while every
    attempt silently failed, and the budget would mean nothing.
    """
    from mollm_bench.providers import BudgetExhausted

    class Broke:
        def generate(self, prompt, temperature, seed):
            raise BudgetExhausted("limit reached")

    with pytest.raises(BudgetExhausted):
        PipelineRunner(Broke()).run(config(), ITEM, seed=1)


def test_a_provider_that_refuses_to_serve_travels_up_untouched():
    """Like the spending ceiling, an unavailable provider is a stop signal, not a failed attempt.

    Swallowed here, every remaining configuration would be written as a model that answers
    nothing, and the release would carry the outage as if it were quality.
    """
    from mollm_bench.providers import ProviderUnavailable

    generator = ScriptedGenerator([ProviderUnavailable("provider answered 503")])

    with pytest.raises(ProviderUnavailable):
        PipelineRunner(generator).run(config(), ITEM, seed=1)


#: Of the prompts the first task was collected with, taken before the wording moved to the task.
COLLECTED_PROMPTS = "76ef94af71bd2fa773c11c2aeaf2d6fe0bb9da5f83d1caa03caec1b58f0b3d28"


def test_the_prompts_of_the_first_collection_have_not_changed():
    """A release only compares with itself: another wording would be another measurement."""
    prompts = [
        build_prompt(QUESTION, passages, variant, can_search)
        for variant in PROMPT_VARIANTS
        for passages in ((), PASSAGES, PASSAGES * 2)
        for can_search in (True, False)
    ]
    digest = hashlib.sha256("\0".join(prompts).encode("utf-8")).hexdigest()

    assert digest == COLLECTED_PROMPTS


def test_a_task_decides_how_it_is_asked_read_and_voted():
    shouting = Dialect(
        examples=(("one?", "ONE"),),
        reply_format="Shout.",
        read_answer=str.upper,
        read_search=lambda text: None,
        vote_key=len,
    )
    generator = ScriptedGenerator(["search: me", "ab", "cd"])

    attempt = PipelineRunner(generator, dialect=shouting).run(
        config(prompt_variant="few_shot_3", samples=3), ITEM, seed=1
    )

    assert attempt.output == "AB", "two answers of one length outvote the longer one"
    assert "Shout." in generator.calls[0].prompt
    assert "Question: one?\nAnswer: ONE" in generator.calls[0].prompt


def test_an_item_may_say_what_to_look_for_first():
    """The tests of a programming problem belong to the question, and not to the search."""
    item = Item(id="q", payload={**ITEM.payload, "query": "arthur 1844"})
    generator = ScriptedGenerator(["Answer: x"])

    PipelineRunner(generator).run(config(top_k=1), item, seed=1)

    assert "Arthur's Magazine began" in generator.calls[0].prompt
    assert "First for Women" not in generator.calls[0].prompt
