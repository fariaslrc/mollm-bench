"""What the runs are measured against, fixed by the table alone.

Every configuration was measured, so the true front of a table is known before any algorithm
runs. That is more than most studies have, and it settles three choices at once: where the
hypervolume stops, which front IGD+ is measured to, and how far a method is from the best
possible answer. None of the three depends on which methods were compared.

A yardstick belongs to one task and one scenario, because the limits decide who is in the table.

    python -m mollm_bench.yardstick releases/some-release

writes the reference of every published scenario into the release, to be read by anyone. The
report refuses a release without it, or whose reference does not follow from the records.

The reasoning is in ``docs/adr/0043-analise-por-tarefa-e-cenario.md``.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

from mollm_bench.metrics import hypervolume, nadir, nondominated, same_points
from mollm_bench.problem import TabularProblem
from mollm_bench.release import IncompatibleRelease, load_release, read_manifest, space_of
from mollm_bench.scenarios import SCENARIOS_V1, SCENARIOS_VERSION, DegenerateScenario

REFERENCE_NAME = "reference.json"

MARGIN = 0.1
"""How far beyond the worst of the front the hypervolume stops, as a share of the range.

At the worst value itself, the extremes of the front would be worth nothing. Far beyond it, they
would be worth more than everything between them.
"""


@dataclass(frozen=True)
class Yardstick:
    """The true front of a table, its best value on each objective, and where volume stops."""

    ideal: tuple[float, ...]
    reference: tuple[float, ...]
    front: tuple[tuple[float, ...], ...]

    @cached_property
    def worth(self) -> float:
        """The hypervolume of the true front, in raw units: the most a run can deliver."""
        return hypervolume(self.front, self.reference)

    def share(self, points: Sequence[Sequence[float]]) -> float:
        """The hypervolume of ``points`` as a share of what the table allows.

        One is the whole true front. What a run delivers never passes it; what a run believes may.
        """
        return hypervolume(points, self.reference) / self.worth

    def scaled(self, points: Sequence[Sequence[float]]) -> tuple[tuple[float, ...], ...]:
        """``points`` with the ideal at zero and the reference at one, on every objective.

        A distance adds objectives up. In raw units the seconds of latency would decide it alone.
        """
        return tuple(
            tuple(
                (value - low) / (high - low)
                for value, low, high in zip(point, self.ideal, self.reference, strict=True)
            )
            for point in points
        )

    def without_instability(self) -> Yardstick:
        """The same table read by error, cost and latency."""
        return Yardstick(
            ideal=self.ideal[:-1],
            reference=self.reference[:-1],
            front=nondominated(without_instability(self.front)),
        )


def without_instability(points: Sequence[Sequence[float]]) -> tuple[tuple[float, ...], ...]:
    """The points without their last objective, to be read by the yardstick that has none."""
    return tuple(tuple(point[:-1]) for point in points)


def yardstick_of(problem: TabularProblem) -> Yardstick:
    """The yardstick of one table. It reads the means of every configuration, and no run."""
    read = [problem.reference(config) for config in problem.catalogue()]
    feasible = [one.objectives for one in read if one.feasible]
    if not feasible:
        raise DegenerateScenario(
            f"no configuration is feasible under {problem.scenario.name!r}, "
            "so there is no front to measure against"
        )
    front = nondominated(feasible)
    ideal = tuple(min(column) for column in zip(*front, strict=True))
    worst = nadir(front)
    # An objective the front does not vary in takes the range of the feasible configurations, and
    # one they do not vary in either takes 1. A range of zero would leave no volume at all.
    ranges = (
        (high - low) or (top - low) or 1.0
        for low, high, top in zip(ideal, worst, nadir(feasible), strict=True)
    )
    reference = tuple(high + MARGIN * range_ for high, range_ in zip(worst, ranges, strict=True))
    return Yardstick(ideal=ideal, reference=reference, front=front)


def _describe(release: Path) -> dict[str, Any]:
    """What the reference file of this release has to say, worked out from its records."""
    space = space_of(read_manifest(release))
    scenarios: dict[str, Any] = {}
    for name, limits in SCENARIOS_V1.items():
        problem = load_release(release, space, limits)
        read = [problem.reference(config) for config in problem.catalogue()]
        try:
            ruler = yardstick_of(problem)
        except DegenerateScenario:
            scenarios[name] = None
            continue
        scenarios[name] = {
            "configurations": len(read),
            "feasible": sum(one.feasible for one in read),
            "front": len(ruler.front),
            "ideal": list(ruler.ideal),
            "reference": list(ruler.reference),
        }
    return {"margin": MARGIN, "scenarios_version": SCENARIOS_VERSION, "scenarios": scenarios}


def write_yardsticks(release: Path) -> Mapping[str, Any]:
    """Write the reference of every published scenario into the release, and return it."""
    found = _describe(Path(release))
    text = json.dumps(found, indent=2, sort_keys=True) + "\n"
    (Path(release) / REFERENCE_NAME).write_text(text, encoding="utf-8", newline="\n")
    return found


def check_yardsticks(release: Path) -> tuple[str, ...]:
    """What in the reference file does not follow from the records; empty when everything does."""
    file = Path(release) / REFERENCE_NAME
    if not file.exists():
        return (
            f"{release} has no {REFERENCE_NAME}; "
            f"write it with: python -m mollm_bench.yardstick {release}",
        )
    expected = _describe(Path(release))
    try:
        stored = json.loads(file.read_text(encoding="utf-8"))
        return tuple(
            f"{name}: the reference written does not follow from the records"
            for name, ruler in expected["scenarios"].items()
            if not _same(stored["scenarios"][name], ruler)
        )
    except (KeyError, TypeError, ValueError) as error:
        raise IncompatibleRelease(f"{file} is not a readable reference: {error}") from error


def _same(stored: Mapping[str, Any] | None, expected: Mapping[str, Any] | None) -> bool:
    if stored is None or expected is None:
        return stored is expected
    points = ("ideal", "reference")
    return same_points([stored[name] for name in points], [expected[name] for name in points])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m mollm_bench.yardstick",
        description="Write into a finished release what the runs over it are measured against.",
    )
    parser.add_argument("release", type=Path)
    release = parser.parse_args(argv).release
    for name, ruler in write_yardsticks(release)["scenarios"].items():
        if ruler is None:
            print(f"{name}: no configuration is feasible")
            continue
        print(
            f"{name}: {ruler['feasible']} of {ruler['configurations']} feasible, "
            f"{ruler['front']} on the front, "
            f"reference {', '.join(f'{value:.6g}' for value in ruler['reference'])}"
        )
    print(release / REFERENCE_NAME)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
