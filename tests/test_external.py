"""Tests for the adapters that let a third-party solver search the measured set.

No solver is installed here, and none ever will be in the gate: the package has no runtime
dependency and the gate runs offline. What is tested is the contract the adapters hold up, with a
stand-in solver, plus the refusal when the library really is absent.
"""

import random
import sys
import types

import pytest

from mollm_bench.external import (
    AskTellAdapter,
    MissingSolver,
    encode,
    nearest,
    pymoo_adapter,
    require,
)
from mollm_bench.imcmoead import IMCMOEAD
from mollm_bench.proposed import ProposedMethod
from mollm_bench.space import SEARCH_SPACE_V1, InactiveValue
from mollm_bench.study import RandomSearch, ReducedGrid, run
from tests.test_proposed import wide_world
from tests.test_space import base_config
from tests.test_study import build_problem, measurement


class Scripted:
    """A stand-in for a library solver, in the ask and tell shape pymoo already speaks."""

    def __init__(self, proposals):
        self.proposals = [list(vector) for vector in proposals]
        self.told = []

    def ask(self):
        if not self.proposals:
            return []
        return [self.proposals.pop(0)]

    def tell(self, vectors, objectives, constraints):
        self.told.append((tuple(tuple(v) for v in vectors), tuple(objectives), tuple(constraints)))


def test_a_configuration_encodes_to_a_vector_of_the_width_of_the_space():
    vector = encode(base_config(), SEARCH_SPACE_V1)

    assert len(vector) == len(SEARCH_SPACE_V1.parameters)


def test_every_coordinate_of_an_encoded_point_lies_in_the_unit_interval():
    vector = encode(base_config(), SEARCH_SPACE_V1)

    assert all(0.0 <= value <= 1.0 for value in vector)


def test_two_configurations_that_differ_only_where_nothing_acts_encode_alike():
    """The encoding agrees with the canonical form, or a point would have two places."""
    one = base_config(retriever="none", top_k=5, chunk_size=512, reranker=1)
    other = base_config(retriever="none", top_k=20, chunk_size=256, reranker=0)

    assert encode(one, SEARCH_SPACE_V1) == encode(other, SEARCH_SPACE_V1)


def test_an_inactive_slot_encodes_to_its_own_value():
    config = base_config(retriever="none")
    canonical = SEARCH_SPACE_V1.canonical(config)
    assert canonical["top_k"] is InactiveValue

    vector = encode(config, SEARCH_SPACE_V1)
    index = [p.name for p in SEARCH_SPACE_V1.parameters].index("top_k")

    assert vector[index] == 0.0


def test_the_ends_of_a_continuous_domain_encode_to_zero_and_one():
    low = encode(base_config(temperature=0.0), SEARCH_SPACE_V1)
    high = encode(base_config(temperature=1.0), SEARCH_SPACE_V1)
    index = [p.name for p in SEARCH_SPACE_V1.parameters].index("temperature")

    assert low[index] == 0.0
    assert high[index] == 1.0


def test_a_vector_that_is_a_measured_point_snaps_to_that_point():
    problem = build_problem()
    catalogue = problem.catalogue()
    target = catalogue[2]

    assert nearest(encode(target, SEARCH_SPACE_V1), catalogue, SEARCH_SPACE_V1) == target


def two_point_catalogue():
    """Only two measured points, so that "between" and "tied" mean what they say."""
    table = {"cot": (measurement(0.10),), "zero_shot": (measurement(0.40),)}
    return build_problem(table).catalogue()


def test_a_vector_between_two_points_snaps_to_the_nearer_one():
    catalogue = two_point_catalogue()
    one = encode(catalogue[0], SEARCH_SPACE_V1)
    other = encode(catalogue[1], SEARCH_SPACE_V1)
    between = tuple(a + (b - a) * 0.4 for a, b in zip(one, other, strict=False))

    assert nearest(between, catalogue, SEARCH_SPACE_V1) == catalogue[0]


def test_a_tie_is_broken_by_the_order_of_the_catalogue():
    """Deterministic, or two runs of the same seed would differ."""
    catalogue = two_point_catalogue()
    one = encode(catalogue[0], SEARCH_SPACE_V1)
    other = encode(catalogue[1], SEARCH_SPACE_V1)
    middle = tuple((a + b) / 2 for a, b in zip(one, other, strict=False))

    assert nearest(middle, catalogue, SEARCH_SPACE_V1) == catalogue[0]


