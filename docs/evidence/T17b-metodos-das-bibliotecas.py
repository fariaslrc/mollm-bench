"""The five library baselines at the size of the study: do they complete, how long, what they deliver.

    pip install -e ".[solvers]" -c scripts/solvers-versions.txt
    python docs/evidence/T17b-metodos-das-bibliotecas.py forms      # the plain qNEHVI against its log form
    python docs/evidence/T17b-metodos-das-bibliotecas.py real       # the one real table so far, T06
    python docs/evidence/T17b-metodos-das-bibliotecas.py made-up    # three tables nobody had seen
    python docs/evidence/T17b-metodos-das-bibliotecas.py units      # what the unit of a limit changes

``forms`` settles a rule of ADR 0046 and reads no performance. On the real table none is read
either: only whether a method completes. The made-up tables are those of T16, with other seeds. This
is no result about any method on real data, and it chose nothing: the rule was committed first.
"""

import dataclasses, importlib.util, random, statistics, sys, time, warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
BUDGET, WORLDS, LIMITS = 200, (13, 14, 15), (2.0, 30.0)


def methods():
    from mollm_bench import solvers
    from mollm_bench.imcmoead import IMCMOEAD
    from mollm_bench.proposed import ProposedMethod
    from mollm_bench.study import RandomSearch, ReducedGrid

    library = (solvers.QNEHVI, solvers.ParEGO, solvers.SMSEMOA, solvers.NSGA3, solvers.NSGA2)
    ours = (IMCMOEAD, RandomSearch, ReducedGrid, ProposedMethod, lambda: ProposedMethod(reevaluate=False))
    names = ("qnehvi", "parego", "sms_emoa", "nsga3", "nsga2", "im_c_moead", "random_search", "reduced_grid", "proposed", "proposed, no re-evaluation")
    return dict(zip(names, library + ours, strict=True))


NAMES = tuple(methods())


