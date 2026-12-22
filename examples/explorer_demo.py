"""The interactive explorer, written from a made-up world, with no provider involved.

Run it with ``python examples/explorer_demo.py``. It builds sixteen measured configurations, two
repetitions each, and writes one self-contained HTML page: move the three ceilings and watch the
feasible set and the Pareto front change.

The numbers are made up; the path they travel is the real one. Open the file it prints.
"""

from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

# So the example runs from a fresh clone, before `pip install -e .`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mollm_bench.explorer import explorer_for, write_explorer
from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.space import SEARCH_SPACE_V1

VARIANTS = ("zero_shot", "few_shot_3", "cot", "cot_self_consistency")
RETRIEVERS = ("none", "bm25", "dense", "hybrid")


def _config(**overrides):
    config = {
        "model": SEARCH_SPACE_V1.parameter("model").domain[0],
        "prompt_variant": "cot",
        "temperature": 0.7,
        "samples": 3,
        "retriever": "dense",
        "top_k": 5,
        "chunk_size": 512,
        "reranker": 1,
        "max_steps": 4,
    }
    config.update(overrides)
    return config


def build_problem(scenario: Scenario) -> TabularProblem:
    """Sixteen configurations with a trade-off on every axis the explorer moves."""
    rng = random.Random(20261222)
    records = {}
    for variant_index, variant in enumerate(VARIANTS):
        for retriever_index, retriever in enumerate(RETRIEVERS):
            config = _config(prompt_variant=variant, retriever=retriever)
            reasons = "cot" in variant
            samples = "self_consistency" in variant
            grounded = retriever != "none"
            records[SEARCH_SPACE_V1.canonical_key(config)] = [
                Measurement(
                    error=max(0.01, 0.60 - 0.12 * reasons - 0.10 * grounded + rng.gauss(0, 0.02)),
                    cost_per_1k=4.0 + 6.0 * samples + 1.5 * retriever_index,
                    latency_p95=0.8 + 1.4 * samples + 0.4 * retriever_index,
                    instability=0.05 - 0.01 * samples,
                    failure_rate=0.01 * (1 + variant_index) - 0.005 * grounded,
                )
                for _ in range(2)
            ]
    return TabularProblem(records=records, space=SEARCH_SPACE_V1, scenario=scenario)


def main() -> int:
    scenario = Scenario("batch", max_latency_p95=30.0, max_failure_rate=0.05)
    problem = build_problem(scenario)
    explorer = explorer_for(problem, title="MOLLM-Bench: explorador de exemplo", steps=4)

    out = Path(tempfile.mkdtemp()) / "explorador.html"
    path = write_explorer(explorer, out)

    print(f"configuracoes: {len(explorer.points)}")
    print(f"degraus por teto: {', '.join(str(size) for size in explorer.sizes)}")
    print(f"estados: {len(explorer.states)}")
    print(f"escrito: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
