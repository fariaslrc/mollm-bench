"""A whole study, from runs to the tables and figures of the paper, with no provider involved.

Run it with ``python examples/study_report.py``. It builds a small measured world, runs the three
algorithms the package carries over two scenarios and five seeds, and writes the report: one
Markdown file and the figures, all generated, none typed by hand.

Its job is to prove the last stretch of the pipeline end to end. The numbers are made up; the path
they travel is the real one.
"""

from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

# So the example runs from a fresh clone, before `pip install -e .`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.proposed import ProposedMethod
from mollm_bench.report import build_report, write_report
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import RandomSearch, ReducedGrid, run_study, write_results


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
    """Sixteen configurations, two repetitions each, with a trade-off a method can find."""
    rng = random.Random(20261222)
    records = {}
    for variant in ("zero_shot", "cot", "few_shot_3", "cot_self_consistency"):
        for retriever in ("none", "bm25", "dense", "hybrid"):
            config = _config(prompt_variant=variant, retriever=retriever)
            quality = 0.6 - 0.1 * ("cot" in variant) - 0.1 * (retriever != "none")
            price = 4.0 + 6.0 * ("self_consistency" in variant) + 4.0 * (retriever == "hybrid")
            latency = 0.8 + 1.4 * ("self_consistency" in variant) + 0.6 * (retriever == "hybrid")
            records[SEARCH_SPACE_V1.canonical_key(config)] = [
                Measurement(
                    error=max(0.01, quality + rng.gauss(0.0, 0.03)),
                    cost_per_1k=price,
                    latency_p95=latency,
                    instability=0.02,
                    failure_rate=0.01,
                )
                for _ in range(2)
            ]
    return TabularProblem(
        records=records, space=SEARCH_SPACE_V1, scenario=scenario, task="ficticia"
    )


def main() -> int:
    problems = {
        "batch": build_problem(Scenario("batch", max_latency_p95=30.0, max_failure_rate=0.05)),
        "realtime": build_problem(Scenario("realtime", max_latency_p95=2.0, max_failure_rate=0.02)),
    }
    algorithms = (RandomSearch(), ReducedGrid(), ProposedMethod())
    results = run_study(algorithms, problems, budget=8, seeds=(1, 2, 3, 4, 5))

    out = Path(tempfile.mkdtemp()) / "report"
    write_results(out.parent / "results.jsonl", results)
    report = build_report(results, problems.values())
    written = write_report(report, out)

    print(f"execucoes: {len(results)}")
    print(f"algoritmos: {', '.join(report.algorithms)}")
    for group in report.groups.values():
        test = group.tests["hypervolume"]
        print(
            f"friedman hypervolume em {group.scenario}: {test.blocks} blocos, "
            f"p = {test.p_value:.4f}, p de Holm = {group.adjusted_p_value:.4f}"
        )
    print(f"arquivos escritos: {len(written)}")
    print(f"relatorio em: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