def t16():
    spec = importlib.util.spec_from_file_location("t16", Path(__file__).with_name("T16-metodo-proposto.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def with_failures(world, relative):
    """A table of T16 where some configurations also fail, under the limits of ``realtime``."""
    from mollm_bench.problem import Scenario, TabularProblem
    from mollm_bench.scenarios import SCENARIOS_V1

    class Relative(Scenario):
        """The same limits, each margin as a share of its limit instead of seconds and rates."""

        def margins(self, one):
            limits = (self.max_latency_p95, self.max_failure_rate, 1.0)
            return tuple(margin / limit for margin, limit in zip(super().margins(one), limits))

    module, rng = t16(), random.Random(f"failures {world}")
    rows = {}
    for key, readings in module.rows(world).items():
        rate = rng.choice((0.0, 0.0, 0.01, 0.03, 0.05, 0.10))
        rows[key] = [dataclasses.replace(one, failure_rate=rate) for one in readings]
    limits = dataclasses.asdict(SCENARIOS_V1["realtime"])
    return TabularProblem(rows, module.SPACE, (Relative if relative else Scenario)(**limits), task="made-up")


def one(job):
    from mollm_bench.release import load_release, read_manifest, space_of
    from mollm_bench.scenarios import SCENARIOS_V1
    from mollm_bench.study import run
    from mollm_bench.yardstick import yardstick_of

    warnings.simplefilter("ignore")  # the library recommends the log form of qNEHVI; when it is used is in ADR 0046
    kind, name, table, seed = job
    if kind == "real":
        release = ROOT / "releases" / "local-01"
        problem = load_release(release, space_of(read_manifest(release)), SCENARIOS_V1[table])
    elif kind == "made-up":
        problem = t16().problem(table[0], False, table[1])
    else:
        problem = with_failures(*table)
    draws = by_log = 0
    if name in ("qnehvi", "parego"):
        from mollm_bench import solvers

        choose = solvers.best_of

        def watched(values, rng):
            nonlocal draws
            draws += values.count(max(values)) > 1
            return choose(values, rng)

        solvers.best_of = watched
    if name == "qnehvi":
        forms = solvers.QNEHVI.acquisitions

        def counted(*args, **terms):
            nonlocal by_log
            for order, form in enumerate(forms(*args, **terms)):
                by_log += order
                yield form

        solvers.QNEHVI.acquisitions = counted
    failed = []
    if name in ("qnehvi", "parego"):
        warnings.filterwarnings("always", message="a fit failed")
        warnings.showwarning = lambda message, *rest, **more: failed.append(str(message))
    start = time.perf_counter()
    result = run(methods()[name](), problem, BUDGET, seed)
    minutes = (time.perf_counter() - start) / 60
    reads = Counter(seen.key for seen in result.history)
    counts = [reads[key] for key in map(problem.space.canonical_key, problem.catalogue())]
    feasible = [at for at, seen in enumerate(result.history, start=1) if seen.feasible]
    found = dict(
        version=result.version, evaluations=result.evaluations, rows=len(reads), table=len(counts), draws=draws,
        by_log=by_log, first=feasible[0] if feasible else BUDGET + 1,
        spread=max(counts) - min(counts), minutes=minutes, failed=len(failed), path=repr([seen.key for seen in result.history]),
    )
    if kind != "real":
        ruler = yardstick_of(problem)
        found["share"] = ruler.share(result.truth)
        found["optimism"] = ruler.share(result.believed) - found["share"]
    return job, found


def compare(job):
    """One run of qNEHVI in which, at every tenth step, the log form is asked about the same choices."""
    import torch
    from botorch.utils.sampling import manual_seed
    from mollm_bench import solvers
    from mollm_bench.study import run

    warnings.simplefilter("ignore")
    (_, name, table, seed), step, now = job, solvers.START, {}
    found = dict(same=[], zero=[], plain=[], log=[])
    forms, choose, start = solvers.QNEHVI.acquisitions, solvers.best_of, time.perf_counter()

    def watched(self, model, seen, seed, **terms):
        nonlocal step
        step += 1
        now.update(tried=forms(self, model, seen, seed, **terms), points=[], built=0, seed=seed, start=time.perf_counter())
        for form in now["tried"]:
            now["built"] += 1

            def kept(points, form=form):
                now["points"].append(points)
                return form(points)

            yield kept

    def chosen(values, rng):
        if now["built"] == 2:
            found["zero"].append(len(set(values)))
        elif step % 10 == 0:
            middle = time.perf_counter()
            with torch.no_grad(), manual_seed(now["seed"]):
                log = next(now["tried"])
                theirs = [value for points in now["points"] for value in log(points).tolist()]
            found["same"].append(values[theirs.index(max(theirs))] == max(values))
            found["plain"].append(middle - now["start"])
            found["log"].append(time.perf_counter() - middle)
        return choose(values, rng)

    solvers.QNEHVI.acquisitions, solvers.best_of = watched, chosen
    try:
        run(solvers.QNEHVI(), t16().problem(table[0], False, table[1]), int(name), seed)
    finally:
        solvers.QNEHVI.acquisitions, solvers.best_of = forms, choose
    return job, {**found, "minutes": (time.perf_counter() - start) / 60}


def forms(workers, budget=BUDGET):
    tables = [(world, limit) for limit in LIMITS for world in (101, 102, 103)]
    done = measure([("forms", str(budget), table, 1) for table in tables], workers, compare)
    print(f"qNEHVI on tables 101 to 103, {budget} evaluations of 432 rows, seed 1; performance not read")
    print("every tenth step, the log form is asked about the same choices, with draws of its own from the same seed")
    print(f"{'table':<8}{'latency':>8}{'steps compared':>16}{'same choice':>13}{'steps at zero':>15}{'values of the log form there':>30}{'plain, s':>10}{'log, s':>8}")
    for job, r in sorted(done.items(), key=lambda pair: (pair[0][2][1], pair[0][2][0])):
        print(
            f"{job[2][0]:<8}{job[2][1]:>6.0f} s{len(r['same']):>16}{sum(r['same']):>13}{len(r['zero']):>15}{f'''{min(r['zero'])} to {max(r['zero'])}''' if r['zero'] else '-':>30}"
            f"{statistics.fmean(r['plain']):>10.1f}{statistics.fmean(r['log']):>8.1f}"
        )
    print(f"in all: {sum(sum(r['same']) for r in done.values())} of {sum(len(r['same']) for r in done.values())} the same; zero everywhere in {sum(len(r['zero']) for r in done.values())} of {len(done) * (budget - 20)} steps")


def measure(jobs, workers, one=one):
    done = {}
    with ProcessPoolExecutor(workers) as pool:
        for future in as_completed([pool.submit(one, job) for job in jobs]):
            job, found = future.result()
            done[job] = found
            print(f"{len(done)} of {len(jobs)}: {job[1]}, {found['minutes']:.1f} min", file=sys.stderr, flush=True)
    return done


def real(workers):
    names, scenarios = NAMES[:5], ("realtime", "batch", "low_budget")
    done = measure([("real", name, scenario, 1) for name in names for scenario in scenarios], workers)
    print(f"the table of T06, {BUDGET} evaluations, three scenarios, seed 1; performance not read")
    print(f"{'':<14}{'completed':>10}{'rows read':>12}{'most minus least reads':>25}{'fits that failed':>18}{'longest, min':>14}   version")
    for name in names:
        runs = [done["real", name, scenario, 1] for scenario in scenarios]
        print(
            f"{name:<14}{sum(r['evaluations'] == BUDGET for r in runs):>5} of 3{min(r['rows'] for r in runs):>6} of {runs[0]['table']}"
            f"{max(r['spread'] for r in runs):>25}{sum(r['failed'] for r in runs):>18}{max(r['minutes'] for r in runs):>14.1f}   {runs[0]['version']}"
        )


def made_up(workers):
    tables = [(world, limit) for world in WORLDS for limit in LIMITS]
    done = measure([("made-up", name, table, 1) for name in NAMES for table in tables], workers)
    print(f"tables {WORLDS}, latency up to {LIMITS[0]:.0f} s and up to {LIMITS[1]:.0f} s, {BUDGET} evaluations of 432 rows, seed 1: 6 runs a method")
    print(f"{'':<28}{'delivered':>10}{'2 s':>8}{'30 s':>8}{'worst':>8}{'optimism':>10}{'proposed ahead':>16}{'rows read':>11}{'first feasible':>16}{'longest, min':>14}")
    for name in NAMES:
        runs = {table: done["made-up", name, table, 1] for table in tables}
        share = {table: found["share"] for table, found in runs.items()}
        ahead = sum(done["made-up", "proposed", table, 1]["share"] > share[table] for table in tables)
        by = [statistics.fmean(share[world, limit] for world in WORLDS) for limit in LIMITS]
        print(
            f"{name:<28}{statistics.fmean(share.values()):>10.3f}{by[0]:>8.3f}{by[1]:>8.3f}{min(share.values()):>8.3f}{statistics.fmean(r['optimism'] for r in runs.values()):>10.3f}"
            f"{ahead:>11} of 6{min(r['rows'] for r in runs.values()):>11}{max(r['first'] for r in runs.values()):>16}{max(r['minutes'] for r in runs.values()):>14.1f}"
        )
    steps = [done["made-up", "qnehvi", table, 1] for table in tables]
    print("steps of qNEHVI, of 180, where the plain form was zero everywhere and the log form decided: " + ", ".join(str(r["by_log"]) for r in steps))
    for name in ("qnehvi", "parego"):
        print(f"ties {name} had to draw: {sum(done['made-up', name, table, 1]['draws'] for table in tables)} in 1080 steps; fits that failed: {sum(done['made-up', name, table, 1]['failed'] for table in tables)}")
    print("first feasible: the evaluation that found the first one, in the latest of the six runs")


def units(workers):
    names, seeds = ("nsga2", "nsga3", "sms_emoa", "im_c_moead", "proposed"), range(1, 6)
    done = measure([("units", name, (world, relative), seed) for name in names for world in WORLDS for relative in (False, True) for seed in seeds], workers)
    print("the same tables with configurations that also fail, under the limits of realtime: 2 s and 2% of failures")
    print("margins in seconds and rates, as the suite hands them out, against the same margins as a share of the limit")
    print(f"{'':<14}{'runs that change':>18}{'delivered, raw':>16}{'relative':>10}{'relative ahead':>16}")
    for name in names:
        raw, relative = ([done["units", name, (world, kind), seed] for world in WORLDS for seed in seeds] for kind in (False, True))
        changed = sum(a["path"] != b["path"] for a, b in zip(raw, relative))
        ahead = sum(b["share"] > a["share"] + 1e-12 for a, b in zip(raw, relative))
        behind = sum(a["share"] > b["share"] + 1e-12 for a, b in zip(raw, relative))
        print(f"{name:<14}{changed:>12} of 15{statistics.fmean(r['share'] for r in raw):>16.3f}{statistics.fmean(r['share'] for r in relative):>10.3f}{ahead:>10} to {behind}")


if __name__ == "__main__":
    modes = {"forms": forms, "real": real, "made-up": made_up, "units": units}
    modes[sys.argv[1]](*map(int, sys.argv[2:] or ["6"]))
