"""Tests for the port of IM-C-MOEA/D, against the method as its author published it.

``tests/data/imcmoead_tape.json`` holds six runs of the published MATLAB code, unmodified: every
random draw it took, every point it proposed and every answer it got. The port is fed the same
draws and the same answers, and has to propose the same points. The recorder is in
``scripts/matlab/imcmoead``; nothing here needs MATLAB.
"""

import json
import math
import random
from pathlib import Path

import pytest

from mollm_bench.external import encode
from mollm_bench.imcmoead import (
    IMCMOEAD,
    InverseModelSolver,
    _neighbours,
    cluster,
    inverse_step,
    penalised,
    settle,
    weight_vectors,
)
from mollm_bench.proposed import _solve
from mollm_bench.study import run
from tests.test_study import build_problem

TAPE = json.loads(
    (Path(__file__).parent / "data" / "imcmoead_tape.json").read_text(encoding="utf-8")
)
CASES = {case["name"]: case for case in TAPE["cases"]}
TOLERANCE = 1e-9
DRAWS = ("uniform", "normal", "index", "sample")


class Replay:
    """The draws of a recorded run, handed out in order through the methods of ``random.Random``.

    It refuses a draw of another kind, so a port that draws in another order fails where it first
    departs from the original instead of agreeing by accident.
    """

    def __init__(self, entries):
        self.left = []
        for kind, values in entries:
            if kind == "sample":
                self.left.append((kind, tuple(value - 1 for value in values)))
            elif kind in DRAWS:
                self.left.extend((kind, value) for value in values)
        self.left.reverse()

    def _next(self, kind):
        assert self.left, f"the port asks for one more {kind} than the original drew"
        found, value = self.left.pop()
        assert found == kind, f"the port asks for a {kind} where the original drew a {found}"
        return value

    def random(self):
        return self._next("uniform")

    def gauss(self, mu, sigma):
        return mu + sigma * self._next("normal")

    def randrange(self, stop):
        value = self._next("index") - 1
        assert 0 <= value < stop
        return value

    def sample(self, population, k):
        chosen = self._next("sample")
        assert len(chosen) == k and max(chosen) < len(population)
        return [population[index] for index in chosen]


def rows(case, kind):
    return [row for entry, values in case["tape"] if entry == kind for row in values]


def replay(case):
    """Run the port on the draws and the answers of the original, and return both sides."""
    solver = InverseModelSolver(
        dimensions=9,
        objectives=4,
        rng=Replay(case["tape"]),
        population=case["asked"],
        clusters=case["clusters"],
    )
    asked, objectives, constraints = (
        rows(case, kind) for kind in ("ask", "objectives", "constraints")
    )
    decisions = rows(case, "decision") or asked
    proposed = []
    while len(proposed) < len(asked):
        batch = solver.ask()
        start, stop = len(proposed), len(proposed) + len(batch)
        proposed.extend(batch)
        solver.tell(decisions[start:stop], objectives[start:stop], constraints[start:stop])
    return solver, proposed, asked


def largest_gap(one, other):
    assert len(one) == len(other)
    return max(
        abs(a - b) for x, y in zip(one, other, strict=True) for a, b in zip(x, y, strict=True)
    )


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_port_proposes_every_point_the_original_proposed(name):
    _, proposed, asked = replay(CASES[name])

    assert largest_gap(proposed, asked) < TOLERANCE


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_port_draws_exactly_what_the_original_drew(name):
    solver, _, _ = replay(CASES[name])

    assert solver.rng.left == []


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_port_ends_with_the_population_of_the_original(name):
    """The last replacement proposes nothing more, so only the population shows it."""
    solver, _, _ = replay(CASES[name])

    assert largest_gap(solver.population, CASES[name]["final"]) < TOLERANCE


def test_the_recorded_runs_cover_both_ways_of_reproducing_and_repeated_points():
    """A tape that never reached the inverse model would prove nothing about it."""
    drew = {name: {kind for kind, _ in case["tape"]} for name, case in CASES.items()}

    assert "normal" in drew["study"] and "normal" in drew["catalogue"]
    assert "normal" not in drew["defaults"]
    repeated = [tuple(row) for row in rows(CASES["catalogue"], "decision")]
    assert len(set(repeated)) < len(repeated)
    assert any(max(row) > 0 for row in rows(CASES["study"], "constraints"))
    assert {row[1] for row in rows(CASES["free"], "objectives")} == {0.0}


@pytest.mark.parametrize(("asked", "given"), [(20, 20), (24, 24), (30, 30), (35, 35), (100, 84)])
def test_the_weights_are_as_many_as_the_lattice_allows(asked, given):
    weights = weight_vectors(asked, objectives=4)

    assert len(weights) == given
    assert all(math.isclose(sum(weight), 1.0, abs_tol=1e-5) for weight in weights)
    assert all(value > 0 for weight in weights for value in weight)


@pytest.mark.parametrize("asked", sorted(TAPE["neighbours"], key=int))
def test_the_neighbours_are_the_ones_the_original_picks_among_ties(asked):
    """A lattice is full of equal distances, and rounding decides which of them come first.

    Sixty more recorded runs showed it: with 84 points or more, twelve of them departed from the
    original because the distances were added up in another way.
    """
    expected = TAPE["neighbours"][asked]

    found = _neighbours(weight_vectors(int(asked), objectives=4), math.ceil(int(asked) / 10))

    assert [[place + 1 for place in row] for row in found] == expected


