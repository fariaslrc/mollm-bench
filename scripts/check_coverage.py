"""Refuse a run where any single module is below the per-module floor.

A total floor hides one module at forty per cent behind fourteen at ninety-five. The module floor
is lower than the total on purpose: it is a line nothing may fall under, not a target.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

MODULE_FLOOR = 85.00
REPORT = Path(__file__).resolve().parent.parent / "coverage.json"


def main() -> int:
    if not REPORT.exists():
        print(f"no coverage report at {REPORT}; run coverage json first")
        return 1
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    below = {
        name: summary["summary"]["percent_covered"]
        for name, summary in sorted(data["files"].items())
        if summary["summary"]["percent_covered"] < MODULE_FLOOR
    }
    for name, percent in below.items():
        print(f"{name}: {percent:.2f}% is below the module floor of {MODULE_FLOOR:.2f}%")
    return 1 if below else 0


if __name__ == "__main__":
    sys.exit(main())
