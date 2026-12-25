"""Refuse a run where any single module is below the per-module floor.

A total floor hides one module at forty per cent behind fourteen at ninety-five. The module floor
is lower than the total on purpose: it is a line nothing may fall under, not a target.

The gate installs no library, so a module that speaks to one cannot be measured there. It is held
to the same floor where the libraries are, by ``scripts/solvers.sh``, which passes ``--libraries``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

MODULE_FLOOR = 85.00
SPEAKS_TO_A_LIBRARY = {"solvers.py"}
REPORT = Path(__file__).resolve().parent.parent / "coverage.json"


def main(argv: list[str]) -> int:
    libraries = "--libraries" in argv
    if not REPORT.exists():
        print(f"no coverage report at {REPORT}; run coverage json first")
        return 1
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    measured = {
        name: summary["summary"]["percent_covered"]
        for name, summary in sorted(data["files"].items())
        if (Path(name.replace("\\", "/")).name in SPEAKS_TO_A_LIBRARY) == libraries
    }
    if not measured:
        print("no module to check: the coverage report does not have the ones this run is about")
        return 1
    below = {name: percent for name, percent in measured.items() if percent < MODULE_FLOOR}
    for name, percent in below.items():
        print(f"{name}: {percent:.2f}% is below the module floor of {MODULE_FLOOR:.2f}%")
    return 1 if below else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
