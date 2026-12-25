"""The ten tables of T17e for each noise, judged by the code of the report. About four minutes.

    python docs/evidence/T17f-conferencia.py

Ten tables, and not nine: Holm then counts ten tests, a little harsher than the design.
"""

import importlib.util, sys, re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "docs/evidence")]
t = importlib.import_module("T17e-reavaliacao")
from mollm_bench.reevaluation import Paired, judge

N = ("proposed, 200", "no re-evaluation, 200")
if __name__ == "__main__":
    noises = ("latency 6%", "latency 35%")
    worlds = range(221, 231)
    jobs = [
        (n, w, t.LIMITS[w % 2], s, v)
        for n in noises
        for w in worlds
        for s in range(1, 32)
        for v in N
    ]
    with ProcessPoolExecutor(8) as pool:
        done = dict(pool.map(t.one, jobs, chunksize=8))
    text = (ROOT / "docs/evidence/T17e-reavaliacao.txt").read_text(encoding="utf-8")
    for n in noises:
        tables = {}
        for w in worlds:
            d = {
                f: tuple(
                    done[n, w, t.LIMITS[w % 2], s, N[0]][f]
                    - done[n, w, t.LIMITS[w % 2], s, N[1]][f]
                    for s in range(1, 32)
                )
                for f in ("optimism", "delivered")
            }
            tables[str(w), "x"] = Paired(
                tuple(range(1, 32)), 200, d["optimism"], d["delivered"], {}
            )
        v = judge(tables)
        line = next(l for l in text.splitlines() if l.startswith(n) and "settled as lower" in l)
        old = re.findall(r"([+-]\d\.\d{4}) \((\d\.\d{4})\)", line)
        new = [(f"{o.belief:+.4f}", f"{o.p_value:.4f}") for o in v.tables.values()]
        print(
            n,
            "| mean and p equal to T17e:",
            sum(a == b for a, b in zip(old, new)),
            "of",
            len(old),
            "| apart:",
            [(a, b) for a, b in zip(old, new) if a != b],
        )
        print(
            "   family of",
            len(tables),
            "| supported",
            v.supported,
            "contradicted",
            v.count("contradicted"),
            "unresolved",
            v.count("unresolved"),
            "|",
            v.outcome,
        )
