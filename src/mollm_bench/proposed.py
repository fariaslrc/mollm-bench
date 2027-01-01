"""The proposed method: decomposition with an inverse model, over a mixed space, under noise.

Three ideas, each answering something the suite made visible.

Decomposition turns one four-objective problem into many single-objective ones, which is what
keeps resolution when Pareto dominance stops separating points. The inverse model learns the map
from objective space back to decision space inside a neighbourhood, so a target on the weight line
becomes a point to try instead of a direction to wander in. And because every evaluation here is a
noisy draw, the leader of a neighbourhood is re-evaluated before it is trusted: under noise,
spending budget on certainty is a move, not a waste.

That re-evaluation is the only one. A proposal lands among the configurations read the fewest
times, as it does for every method of the study (ADR 0045). And every objective
is read on the scale of the front the search believes in, so writing a cost in cents or a latency
in milliseconds changes no choice.

Nothing here imports a solver, and nothing reads the reference truth.

The reasoning is in ``docs/adr/0015-metodo-proposto.md`` and
``docs/adr/0044-metodo-proposto-orcamento-e-escala.md``.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from mollm_bench.external import encode, nearest
from mollm_bench.metrics import nondominated
from mollm_bench.problem import excesses, mean_margins
from mollm_bench.study import START, Oracle

WEIGHT_FLOOR = 1e-6
"""No objective is ever free.

