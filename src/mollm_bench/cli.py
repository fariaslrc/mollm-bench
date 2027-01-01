"""The collection command: estimate, confirm, collect, resume.

Running this is the only moment the project spends money, so the default is a dry run. Without an
explicit ``--yes`` it prints the bill and stops. With it, the collection starts and can be
interrupted at any point: whatever was already measured stays in the release, and a second run
resumes instead of paying twice.

The reasoning is in ``docs/adr/0008-comando-de-coleta.md``.
"""

from __future__ import annotations

import argparse
import datetime as _datetime
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mollm_bench import __version__
from mollm_bench.catalogue import read_configurations
from mollm_bench.collect import SEED_STEP, attempt_all, estimate_cost, seeds_of, summarise
from mollm_bench.finqa import DIALECT as FINQA_DIALECT
from mollm_bench.finqa import FinQA, load_finqa
from mollm_bench.hotpotqa import HotpotQA, load_hotpot
from mollm_bench.mbpp import MBPP, PARTS, load_mbpp, read_examples
from mollm_bench.mbpp import dialect as mbpp_dialect
from mollm_bench.pipeline import QUESTIONS, SAMPLE_SEED_STEP, Dialect, PipelineRunner
from mollm_bench.providers import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_TIMEOUT_S,
    BudgetCap,
    BudgetExhausted,
    HTTPGenerator,
    Ledger,
    Pricing,
    ProviderUnavailable,
    RateLimiter,
    Retrying,
)
from mollm_bench.release import (
    IncompatibleRelease,
    Manifest,
    already_collected,
    append_attempts,
    append_record,
    append_repetition,
    check_resume,
    discard_partial,
    has_records,
    kept_repetitions,
    load_repetitions,
    write_manifest,
)
from mollm_bench.scenarios import ScenarioCheck, check_scenarios
from mollm_bench.space import SearchSpace, search_space
from mollm_bench.task import Task

#: The pilot grid: four points per model, chosen to cross the retrieval switch and the prompt
#: variant. Small on purpose, because its job is to measure the real price per call before anybody
#: commits to a full release.
_PILOT_POINTS = (
    ("zero_shot", "none"),
    ("zero_shot", "bm25"),
    ("cot", "none"),
    ("cot", "bm25"),
)


@dataclass(frozen=True)
class Plan:
    """Everything the collection needs, decided before it starts."""

    dataset: Path
    release: Path
    models: Sequence[str]
    prices: Mapping[str, tuple[float, float]]
    items: int
    seeds: Sequence[int]
    repetitions: int
    budget_usd: float
    base_url: str = "https://api.openai.com/v1"
    api_key_env: str = "MOLLM_API_KEY"
    metric: str = "em"
    item_seed: int = 1
    suite_version: str = __version__
    notes: str = ""
    per_minute: float | None = None
    send_seed: bool = True
    price_basis: str = "billed"
    daily_quota: int | None = None
    timeout_s: float = DEFAULT_TIMEOUT_S
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    #: What to measure; the pilot grid when nothing is given.
    configurations: Sequence[Mapping[str, Any]] | None = None
    task: str = "hotpotqa"
    #: Only for ``mbpp``: the file with the solved examples, the part asked, and what to leave out.
    examples: Path | None = None
    part: str = "test"
    excluded: Sequence[str] = ()
    #: What the provider was set to hold. Declared, because no reply says it.
    context_length: int | None = None


#: The tasks the command knows.
TASKS = ("hotpotqa", "finqa", "mbpp")


@dataclass(frozen=True)
class Summary:
    """What a run did, whether it spent anything or not."""

    attempts_planned: int
    estimated_usd: float
    configurations_collected: int
    configurations_skipped: int
    spent_usd: float
    stopped_by_budget: bool
    stopped_by_provider: bool = False

    def __str__(self) -> str:
        return (
            f"planned {self.attempts_planned} attempts (about USD {self.estimated_usd:.2f}); "
            f"collected {self.configurations_collected}, skipped {self.configurations_skipped}, "
            f"spent USD {self.spent_usd:.4f}"
            + (", stopped by the budget" if self.stopped_by_budget else "")
            + (", stopped by the provider" if self.stopped_by_provider else "")
        )


def pilot_configurations(models: Sequence[str]) -> tuple[dict[str, Any], ...]:
    """Four points per model, every one a distinct canonical configuration."""
    configurations = []
    for model in models:
        for variant, retriever in _PILOT_POINTS:
            configurations.append(
                {
                    "model": model,
                    "prompt_variant": variant,
                    "temperature": 0.0,
                    "samples": 1,
                    "retriever": retriever,
                    "top_k": 5,
                    "chunk_size": 512,
                    "reranker": 0,
                    "max_steps": 2,
                }
            )
    return tuple(configurations)


