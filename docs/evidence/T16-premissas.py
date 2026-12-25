"""Four premises of the analysis, checked where the answer is known or the world is made up.

    python docs/evidence/T16-premissas.py

Nothing here is a result about models or methods. In the table of items 2 to 5 the numbers were
drawn with no relation to the configuration, so there is nothing in it for a method to learn.
"""
import random, statistics, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments/T07")]
import otimismo
from mollm_bench import yardstick
from mollm_bench.analysis import average_ranks, friedman, holm
from mollm_bench.imcmoead import IMCMOEAD
from mollm_bench.metrics import hypervolume, igd_plus, nondominated
from mollm_bench.problem import Scenario, TabularProblem
from mollm_bench.proposed import ProposedMethod
from mollm_bench.study import RandomSearch, ReducedGrid, deliveries, run
LIMITS = (Scenario("batch", 30.0, 0.05), Scenario("realtime", 2.0, 0.02), Scenario("low_budget", 30.0, 0.05, 0.15))
METHODS = (RandomSearch, ReducedGrid, IMCMOEAD, ProposedMethod)
SEEDS = range(1, 9)
def table(limits):
    made = otimismo.table(random.Random(1), 0.02, 2, 3, True, (0.0, 0.5, 0.75, 1.0))
    return TabularProblem(made._records, made.space, limits, task="made-up")
def one(job):
    limits, method = LIMITS[job[0]], METHODS[job[1]]
    problem = table(limits)
    result = run(method(), problem, 200, job[2])
    ruler = yardstick.yardstick_of(problem)
    ideal, worst = ruler.ideal, [max(c) for c in zip(*ruler.front)]
    shares = []
    for margin in (0.01, 0.1, 0.5, 1.0):
        corner = [w + margin * (w - i) for w, i in zip(worst, ideal)]
        shares.append(hypervolume(result.truth, corner) / hypervolume(ruler.front, corner))
    raw = igd_plus(result.truth, ruler.front)
    scaled = igd_plus(ruler.scaled(result.truth), ruler.scaled(ruler.front))
    path = [ruler.share(front) for front in deliveries(result, problem)]
    goal = 0.8
    seen = [o.objectives for o in result.history]
    old = ruler.share(seen) >= goal  # what the old budget to target would call reached, sometime
    first = next((n for n, v in enumerate(path) if v >= goal), None)
    lost = first is not None and min(path[first:]) < goal
    return job, shares, raw, scaled, old, first is not None, lost, max(path) >= 0.95
def pooled(worlds=20_000, methods=4, seeds=31):
    """Methods that do not differ, three scenarios that repeat the draws of a seed."""
    rng, wrong, alone = random.Random(1), 0, 0
    for _ in range(worlds // 10):
        block = [[rng.random() for _ in range(methods)] for _ in range(seeds)]
        wrong += friedman(block * 3).p_value < 0.05
        alone += friedman(block).p_value < 0.05
    return wrong / (worlds // 10), alone / (worlds // 10)
if __name__ == "__main__":
    print("1. Equal methods, 31 seeds, three scenarios that repeat the draws (2,000 worlds):")
    print("   93 blocks accuse a difference in %.1f%%; 31 blocks in %.1f%%" % tuple(100 * x for x in pooled()))
    rng = random.Random(2)
    worlds = [[rng.random() for _ in range(9)] for _ in range(20_000)]
    print("   nine tests of nothing: %.1f%% uncorrected, %.1f%% with Holm" % (
        100 * statistics.fmean(min(w) < 0.05 for w in worlds), 100 * statistics.fmean(min(holm(w)) < 0.05 for w in worlds)))
    jobs = [(s, m, seed) for m in (3, 2, 1, 0) for s in range(3) for seed in SEEDS]
    with ProcessPoolExecutor(8) as pool: found = {row[0]: row[1:] for row in pool.map(one, jobs)}
    print("\n2. Mean rank of the delivered hypervolume by margin, 8 seeds, methods random/grid/imcmoead/proposed:")
    for s, limits in enumerate(LIMITS):
        for k, margin in enumerate((0.01, 0.1, 0.5, 1.0)):
            ranks = [average_ranks([found[s, m, seed][0][k] for m in range(4)], False) for seed in SEEDS]
            print(f"   {limits.name:<11} margin {margin:<5}", " ".join(f"{statistics.fmean(c):.2f}" for c in zip(*ranks)))
    print("\n3. IGD+ in raw units and scaled: pairs of methods on one seed that change order:")
    flips = total = 0
    for s in range(3):
        for seed in SEEDS:
            for a in range(4):
                for b in range(a):
                    x, y = found[s, a, seed], found[s, b, seed]
                    total += 1; flips += (x[1] - y[1]) * (x[2] - y[2]) < 0
    print(f"   {flips} of {total}")
    rows = list(found.values())
    print("\n4. Reaching 80% of the true front, of", len(rows), "runs:")
    print("   the draws seen, put together, reach it:", sum(r[3] for r in rows))
    print("   the run really delivered it at some moment:", sum(r[4] for r in rows), "| and lost it later:", sum(r[5] for r in rows))
    print("   seen as reached and never delivered:", sum(r[3] and not r[4] for r in rows))
    print("\n5. Runs that deliver 95% of the true front at some moment, of 24 per method:")
    for m, name in enumerate(("random_search", "reduced_grid", "im_c_moead", "proposed")):
        print(f"   {name:<14} {sum(row[6] for job, row in found.items() if job[1] == m)}")
