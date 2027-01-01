"""Run the ten methods of the study on a release, without showing how any of them did.

    python scripts/comparison.py run releases/hotpotqa-01 --out runs/hotpotqa-01 --workers 4
    python scripts/comparison.py collect releases/hotpotqa-01 --out runs/hotpotqa-01

``run`` writes one file per run, so it can stop and go on, and prints only counts and times. Nothing
about performance is printed: the protocol was fixed before the data, and nobody should see half of
a comparison while the other half can still be changed. ``collect`` joins the files in a fixed order
for ``python -m mollm_bench.report``, and refuses while a single run is missing.

The methods of pymoo and BoTorch need the optional extra, in the versions of
``scripts/solvers-versions.txt``. The others need nothing.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mollm_bench import __version__, solvers
from mollm_bench.imcmoead import IMCMOEAD
from mollm_bench.proposed import ProposedMethod
from mollm_bench.release import load_release, read_manifest, space_of
from mollm_bench.scenarios import scenario
from mollm_bench.study import (
    Algorithm,
    RandomSearch,
    ReducedGrid,
    read_results,
    run,
    write_results,
)

METHODS: dict[str, Callable[[], Algorithm]] = {
    "random_search": RandomSearch,
    "reduced_grid": ReducedGrid,
    "nsga2": solvers.NSGA2,
    "nsga3": solvers.NSGA3,
    "sms_emoa": solvers.SMSEMOA,
    "parego": solvers.ParEGO,
    "qnehvi": solvers.QNEHVI,
    "im_c_moead": IMCMOEAD,
    "im_c_moead_mixed": ProposedMethod,
    "im_c_moead_mixed_no_reeval": lambda: ProposedMethod(reevaluate=False),
}
"""The ten methods of ADR 0039, by the name each one signs its runs with."""

ABLATIONS: dict[str, Callable[[], Algorithm]] = {
    "im_c_moead_mixed_no_inverse": lambda: ProposedMethod(inverse=False),
    "im_c_moead_mixed_no_instability": lambda: ProposedMethod(instability=False),
}
"""Outside the ten, and only run when asked for by name (ADR 0053)."""

EVERY = METHODS | ABLATIONS

SCENARIOS = ("realtime", "batch", "low_budget")
BUDGETS = (200, 50)
SEEDS = tuple(range(1, 32))


class Job(NamedTuple):
    method: str
    scenario: str
    budget: int
    seed: int

    def file(self, out: Path) -> Path:
        return out / str(self.budget) / self.scenario / f"{self.method}-{self.seed:02d}.jsonl"


def jobs(
    methods: Sequence[str] = tuple(METHODS),
    scenarios: Sequence[str] = SCENARIOS,
    budgets: Sequence[int] = BUDGETS,
    seeds: Sequence[int] = SEEDS,
) -> list[Job]:
    """Every run asked for, in the order the results are joined in."""
    return [
        Job(method, name, budget, seed)
        for budget in budgets
        for name in scenarios
        for method in methods
        for seed in seeds
    ]


def execute(release: Path, out: Path, job: Job) -> float:
    """Make one run and store it whole. Returns the seconds it took, and nothing else."""
    space = space_of(read_manifest(release))
    problem = load_release(release, space, scenario(job.scenario))
    began = time.perf_counter()
    result = run(EVERY[job.method](), problem, budget=job.budget, seed=job.seed)
    seconds = time.perf_counter() - began
    if result.algorithm != job.method:
        raise ValueError(f"{job.method} signed its run as {result.algorithm}")
    if result.evaluations != job.budget:
        raise ValueError(f"{job} spent {result.evaluations} evaluations")

    target = job.file(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Written aside and renamed, so a file that exists is a run that ended.
    partial = target.with_suffix(".partial")
    write_results(partial, [result])
    conditions = {
        "seconds": round(seconds, 3),
        "suite": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
    }
    target.with_suffix(".json").write_text(json.dumps(conditions) + "\n", encoding="utf-8")
    partial.replace(target)
    return seconds


def pending(out: Path, wanted: Sequence[Job]) -> list[Job]:
    return [job for job in wanted if not job.file(out).exists()]


def run_all(release: Path, out: Path, wanted: Sequence[Job], workers: int) -> int:
    """Run what is missing. A run that fails is named and does not stop the others."""
    missing = pending(out, wanted)
    print(f"{len(wanted) - len(missing)} of {len(wanted)} runs already there", flush=True)
    failed = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        waiting = {pool.submit(execute, release, out, job): job for job in missing}
        for done, future in enumerate(as_completed(waiting), start=1):
            job = waiting[future]
            error = future.exception()
            if error is not None:
                failed += 1
                print(f"FAILED {tuple(job)}: {error!r}", flush=True)
            elif done % 50 == 0 or future.result() > 60:
                print(f"{done} of {len(missing)}, last {future.result():.1f} s", flush=True)
    print(f"{len(pending(out, wanted))} runs missing, {failed} failed")
    return 1 if failed else 0


def collect(out: Path, wanted: Sequence[Job]) -> list[Any]:
    """Every run in a fixed order, or a refusal that says how many are missing."""
    missing = pending(out, wanted)
    if missing:
        raise SystemExit(f"refused: {len(missing)} runs missing, the first is {tuple(missing[0])}")
    results = []
    for job in wanted:
        (result,) = read_results(job.file(out))
        found = Job(result.algorithm, result.scenario, result.budget, result.seed)
        if found != job:
            raise SystemExit(f"refused: {job.file(out)} holds {tuple(found)}")
        conditions = job.file(out).with_suffix(".json")
        suite = json.loads(conditions.read_text(encoding="utf-8"))["suite"]
        if suite != __version__:
            raise SystemExit(f"refused: {conditions} was made by suite {suite}")
        results.append(result)
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("run", "collect"))
    parser.add_argument("release", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--methods", nargs="+", choices=tuple(EVERY), default=tuple(METHODS))
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument("--budgets", nargs="+", type=int, default=BUDGETS)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--workers", type=int, default=1)
    chosen = parser.parse_args(argv)
    wanted = jobs(chosen.methods, chosen.scenarios, chosen.budgets, chosen.seeds)
    if chosen.action == "run":
        return run_all(chosen.release, chosen.out, wanted, chosen.workers)
    for budget in chosen.budgets:
        one = [job for job in wanted if job.budget == budget]
        path = chosen.out / f"runs-{budget}.jsonl"
        write_results(path, collect(chosen.out, one))
        print(f"{len(one)} runs in {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
