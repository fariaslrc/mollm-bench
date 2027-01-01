"""Check the opened results without the suite: nothing here imports mollm_bench.

The hypervolume comes from pymoo, the Friedman test and the ranks from scipy, and the truth of each
configuration from the published repetitions. Runs in the environment of the solvers:

    python -B docs/evidence/T17h-resultados.py RUNS ABLATIONS RELEASE
"""

import json
import sys
from pathlib import Path

import numpy as np
from pymoo.indicators.hv import HV
from scipy.stats import friedmanchisquare, rankdata, studentized_range

OBJECTIVES = ("error", "cost_per_1k", "latency_p95", "instability")
NAMES = ("model", "prompt_variant", "temperature", "samples", "retriever", "top_k", "chunk_size")
NAMES += ("reranker", "max_steps")
PROPOSED, PLAIN = "im_c_moead_mixed", "im_c_moead_mixed_no_reeval"
PLANNED_TABLES = 9
# Scenarios v1: latency p95, failure rate and cost, typed again here on purpose.
INF = float("inf")
LIMITS = {"realtime": (2.0, 0.02, INF), "batch": (30.0, 0.05, INF), "low_budget": (30.0, 0.05, 1.0)}


def lines(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def same(key, config):
    return all(k == "__inactive__" or k == config[n] for k, n in zip(key, NAMES, strict=True))


def sign_flip(differences, draws=200_000):
    signs = np.random.default_rng(20270101).choice([-1.0, 1.0], size=(draws, len(differences)))
    hits = np.abs(signs @ differences) >= abs(differences.sum()) - 1e-12
    return (hits.sum() + 1) / (draws + 1)


def holm(values):
    """Adjusted p-values; the tables still missing enter as 1."""
    padded = sorted(values) + [1.0] * (PLANNED_TABLES - len(values))
    adjusted = np.minimum(1, np.maximum.accumulate([(9 - i) * p for i, p in enumerate(padded)]))
    return [adjusted[padded.index(p)] for p in values]


runs, ablations, release = lines(sys.argv[1]), lines(sys.argv[2]), Path(sys.argv[3])
records = lines(release / "records.jsonl")
rulers = json.loads((release / "reference.json").read_text(encoding="utf-8"))["scenarios"]
truth = [
    (r["config"], np.array([np.mean([m[o] for m in r["measurements"]]) for o in OBJECTIVES]))
    for r in records
]
failures = [np.mean([m["failure_rate"] for m in r["measurements"]]) for r in records]
found = {}


def read(key):
    text = json.dumps(key)
    if text not in found:
        matches = [point for config, point in truth if same(key, config)]
        assert len(matches) == 1, (key, len(matches))
        found[text] = matches[0]
    return found[text]


def share(points, scenario):
    """Hypervolume over that of the true front, on axes scaled to the unit box."""
    low = np.array(rulers[scenario]["ideal"])
    span = np.array(rulers[scenario]["reference"]) - low
    points = np.array(points)
    return HV(ref_point=np.ones(4))((points - low) / span)


def matrix(source, scenario, field):
    table = {}
    for run in source:
        if run["scenario"] == scenario:
            table.setdefault(run["algorithm"], {})[run["seed"]] = field(run)
    return {name: np.array([by[s] for s in sorted(by)]) for name, by in sorted(table.items())}


worst = 0.0
for run in runs + ablations:
    # The points the run file calls the truth of what was delivered have to be in the release.
    read_again = np.array([read(key) for key in run["announced"]])
    for point in np.array(run["truth"]):
        worst = max(worst, np.abs(read_again - point).max(axis=1).min())
print(f"largest distance between a stored truth and the release: {worst:.2e}")
reval, ablated = {}, {}
for scenario, ruler in rulers.items():
    # Every feasible configuration: the dominated ones add nothing to a hypervolume.
    latency, failure, cost = LIMITS[scenario]
    feasible = [
        p
        for (_, p), f in zip(truth, failures, strict=True)
        if p[2] <= latency and p[1] <= cost and f <= failure
    ]
    assert len(feasible) == ruler["feasible"], (len(feasible), ruler["feasible"])
    delivered = matrix(runs, scenario, lambda r: share(r["truth"], r["scenario"]))
    believed = matrix(runs, scenario, lambda r: share(r["believed"], r["scenario"]))
    total = share(feasible, scenario)
    print(f"\n{scenario}: {len(feasible)} feasible, true front {total:.6f} in the unit box")
    delivered = {k: v / total for k, v in delivered.items()}
    believed = {k: v / total for k, v in believed.items()}
    # Equal deliveries reach here 1e-16 apart; without the rounding that would break ties.
    values = np.round(np.array(list(delivered.values())), 12)
    ranks = rankdata(-values, axis=0).mean(axis=1)
    test = friedmanchisquare(*values)
    k, n = values.shape
    gap = studentized_range.ppf(0.95, k, 1e6) / np.sqrt(2) * np.sqrt(k * (k + 1) / (6 * n))
    print(f"  Friedman {test.statistic:.4f}, p {test.pvalue:.2e}, critical difference {gap:.4f}")
    for (name, row), rank in sorted(zip(delivered.items(), ranks, strict=True), key=lambda x: x[1]):
        mine = ranks[list(delivered).index(PROPOSED)] - rank
        word = "differs" if abs(mine) > gap else "-"
        print(f"  {name:28} mean {row.mean():.4f} rank {rank:.2f} against proposed: {word}")
    error = {k: believed[k] - delivered[k] for k in (PROPOSED, PLAIN)}
    d = error[PROPOSED] - error[PLAIN]
    reval[scenario] = (d.mean(), sign_flip(d), (delivered[PROPOSED] - delivered[PLAIN]).mean())
    for name, row in matrix(
        ablations, scenario, lambda r: share(r["truth"], r["scenario"])
    ).items():
        d = delivered[PROPOSED] - row / total
        ablated.setdefault(name, {})[scenario] = (d.mean(), sign_flip(d))

print("\nreevaluation: belief error, p, Holm, price in delivery")
for (s, (m, p, price)), h in zip(reval.items(), holm([v[1] for v in reval.values()]), strict=True):
    print(f"  {s:11} {m:+.4f} {p:.4f} {h:.4f} {price:+.4f}")
for name, by in ablated.items():
    print(f"\nproposed minus {name}: delivery, p, Holm")
    for (s, (m, p)), h in zip(by.items(), holm([v[1] for v in by.values()]), strict=True):
        print(f"  {s:11} {m:+.4f} {p:.4f} {h:.4f}")