A weight of exactly zero would let a subproblem ignore one objective completely, and the point it
converges to would be unbounded there. The floor keeps it barely alive, which is the usual reading
of Tchebycheff with a zero weight.
"""


def simplex_lattice(objectives: int, divisions: int) -> tuple[tuple[float, ...], ...]:
    """The Das and Dennis lattice: every weight with coordinates on a grid, summing to one.

    For ``m`` objectives and ``H`` divisions there are ``C(H + m - 1, m - 1)`` of them, corners
    included, so every extreme of the front has a subproblem that points at it.
    """
    if objectives < 1:
        raise ValueError(f"a lattice needs at least one objective, got {objectives!r}")
    if divisions < 1:
        raise ValueError(f"a lattice needs at least one division, got {divisions!r}")

    def walk(left: int, slots: int) -> list[list[int]]:
        if slots == 1:
            return [[left]]
        return [
            [first, *rest] for first in range(left + 1) for rest in walk(left - first, slots - 1)
        ]

    return tuple(tuple(part / divisions for part in parts) for parts in walk(divisions, objectives))


def tchebycheff(
    objectives: Sequence[float], weight: Sequence[float], ideal: Sequence[float]
) -> float:
    """The largest weighted distance from the ideal point, which is what a subproblem minimises."""
    if not (len(objectives) == len(weight) == len(ideal)):
        raise ValueError("objectives, weight and ideal must have the same width")
    return max(
        max(value, WEIGHT_FLOOR) * abs(objective - reference)
        for value, objective, reference in zip(weight, objectives, ideal, strict=True)
    )


def better(value: float, violation: float, other_value: float, other_violation: float) -> bool:
    """Feasibility first: a feasible point beats any infeasible one, however good its objectives.

    Among infeasible points the one that violates less wins, which gives a search stuck outside the
    feasible region a direction back into it. A tie never replaces the incumbent: churning the
    population without improving it only costs budget.
    """
    feasible, other_feasible = violation <= 0, other_violation <= 0
    if feasible != other_feasible:
        return feasible
    if not feasible:
        return violation < other_violation
    return value < other_value


@dataclass(frozen=True)
class InverseModel:
    """A ridge least squares map from objective space back to decision space.

    Inside one neighbourhood the relation is close enough to linear to be worth a model, and a
    linear one is the only kind this package can fit without a dependency. The ridge is not a
    detail: neighbourhood points are often nearly collinear, and without it the system is singular
    exactly when the search is doing well.
    """

    coefficients: tuple[tuple[float, ...], ...]

    @classmethod
    def fit(
        cls,
        objectives: Sequence[Sequence[float]],
        decisions: Sequence[Sequence[float]],
        ridge: float = 1e-6,
    ) -> InverseModel:
        rows = [list(map(float, row)) + [1.0] for row in objectives]
        targets = [list(map(float, row)) for row in decisions]
        if not rows:
            raise ValueError("an inverse model needs at least one point")
        if len(rows) != len(targets):
            raise ValueError(f"{len(rows)} objective rows against {len(targets)} decision rows")

        width = len(rows[0])
        normal = [
            [
                sum(row[i] * row[j] for row in rows) + (ridge if i == j else 0.0)
                for j in range(width)
            ]
            for i in range(width)
        ]
        right = [
            [
                sum(row[i] * target[k] for row, target in zip(rows, targets, strict=True))
                for k in range(len(targets[0]))
            ]
            for i in range(width)
        ]
        return cls(coefficients=_solve(normal, right))

    def predict(self, objectives: Sequence[float]) -> tuple[float, ...]:
        row = [*map(float, objectives), 1.0]
        width = len(self.coefficients[0])
        return tuple(
            sum(row[i] * self.coefficients[i][k] for i in range(len(row))) for k in range(width)
        )


class SingularSystem(ValueError):
    """Raised when the fit has no single answer, which is what the ridge is there to prevent."""


def _solve(matrix: list[list[float]], right: list[list[float]]) -> tuple[tuple[float, ...], ...]:
    """Gaussian elimination with partial pivoting, for the small systems a neighbourhood gives."""
    size = len(matrix)
    width = len(right[0])
    augmented = [list(matrix[i]) + list(right[i]) for i in range(size)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            raise SingularSystem(
                "the points carry no information in one direction; fit with a ridge"
            )
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(size):
            if row != column and augmented[row][column] != 0.0:
                factor = augmented[row][column]
                augmented[row] = [
                    value - factor * other
                    for value, other in zip(augmented[row], augmented[column], strict=True)
                ]
    return tuple(tuple(row[size : size + width]) for row in augmented)


@dataclass
class _Belief:
    """What the search knows about one configuration: the mean of its own draws, and how many."""

    config: Mapping[str, Any]
    objectives: tuple[float, ...]
    margins: tuple[tuple[float, ...], ...]

    @property
    def draws(self) -> int:
        return len(self.margins)

    @property
    def excesses(self) -> tuple[float, ...]:
        """How far the mean of the draws breaks each limit (ADR 0037), as the runner reads it."""
        return excesses(mean_margins(self.margins))

    def updated(self, objectives: Sequence[float], margins: Sequence[float]) -> _Belief:
        count = self.draws + 1
        merged = tuple(
            (old * self.draws + new) / count
            for old, new in zip(self.objectives, objectives, strict=True)
        )
        return _Belief(
            config=self.config, objectives=merged, margins=(*self.margins, tuple(margins))
        )


@dataclass(frozen=True)
class _Scale:
    """What a step on each objective, and a break of each limit, is worth to this search.

    Zero is the best value of the front the search believes in and one is its worst, so an
    objective weighs by how far the front stretches along it and not by the unit it is written in.
    A broken limit is a share of the worst break seen of that same limit.
    """

    low: tuple[float, ...]
    widths: tuple[float, ...]
    worst: tuple[float, ...]

    @classmethod
    def of(cls, beliefs: Collection[_Belief]) -> _Scale:
        every = [belief.objectives for belief in beliefs]
        # Before anything looks feasible, everything is all there is to take a scale from.
        legal = [one.objectives for one in beliefs if not any(one.excesses)] or every
        front = nondominated(legal)
        # An objective the front does not vary in takes the range of what looks feasible, and then
        # of everything. One that never varied separates nothing, whatever it is divided by.
        widths = (
            front_width or legal_width or width or 1.0
            for front_width, legal_width, width in zip(
                _ranges(front), _ranges(legal), _ranges(every), strict=True
            )
        )
        return cls(
            low=ideal_point(front),
            widths=tuple(widths),
            worst=tuple(max(column) for column in zip(*(b.excesses for b in beliefs), strict=True)),
        )

    def place(self, objectives: Sequence[float]) -> tuple[float, ...]:
        return tuple(
            (value - low) / width
            for value, low, width in zip(objectives, self.low, self.widths, strict=True)
        )

    def violation(self, broken: Sequence[float]) -> float:
        """Zero when no limit is broken, and never zero when one is."""
        return math.fsum(
            excess / worst for excess, worst in zip(broken, self.worst, strict=True) if excess > 0
        )


def _ranges(points: Sequence[Sequence[float]]) -> tuple[float, ...]:
    return tuple(max(column) - min(column) for column in zip(*points, strict=True))


class _Memory:
    """Everything a run has paid for, and the scale it reads it on."""

    def __init__(self, oracle: Oracle, objectives: int = 4) -> None:
        self._oracle = oracle
        self._objectives = objectives
        self._configs = {oracle.space.canonical_key(one): one for one in oracle.candidates}
        self._scale = _Scale((), (), ())
        self.beliefs: dict[tuple[Any, ...], _Belief] = {}

    def read(self, key: tuple[Any, ...]) -> None:
        """Spend one evaluation. What it says may move the front, and the scale with it."""
        evaluation = self._oracle.evaluate(self._configs[key])
        heard = tuple(evaluation.objectives[: self._objectives])
        known = self.beliefs.get(key)
        self.beliefs[key] = (
            _Belief(self._configs[key], heard, (evaluation.margins,))
            if known is None
            else known.updated(heard, evaluation.margins)
        )
        self._scale = _Scale.of(self.beliefs.values())

    def place(self, key: tuple[Any, ...]) -> tuple[float, ...]:
        """Where a configuration stands, on the scale of the search."""
        return self._scale.place(self.beliefs[key].objectives)

    def judged(self, key: tuple[Any, ...], weight: Sequence[float]) -> tuple[float, float]:
        """How one configuration serves one subproblem: its distance, and how much it breaks."""
        place = self.place(key)
        return (
            tchebycheff(place, weight, ideal=(0.0,) * len(place)),
            self._scale.violation(self.beliefs[key].excesses),
        )


class ProposedMethod:
    """IM-C-MOEA/D over a mixed, measured, noisy space.

    ``reevaluate`` switches off the one rule that distinguishes this method from a constrained
    decomposition method, which is the ablation the protocol asks for. With it off, nothing is
    read twice while something is unread.

    ``inverse`` and ``instability`` switch off the other two components the protocol judges, one
    at a time (ADR 0053). Without the inverse model, a proposal is the incumbent, perturbed. Without
    the instability, the search decides on error, cost and latency, over the lattice of three
    objectives closest in size, and is still measured on all four.
    """

    def __init__(
        self,
        divisions: int = 3,
        neighbourhood: int = 4,
        ridge: float = 1e-6,
        reevaluate: bool = True,
        inverse: bool = True,
        instability: bool = True,
        max_draws: int = 2,
        step: float = 0.15,
    ) -> None:
        if [reevaluate, inverse, instability].count(False) > 1:
            raise ValueError("an ablation removes one component, or its effect belongs to none")
        self.divisions = divisions
        self.neighbourhood = neighbourhood
        self.ridge = ridge
        self.reevaluate = reevaluate
        self.inverse = inverse
        self.instability = instability
        self.max_draws = max_draws
        self.step = step
        removed = [
            name
            for name, kept in (
                ("no_reeval", reevaluate),
                ("no_inverse", inverse),
                ("no_instability", instability),
            )
            if not kept
        ]
        self.name = "_".join(["im_c_moead_mixed", *removed])
        self.version = "3"

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        objectives = 4 if self.instability else 3
        memory = _Memory(oracle, objectives)
        # Three divisions of four objectives are 20 subproblems, and five of three are 21.
        divisions = self.divisions if self.instability else self.divisions + 2
        weights = simplex_lattice(objectives, divisions)
        neighbours = _neighbourhoods(weights, self.neighbourhood)

        # Every method reads the same start. A subproblem more than it has cycles, as below.
        seeds = len(weights) if self.instability else START
        order = [oracle.space.canonical_key(one) for one in oracle.start(seeds)]
        population: list[tuple[Any, ...]] = []
        for index in range(len(weights)):
            key = order[index % len(order)]
            # Fewer measured points than subproblems is the normal case in a small table, so the
            # seeding cycles through them. Handing the same point to a second subproblem is an
            # assignment, not a measurement: paying for it twice would burn the budget before
            # the search began.
            if key not in memory.beliefs:
                if oracle.remaining <= 0:
                    break
                memory.read(key)
            population.append(key)

        # One subproblem per weight, or the budget ended before the population was even seeded.
        # There is nothing to evolve in the second case, and every slot is filled in the first.
        if len(population) < len(weights):
            return [belief.config for belief in memory.beliefs.values()]

        while oracle.remaining > 0:
            for index, weight in enumerate(weights):
                if oracle.remaining <= 0:
                    break
                incumbent = population[index]
                held = [population[other] for other in neighbours[index]]
                if self.reevaluate and wants_certainty(
                    _is_leader(incumbent, held, weight, memory),
                    memory.beliefs[incumbent].draws,
                    self.max_draws,
                ):
                    memory.read(incumbent)
                    continue
                key = self._propose(incumbent, held, weight, memory, oracle)
                memory.read(key)
                for place in (index, *neighbours[index]):
                    if better(
                        *memory.judged(key, weights[place]),
                        *memory.judged(population[place], weights[place]),
                    ):
                        population[place] = key

        return [belief.config for belief in memory.beliefs.values()]

    def _propose(
        self,
        incumbent: tuple[Any, ...],
        held: Sequence[tuple[Any, ...]],
        weight: Sequence[float],
        memory: _Memory,
        oracle: Oracle,
    ) -> tuple[Any, ...]:
        """A point to try: the inverse model where there is data, a perturbation where not."""
        space, rng = oracle.space, oracle.rng
        # Each neighbour once, in a fixed order: that of a set changes from process to process.
        sample = list(dict.fromkeys(held))

        if self.inverse and len(sample) >= 3:
            model = InverseModel.fit(
                [memory.place(key) for key in sample],
                [encode(memory.beliefs[key].config, space) for key in sample],
                ridge=self.ridge,
            )
            vector = model.predict([value * self.step * rng.random() for value in weight])
        else:
            vector = encode(memory.beliefs[incumbent].config, space)

        jittered = [value + rng.gauss(0.0, self.step) for value in vector]
        return space.canonical_key(nearest(jittered, oracle.least_read(), space))


def _is_leader(
    incumbent: tuple[Any, ...],
    held: Sequence[tuple[Any, ...]],
    weight: Sequence[float],
    memory: _Memory,
) -> bool:
    """True when a subproblem's incumbent is the best its neighbourhood has to offer."""
    mine = memory.judged(incumbent, weight)
    return not any(better(*memory.judged(key, weight), *mine) for key in held)


