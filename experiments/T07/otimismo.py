"""A made-up world: how much optimism does noise of a known size give a random search?

Nothing here is a result about models or about methods. The table has 432 rows with invented
errors, costs and latencies, only error and instability vary between repetitions, and the size of
that noise is chosen. It answers three questions of design, before the data: which objective
carries the optimism, what the numbers of seeds and of repetitions do to it, and how well the short
test can tell a noise from the 0.01 of its rule. Run from the root:

    python experiments/T07/otimismo.py
"""

import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mollm_bench.catalogue import study_catalogue  # noqa: E402
from mollm_bench.metrics import hypervolume  # noqa: E402
from mollm_bench.problem import Measurement, Scenario, TabularProblem  # noqa: E402
from mollm_bench.space import search_space  # noqa: E402
from mollm_bench.study import RandomSearch, run  # noqa: E402

MODELS = ("a", "b", "c")
TABLES, RUNS, BUDGET = 8, 3, 200


def table(rng, sigma, seeds, repetitions, instability, shares):
    """``sigma`` is the deviation of the error between repetitions; ``shares`` scales it by row."""
    space, records = search_space(MODELS), {}
    for config in study_catalogue(MODELS, (0.3, 0.7, 1.0)):
        effort = rng.gauss(0, 1)
        cost = math.exp(-2.2 + 0.9 * effort)
        latency = math.exp(0.8 + 0.54 * effort + 0.72 * rng.gauss(0, 1))
        quality = min(0.95, max(0.05, 0.35 + 0.032 * effort + 0.072 * rng.gauss(0, 1)))
        own = sigma * rng.choice(shares) * math.sqrt(seeds)
        measured = []
        for _ in range(repetitions):
            per_seed = [quality + rng.gauss(0, own) for _ in range(seeds)]
            error = min(1.0, max(0.0, 1 - statistics.fmean(per_seed)))
            spread = statistics.pstdev(per_seed) if instability else 0.0
            measured.append(Measurement(error, cost, latency, spread, 0.0))
        records[space.canonical_key(config)] = measured
    return TabularProblem(records=records, space=space, scenario=Scenario("free"))


def optimism(**world):
    """Believed over delivered hypervolume, in percent, one number per run."""
    found = []
    for number in range(TABLES):
        problem = table(random.Random(number), **world)
        truth = [problem.reference(config).objectives for config in problem.catalogue()]
        corner = tuple(1.1 * max(column) + 1e-6 for column in zip(*truth, strict=True))
        for seed in range(1, RUNS + 1):
            result = run(RandomSearch(), problem, BUDGET, seed)
            delivered = hypervolume(result.truth, corner)
            found.append(100 * (hypervolume(result.believed, corner) / delivered - 1))
    return found


def precision(share, cells=100, draws=4, worlds=4000):
    """The noise the short test would report, when ``share`` of the questions change their score.

    One model and one temperature: 50 questions under 2 prompts, right or wrong at each draw.
    """
    rng = random.Random(1)
    found = []
    for _ in range(worlds):
        spread = []
        for _ in range(cells):
            right = rng.random() if rng.random() < share else 0.0
            spread.append(statistics.variance([float(rng.random() < right) for _ in range(draws)]))
        found.append(math.sqrt(statistics.fmean(spread) / 100))
    found.sort()
    passed = statistics.fmean(sigma >= 0.01 for sigma in found)
    return math.sqrt(share / 6 / 100), found[worlds // 20], found[-worlds // 20], passed


def main():
    mixed, equal = (0.0, 0.5, 0.75, 1.0), (1.0,)
    print("noise of the rows    sigma  seeds  repetitions  instability  optimism, % (deviation)")
    for name, shares in (("the same in all", equal), ("none in a quarter", mixed)):
        for sigma, seeds, repetitions, instability in (
            (0.01, 2, 5, False),
            (0.02, 2, 5, False),
            (0.01, 2, 5, True),
            (0.02, 2, 5, True),
            (0.02, 2, 3, True),
            (0.02, 5, 5, True),
        ):
            values = optimism(
                sigma=sigma, seeds=seeds, repetitions=repetitions,
                instability=instability, shares=shares,
            )  # fmt: skip
            print(
                f"{name:<19} {sigma:>6} {seeds:>6} {repetitions:>12} "
                f"{'objective' if instability else 'left out':>12} "
                f"{statistics.fmean(values):>12.1f} ({statistics.stdev(values):.1f})",
                flush=True,
            )
    print(f"\n{TABLES} tables x {RUNS} runs of random search per line, {BUDGET} evaluations each")
    print("\nquestions that change  true sigma  90% of the estimates  passes the 0.01 of the rule")
    for share in (0.02, 0.06, 0.12, 0.24, 0.40):
        sigma, low, high, passed = precision(share)
        print(f"{share:>21.0%} {sigma:>11.4f}  {low:>8.4f} to {high:.4f} {passed:>29.0%}")


if __name__ == "__main__":
    main()
