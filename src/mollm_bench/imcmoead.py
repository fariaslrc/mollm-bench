"""IM-C-MOEA/D, the published method the proposed one starts from, as a baseline.

L. R. C. Farias and A. F. R. Araújo, "An inverse modeling constrained multi-objective
evolutionary algorithm based on decomposition", IEEE SMC, 2024. Its code is MATLAB, in PlatEMO
(Y. Tian, R. Cheng, X. Zhang and Y. Jin, IEEE Computational Intelligence Magazine, 2017), and its
operator adapts the one of IM-MOEA. Every other baseline runs from its own library (ADR 0013); this
one has none in Python, so it is ported from the published code and held to it: fed the same random
draws and the same answers, it proposes the same points (``tests/test_imcmoead.py``).

Being a port, it keeps what the original does even where one might do otherwise. Those places say
"as published". What this suite changes is only where the points come from: a proposal is snapped
to a measured configuration among the least read, as it is for every method (ADR 0045), and the
method learns from the configuration that was measured.

The reasoning is in ``docs/adr/0041-porte-do-im-c-moead.md``.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import accumulate
from typing import Any

from mollm_bench.external import AskTellAdapter
from mollm_bench.problem import excesses
from mollm_bench.proposed import WEIGHT_FLOOR, simplex_lattice
from mollm_bench.study import Oracle

GP_NOISE = 0.01**2
"""Noise variance of the Gaussian process. Fixed, as published: nothing is fitted."""

MODELLED = 3
"""How many decision variables each inverse model moves, as published."""

MUTATION_INDEX = 20
"""Distribution index of the polynomial mutation, as published."""

CLUSTERING_ROUNDS = 100
"""Where the clustering gives up, which is the default of the toolbox the original calls."""


def weight_vectors(count: int, objectives: int) -> tuple[tuple[float, ...], ...]:
    """At most ``count`` weights, spread evenly in one layer, or in two when one is too coarse.

    With fewer divisions than objectives a single layer has weights only on the border, so a
    second one, shrunk towards the centre, takes whatever room is left.
    """

    def largest(room: int) -> int:
        divisions = 0
        while math.comb(divisions + objectives, objectives - 1) <= room:
            divisions += 1
        return divisions

    outer = max(1, largest(count))
    layers = list(simplex_lattice(objectives, outer))
    inner = largest(count - len(layers)) if outer < objectives else 0
    if inner:
        shift = 1 / (2 * objectives)
        layers += [
            tuple(value / 2 + shift for value in weight)
            for weight in simplex_lattice(objectives, inner)
        ]
    return tuple(tuple(max(value, WEIGHT_FLOOR) for value in weight) for weight in layers)


def inverse_step(
    x: Sequence[float], y: Sequence[float], targets: Sequence[float]
) -> tuple[list[float], list[float]]:
    """Mean and variance of the Gaussian process that maps one objective to one decision variable.

    With a linear kernel, a zero mean and a fixed noise, the posterior is a line through the
    origin, and no matrix has to be solved.
    """
    precision = math.fsum(value * value for value in x) + GP_NOISE
    slope = math.fsum(a * b for a, b in zip(x, y, strict=True)) / precision
    return (
        [slope * target for target in targets],
        [GP_NOISE * target * target / precision + GP_NOISE for target in targets],
    )


def cluster(points: Sequence[Sequence[float]], groups: int, rng: random.Random) -> list[int]:
    """k-means with k-means++ seeds: the group of each point, and no group ever empty."""
    seeds = [rng.randrange(len(points))]
    nearest = [_squared(point, points[seeds[0]]) for point in points]
    while len(seeds) < groups:
        reach = list(accumulate(nearest))
        if reach[-1] == 0:
            chosen = rng.randrange(len(points))
        else:
            mark = rng.random() * reach[-1]
            chosen = next((i for i, value in enumerate(reach) if value > mark), len(points) - 1)
        seeds.append(chosen)
        nearest = [
            min(old, _squared(point, points[chosen]))
            for old, point in zip(nearest, points, strict=True)
        ]

    return settle(points, seeds)


def settle(points: Sequence[Sequence[float]], seeds: Sequence[int]) -> list[int]:
    """The groups k-means reaches when its centres start at the points ``seeds`` names.

    A point leaves its group only for one strictly closer. A group left without members takes the
    point that is farthest from its own centre.
    """
    groups = len(seeds)
    centres = [tuple(points[seed]) for seed in seeds]
    labels = [min(range(groups), key=lambda g: _squared(point, centres[g])) for point in points]
    previous, total = labels, math.inf
    for _ in range(CLUSTERING_ROUNDS):
        centres = _centres(points, labels, groups)
        reached = math.fsum(
            _squared(point, centres[label]) for point, label in zip(points, labels, strict=True)
        )
        if reached >= total:
            return previous
        previous, total = list(labels), reached
        labels = [
            _closest(point, label, centres) for point, label in zip(points, labels, strict=True)
        ]
        if labels == previous:
            break
    return labels


def _closest(point: Sequence[float], label: int, centres: Sequence[Sequence[float]]) -> int:
    distances = [_squared(point, centre) for centre in centres]
    best = min(distances)
    return label if distances[label] <= best else distances.index(best)


def _centres(
    points: Sequence[Sequence[float]], labels: list[int], groups: int
) -> list[tuple[float, ...]]:
    """The mean of each group. ``labels`` changes when an empty group has to be given a point."""

    def mean(group: int) -> tuple[float, ...]:
        members = [point for point, label in zip(points, labels, strict=True) if label == group]
        return tuple(math.fsum(column) / len(members) for column in zip(*members, strict=True))

    empty = [group for group in range(groups) if group not in labels]
    centres = [() if group in empty else mean(group) for group in range(groups)]
    for group in empty:
        distances = [
            _squared(point, centres[label]) for point, label in zip(points, labels, strict=True)
        ]
        lonely = distances.index(max(distances))
        if labels.count(labels[lonely]) < 2:
            shared = min(label for label in labels if labels.count(label) > 1)
            lonely = labels.index(shared)
        left = labels[lonely]
        labels[lonely] = group
        centres[group] = tuple(points[lonely])
        centres[left] = mean(left)
    return centres


def _squared(one: Sequence[float], other: Sequence[float]) -> float:
    """Squared distance, added up in plain order.

    Not with ``sum``: from Python 3.12 on it corrects the rounding, and a lattice is so full of
    equal distances that the last bit decides who is a neighbour of whom.
    """
    total = 0.0
    for a, b in zip(one, other, strict=True):
        total += (a - b) * (a - b)
    return total


def penalised(
    objectives: Sequence[Sequence[float]], violations: Sequence[float]
) -> list[tuple[float, ...]]:
    """An infeasible point scores the worst value of each objective plus all it violates."""
    worst = [max(column) for column in zip(*objectives, strict=True)]
    return [
        tuple(value + violation for value in worst) if violation > 0 else tuple(row)
        for row, violation in zip(objectives, violations, strict=True)
    ]


@dataclass(frozen=True)
class _Solution:
    vector: tuple[float, ...]
    objectives: tuple[float, ...]
    violation: float


class InverseModelSolver:
    """The search itself, over the unit cube, in the ask and tell shape of ``external.AskTell``.

    One ``ask`` is one generation. ``rng`` is read in the order the published code reads its own,
    which is what lets a recorded run of it be replayed here.
    """

    def __init__(
        self, dimensions: int, objectives: int, rng: random.Random, population: int, clusters: int
    ) -> None:
        self.weights = weight_vectors(population, objectives)
        if not 1 <= clusters <= len(self.weights):
            raise ValueError(f"{clusters} groups for a population of {len(self.weights)}")
        self.dimensions = dimensions
        self.objectives = objectives
        self.rng = rng
        self.clusters = clusters
        self._neighbours = _neighbours(self.weights, math.ceil(population / 10))
        self._solutions: list[_Solution] = []
        self._ideal: tuple[float, ...] = ()

    @property
    def population(self) -> tuple[tuple[float, ...], ...]:
        return tuple(solution.vector for solution in self._solutions)

    def ask(self) -> list[list[float]]:
        if not self._solutions:
            return self._uniform(len(self.weights))
        labels = cluster(
            [solution.objectives for solution in self._solutions], self.clusters, self.rng
        )
        offspring: list[list[float]] = []
        for group in sorted(set(labels)):
            members = [
                solution
                for solution, label in zip(self._solutions, labels, strict=True)
                if label == group
            ]
            offspring += self._reproduce([self._winner(members) for _ in members])
        return offspring

    def tell(
        self,
        vectors: Sequence[Sequence[float]],
        objectives: Sequence[Sequence[float]],
        constraints: Sequence[Sequence[float]],
    ) -> None:
        told = [
            _Solution(tuple(vector), tuple(values), sum(excesses(margins)))
            for vector, values, margins in zip(vectors, objectives, constraints, strict=True)
        ]
        if not self._solutions:
            self._solutions = told
            self._ideal = tuple(min(column) for column in zip(*objectives, strict=True))
            return
        self._replace(told)

    def _winner(self, members: Sequence[_Solution]) -> _Solution:
        """Two at random, and the one that violates less. A tie goes to the first."""
        first = members[self.rng.randrange(len(members))]
        second = members[self.rng.randrange(len(members))]
        return second if second.violation < first.violation else first

    def _reproduce(self, parents: Sequence[_Solution]) -> list[list[float]]:
        """The inverse models where the group is large enough for them, then the mutation."""
        if len(parents) < 2 * self.objectives:
            children = [list(parent.vector) for parent in parents]
        else:
            children = [
                child
                for objective in range(self.objectives)
                for child in self._from_inverse_models(parents, objective)
            ]
        return self._mutate(children)

    def _from_inverse_models(
        self, parents: Sequence[_Solution], objective: int
    ) -> list[list[float]]:
        """Children placed where a line of targets on one objective says they should be."""
        values = [parent.objectives[objective] for parent in parents]
        low = 1.5 * min(values) - 0.5 * max(values)
        high = 1.5 * max(values) - 0.5 * min(values)
        chosen = self.rng.sample(range(len(parents)), len(parents) // self.objectives)
        targets = [low + (high - low) * i / (len(chosen) - 1) for i in range(len(chosen))]
        children = [list(parents[index].vector) for index in chosen]
        x = [values[index] for index in chosen]
        for variable in self.rng.sample(range(self.dimensions), min(MODELLED, self.dimensions)):
            y = [parents[index].vector[variable] for index in chosen]
            means, variances = inverse_step(x, y, targets)
            width = self.rng.random()
            for child, mean, variance in zip(children, means, variances, strict=True):
                child[variable] = mean + width * math.sqrt(variance) * self.rng.gauss(0.0, 1.0)
        return children

    def _mutate(self, children: list[list[float]]) -> list[list[float]]:
        """A value outside the cube is drawn again; then each one mutates with probability 1/D."""
        fresh, where, how = (self._uniform(len(children)) for _ in range(3))
        power = MUTATION_INDEX + 1
        for i, child in enumerate(children):
            for d, value in enumerate(child):
                if not 0.0 <= value <= 1.0:
                    value = fresh[i][d]
                if where[i][d] < 1 / self.dimensions:
                    u = how[i][d]
                    if u <= 0.5:
                        value += (2 * u + (1 - 2 * u) * (1 - value) ** power) ** (1 / power) - 1
                    else:
                        reach = 2 * (1 - u) + 2 * (u - 0.5) * value**power
                        value += 1 - reach ** (1 / power)
                child[d] = value
        return children

    def _uniform(self, count: int) -> list[list[float]]:
        """``count`` points in the cube, drawn one variable at a time, as published."""
        columns = [[self.rng.random() for _ in range(count)] for _ in range(self.dimensions)]
        return [list(row) for row in zip(*columns, strict=True)]

    def _replace(self, offspring: Sequence[_Solution]) -> None:
        """Each child goes to the subproblem it serves best, and to the neighbours it improves.

        As published, a child is compared with the scores the population had before the
        generation, while its violation is compared with whoever holds the place now. Two children
        that improve the same place therefore leave it to the last one, not to the best one.
        """
        old, new = (
            penalised([one.objectives for one in group], [one.violation for one in group])
            for group in (self._solutions, offspring)
        )
        self._ideal = tuple(min(column) for column in zip(self._ideal, *new, strict=True))
        nadir = [max(column) for column in zip(*old, *new, strict=True)]
        spans = [high - low for high, low in zip(nadir, self._ideal, strict=True)]

        def score(row: Sequence[float], weight: Sequence[float]) -> float:
            """Tchebycheff on normalised objectives. One that does not vary separates nothing."""
            return max(
                (value - low) / span * w if span > 0 else 0.0
                for value, low, span, w in zip(row, self._ideal, spans, weight, strict=True)
            )

        for child, row in zip(offspring, new, strict=True):
            scores = [score(row, weight) for weight in self.weights]
            for place in self._neighbours[scores.index(min(scores))]:
                improves = score(old[place], self.weights[place]) >= scores[place]
                if improves and self._solutions[place].violation >= child.violation:
                    self._solutions[place] = child


def _neighbours(weights: Sequence[Sequence[float]], size: int) -> tuple[tuple[int, ...], ...]:
    """The ``size`` nearest weights of each weight, itself included, as published.

    The root changes no order, except among distances that differ only by rounding. The original
    takes it, and those ties are many.
    """
    result = []
    for weight in weights:
        distances = [math.sqrt(_squared(weight, other)) for other in weights]
        order = sorted(range(len(weights)), key=distances.__getitem__)
        result.append(tuple(order[:size]))
    return tuple(result)


class IMCMOEAD:
    """The baseline of the study.

    ``population`` and ``clusters`` were fixed before any comparison (ADR 0041). Twenty is the
    number of subproblems of the proposed method, and two keeps the ten points per group of the
    published setting, without which its inverse model never runs.
    """

    name = "im_c_moead"
    version = "3, port of PlatEMO d0427d9"

    def __init__(self, population: int = 20, clusters: int = 2) -> None:
        self.population = population
        self.clusters = clusters

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        solver = InverseModelSolver(
            dimensions=len(oracle.space.parameters),
            objectives=4,
            rng=oracle.rng,
            population=self.population,
            clusters=self.clusters,
        )
        adapter = AskTellAdapter(solver, self.name, self.version, start=len(solver.weights))
        return adapter.search(oracle)