def ideal_point(objectives: Sequence[Sequence[float]]) -> tuple[float, ...]:
    """The best value seen so far on each objective: the reference every weight points at.

    Every objective is minimised, so the ideal is the running minimum. Pointing the weights at the
    worst value instead would send every subproblem away from the front.
    """
    return tuple(min(column) for column in zip(*objectives, strict=True))


def wants_certainty(leading: bool, draws: int, max_draws: int) -> bool:
    """The rule that distinguishes this method: buy certainty about the leader before trusting it.

    Only the leader of a neighbourhood is worth a second draw: it is the point that will be
    reported, and the one whose ranking a lucky draw would have bought. The cap keeps the method
    from spending the whole budget on certainty about a point it already knows.
    """
    return leading and draws < max_draws


def _neighbourhoods(weights: Sequence[Sequence[float]], size: int) -> tuple[tuple[int, ...], ...]:
    """The ``size`` nearest subproblems of each subproblem, itself excluded."""
    result = []
    for index, weight in enumerate(weights):
        distances = sorted(
            (
                sum((a - b) ** 2 for a, b in zip(weight, other, strict=True)),
                position,
            )
            for position, other in enumerate(weights)
            if position != index
        )
        result.append(tuple(position for _, position in distances[:size]))
    return tuple(result)
