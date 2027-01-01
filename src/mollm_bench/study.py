"""Running a study: an enforced budget, a hidden truth, and a seed that reproduces everything.

This is where RQ2 becomes measurable. An algorithm sees an :class:`Oracle`: a counted, noisy view
of the measured set, with no way to reach the reference mean. It reports the configurations it
believes in, and the runner reads those same configurations twice, once as the algorithm saw them
and once against the reference truth. The gap between the two fronts is the belief error.

Nothing here imports a solver. Third-party baselines enter as adapters that satisfy
:class:`Algorithm`, behind an optional extra, so the package itself keeps no runtime dependency
and an offline gate stays offline.

The reasoning is in ``docs/adr/0012-execucao-do-estudo.md``.
"""

from __future__ import annotations

import functools
import json
import random
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from mollm_bench.metrics import hypervolume, nondominated, same_points
from mollm_bench.problem import (
    Evaluation,
    TabularProblem,
    UnknownConfiguration,
    excesses,
    mean_margins,
)
from mollm_bench.release import decode_value, encode_value

ALGORITHM_STREAM_OFFSET = 10_000_019
"""Distance between the seed of the noise and the seed an algorithm samples from.

Two streams, one seed. What an algorithm samples never moves the noise it is served.
"""

START = 20
"""How many configurations a method reads before it learns anything.

It is the population of the evolutionary methods and the number of subproblems of the proposed
one. They all begin with the same ones, which :meth:`Oracle.start` draws (ADR 0052).
"""


class BudgetSpent(RuntimeError):
    """Raised when an algorithm asks for one evaluation more than it was given.

    The budget is enforced rather than trusted. An algorithm that overspends would be compared
    against others on a different budget, and no table would show it.
    """


@dataclass(frozen=True)
class Observation:
    """One draw: what the algorithm asked for and what it got back."""

    key: tuple[Any, ...]
    objectives: tuple[float, float, float, float]
    margins: tuple[float, float, float]

    @property
    def feasible(self) -> bool:
        return sum(excesses(self.margins)) == 0


class Algorithm(Protocol):
    """What a baseline or a proposed method has to be.

    ``search`` spends the oracle and returns the configurations it believes in. Every one of them
    must have been evaluated: believing is not free, or an algorithm would believe in the whole
    catalogue at no cost.
    """

    name: str
    version: str

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]: ...


class Oracle:
    """The only thing an algorithm may touch.

    It counts, it refuses past the budget, it draws noisy repetitions, and it has no path to the
    reference mean. The absence is the design: an algorithm that could read the truth would answer
    RQ2 by assuming its conclusion.
    """

    def __init__(
        self,
        problem: TabularProblem,
        budget: int,
        rng: random.Random,
        algorithm_rng: random.Random | None = None,
    ) -> None:
        if budget < 1:
            raise ValueError(f"a run needs at least one evaluation, got {budget!r}")
        self._problem = problem
        self._budget = int(budget)
        self._noise = rng.getrandbits(64)
        self._history: list[Observation] = []
        self._candidates = problem.catalogue()
        self._readings = {problem.space.canonical_key(one): 0 for one in self._candidates}
        self.rng = algorithm_rng if algorithm_rng is not None else random.Random(rng.random())

    @property
    def candidates(self) -> tuple[dict[str, Any], ...]:
        """The measured set. Searching outside it would spend budget on points that do not exist."""
        return self._candidates

    def least_read(self) -> tuple[dict[str, Any], ...]:
        """The candidates this run read the fewest times: the unread, while there are any.

        This is where a point goes when it is not the algorithm that names it: a vector snapped to
        the table, a draw at random. Reading a known point again is free to be a decision, through
        :meth:`evaluate`, and never an accident of the table (ADR 0045).
        """
        fewest = min(self._readings.values())
        return tuple(
            one
            for one, count in zip(self._candidates, self._readings.values(), strict=True)
            if count == fewest
        )

    def start(self, size: int = START) -> tuple[dict[str, Any], ...]:
        """The first configurations of every method that learns: a draw without repetition.

        Each library would spread its own start over the cube, and the nearest measured point to a
        uniform vector is not a uniform measured point. The seed alone decides this draw, so that
        what one method gains over another comes from what it does next (ADR 0052). It costs
        nothing to ask, and each reading is paid for as any other.
        """
        order = list(self._candidates)
        random.Random(f"{self._noise}|start").shuffle(order)
        return tuple(order[:size])

    @property
    def space(self):
        """The space the candidates are spelled in. An adapter needs it to encode a point.

        It carries no measurement and no reference value, so exposing it widens nothing.
        """
        return self._problem.space

    @property
    def budget(self) -> int:
        return self._budget

    @property
    def spent(self) -> int:
        return len(self._history)

    @property
    def remaining(self) -> int:
        return self._budget - self.spent

    @property
    def history(self) -> tuple[Observation, ...]:
        return tuple(self._history)

    def evaluate(self, config: Mapping[str, Any]) -> Evaluation:
        """One noisy draw of one measured configuration, charged to the budget.

        The seed, the configuration and how many times it was read before decide the draw, and the
        rest of the run does not. Two methods that read the same configuration on the same seed
        are told the same, whatever each of them read on the way (ADR 0052).
        """
        if self.remaining <= 0:
            raise BudgetSpent(f"the budget of {self._budget} evaluations is spent")
        key = self._problem.space.canonical_key(config)
        spelled = json.dumps([encode_value(value) for value in key])
        # Seeded by a text, which Python digests the same way in every process and system. A
        # configuration that was never measured is refused below, before it counts for anything.
        draw = random.Random(f"{self._noise}|{self._readings.get(key, 0)}|{spelled}")
        evaluation = self._problem.evaluate(config, draw)
        self._readings[key] += 1
        self._history.append(
            Observation(
                key=key,
                objectives=evaluation.objectives,
                margins=evaluation.margins,
            )
        )
        return evaluation