def _least_replies(config: Mapping[str, Any]) -> int:
    """Replies one attempt cannot do without: one per sample. Searching again only adds to it."""
    return int(config["samples"]) if config["temperature"] > 0 else 1


def _mean_price(plan: Plan, configurations: Sequence[Mapping[str, Any]]) -> float:
    """A crude figure per attempt: every reply at the mean of its token prices, over a 1k call."""
    prices = [
        _least_replies(config) * sum(plan.prices[config["model"]]) / 2 for config in configurations
    ]
    return sum(prices) / len(prices)


def _check_seeds(seeds: Sequence[int]) -> None:
    """Refuse seeds that would hand one draw to two samples or to two repetitions."""
    if len(set(seeds)) < len(seeds) or not all(0 <= seed < SAMPLE_SEED_STEP for seed in seeds):
        raise ValueError(
            f"seeds must be distinct and from 0 to {SAMPLE_SEED_STEP - 1}, got {list(seeds)}"
        )


def _check_task(plan: Plan) -> None:
    """Refuse a plan whose task could not be built, before anybody confirms it."""
    if plan.task not in TASKS:
        raise ValueError(f"unknown task {plan.task!r}; choose one of {', '.join(TASKS)}")
    if plan.task == "mbpp" and plan.examples is None:
        raise ValueError("mbpp needs --examples, the file its solved examples come from")
    if plan.task != "mbpp" and (plan.examples or plan.excluded):
        raise ValueError(f"--examples and --exclude belong to mbpp, not to {plan.task}")
    if plan.context_length is not None and plan.context_length <= plan.max_output_tokens:
        raise ValueError(
            f"a context of {plan.context_length} tokens leaves no room for a prompt beside a "
            f"reply of {plan.max_output_tokens}"
        )


def build_task(plan: Plan) -> tuple[Task, Dialect]:
    """The task of a plan, and how it is asked."""
    if plan.task == "finqa":
        return FinQA(load_finqa(plan.dataset, plan.items, plan.item_seed)), FINQA_DIALECT
    if plan.task == "mbpp":
        assert plan.examples is not None  # _check_task
        examples = read_examples(plan.examples)
        speech = mbpp_dialect(examples)
        items = load_mbpp(
            plan.dataset, examples, plan.part, plan.items, plan.item_seed, plan.excluded
        )
        return MBPP(items, speech), speech
    items = load_hotpot(plan.dataset, limit=plan.items, seed=plan.item_seed)
    return HotpotQA(items, metric=plan.metric), QUESTIONS


