"""What the re-evaluation of the proposed method costs, what it earns, and why.

    python docs/evidence/T17e-reavaliacao.py noise       # how much the real table T06 varies
    python docs/evidence/T17e-reavaliacao.py measure 8   # the comparison, in 8 processes
    python docs/evidence/T17e-reavaliacao.py power 8     # can 31 seeds settle the criterion of the protocol?

The tables are those of T16 under seeds nobody had seen, with one thing they lacked: a latency that
changes from one repetition to the next. This is no result about any method on real data, and the
rule that reads it was committed first, in ADR 0047.
"""

import dataclasses, importlib.util, math, random, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
from mollm_bench.metrics import nondominated
from mollm_bench.problem import Scenario, TabularProblem
from mollm_bench.proposed import ProposedMethod
from mollm_bench.release import load_release, read_manifest, space_of
from mollm_bench.scenarios import SCENARIOS_V1
from mollm_bench.study import _announce, _believed, run
from mollm_bench.yardstick import yardstick_of

WORLDS, LIMITS, SEEDS = range(201, 221), (2.0, 30.0), range(1, 6)
# How many times the noise of T16 on error and instability, and the spread of latency between repetitions.
NOISES = {"as before": (1, 0.0), "latency 6%": (1, 0.06), "latency 35%": (1, 0.35), "error x3, latency 35%": (3, 0.35)}
RESAMPLES = 10_000


class LateReReading(ProposedMethod):
    """The same search without re-evaluation; its last 20 readings repeat what it is about to announce."""

    def __init__(self, late=20):
        super().__init__(reevaluate=False)
        self.late, self.name = late, "late"

    def search(self, oracle):
        class Until:
            def __getattr__(_, name):
                return getattr(oracle, name)

            @property
            def remaining(_):
                return oracle.remaining - self.late

        believed = list(super().search(Until()))
        by_key = {oracle.space.canonical_key(one): one for one in believed}
        while oracle.remaining > 0:
            draws = {}
            for seen in oracle.history:
                draws.setdefault(seen.key, []).append(seen)
            beliefs = {key: _believed(some) for key, some in draws.items()}
            _, announced = _announce({key: one for key, one in beliefs.items() if one.feasible})
            fewest = min(len(draws[key]) for key in announced or draws)
            oracle.evaluate(by_key[oracle.rng.choice([key for key in announced or draws if len(draws[key]) == fewest])])
        return believed


# The method and its ablation, each also with the 20 evaluations that make their distinct rows equal.
VARIANTS = {
    "proposed, 200": (lambda: ProposedMethod(), 200),
    "no re-evaluation, 200": (lambda: ProposedMethod(reevaluate=False), 200),
    "no re-evaluation, 180": (lambda: ProposedMethod(reevaluate=False), 180),
    "proposed, 220": (lambda: ProposedMethod(), 220),
    "re-reads at the end, 200": (LateReReading, 200),
}


def problem(world, limit, noise):
    spec = importlib.util.spec_from_file_location("t16", Path(__file__).with_name("T16-metodo-proposto.py"))
    t16 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t16)
    times, spread = NOISES[noise]
    rng, rows = random.Random(f"latency {world}"), {}
    for key, readings in t16.rows(world).items():
        middle = statistics.fmean(one.error for one in readings)
        rows[key] = [
            dataclasses.replace(
                one,
                error=min(1.0, max(0.0, middle + times * (one.error - middle))),
                instability=times * one.instability,
                latency_p95=one.latency_p95 * math.exp(spread * rng.gauss(0, 1)),
            )
            for one in readings
        ]
    return TabularProblem(rows, t16.SPACE, Scenario("x", max_latency_p95=limit), task="made-up")


def one(job):
    noise, world, limit, seed, name = job
    table = problem(world, limit, noise)
    method, budget = VARIANTS[name]
    start = time.perf_counter()
    result = run(method(), table, budget, seed)
    ruler, names = yardstick_of(table), [parameter.name for parameter in table.space.parameters]
    keys = [seen.key for seen in result.history]
    read = [table.reference(dict(zip(names, key))) for key in dict.fromkeys(keys)]
    found = ruler.share(nondominated([one.objectives for one in read if one.feasible]))
    again = [at for at, key in enumerate(keys) if key in keys[:at]]
    final = set(result.announced)
    delivered = ruler.share(result.truth)
    return job, dict(
        delivered=delivered, missed=1 - found, misjudged=found - delivered, rows=len(set(keys)),
        optimism=ruler.share(result.believed) - delivered, broken=result.false_feasible,
        rereads=len(again), when=statistics.median(again) + 1 if again else None,
        useful=sum(keys[at] in final for at in again), announced=len(final), seconds=time.perf_counter() - start,
    )


def interval(by_world):
    """The mean over tables and its 95% interval, resampling whole tables: runs of one table are not independent."""
    rng, means = random.Random(0), [statistics.fmean(some) for some in by_world]
    drawn = sorted(statistics.fmean(rng.choices(means, k=len(means))) for _ in range(RESAMPLES))
    return statistics.fmean(means), drawn[int(0.025 * RESAMPLES)], drawn[int(0.975 * RESAMPLES) - 1]