@dataclass(frozen=True)
class RunResult:
    """One algorithm, one table, one seed: everything needed to redo and to analyse it.

    The table is a task read under the limits of a scenario.

    ``believed`` is the front the algorithm announced: of the configurations it handed back, those
    that look feasible and nondominated in its own draws. ``announced`` names them. ``truth`` is
    what that announcement delivers: the same configurations, and no others, read against the
    reference, without the ones that break a limit there (ADR 0037).
    """

    algorithm: str
    version: str
    task: str
    scenario: str
    seed: int
    budget: int
    evaluations: int
    believed: tuple[tuple[float, ...], ...]
    truth: tuple[tuple[float, ...], ...]
    feasible_believed: int
    infeasible_believed: int
    history: tuple[Observation, ...]
    announced: tuple[tuple[Any, ...], ...]
    false_feasible: int

    def belief_error(self, reference: Sequence[float]) -> float:
        """Believed hypervolume minus true hypervolume. Positive is optimism."""
        return hypervolume(self.believed, reference) - hypervolume(self.truth, reference)


def run(algorithm: Algorithm, problem: TabularProblem, budget: int, seed: int) -> RunResult:
    """Run one algorithm once and read its answer twice, as it saw it and as it is."""
    oracle = Oracle(
        problem,
        budget=budget,
        rng=random.Random(seed),
        algorithm_rng=random.Random(seed + ALGORITHM_STREAM_OFFSET),
    )
    believed_configs = list(algorithm.search(oracle))

    seen: dict[tuple[Any, ...], list[Observation]] = {}
    for observed in oracle.history:
        seen.setdefault(observed.key, []).append(observed)

    beliefs: dict[tuple[Any, ...], Observation] = {}
    infeasible: set[tuple[Any, ...]] = set()
    for config in believed_configs:
        key = problem.space.canonical_key(config)
        draws = seen.get(key)
        if not draws:
            raise ValueError(
                "the algorithm believes in a configuration it never evaluated; "
                "believing costs budget"
            )
        belief = _believed(draws)
        if belief.feasible:
            beliefs[key] = belief
        else:
            infeasible.add(key)

    # The announcement is closed here, before the reference is opened. A dominated point that
    # turned out to be good was not announced, and gets no credit for it.
    believed, announced = _announce(beliefs)
    delivered = _deliver(announced, functools.partial(_reference, problem))

    return RunResult(
        algorithm=algorithm.name,
        version=algorithm.version,
        task=problem.task,
        scenario=problem.scenario.name,
        seed=int(seed),
        budget=int(budget),
        evaluations=oracle.spent,
        believed=believed,
        truth=nondominated(delivered),
        feasible_believed=len(beliefs),
        infeasible_believed=len(infeasible),
        history=oracle.history,
        announced=announced,
        false_feasible=len(announced) - len(delivered),
    )


