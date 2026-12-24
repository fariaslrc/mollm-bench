"""Which configurations a study measures, and how a list of them reaches the command.

The table has to be larger than what one run can read. A run has 200 evaluations, so over a table
of 200 rows a method could read all of them once and the study would compare nothing. The catalogue
keeps twice that, and only rows whose pipeline this package can really run.

It has two parts. Without a retriever there are few pipelines, and all of them are in. With one
there are thousands, and a seeded draw takes an equal share of each value of each parameter. Every
model gets the same pipelines, so that a difference between models is never a difference between
draws.

The reasoning is in ``docs/adr/0042-catalogo-e-ruido.md``.
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from mollm_bench.space import search_space

#: ``cot_self_consistency`` is left out: it has the prompt of ``cot``, and the vote depends only on
#: ``samples``, so the two are one pipeline under two names.
PROMPTS = ("zero_shot", "few_shot_3", "cot")
SAMPLES = (1, 3, 5)
TOP_K = (1, 3, 5, 10, 20)
CHUNK_SIZES = (256, 512, 1024)
RERANKERS = (0, 1)
MAX_STEPS = (1, 2, 4, 8)

#: Three models at this size are 432 rows, more than twice the 200 evaluations of a run.
PER_MODEL = 144

#: These need an embedder, and the command has none to give them.
_NEED_EMBEDDER = ("dense", "hybrid")


def study_catalogue(
    models: Sequence[str],
    temperatures: Sequence[float],
    per_model: int = PER_MODEL,
    seed: int = 1,
) -> tuple[dict[str, Any], ...]:
    """The configurations of a study: temperature zero and ``temperatures``, for every model."""
    if not temperatures or 0 in temperatures or len(set(temperatures)) < len(temperatures):
        raise ValueError("give each temperature above zero once; zero is always in the catalogue")
    sampling = [(0.0, 1), *itertools.product(map(float, temperatures), SAMPLES)]
    alone = [
        _pipeline(prompt, temperature, samples)
        for prompt in PROMPTS
        for temperature, samples in sampling
    ]
    # One passage has no order, so reranking it is not a second pipeline.
    retrievals = len(CHUNK_SIZES) * len(MAX_STEPS) * (len(TOP_K) * len(RERANKERS) - 1)
    most = len(alone) * (1 + retrievals)
    if not len(alone) < per_model <= most:
        raise ValueError(
            f"between {len(alone) + 1} and {most} pipelines per model, not {per_model}"
        )

    searching = _draw(per_model - len(alone), (0.0, *temperatures), random.Random(seed).random)
    space = search_space(models)
    configurations = tuple(
        {"model": model, **pipeline} for model in models for pipeline in (*alone, *searching)
    )
    for config in configurations:
        space.canonical_key(config)
    return configurations


def _pipeline(
    prompt: str,
    temperature: float,
    samples: int,
    retriever: str = "none",
    top_k: int = 1,
    chunk_size: int = 512,
    reranker: int = 0,
    max_steps: int = 1,
) -> dict[str, Any]:
    """One pipeline, with every label that cannot act on it set to a single value."""
    return {
        "prompt_variant": prompt,
        "temperature": float(temperature),
        "samples": samples if temperature > 0 else 1,
        "retriever": retriever,
        "top_k": top_k,
        "chunk_size": chunk_size,
        "reranker": reranker if top_k > 1 else 0,
        "max_steps": max_steps,
    }


def _draw(
    size: int, temperatures: Sequence[float], uniform: Callable[[], float]
) -> list[dict[str, Any]]:
    """``size`` distinct pipelines with retrieval, each value of each parameter in equal shares.

    Only ``uniform`` is drawn from, because it is the one generator Python promises never to
    change, and a catalogue that changed between versions could not be resumed.
    """
    domains = (PROMPTS, temperatures, SAMPLES, ("bm25",), TOP_K, CHUNK_SIZES, RERANKERS, MAX_STEPS)
    columns = [
        sorted((domain[row % len(domain)] for row in range(size)), key=lambda _: uniform())
        for domain in domains
    ]
    drawn: list[dict[str, Any]] = []
    for values in zip(*columns, strict=True):
        pipeline = _pipeline(*values)
        while pipeline in drawn:
            pipeline = _pipeline(*(domain[int(uniform() * len(domain))] for domain in domains))
        drawn.append(pipeline)
    return drawn


def read_configurations(path: Path, models: Sequence[str]) -> tuple[dict[str, Any], ...]:
    """The configurations of a file, refused whole if the command cannot measure one of them."""
    stored = json.loads(Path(path).read_text(encoding="utf-8"))
    if not (isinstance(stored, list) and stored and all(isinstance(one, dict) for one in stored)):
        raise ValueError(f"{path} must hold a list of configurations")
    space = search_space(models)
    seen: dict[tuple[Any, ...], int] = {}
    for number, config in enumerate(stored, start=1):
        key = space.canonical_key(config)
        if key in seen:
            raise ValueError(f"configuration {number} is number {seen[key]} twice")
        if config["retriever"] in _NEED_EMBEDDER:
            raise ValueError(f"configuration {number}: {config['retriever']} needs an embedder")
        seen[key] = number
    unmeasured = sorted(set(models) - {config["model"] for config in stored})
    if unmeasured:
        raise ValueError(f"no configuration for {', '.join(unmeasured)}")
    return tuple(stored)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the catalogue of a study, for ``mollm_bench.cli --configurations``."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--models", required=True, nargs="+")
    parser.add_argument("--temperatures", required=True, nargs="+", type=float)
    parser.add_argument("--per-model", type=int, default=PER_MODEL)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", required=True, type=Path)
    given = parser.parse_args(argv)
    configurations = study_catalogue(given.models, given.temperatures, given.per_model, given.seed)
    lines = ",\n".join(json.dumps(config) for config in configurations)
    given.out.write_text(f"[\n{lines}\n]\n", encoding="utf-8", newline="\n")
    print(f"{len(configurations)} configurations in {given.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
