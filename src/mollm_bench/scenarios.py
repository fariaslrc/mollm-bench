"""The named scenarios and the check that keeps them from being decorative.

A scenario is a published contract: three hard limits, fixed once and versioned, so that two
papers that both say ``realtime`` are comparing the same region. The limits live here rather than
in each study's script, because a threshold chosen after seeing the results is not a constraint,
it is a conclusion.

The check exists for the other failure, the quiet one. A limit no configuration violates reads as
a constraint in the text and changes nothing in the data; a limit every configuration violates
leaves the study with nothing to search. Both make a constrained study a story about an
unconstrained one, and neither is visible in a table of hypervolumes.

The reasoning behind the thresholds and the check is in ``docs/adr/0011-cenarios-nomeados.md``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from mollm_bench.problem import Measurement, Scenario, mean_measurement

SCENARIOS_VERSION = "v1"

SCENARIOS_V1: Mapping[str, Scenario] = MappingProxyType(
    {
        "realtime": Scenario(
            name="realtime",
            max_latency_p95=2.0,
            max_failure_rate=0.02,
            max_cost_per_1k=None,
        ),
        "batch": Scenario(
            name="batch",
            max_latency_p95=30.0,
            max_failure_rate=0.05,
            max_cost_per_1k=None,
        ),
        "low_budget": Scenario(
            name="low_budget",
            max_latency_p95=30.0,
            max_failure_rate=0.05,
            max_cost_per_1k=1.0,
        ),
    }
)

CONSTRAINT_NAMES = ("g1 latency_p95", "g2 failure_rate", "g3 cost_per_1k")


class UnknownScenario(LookupError):
    """Raised for a name no published scenario carries.

    Falling back to an unconstrained default would let a typo turn a constrained study into an
    unconstrained one, and the tables would not show it.
    """


class DegenerateScenario(ValueError):
    """Raised when a scenario decides nothing, or decides everything, over a given set."""


@dataclass(frozen=True)
class ScenarioCheck:
    """What one scenario does to one set of measured configurations."""

    name: str
    configurations: int
    feasible: int
    borderline: int
    binding: tuple[bool, bool, bool]

    @property
    def feasibility_rate(self) -> float:
        return self.feasible / self.configurations

    @property
    def problems(self) -> tuple[str, ...]:
        """Every reason this scenario is unusable over this set, in words. Empty when healthy."""
        reasons: list[str] = []
        if self.feasible == 0:
            reasons.append(
                f"no configuration out of {self.configurations} is feasible, "
                "so the scenario leaves nothing to search"
            )
        if not any(self.binding):
            reasons.append(
                "no limit excludes any configuration, so the scenario constrains nothing "
                "and its results are those of an unconstrained study"
            )
        return tuple(reasons)

    @property
    def degenerate(self) -> bool:
        return bool(self.problems)

    def raise_if_degenerate(self) -> None:
        """Turn the report into a refusal. The caller chooses when that is right.

        A collection still in progress may legitimately be degenerate; a published release may
        not, which is why the check reports and only the caller refuses.
        """
        if self.degenerate:
            raise DegenerateScenario(f"scenario {self.name!r}: " + "; ".join(self.problems))


def scenario(name: str) -> Scenario:
    """The published scenario of that name."""
    try:
        return SCENARIOS_V1[name]
    except KeyError:
        known = ", ".join(sorted(SCENARIOS_V1))
        raise UnknownScenario(
            f"unknown scenario {name!r}; the published ones are {known}"
        ) from None


def check_scenario(limits: Scenario, repetitions: Iterable[Sequence[Measurement]]) -> ScenarioCheck:
    """Measure what ``limits`` does to a set of configurations, one group of repetitions each.

    Feasibility is read off the reference mean, because a scenario is a property of the
    configuration and not of a draw. A configuration whose repetitions disagree is counted as
    borderline as well: under noise it sits on the boundary, and an algorithm will see it on both
    sides.
    """
    groups = [tuple(group) for group in repetitions]
    if not groups:
        raise ValueError("a scenario check needs at least one configuration")
    if any(len(group) == 0 for group in groups):
        raise ValueError("every configuration must carry at least one repetition")

    feasible = 0
    borderline = 0
    excluded = [False, False, False]
    for group in groups:
        violations = limits.violations(mean_measurement(group))
        if sum(violations) == 0:
            feasible += 1
        for index, excess in enumerate(violations):
            if excess > 0:
                excluded[index] = True
        sides = {sum(limits.violations(one)) == 0 for one in group}
        if len(sides) > 1:
            borderline += 1

    return ScenarioCheck(
        name=limits.name,
        configurations=len(groups),
        feasible=feasible,
        borderline=borderline,
        binding=(excluded[0], excluded[1], excluded[2]),
    )


def check_scenarios(
    repetitions: Iterable[Sequence[Measurement]],
) -> dict[str, ScenarioCheck]:
    """Run every published scenario over the same set, which is what a release report needs."""
    groups = [tuple(group) for group in repetitions]
    return {name: check_scenario(limits, groups) for name, limits in SCENARIOS_V1.items()}