def measure(workers):
    jobs = [(n, w, lim, s, v) for w in WORLDS for n in NOISES for lim in LIMITS for s in SEEDS for v in VARIANTS]
    done = {}
    with ProcessPoolExecutor(workers) as pool:
        for future in as_completed([pool.submit(one, job) for job in jobs]):
            job, found = future.result()
            done[job] = found
            if len(done) % 100 == 0:
                print(f"{len(done)} of {len(jobs)}", file=sys.stderr, flush=True)

    def mean(noise, name, field):
        return statistics.fmean(done[noise, w, lim, s, name][field] for w in WORLDS for lim in LIMITS for s in SEEDS)

    print(f"{len(WORLDS)} tables of 432 rows, seeds {WORLDS[0]} to {WORLDS[-1]}; two limits, five seeds: {len(WORLDS) * len(LIMITS) * len(SEEDS)} runs a line")
    print("share of the true front: delivered + never read + read and misjudged = 1")
    print(f"{'':<50}{'delivered':>10}{'never read':>12}{'misjudged':>11}{'optimism':>10}{'broken':>8}{'rows':>6}")
    for noise in NOISES:
        for name in VARIANTS:
            cells = [mean(noise, name, field) for field in ("delivered", "missed", "misjudged", "optimism", "broken", "rows")]
            print(f"{noise:<24}{name:<26}{cells[0]:>10.4f}{cells[1]:>12.4f}{cells[2]:>11.4f}{cells[3]:>10.4f}{cells[4]:>8.2f}{cells[5]:>6.0f}")
    pairs = {
        "the rule as it is": ("proposed, 200", "no re-evaluation, 200"),
        "what it costs: 20 rows less": ("no re-evaluation, 180", "no re-evaluation, 200"),
        "what it earns: 20 re-reads": ("proposed, 200", "no re-evaluation, 180"),
        "the same re-reads, for free": ("proposed, 220", "no re-evaluation, 200"),
        "re-reads left to the end": ("re-reads at the end, 200", "no re-evaluation, 200"),
        "the end instead of early": ("re-reads at the end, 200", "proposed, 200"),
    }
    for field in ("delivered", "optimism"):
        print(f"\ndifference in {field}, paired by table, limit and seed, with the 95% interval over tables")
        for noise in NOISES:
            for label, (a, b) in pairs.items():
                by = [[done[noise, w, lim, s, a][field] - done[noise, w, lim, s, b][field] for lim in LIMITS for s in SEEDS] for w in WORLDS]
                middle, low, high = interval(by)
                ahead = sum(d > 0 for some in by for d in some)
                print(f"{noise:<24}{label:<30}{middle:>+9.4f}   [{low:+.4f}, {high:+.4f}]   higher in {ahead} of {sum(map(len, by))}")
    print("\nthe re-reads: how many, the middle one of them, and how many were of a configuration announced at the end")
    for noise in NOISES:
        for name in ("proposed, 200", "re-reads at the end, 200"):
            some = [done[noise, w, lim, s, name] for w in WORLDS for lim in LIMITS for s in SEEDS]
            print(f"{noise:<24}{name:<26}{statistics.fmean(r['rereads'] for r in some):>6.1f}   at evaluation {statistics.fmean(r['when'] for r in some if r['when']):>4.0f}   {sum(r['useful'] for r in some) / sum(r['rereads'] for r in some):>5.0%} announced, of {statistics.fmean(r['announced'] for r in some):.0f} on the front")


def flipped(differences, draws=RESAMPLES):
    """Two-sided p of the mean of paired differences, by flipping their signs at random."""
    rng, seen = random.Random(0), abs(math.fsum(differences))
    beyond = sum(abs(math.fsum(d if rng.random() < 0.5 else -d for d in differences)) >= seen * (1 - 1e-12) for _ in range(draws))
    return (beyond + 1) / (draws + 1)


def power(workers):
    """The criterion of section 6 of the protocol, on ten tables of its own; one table is one of the nine tests."""
    worlds, names = range(221, 231), ("proposed, 200", "no re-evaluation, 200")
    jobs = [(n, w, LIMITS[w % 2], s, v) for n in ("latency 6%", "latency 35%") for w in worlds for s in range(1, 32) for v in names]
    with ProcessPoolExecutor(workers) as pool:
        done = dict(pool.map(one, jobs, chunksize=8))
    print(f"tables {worlds[0]} to {worlds[-1]}, 31 seeds each; p of the paired difference in optimism, by flipping signs")
    print("settled: p under 0.05 / 9, which Holm asks of the smallest of nine")
    for noise in ("latency 6%", "latency 35%"):
        found = []
        for w in worlds:
            some = [done[noise, w, LIMITS[w % 2], s, names[0]]["optimism"] - done[noise, w, LIMITS[w % 2], s, names[1]]["optimism"] for s in range(1, 32)]
            found.append((statistics.fmean(some), flipped(some)))
        lower = sum(m < 0 and p < 0.05 / 9 for m, p in found)
        higher = sum(m > 0 and p < 0.05 / 9 for m, p in found)
        print(f"{noise:<14} settled as lower in {lower} of 10, as higher in {higher}; under 0.05 alone in {sum(p < 0.05 for _, p in found)}; mean and p: " + ", ".join(f"{m:+.4f} ({p:.4f})" for m, p in found))


def noise():
    release = ROOT / "releases" / "local-01"
    table = load_release(release, space_of(read_manifest(release)), SCENARIOS_V1["realtime"])
    rows = [table.repetitions(config) for config in table.catalogue()]
    print(f"T06: {len(rows)} configurations, {len(rows[0])} repetitions, temperature zero; standard deviation between repetitions")
    for index, name in enumerate(("error", "cost", "latency", "instability")):
        spread = [statistics.stdev(one.objectives[index] for one in some) for some in rows]
        middle = [statistics.fmean(one.objectives[index] for one in some) for some in rows]
        share = [s / m for s, m in zip(spread, middle) if m]
        print(f"{name:<12} varies in {sum(s > 0 for s in spread):>2} of {len(rows)}   largest {max(spread):.4f}   as a share of the mean: median {statistics.median(share or [0]):.3f}, largest {max(share or [0]):.3f}")


if __name__ == "__main__":
    modes = {"noise": noise, "measure": measure, "power": power}
    modes[sys.argv[1]](*map(int, sys.argv[2:]))