def _announce(
    beliefs: Mapping[tuple[Any, ...], Observation],
) -> tuple[tuple[tuple[float, ...], ...], tuple[tuple[Any, ...], ...]]:
    """The front of what looks feasible, and every configuration that sits on it."""
    front = nondominated([belief.objectives for belief in beliefs.values()])
    on_front = set(front)
    return front, tuple(key for key, one in beliefs.items() if one.objectives in on_front)


def _reference(problem: TabularProblem, key: tuple[Any, ...]) -> Evaluation:
    names = (parameter.name for parameter in problem.space.parameters)
    return problem.reference(dict(zip(names, key, strict=True)))


def _deliver(
    announced: Iterable[tuple[Any, ...]], reference: Callable[[tuple[Any, ...]], Evaluation]
) -> list[tuple[float, ...]]:
    """What an announcement is worth: its own configurations, read by the reference (ADR 0037)."""
    read = [reference(key) for key in announced]
    return [one.objectives for one in read if one.feasible]


def promises(
    result: RunResult, problem: TabularProblem
) -> tuple[tuple[tuple[float, ...], tuple[float, ...] | None], ...]:
    """Each announced configuration as the run believed it, next to what the reference says.

    ``None`` stands for a configuration that breaks a limit there: whoever picks it gets nothing.
    """
    draws: dict[tuple[Any, ...], list[Observation]] = {key: [] for key in result.announced}
    for observed in result.history:
        if observed.key in draws:
            draws[observed.key].append(observed)
    pairs = []
    for key, seen in draws.items():
        actual = _reference(problem, key)
        pairs.append((_believed(seen).objectives, actual.objectives if actual.feasible else None))
    return tuple(pairs)


def deliveries(
    result: RunResult, problem: TabularProblem
) -> tuple[tuple[tuple[float, ...], ...], ...]:
    """What the run would have delivered had it stopped after each of its evaluations.

    The rule is the one :func:`run` applies at the end, over everything evaluated so far. It is
    the same for every method, and the last front is ``truth`` for those that hand back all they
    evaluated.
    """
    reference = functools.cache(functools.partial(_reference, problem))
    draws: dict[tuple[Any, ...], list[Observation]] = {}
    beliefs: dict[tuple[Any, ...], Observation] = {}
    path = []
    for observed in result.history:
        draws.setdefault(observed.key, []).append(observed)
        beliefs[observed.key] = _believed(draws[observed.key])
        _, announced = _announce({key: one for key, one in beliefs.items() if one.feasible})
        path.append(nondominated(_deliver(announced, reference)))
    return tuple(path)


def check_run(result: RunResult, problem: TabularProblem) -> None:
    """Refuse a run whose announcement is not worth, on this table, what the run recorded."""
    try:
        delivered = _deliver(result.announced, functools.partial(_reference, problem))
    except (UnknownConfiguration, ValueError) as error:
        raise _another_table(result) from error
    broken = len(result.announced) - len(delivered)
    if broken != result.false_feasible or not same_points(nondominated(delivered), result.truth):
        raise _another_table(result)


def _another_table(result: RunResult) -> ValueError:
    return ValueError(
        f"{result.algorithm!r} on {result.task!r}, {result.scenario!r}, seed {result.seed} was "
        "not made on this table: what it announced is not worth here what it recorded"
    )


def _believed(draws: Sequence[Observation]) -> Observation:
    """What the algorithm knows about one configuration: the mean of its own draws.

    Not the last draw, and not the best: an algorithm that spends budget re-evaluating a point
    knows it better, and the belief has to reward that or noise-aware search would be invisible.
    """
    width = len(draws[0].objectives)
    objectives = tuple(
        sum(draw.objectives[index] for draw in draws) / len(draws) for index in range(width)
    )
    margins = mean_margins([draw.margins for draw in draws])
    return Observation(key=draws[0].key, objectives=objectives, margins=margins)