@pytest.mark.parametrize(("nudge", "winner"), [(1e-15, 0), (1e-6, 1)])
def test_rounding_breaks_no_tie_and_a_real_difference_does(nudge, winner):
    """A sum rounds differently from Python 3.11 to 3.12, and the run must not feel it."""
    catalogue = two_point_catalogue()
    one = encode(catalogue[0], SEARCH_SPACE_V1)
    other = encode(catalogue[1], SEARCH_SPACE_V1)
    middle = tuple((a + b) / 2 + nudge * (b - a) for a, b in zip(one, other, strict=True))

    assert nearest(middle, catalogue, SEARCH_SPACE_V1) == catalogue[winner]


def test_a_coordinate_outside_the_unit_interval_is_brought_back_to_the_edge():
    """Solvers overshoot their bounds. Reading the overshoot literally changes which point wins.

    The two candidates differ in two coordinates. Clamped, the proposal is at the cube's edge and
    the near one wins; read literally, the huge overshoot in the first coordinate outweighs
    everything else and the other one wins.
    """
    names = [p.name for p in SEARCH_SPACE_V1.parameters]
    variant, temperature = names.index("prompt_variant"), names.index("temperature")
    near = base_config(prompt_variant="zero_shot", temperature=0.9)
    far_in_one = base_config(prompt_variant="cot", temperature=0.0)

    proposal = list(encode(near, SEARCH_SPACE_V1))
    proposal[variant] = -5.0
    proposal[temperature] = 0.0

    assert nearest(proposal, [near, far_in_one], SEARCH_SPACE_V1) == far_in_one


def test_a_batch_larger_than_the_budget_spends_only_what_is_left():
    """A solver asks in batches. The budget is the suite's, not the batch's."""

    class Batch:
        def __init__(self, vectors):
            self.vectors = vectors

        def ask(self):
            return self.vectors

        def tell(self, vectors, objectives, constraints):
            pass

    problem = build_problem()
    catalogue = problem.catalogue()
    solver = Batch([encode(config, SEARCH_SPACE_V1) for config in catalogue])
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    result = run(adapter, problem, budget=2, seed=1)

    assert result.evaluations == 2


def test_a_vector_of_the_wrong_width_is_refused():
    problem = build_problem()

    with pytest.raises(ValueError):
        nearest((0.1, 0.2), problem.catalogue(), SEARCH_SPACE_V1)


def test_the_adapter_evaluates_what_the_solver_proposed_after_snapping_it():
    problem = build_problem()
    catalogue = problem.catalogue()
    solver = Scripted([encode(catalogue[1], SEARCH_SPACE_V1)])
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    result = run(adapter, problem, budget=1, seed=1)

    assert result.evaluations == 1
    assert result.history[0].key == SEARCH_SPACE_V1.canonical_key(catalogue[1])


def test_the_adapter_tells_the_solver_what_it_observed():
    """A solver that is not told the objectives is a random search with extra steps."""
    problem = build_problem()
    catalogue = problem.catalogue()
    solver = Scripted([encode(catalogue[0], SEARCH_SPACE_V1)])
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    run(adapter, problem, budget=1, seed=1)

    assert len(solver.told) == 1
    _, objectives, constraints = solver.told[0]
    assert len(objectives[0]) == 4
    assert len(constraints[0]) == 3


def test_the_adapter_stops_at_the_budget_however_much_the_solver_asks():
    problem = build_problem()
    catalogue = problem.catalogue()
    solver = Scripted([encode(config, SEARCH_SPACE_V1) for config in catalogue] * 3)
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    result = run(adapter, problem, budget=3, seed=1)

    assert result.evaluations == 3


def test_the_adapter_stops_when_the_solver_has_nothing_more_to_ask():
    problem = build_problem()
    solver = Scripted([encode(problem.catalogue()[0], SEARCH_SPACE_V1)])
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    result = run(adapter, problem, budget=10, seed=1)

    assert result.evaluations == 1


def test_the_adapter_carries_the_library_version_into_the_result():
    """Which version produced a baseline is part of the result, not of the prose."""
    problem = build_problem()
    solver = Scripted([encode(problem.catalogue()[0], SEARCH_SPACE_V1)])
    adapter = AskTellAdapter(solver, name="nsga2", version="pymoo 0.6.1")

    result = run(adapter, problem, budget=1, seed=1)

    assert result.algorithm == "nsga2"
    assert result.version == "pymoo 0.6.1"


