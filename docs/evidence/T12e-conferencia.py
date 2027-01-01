"""Recompute, without the suite, the numbers the results section takes from the reports.

Delivered hypervolume, belief error and mean ranks of the ten methods, at both budgets, with the
hypervolume of pymoo. The true front comes from the published repetitions.

    python -B docs/evidence/T12e-conferencia.py RUNS_200 RUNS_50 RELEASE
"""

import json
import sys
from pathlib import Path

import numpy as np
from pymoo.indicators.hv import HV
from scipy.stats import rankdata

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.paper_results import BELIEF, DELIVERED, METHODS, REPORTS, read_report  # noqa: E402

OBJECTIVES = ("error", "cost_per_1k", "latency_p95", "instability")
LIMITS = {"realtime": (2.0, 0.02, 1e9), "batch": (30.0, 0.05, 1e9), "low_budget": (30.0, 0.05, 1.0)}
release = Path(sys.argv[3])
rulers = json.loads((release / "reference.json").read_text("utf-8"))["scenarios"]
records = [json.loads(x) for x in (release / "records.jsonl").read_text("utf-8").splitlines()]


def mean(record, name):
    return np.mean([one[name] for one in record["measurements"]])


table = np.array([[mean(r, name) for name in (*OBJECTIVES, "failure_rate")] for r in records])


def volume(points, scenario):
    low = np.array(rulers[scenario]["ideal"])
    span = np.array(rulers[scenario]["reference"]) - low
    return HV(ref_point=np.ones(4))((np.array(points) - low) / span)


whole = {}
for scenario, (latency, failure, cost) in LIMITS.items():
    keep = (table[:, 2] <= latency) & (table[:, 4] <= failure) & (table[:, 1] <= cost)
    whole[scenario] = volume(table[keep, :4], scenario)
for budget, path in (("200", sys.argv[1]), ("50", sys.argv[2])):
    report = read_report(REPORTS / f"hotpotqa-01-{budget}.md")
    got = {}
    with Path(path).open(encoding="utf-8") as handle:
        for run in map(json.loads, handle):
            s = run["scenario"]
            truth = volume(run["truth"], s) / whole[s]
            believed = volume(run["believed"], s) / whole[s]
            got[s, run["algorithm"], run["seed"]] = (truth, believed - truth)
    worst = {"mean": 0.0, "deviation": 0.0, "rank": 0.0}
    for s in LIMITS:
        values = np.array([[got[s, m, seed] for seed in range(1, 32)] for m in METHODS])
        ranks = rankdata(-np.round(values[:, :, 0], 12), axis=0).mean(axis=1)
        for i, method in enumerate(METHODS):
            for j, metric in enumerate((DELIVERED, BELIEF)):
                mine = values[i, :, j].mean(), values[i, :, j].std(ddof=1)
                for name, a, b in zip(worst, mine, report[s, metric, method][1:3], strict=False):
                    worst[name] = max(worst[name], abs(a - float(b)))
            printed = float(report[s, f"{DELIVERED}, rank", method][0])
            worst["rank"] = max(worst["rank"], abs(ranks[i] - printed))
    # The report prints four decimals, and two for the ranks.
    fine = worst["mean"] < 6e-5 and worst["deviation"] < 6e-5 and worst["rank"] < 6e-3
    shown = ", ".join(f"{name} {value:.1e}" for name, value in worst.items())
    print(f"{budget} evaluations, {len(got)} runs: largest differences {shown}: {fine}")
