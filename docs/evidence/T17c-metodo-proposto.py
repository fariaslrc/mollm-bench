"""The proposed method before and after ADR 0044, on made-up tables, with 200 evaluations.

    python docs/evidence/T17c-metodo-proposto.py

Six made-up tables of 432 rows: the two of T16 and four nobody had seen. This is no result about
any method on real data, and it chose nothing: the rule was committed first. Version 1 is read from
the history of the repository, so a shallow clone has to fetch it. The rows marked
as diagnostics are no methods of the study.
"""

import builtins, importlib.util, statistics, subprocess, sys, tempfile, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
from mollm_bench import external, proposed
from mollm_bench.external import encode, nearest
from mollm_bench.imcmoead import IMCMOEAD, InverseModelSolver
from mollm_bench.proposed import WEIGHT_FLOOR, InverseModel, ProposedMethod, _Memory
from mollm_bench.study import RandomSearch, run
from mollm_bench.yardstick import yardstick_of


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


T16 = load("t16", Path(__file__).with_name("T16-metodo-proposto.py"))


def version_1():
    old = subprocess.run(
        ["git", "show", "c5aa156:src/mollm_bench/proposed.py"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "proposed_v1.py"
        file.write_bytes(old)
        return load("proposed_v1", file).ProposedMethod


V1 = version_1()


class RandomNeverTwice:
    """Random search without replacement: what the budget alone buys once nothing is read twice."""

    name, version = "random_never_twice", "diagnostic"

    def search(self, oracle):
        chosen = oracle.rng.sample(oracle.candidates, oracle.remaining)
        for config in chosen:
            oracle.evaluate(config)
        return chosen


class PublishedNeverTwice:
    """The published method, its proposals landing on the least read configuration instead."""

    name, version = "im_c_moead_least_read", "diagnostic"

    def search(self, oracle):
        space, memory = oracle.space, _Memory(oracle)
        solver = InverseModelSolver(len(space.parameters), 4, oracle.rng, 20, 2)
        while oracle.remaining > 0:
            told = []
            for vector in solver.ask()[: oracle.remaining]:
                config = nearest(vector, oracle.least_read(), space)
                memory.read(space.canonical_key(config))
                seen = oracle.history[-1]
                told.append((encode(config, space), seen.objectives, seen.margins))
            solver.tell(*zip(*told))
        return [belief.config for belief in memory.beliefs.values()]


class AimAlongTheWeight(ProposedMethod):
    """The target where Tchebycheff has its optimum: far on what weighs little, near on the rest."""

    def _propose(self, incumbent, held, weight, memory, oracle):
        space, rng = oracle.space, oracle.rng
        sample = list(dict.fromkeys(held))
        if len(sample) >= 3:
            model = InverseModel.fit(
                [memory.place(key) for key in sample],
                [encode(memory.beliefs[key].config, space) for key in sample],
                ridge=self.ridge,
            )
            away = [1 / max(value, WEIGHT_FLOOR) for value in weight]
            reach = rng.random() / max(away)
            vector = model.predict([value * reach for value in away])
        else:
            vector = encode(memory.beliefs[incumbent].config, space)
        jittered = [value + rng.gauss(0.0, self.step) for value in vector]
        return space.canonical_key(nearest(jittered, oracle.least_read(), space))


METHODS = {
    "random_search": RandomSearch,
    "im_c_moead, as published": IMCMOEAD,
    "proposed, version 1": V1,
    "proposed, version 1, no re-evaluation": lambda: V1(reevaluate=False),
    "proposed, version 2": ProposedMethod,
    "proposed, version 2, no re-evaluation": lambda: ProposedMethod(reevaluate=False),
    "[diagnostic] random, never twice": RandomNeverTwice,
    "[diagnostic] im_c_moead, least read": PublishedNeverTwice,
    "[diagnostic] version 2, other target": AimAlongTheWeight,
}
WORLDS, LIMITS, SEEDS = (1, 2, 3, 4, 5, 6), (2.0, 30.0), (1, 2, 3, 4, 5)


def plain_sum(values, start=0):
    """How Python 3.11 adds up. From 3.12 on, ``sum`` corrects the rounding."""
    for value in values:
        start = start + value
    return start


def one(job):
    world, limit, reading, name, seed = job
    problem = T16.problem(world, reading == "scaled", limit)
    external.sum = proposed.sum = plain_sum if reading == "3.11" else builtins.sum
    start = time.perf_counter()
    result = run(METHODS[name](), problem, 200, seed)
    seconds = time.perf_counter() - start
    reads = Counter(seen.key for seen in result.history)
    ruler = yardstick_of(problem)
    share = ruler.share(result.truth)
    return job, dict(
        share=share, optimism=ruler.share(result.believed) - share, rows=len(reads), most=max(reads.values()),
        path=[seen.key for seen in result.history], seconds=seconds,
    )


if __name__ == "__main__":
    again = {
        "scaled": ("proposed, version 1", "proposed, version 2", "proposed, version 2, no re-evaluation"),
        "3.11": ("im_c_moead, as published", "proposed, version 2"),
    }
    jobs = [
        (w, lim, reading, name, s)
        for name in METHODS for w in WORLDS for lim in LIMITS for s in SEEDS
        for reading in ("raw", "scaled", "3.11") if reading == "raw" or name in again[reading]
    ]
    with ProcessPoolExecutor(14) as pool:
        found = dict(pool.map(one, jobs, chunksize=4))

    def pick(name, field, worlds=WORLDS, limits=LIMITS, reading="raw"):
        return [found[w, lim, reading, name, s][field] for w in worlds for lim in limits for s in SEEDS]

    print("share of the true front delivered: mean of 5 seeds in each table and limit")
    print(f"{'':<40}{'T16 tables':>12}{'new tables':>12}{'2 s':>8}{'30 s':>8}{'worst':>8}{'optimism':>10}{'beats random':>14}{'never twice':>13}")
    for name in METHODS:
        mean = lambda **where: statistics.fmean(pick(name, "share", **where))
        wins = [
            sum(a > b for a, b in zip(pick(name, "share"), pick(rival, "share")))
            for rival in ("random_search", "[diagnostic] random, never twice")
        ]
        print(
            f"{name:<40}{mean(worlds=(1, 2)):>12.3f}{mean(worlds=(3, 4, 5, 6)):>12.3f}{mean(limits=(2.0,)):>8.3f}"
            f"{mean(limits=(30.0,)):>8.3f}{min(pick(name, 'share')):>8.3f}{statistics.fmean(pick(name, 'optimism')):>10.3f}"
            f"{wins[0]:>8} of 60{wins[1]:>7} of 60"
        )
    print("\nhow the 200 evaluations were spent\n" + " " * 40 + "rows read, of 432   most reads of one row   seconds per run")
    for name in METHODS:
        print(
            f"{name:<40}{statistics.fmean(pick(name, 'rows')):>17.0f}{max(pick(name, 'most')):>24}"
            f"{statistics.fmean(pick(name, 'seconds')):>18.2f}"
        )
    for reading, title in (
        ("scaled", "each objective and its limit are divided by their range"),
        ("3.11", "sums add up in plain order, as in Python 3.11"),
    ):
        print(f"\nruns whose path changes when {title}")
        for name in again[reading]:
            changed = sum(a != b for a, b in zip(pick(name, "path"), pick(name, "path", reading=reading)))
            print(f"{name:<40}{changed:>3} of 60")

    print("\nversion 2 against its ablation, run by run")
    pairs = list(zip(pick("proposed, version 2", "share"), pick("proposed, version 2, no re-evaluation", "share")))
    print(f"re-evaluating delivers more in {sum(a > b for a, b in pairs)}, less in {sum(a < b for a, b in pairs)}, "
          f"the same in {sum(a == b for a, b in pairs)}; mean difference {statistics.fmean(a - b for a, b in pairs):+.4f}")
