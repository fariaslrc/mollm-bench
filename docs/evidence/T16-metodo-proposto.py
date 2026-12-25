"""What the methods with an inverse model do with 200 evaluations of a table of 432 rows.

    python docs/evidence/T16-metodo-proposto.py

A made-up table WITH structure: error, cost and latency follow from the configuration. It is read
twice, in raw units and with every objective (and the limit) divided by its range. A method that
does not depend on units makes the same choices in both. This is no result about any method.
"""
import math, random, statistics, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
from mollm_bench.catalogue import study_catalogue
from mollm_bench.imcmoead import IMCMOEAD
from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.proposed import ProposedMethod
from mollm_bench.space import search_space
from mollm_bench.study import RandomSearch, run
from mollm_bench.yardstick import yardstick_of
MODELS = ("a", "b", "c"); SPACE = search_space(MODELS)
class NoReeval(ProposedMethod):
    def __init__(self): super().__init__(reevaluate=False)
METHODS = (RandomSearch, IMCMOEAD, ProposedMethod, NoReeval)
def rows(world):
    rng = random.Random(world); out = {}
    for c in study_catalogue(MODELS, (0.3, 0.7, 1.0)):
        k = SPACE.canonical(c); num = lambda v: v if isinstance(v, (int, float)) else 0
        size = {"a": 0.0, "b": 0.5, "c": 1.0}[c["model"]]; samples = max(1, num(k["samples"])); top = num(k["top_k"])
        words = {"zero_shot": 0.0, "few_shot_3": 0.5, "cot": 1.0}[c["prompt_variant"]]
        quality = 0.25 + 0.15 * size + 0.08 * words + 0.12 * math.log1p(top) / 3 + 0.03 * math.log(samples) - 0.05 * num(k["temperature"]) + rng.gauss(0, 0.015)
        cost = 0.02 * (1 + 3 * size) * samples * (1 + 2 * words + 0.25 * top)
        latency = 0.4 * (1 + size) * samples ** 0.9 * (1 + 3 * words + 0.05 * top) * math.exp(rng.gauss(0, 0.1))
        noise = 0.03 * num(k["temperature"]) / math.sqrt(samples)
        out[SPACE.canonical_key(c)] = [Measurement(min(1, max(0, 1 - quality + rng.gauss(0, noise))), cost, latency, abs(rng.gauss(0, noise)), 0.0) for _ in range(3)]
    return out
def problem(world, scaled, limit):
    made = rows(world)
    s = [1.0] * 4
    if scaled:
        s = [max(max(m.objectives[i] for m in r) for r in made.values()) for i in range(4)]
        made = {k: [Measurement(*(v / u for v, u in zip(m.objectives, s)), 0.0) for m in r] for k, r in made.items()}
    return TabularProblem(made, SPACE, Scenario("x", max_latency_p95=limit / s[2]), task="made-up")
def one(job):
    world, scaled, limit, m, seed = job
    p = problem(world, scaled, limit)
    result = run(METHODS[m](), p, 200, seed)
    return job, yardstick_of(p).share(result.truth), len({seen.key for seen in result.history})
if __name__ == "__main__":
    jobs = [(w, u, lim, m, s) for m in (3, 2, 1, 0) for w in (1, 2) for u in (False, True) for lim in (2.0, 30.0) for s in range(1, 6)]
    with ProcessPoolExecutor(8) as pool: found = {job: rest for job, *rest in pool.map(one, jobs)}
    print("share of the true front delivered, mean of 2 worlds x 5 seeds\nlimit   method                       raw units   scaled   runs that change   rows read, of 432")
    for lim in (2.0, 30.0):
        for m, name in enumerate(("random_search", "im_c_moead", "proposed", "proposed, no re-evaluation")):
            pick = lambda u, i: [found[w, u, lim, m, s][i] for w in (1, 2) for s in range(1, 6)]
            raw, scaled = pick(False, 0), pick(True, 0)
            print(f"{lim:>4} s  {name:<28} {statistics.fmean(raw):>8.3f} {statistics.fmean(scaled):>8.3f}   {sum(abs(a-b) > 1e-9 for a, b in zip(raw, scaled)):>8} of 10 {statistics.fmean(pick(False, 1)):>14.0f}")
