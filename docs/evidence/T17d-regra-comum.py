"""Every method before and after ADR 0045, on six made-up tables nobody had seen, 200 evaluations.

    python docs/evidence/T17d-regra-comum.py

"Before" is the package of commit c40a0da, read from the history of the repository and run as it
was; a shallow clone has to fetch it. The tables are those of T16, with other seeds. This is no
result about any method on real data, and it chose nothing: the rule was committed first.
"""

import importlib.util, io, statistics, subprocess, sys, tarfile, tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORLDS, LIMITS, SEEDS = (7, 8, 9, 10, 11, 12), (2.0, 30.0), (1, 2, 3, 4, 5)
NAMES = ("random_search", "reduced_grid", "im_c_moead", "proposed", "proposed, no re-evaluation")
state = {}


def use(source):
    """Load one version of the package in this process, and the tables on top of it."""
    sys.path.insert(0, source)
    import mollm_bench.proposed

    assert Path(mollm_bench.proposed.__file__).is_relative_to(source)
    spec = importlib.util.spec_from_file_location("t16", Path(__file__).with_name("T16-metodo-proposto.py"))
    state["t16"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(state["t16"])


def one(job):
    from mollm_bench import external
    from mollm_bench.imcmoead import IMCMOEAD
    from mollm_bench.proposed import ProposedMethod
    from mollm_bench.study import RandomSearch, ReducedGrid, run
    from mollm_bench.yardstick import yardstick_of

    world, limit, name, seed = job
    make = dict(zip(NAMES, (RandomSearch, ReducedGrid, IMCMOEAD, ProposedMethod, lambda: ProposedMethod(reevaluate=False))))
    gaps, real = [], external.nearest

    def nearest(vector, candidates, space):
        """How far a proposal lands from the vector asked for, inside the cube."""
        chosen = real(vector, candidates, space)
        asked = [min(1.0, max(0.0, value)) for value in vector]
        gaps.append(sum((a - b) ** 2 for a, b in zip(asked, external.encode(chosen, space))) ** 0.5)
        return chosen

    external.nearest = nearest
    problem = state["t16"].problem(world, False, limit)
    result = run(make[name](), problem, 200, seed)
    reads, ruler = Counter(seen.key for seen in result.history), yardstick_of(problem)
    share = ruler.share(result.truth)
    return job, dict(
        share=share, optimism=ruler.share(result.believed) - share, rows=len(reads), most=max(reads.values()),
        path=repr([(seen.key, seen.objectives) for seen in result.history]),
        early=statistics.fmean(gaps[:50]) if gaps else None, late=statistics.fmean(gaps[-50:]) if gaps else None,
    )


def measure(source):
    jobs = [(w, lim, n, s) for n in NAMES for w in WORLDS for lim in LIMITS for s in SEEDS]
    with ProcessPoolExecutor(7, initializer=use, initargs=(str(source),)) as pool:
        yield from pool.map(one, jobs, chunksize=4)


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    archive = subprocess.run(["git", "archive", "c40a0da", "src"], cwd=ROOT, capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as folder:
        tarfile.open(fileobj=io.BytesIO(archive)).extractall(folder, filter="data")
        with ThreadPoolExecutor(2) as both:
            before, after = both.map(lambda s: dict(measure(s)), (Path(folder).resolve() / "src", ROOT / "src"))

    def pick(found, name, field):
        return [found[w, lim, name, s][field] for w in WORLDS for lim in LIMITS for s in SEEDS]

    print("share of the true front delivered, mean of 60 runs, and how many of the 200 readings were of distinct rows")
    print(f"{'':<30}{'before':>8}{'after':>8}{'worst after':>13}{'optimism':>10}{'rows before':>13}{'rows after':>12}{'most reads':>12}{'same runs':>12}")
    for name in NAMES:
        mean = lambda found, field: statistics.fmean(pick(found, name, field))
        same = sum(a == b for a, b in zip(pick(before, name, "path"), pick(after, name, "path")))
        print(
            f"{name:<30}{mean(before, 'share'):>8.3f}{mean(after, 'share'):>8.3f}{min(pick(after, name, 'share')):>13.3f}"
            f"{mean(after, 'optimism'):>10.3f}{mean(before, 'rows'):>13.0f}{mean(after, 'rows'):>12.0f}"
            f"{max(pick(before, name, 'most')):>7} -> {max(pick(after, name, 'most'))}{same:>6} of 60"
        )
    print("\nruns where the proposed method delivers more, of 60")
    for name in NAMES[:3]:
        wins = [sum(a > b for a, b in zip(pick(f, "proposed", "share"), pick(f, name, "share"))) for f in (before, after)]
        print(f"against {name:<22}{wins[0]:>4} before {wins[1]:>4} after")
    print("\ndistance from the vector im_c_moead asked for to the row it got, first and last 50 proposals")
    for title, found in (("before", before), ("after", after)):
        print(f"{title:<8}{statistics.fmean(pick(found, 'im_c_moead', 'early')):>6.3f}{statistics.fmean(pick(found, 'im_c_moead', 'late')):>8.3f}")