def run_study(
    algorithms: Sequence[Algorithm],
    problems: Mapping[str, TabularProblem],
    budget: int,
    seeds: Sequence[int],
) -> tuple[RunResult, ...]:
    """Every algorithm, on every scenario, on every seed, in a fixed order."""
    results = []
    for scenario in sorted(problems):
        for algorithm in algorithms:
            for seed in seeds:
                results.append(run(algorithm, problems[scenario], budget=budget, seed=seed))
    return tuple(results)


class RandomSearch:
    """Uniform sampling of the measured set, without replacement, until the budget is gone.

    The reference every method has to beat. A proposal that does not is not a contribution.
    Drawing with replacement, as version 1 did, would make it easier to beat for no reason.
    """

    name = "random_search"
    version = "3"

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        chosen: list[Mapping[str, Any]] = []
        while oracle.remaining > 0:
            config = oracle.rng.choice(oracle.least_read())
            oracle.evaluate(config)
            chosen.append(config)
        return chosen


class ReducedGrid:
    """A deterministic sweep of the measured set, in even steps, with no repetition.

    It answers a question random search cannot: how much of the result is the budget alone. The
    steps take the whole table whatever the budget. From the top down, as version 1 went, a budget
    smaller than the table would never meet the models that were collected last.
    """

    name = "reduced_grid"
    version = "2"

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        chosen: list[Mapping[str, Any]] = []
        rows = len(oracle.candidates)
        steps = min(oracle.budget, rows)
        for step in range(steps):
            config = oracle.candidates[step * rows // steps]
            oracle.evaluate(config)
            chosen.append(config)
        return chosen


def write_results(path: Path, results: Iterable[RunResult]) -> None:
    """One JSON object a line, so a run can be appended and a reviewer can read it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for result in results:
            handle.write(json.dumps(_as_record(result), sort_keys=True) + "\n")


def read_results(path: Path) -> tuple[RunResult, ...]:
    """Read back exactly what :func:`write_results` wrote."""
    results = []
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                results.append(_from_record(json.loads(line)))
    return tuple(results)


def _as_record(result: RunResult) -> dict[str, Any]:
    return {
        "algorithm": result.algorithm,
        "version": result.version,
        "task": result.task,
        "scenario": result.scenario,
        "seed": result.seed,
        "budget": result.budget,
        "evaluations": result.evaluations,
        "believed": [list(point) for point in result.believed],
        "truth": [list(point) for point in result.truth],
        "feasible_believed": result.feasible_believed,
        "infeasible_believed": result.infeasible_believed,
        "history": [
            {
                "key": [encode_value(value) for value in observed.key],
                "objectives": list(observed.objectives),
                "margins": list(observed.margins),
            }
            for observed in result.history
        ],
        "announced": [[encode_value(value) for value in key] for key in result.announced],
        "false_feasible": result.false_feasible,
    }


def _from_record(record: Mapping[str, Any]) -> RunResult:
    if "announced" not in record:
        raise ValueError(
            "this run was recorded before ADR 0037: it does not say which configurations it "
            "announced, and its fronts follow the old rule. Run the study again"
        )
    if "task" not in record:
        raise ValueError(
            "this run was recorded before ADR 0043: it does not say which task it searched, and "
            "each task is tested on its own. Run the study again"
        )
    return RunResult(
        algorithm=record["algorithm"],
        version=record["version"],
        task=record["task"],
        scenario=record["scenario"],
        seed=record["seed"],
        budget=record["budget"],
        evaluations=record["evaluations"],
        believed=tuple(tuple(point) for point in record["believed"]),
        truth=tuple(tuple(point) for point in record["truth"]),
        feasible_believed=record["feasible_believed"],
        infeasible_believed=record["infeasible_believed"],
        history=tuple(
            Observation(
                key=tuple(decode_value(value) for value in observed["key"]),
                objectives=tuple(observed["objectives"]),
                margins=tuple(observed["margins"]),
            )
            for observed in record["history"]
        ),
        announced=tuple(tuple(decode_value(value) for value in key) for key in record["announced"]),
        false_feasible=record["false_feasible"],
    )