def test_a_point_already_read_sends_the_proposal_to_the_next_nearest():
    """The table folds nearby vectors into one point. Reading it again was nobody's decision."""
    problem = build_problem()
    catalogue = problem.catalogue()
    point = encode(catalogue[0], SEARCH_SPACE_V1)
    solver = Scripted([point] * 5)
    adapter = AskTellAdapter(solver, name="scripted", version="test", measured_vectors=True)

    result = run(adapter, problem, budget=5, seed=4)

    expected, left = [], list(catalogue)
    while left:
        expected.append(nearest(point, left, SEARCH_SPACE_V1))
        left.remove(expected[-1])
    expected.append(catalogue[0])  # everything was read once, so the point itself is free again
    keys = [SEARCH_SPACE_V1.canonical_key(config) for config in expected]
    assert [observed.key for observed in result.history] == keys
    assert [told[0][0] for told in solver.told] == [encode(c, SEARCH_SPACE_V1) for c in expected]


class Wandering:
    """A solver that proposes at random inside one corner, where the table has few points."""

    def __init__(self):
        self.rng = random.Random(1)

    def ask(self):
        return [[0.2 * self.rng.random() for _ in SEARCH_SPACE_V1.parameters] for _ in range(7)]

    def tell(self, vectors, objectives, constraints):
        pass


METHODS = {
    "random search": RandomSearch,
    "reduced grid": ReducedGrid,
    "published": IMCMOEAD,
    "library": lambda: AskTellAdapter(Wandering(), name="library", version="test"),
    "proposed, without its rule": lambda: ProposedMethod(reevaluate=False),
}


@pytest.mark.parametrize("method", METHODS.values(), ids=METHODS)
def test_no_method_reads_a_point_twice_by_accident(method):
    """One rule for all: what a method gains has to come from its search, not from the suite."""
    for seed in (1, 2, 3):
        result = run(method(), wide_world(), budget=50, seed=seed)

        assert len({observed.key for observed in result.history}) == 50


def test_the_adapter_believes_only_in_what_it_evaluated():
    problem = build_problem()
    solver = Scripted([encode(problem.catalogue()[0], SEARCH_SPACE_V1)])
    adapter = AskTellAdapter(solver, name="scripted", version="pymoo 0.0-test")

    result = run(adapter, problem, budget=5, seed=1)

    assert result.feasible_believed + result.infeasible_believed == 1


def test_an_absent_library_is_refused_with_the_extra_that_installs_it():
    with pytest.raises(MissingSolver) as raised:
        require("a_solver_nobody_installed")

    assert "solvers" in str(raised.value)


def test_the_package_itself_imports_without_any_solver():
    """The gate is offline and the package has no runtime dependency."""
    assert "pymoo" not in sys.modules


def test_the_pymoo_adapter_records_the_version_of_the_library_it_found(monkeypatch):
    fake = types.ModuleType("pymoo")
    fake.__version__ = "0.6.1-fake"

    class Solver:
        def ask(self):
            return []

        def tell(self, vectors, objectives, constraints):
            pass

    monkeypatch.setitem(sys.modules, "pymoo", fake)

    adapter = pymoo_adapter(Solver(), name="nsga2")

    assert adapter.version == "pymoo 0.6.1-fake"
    assert adapter.name == "nsga2"


def test_the_pymoo_adapter_refuses_when_the_library_is_absent(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymoo", None)

    with pytest.raises(MissingSolver):
        pymoo_adapter(object(), name="nsga2")


def test_an_adapter_can_tell_the_solver_the_point_that_was_really_measured():
    """A solver that learns from positions has to learn from where the answer came from."""
    problem = build_problem()
    catalogue = problem.catalogue()
    proposal = [value * 0.9 for value in encode(catalogue[0], SEARCH_SPACE_V1)]
    measured = nearest(proposal, catalogue, SEARCH_SPACE_V1)

    told = {}
    for measured_vectors in (False, True):
        solver = Scripted([proposal])
        adapter = AskTellAdapter(
            solver, name="scripted", version="test", measured_vectors=measured_vectors
        )
        run(adapter, problem, budget=1, seed=1)
        told[measured_vectors] = solver.told[0][0][0]

    assert told[False] == tuple(proposal)
    assert told[True] == encode(measured, SEARCH_SPACE_V1) != tuple(proposal)