def run_collection(
    plan: Plan,
    generator_for: Callable[[str], Any],
    confirmed: bool,
    printer: Callable[[str], None] = print,
) -> Summary:
    """Estimate, then collect if confirmed. Returns what happened either way."""
    missing = [model for model in plan.models if model not in plan.prices]
    if missing:
        raise ValueError(f"no price given for {', '.join(missing)}; the manifest would be unusable")

    for model in plan.models:
        if not any(plan.prices[model]):
            printer(
                f"warning: {model} costs nothing, so the cost objective will not tell its "
                "configurations apart; a local model takes --model-size"
            )

    _check_seeds(plan.seeds)
    _check_task(plan)
    configurations = tuple(plan.configurations or pilot_configurations(plan.models))
    estimate = estimate_cost(
        configurations=len(configurations),
        items=plan.items,
        seeds=len(plan.seeds),
        repetitions=plan.repetitions,
        cost_per_attempt=_mean_price(plan, configurations),
    )
    per_configuration = estimate.attempts // len(configurations)
    replies = per_configuration * sum(map(_least_replies, configurations))
    printer(f"{len(configurations)} configurations, {estimate}, at least {replies} replies")
    if plan.daily_quota:
        days = math.ceil(replies / plan.daily_quota)
        printer(
            f"at {plan.daily_quota} calls a day, this plan needs {days} day(s); "
            f"shrink --items, --seeds or --repetitions to fit one day"
        )

    if not confirmed:
        printer("dry run: nothing was called and nothing was written. Pass --yes to collect.")
        return Summary(
            attempts_planned=estimate.attempts,
            estimated_usd=estimate.usd,
            configurations_collected=0,
            configurations_skipped=0,
            spent_usd=0.0,
            stopped_by_budget=False,
        )

    # The space carries the models of this collection, which are the provider's own names.
    space = search_space(plan.models)
    task, speech = build_task(plan)
    graded = getattr(task, "graded", True)
    release = Path(plan.release)

    manifest = Manifest(
        suite_version=plan.suite_version,
        task=task.name,
        space_version=space.version,
        repetitions=plan.repetitions,
        seeds=tuple(plan.seeds),
        seed_step=SEED_STEP,
        models=tuple(plan.models),
        prices_usd={model: plan.prices[model][0] for model in plan.models},
        output_prices_usd={model: plan.prices[model][1] for model in plan.models},
        item_ids=tuple(item.id for item in task.items),
        collected_at=_datetime.date.today().isoformat(),
        price_basis=plan.price_basis,
        max_output_tokens=plan.max_output_tokens,
        context_length=plan.context_length,
        graded=graded,
        notes=plan.notes,
    )
    if has_records(release):
        unrecorded = check_resume(release, manifest)
        if unrecorded:
            printer(
                f"warning: this release never recorded {', '.join(unrecorded)}; "
                "check by hand that they have not changed"
            )
    else:
        # Nothing was measured yet, so there is nothing to mix with.
        write_manifest(release, manifest)

    done = already_collected(release, space)
    ledger = Ledger()

    def wrap(model: str) -> Any:
        generator: Any = BudgetCap(generator_for(model), plan.budget_usd, ledger=ledger)
        if plan.per_minute:
            generator = RateLimiter(generator, per_minute=plan.per_minute)
        return PipelineRunner(Retrying(generator), dialect=speech)

    runners = {model: wrap(model) for model in plan.models}

    collected = skipped = 0
    stopped = refused = False
    for config in configurations:
        if space.canonical_key(config) in done:
            skipped += 1
            continue
        measurements = list(kept_repetitions(release, config, space))
        if measurements:
            printer(
                f"{space.describe(config)}: "
                f"{len(measurements)} of {plan.repetitions} repetitions already measured"
            )
        try:
            while len(measurements) < plan.repetitions:
                repetition = len(measurements) + 1
                seeds = seeds_of(plan.seeds, SEED_STEP, repetition)
                attempts = attempt_all(config, task, runners[config["model"]], seeds)
                append_attempts(release, config, repetition, attempts)
                measurement = summarise(attempts)
                append_repetition(release, config, measurement)
                measurements.append(measurement)
        except BudgetExhausted as error:
            printer(f"stopping: {error}")
            stopped = True
            break
        except ProviderUnavailable as error:
            # Not a measurement. Carrying on would write the outage into the release as a model
            # that answers nothing; the collection resumes from what is already recorded.
            printer(f"stopping: {error}")
            refused = True
            break
        append_record(release, config, measurements, space=space)
        collected += 1
        printer(f"collected {space.describe(config)}")

    discard_partial(release, space)

    summary = Summary(
        attempts_planned=estimate.attempts,
        estimated_usd=estimate.usd,
        configurations_collected=collected,
        configurations_skipped=skipped,
        spent_usd=ledger.spent,
        stopped_by_budget=stopped,
        stopped_by_provider=refused,
    )
    printer(str(summary))
    if collected and not graded:
        printer("these answers are not graded: take the release to mollm_bench.grading")
    elif collected:
        report_scenarios(release, space, printer)
    return summary


def report_scenarios(
    release: Path, space: SearchSpace, printer: Callable[[str], None] = print
) -> dict[str, ScenarioCheck]:
    """Say what each published scenario does to the release that was just written.

    This is the automatic part of the check. A release whose limits exclude nothing, or exclude
    everything, is still a valid release; it simply cannot carry a constrained study, and the one
    moment that fact is cheap to learn is right after the collection.
    """
    groups = load_repetitions(release, space)
    checks = check_scenarios(groups)
    for name, check in checks.items():
        printer(
            f"scenario {name}: {check.feasible}/{check.configurations} feasible, "
            f"{check.borderline} borderline"
        )
        for reason in check.problems:
            printer(f"  warning: {reason}")
    return checks


def _parse_price(value: str) -> tuple[str, tuple[float, float]]:
    model, _, numbers = value.partition("=")
    inputs, _, outputs = numbers.partition(",")
    try:
        return model, (float(inputs), float(outputs))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"expected MODEL=input_per_1k,output_per_1k, got {value!r}"
        ) from None


def _parse_size(value: str) -> tuple[str, float]:
    model, _, billions = value.partition("=")
    try:
        return model, float(billions)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected MODEL=BILLIONS, got {value!r}") from None