def test_the_closed_form_is_the_gaussian_process_it_replaces():
    """Linear kernel, zero mean, noise of 0.01: the same posterior as solving the full system."""
    x, y, targets = [0.4, 1.3, 2.0], [0.2, 0.9, 0.5], [0.1, 1.0, 2.4]
    noise = 0.01**2
    kernel = [
        [a * b + (noise if i == j else 0.0) for j, b in enumerate(x)] for i, a in enumerate(x)
    ]
    weights = _solve([list(row) for row in kernel], [[value] for value in y])

    mean, variance = inverse_step(x, y, targets)

    for target, one, spread in zip(targets, mean, variance, strict=True):
        cross = [target * a for a in x]
        explained = _solve([list(row) for row in kernel], [[value] for value in cross])
        assert one == pytest.approx(sum(c * w[0] for c, w in zip(cross, weights, strict=True)))
        left = target * target - sum(c * e[0] for c, e in zip(cross, explained, strict=True))
        assert spread == pytest.approx(left + noise, abs=1e-9)


def test_the_groups_are_the_ones_of_the_toolbox_when_points_repeat():
    """A measured set repeats points, so ties are the normal case here."""
    for one in TAPE["groupings"]:
        labels = cluster(one["points"], one["groups"], Replay(one["tape"]))

        assert [label + 1 for label in labels] == one["labels"], f"seed {one['seed']}"


def test_a_group_that_empties_on_the_way_is_refilled_as_the_toolbox_does():
    """Rare: fewer than one start in ten thousand. These were found by search."""
    for one in TAPE["emptied"]:
        labels = settle(one["points"], [seed - 1 for seed in one["seeds"]])

        assert [label + 1 for label in labels] == one["labels"]


def test_two_clouds_are_two_groups():
    points = [(0.0, 0.1), (0.1, 0.0), (5.0, 5.1), (5.1, 5.0), (0.0, 0.0)]

    labels = cluster(points, 2, random.Random(3))

    assert labels[0] == labels[1] == labels[4]
    assert labels[2] == labels[3] != labels[0]


def test_every_group_has_a_member_even_when_the_points_repeat():
    """A measured set repeats points, and an empty group would lose its share of the offspring."""
    labels = cluster([(0.0, 0.0)] * 5 + [(1.0, 1.0)], 4, random.Random(1))

    assert set(labels) == {0, 1, 2, 3}


def test_a_point_that_breaks_a_limit_is_pushed_behind_the_worst_one():
    objectives = [(1.0, 4.0), (3.0, 2.0), (0.0, 0.0)]

    assert penalised(objectives, [0.0, 0.0, 0.5]) == [(1.0, 4.0), (3.0, 2.0), (3.5, 4.5)]


def test_a_generation_with_a_single_value_in_every_objective_is_survived():
    """Nothing separates the points, and dividing by their spread would divide by zero."""
    solver = InverseModelSolver(9, 4, random.Random(1), population=20, clusters=2)
    for _ in range(3):
        batch = solver.ask()
        solver.tell(batch, [(1.0, 1.0, 1.0, 1.0)] * len(batch), [(0.0, 0.0, 0.0)] * len(batch))

    assert len(solver.population) == 20


def test_more_groups_than_points_is_refused():
    with pytest.raises(ValueError, match="21 groups"):
        InverseModelSolver(9, 4, random.Random(1), population=20, clusters=21)


def test_the_method_spends_the_budget_of_the_study_and_says_which_code_it_follows():
    result = run(IMCMOEAD(), build_problem(), budget=200, seed=1)

    assert result.evaluations == 200
    assert result.algorithm == "im_c_moead"
    assert "PlatEMO d0427d9" in result.version


def test_the_method_learns_from_the_configurations_that_were_measured(monkeypatch):
    """The original stores the point it evaluated, and the proposed method does the same."""
    solvers = []

    class Kept(InverseModelSolver):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            solvers.append(self)

    monkeypatch.setattr("mollm_bench.imcmoead.InverseModelSolver", Kept)
    problem = build_problem()
    run(IMCMOEAD(), problem, budget=60, seed=1)

    measured = {encode(config, problem.space) for config in problem.catalogue()}
    assert set(solvers[0].population) <= measured


def test_the_same_seed_gives_the_same_run_and_another_seed_another():
    method, problem = IMCMOEAD(), build_problem()

    first = run(method, problem, budget=60, seed=4)

    assert run(method, problem, budget=60, seed=4) == first
    assert run(method, problem, budget=60, seed=5).history != first.history


def test_a_budget_smaller_than_the_population_is_spent_and_survived():
    assert run(IMCMOEAD(), build_problem(), budget=7, seed=1).evaluations == 7


def test_the_groups_of_the_study_always_leave_one_large_enough_for_the_inverse_model():
    """Twenty points in two groups: one of them has ten or more, and the model needs eight."""
    method = IMCMOEAD()

    assert math.ceil(method.population / method.clusters) >= 2 * 4
    assert method.population / method.clusters == 100 / 10
