"""A full collection, end to end, offline: measure, write a release, load it back.

Run it with ``python examples/offline_collection.py``. It calls no provider and costs nothing; it
exists so the pipeline can be seen working before any money is spent.
"""

from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

# So the example runs from a fresh clone, before `pip install -e .`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mollm_bench.collect import attempt_all, estimate_cost, summarise
from mollm_bench.problem import Scenario
from mollm_bench.release import (
    Manifest,
    append_attempts,
    append_record,
    load_release,
    write_manifest,
)
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.task import Attempt, Item, Runner


class Addition:
    """Two-term addition, scored exactly."""

    name = "addition"

    def __init__(self) -> None:
        self.items = tuple(
            Item(id=f"i{n}", payload=(n, n + 1), reference=str(2 * n + 1)) for n in range(5)
        )

    def score(self, item: Item, output: str) -> float:
        return 1.0 if output == item.reference else 0.0


class PretendRunner(Runner):
    """Stands in for a provider: a configuration's quality rises with its price."""

    def __init__(self, seed: int = 0) -> None:
        self._rng = random.Random(seed)

    def run(self, config, item, seed):
        skill = {"model-a-small": 0.6, "model-a-medium": 0.8, "model-a-large": 0.95}
        right = self._rng.random() < skill.get(config["model"], 0.5)
        a, b = item.payload
        return Attempt(
            output=str(a + b) if right else "0",
            cost_usd=0.0005 if "small" in config["model"] else 0.004,
            latency_s=0.4 if "small" in config["model"] else 1.1,
        )


def main() -> None:
    task, runner = Addition(), PretendRunner()
    configs = [
        {
            "model": model,
            "prompt_variant": "cot",
            "temperature": 0.2,
            "samples": 3,
            "retriever": "none",
            "top_k": 5,
            "chunk_size": 512,
            "reranker": 0,
            "max_steps": 2,
        }
        for model in ("model-a-small", "model-a-medium", "model-a-large")
    ]
    seeds, repetitions = (1, 2, 3), 4

    print(estimate_cost(len(configs), len(task.items), len(seeds), repetitions, 0.002))

    with tempfile.TemporaryDirectory() as directory:
        release = Path(directory)
        write_manifest(
            release,
            Manifest(
                suite_version="0.1.0-example",
                task=task.name,
                space_version=SEARCH_SPACE_V1.version,
                repetitions=repetitions,
                seeds=seeds,
                models=tuple(config["model"] for config in configs),
                prices_usd={"model-a-small": 0.0005, "model-a-large": 0.004},
                collected_at="2026-12-20",
                notes="offline example, no provider was called",
            ),
        )
        for config in configs:
            measurements = []
            for repetition in range(1, repetitions + 1):
                attempts = attempt_all(config, task, runner, seeds)
                append_attempts(release, config, repetition, attempts)
                measurements.append(summarise(attempts))
            append_record(release, config, measurements, space=SEARCH_SPACE_V1)

        problem = load_release(
            release,
            space=SEARCH_SPACE_V1,
            scenario=Scenario(name="batch", max_latency_p95=5.0, max_failure_rate=0.1),
        )
        for config in configs:
            drawn = problem.evaluate(config, random.Random(7)).objectives
            mean = problem.reference(config).objectives
            print(
                f"{config['model']:>16}  erro sorteado {drawn[0]:.2f}  "
                f"erro de referencia {mean[0]:.2f}  custo/1k USD {mean[1]:.2f}"
            )


if __name__ == "__main__":
    main()