def generator_from(plan: Plan, model: str) -> HTTPGenerator:
    """The generator the command builds for one model of the plan."""
    return HTTPGenerator(
        base_url=plan.base_url,
        model=model,
        api_key_env=plan.api_key_env,
        pricing=Pricing(*plan.prices[model]),
        send_seed=plan.send_seed,
        timeout=plan.timeout_s,
        max_output_tokens=plan.max_output_tokens,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect a MOLLM-Bench release.")
    parser.add_argument("--dataset", required=True, type=Path, help="file with the questions")
    parser.add_argument("--task", default="hotpotqa", choices=TASKS)
    parser.add_argument(
        "--examples", type=Path, default=None, help="mbpp only: mbpp.jsonl, for solved examples"
    )
    parser.add_argument("--part", default="test", choices=sorted(PARTS), help="mbpp only")
    parser.add_argument(
        "--exclude", nargs="+", default=(), help="mbpp only: problems whose own solution fails"
    )
    parser.add_argument(
        "--context-length",
        type=int,
        default=None,
        help="tokens the provider was set to hold; recorded, not sent",
    )
    parser.add_argument("--release", required=True, type=Path, help="output directory")
    parser.add_argument("--models", required=True, nargs="+")
    parser.add_argument(
        "--price",
        default=[],
        action="append",
        type=_parse_price,
        help="MODEL=input_per_1k,output_per_1k, once per model",
    )
    parser.add_argument(
        "--model-size",
        default=[],
        action="append",
        type=_parse_size,
        help="MODEL=BILLIONS of parameters, once per model, for models that run locally: the "
        "price is the published one for that size, and replaces --price",
    )
    parser.add_argument(
        "--configurations",
        type=Path,
        default=None,
        help="JSON list of what to measure, as mollm_bench.catalogue writes it; four points per "
        "model if omitted",
    )
    parser.add_argument("--items", type=int, default=50)
    parser.add_argument("--seeds", type=int, nargs="+", default=(1, 2, 3))
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--budget", required=True, type=float, help="ceiling in USD")
    parser.add_argument("--base-url", default="https://api.openai.com/v1")
    parser.add_argument("--api-key-env", default="MOLLM_API_KEY")
    parser.add_argument("--metric", default="em", choices=("em", "f1"))
    parser.add_argument("--notes", default="")
    parser.add_argument(
        "--per-minute",
        type=float,
        default=None,
        help="pace the calls, for a tier that refuses bursts",
    )
    parser.add_argument(
        "--daily-quota",
        type=int,
        default=None,
        help="calls a day the tier allows, to warn how long the plan takes",
    )
    parser.add_argument(
        "--no-seed", action="store_true", help="omit the seed, for an endpoint that rejects it"
    )
    parser.add_argument(
        "--price-basis",
        default=None,
        choices=("billed", "list"),
        help="'list' when nothing is charged, as on a free tier; 'billed' if omitted",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_S,
        help="seconds to wait for one reply, above the slowest model you mean to measure",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=DEFAULT_MAX_OUTPUT_TOKENS,
        help="longest reply allowed; a longer one is cut and counts as a failure of the model",
    )
    parser.add_argument("--yes", action="store_true", help="really call the provider and spend")
    return parser


def plan_from(arguments: argparse.Namespace) -> Plan:
    """The plan the command line describes."""
    if arguments.model_size and (arguments.price or arguments.price_basis):
        raise ValueError("--model-size sets every price of a release: drop --price and its basis")
    by_size = {model: Pricing.for_size(billions) for model, billions in arguments.model_size}
    prices = {model: (p.input_per_1k, p.output_per_1k) for model, p in by_size.items()}
    return Plan(
        dataset=arguments.dataset,
        release=arguments.release,
        models=tuple(arguments.models),
        prices=prices or dict(arguments.price),
        items=arguments.items,
        seeds=tuple(arguments.seeds),
        repetitions=arguments.repetitions,
        budget_usd=arguments.budget,
        base_url=arguments.base_url,
        api_key_env=arguments.api_key_env,
        metric=arguments.metric,
        notes=arguments.notes,
        per_minute=arguments.per_minute,
        send_seed=not arguments.no_seed,
        price_basis="size" if by_size else arguments.price_basis or "billed",
        daily_quota=arguments.daily_quota,
        timeout_s=arguments.timeout,
        max_output_tokens=arguments.max_output_tokens,
        configurations=arguments.configurations
        and read_configurations(arguments.configurations, arguments.models),
        task=arguments.task,
        examples=arguments.examples,
        part=arguments.part,
        excluded=tuple(arguments.exclude),
        context_length=arguments.context_length,
    )


def main(
    argv: Sequence[str] | None = None, generator_for: Callable[[str], Any] | None = None
) -> int:
    arguments = _parser().parse_args(argv)
    plan = plan_from(arguments)

    def build(model: str) -> Any:
        return generator_from(plan, model)

    try:
        run_collection(plan, generator_for=generator_for or build, confirmed=arguments.yes)
    except IncompatibleRelease as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
