"""The library baselines against the real libraries. Not part of the gate, which installs none.

    bash scripts/solvers.sh

A stand-in only says what we believe a library does. It was a stand-in that let an adapter through
which the real pymoo refused on its first call (``docs/evidence/T17b-red.txt``).
"""

import random
import warnings
from importlib import metadata

import numpy
import pytest
import torch
from botorch.exceptions import ModelFittingError
from tests.test_proposed import wide_world

from mollm_bench import solvers
from mollm_bench.external import encode
from mollm_bench.problem import Measurement, Scenario, TabularProblem, excesses
from mollm_bench.solvers import NSGA2, NSGA3, QNEHVI, SMSEMOA, Adviser, ParEGO, PymooSolver
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.study import Oracle, run

EVOLUTIONARY = (NSGA2, NSGA3, SMSEMOA)
BAYESIAN = (ParEGO, QNEHVI)
EVERY = pytest.mark.parametrize("method", EVOLUTIONARY + BAYESIAN, ids=lambda one: one.name)
START, BUDGET = solvers.START, 26


def keys(result):
    return [observed.key for observed in result.history]


def path(result):
    return [(observed.key, observed.objectives) for observed in result.history]


@EVERY
def test_a_method_spends_its_budget_on_distinct_configurations(method):
    result = run(method(), wide_world(), budget=BUDGET, seed=1)

    assert result.evaluations == len(set(keys(result))) == BUDGET
    assert result.feasible_believed + result.infeasible_believed == BUDGET


@EVERY
def test_every_method_starts_from_the_twenty_the_seed_drew(method):
    for seed in (1, 2):
        drawn = Oracle(wide_world(), budget=BUDGET, rng=random.Random(seed)).start(START)

        history = keys(run(method(), wide_world(), budget=BUDGET, seed=seed))

        assert history[:START] == [SEARCH_SPACE_V1.canonical_key(one) for one in drawn]


@EVERY
def test_the_same_seed_gives_the_same_run_even_from_the_same_object(method):
    """A solver keeps what it learned. One left over from the last run would start ahead."""
    same = method()

    first = run(same, wide_world(), budget=BUDGET, seed=3)
    again = run(same, wide_world(), budget=BUDGET, seed=3)
    other = run(same, wide_world(), budget=BUDGET, seed=4)

    assert path(first) == path(again)
    assert set(keys(first)[:START]) != set(keys(other)[:START])


@EVERY
def test_no_method_draws_from_a_generator_without_a_seed(method, monkeypatch):
    """One unseeded draw in a rare tie is enough for a seed to stop naming one run."""
    real = numpy.random.default_rng

    def seeded(seed=None):
        assert seed is not None, "a generator nobody seeded"
        return real(seed)

    monkeypatch.setattr(numpy.random, "default_rng", seeded)
    budgets = {1: 60, 2: 60, 3: 60} if method in EVOLUTIONARY else {3: BUDGET}
    for seed, budget in budgets.items():
        run(method(), wide_world(), budget=budget, seed=seed)


def mirrored(problem):
    """The same configurations with the ranking of the first three objectives turned around."""
    records = {}
    for config in problem.catalogue():
        records[problem.space.canonical_key(config)] = [
            Measurement(
                error=1.0 - one.error,
                cost_per_1k=100.0 - one.cost_per_1k,
                latency_p95=10.0 - one.latency_p95,
                instability=one.instability,
                failure_rate=one.failure_rate,
            )
            for one in problem.repetitions(config)
        ]
    return TabularProblem(records, problem.space, Scenario("mirrored", max_latency_p95=8.0))


@EVERY
def test_what_a_method_reads_next_depends_on_the_answers(method):
    """One that never hears the answers would make the same proposals on both tables."""
    one = run(method(), wide_world(), budget=2 * START, seed=2)
    other = run(method(), mirrored(wide_world()), budget=2 * START, seed=2)

    assert keys(one)[:START] == keys(other)[:START]
    assert set(keys(one)) != set(keys(other))


@EVERY
def test_a_table_smaller_than_the_budget_is_read_evenly(method):
    """The one real table collected so far has twelve rows, and a model of repeated rows."""
    small = wide_world()
    records = {
        small.space.canonical_key(one): small.repetitions(one) for one in small.catalogue()[::6]
    }
    problem = TabularProblem(records, small.space, small.scenario)

    result = run(method(), problem, budget=BUDGET, seed=5)

    assert result.evaluations == BUDGET
    assert {keys(result).count(key) for key in records} == {2, 3}


@EVERY
def test_the_version_names_the_library_that_made_the_run(method):
    library = "pymoo" if method in EVOLUTIONARY else "botorch"

    assert method().version.startswith(f"2, {library} {metadata.version(library)}")
    assert run(method(), wide_world(), budget=1, seed=1).version == method().version


@pytest.mark.parametrize(
    ("method", "later"), [(NSGA2, 20), (NSGA3, 20), (SMSEMOA, 1)], ids=lambda one: str(one)[-12:]
)
def test_the_start_has_twenty_points_and_each_step_the_published_number(method, later):
    solver = PymooSolver(method().algorithm(), dimensions=9, seed=1)
    sizes = []
    for _ in range(3):
        vectors = solver.ask()
        sizes.append(len(vectors))
        answers = [[sum(v), v[0], 1 - v[1], v[2]] for v in vectors]
        solver.tell(vectors, answers, [[v[3] - 0.5, 0.0, 0.0] for v in vectors])

    assert sizes == [20, later, later]


def test_nsga3_has_one_direction_for_each_member():
    directions = NSGA3().algorithm().ref_dirs

    assert directions.shape == (20, 4)
    assert directions.sum(axis=1) == pytest.approx(numpy.ones(20))


@pytest.mark.parametrize("method", EVOLUTIONARY, ids=lambda one: one.name)
def test_the_library_holds_the_points_measured_with_their_own_answers(method):
    """Position, objectives and violation of each member are those of one real reading."""
    held = {}

    class Watched(method):
        def algorithm(self):
            held["algorithm"] = super().algorithm()
            return held["algorithm"]

    problem = wide_world(max_latency=2.0, max_cost=8.0)
    result = run(Watched(), problem, budget=3 * START, seed=6)

    readings = {}
    names = [parameter.name for parameter in problem.space.parameters]
    for observed in result.history:
        vector = encode(dict(zip(names, observed.key, strict=True)), problem.space)
        readings[vector] = (observed.objectives, sum(excesses(observed.margins)))
    members = held["algorithm"].pop
    assert len(members) == START
    assert max(violation for _, violation in readings.values()) > 0
    for member in members:
        objectives, violation = readings[tuple(member.X)]
        assert tuple(member.F) == objectives
        assert member.CV[0] == pytest.approx(violation, abs=1e-12)


def line(points):
    """Rows along one coordinate: two objectives fall as it grows, and nothing else changes."""
    rows = [[0.0, 0.0, x, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0] for x in points]
    return rows, [(1.0 - x, 2.0 - x * x, 1.0, 0.0) for x in points]


@pytest.mark.parametrize("method", BAYESIAN, ids=lambda one: one.name)
@pytest.mark.parametrize(("limit", "chosen"), [(9.0, 2), (0.65, 1)])
def test_the_choice_is_the_best_that_respects_the_limit(method, limit, chosen):
    """The good end wins until a limit cuts it off, and then the next one does."""
    points = [0.02 * i for i in range(20)] + [0.7, 0.8]
    if limit == 9.0:
        points = points[:20]
    rows, objectives = line(points)
    margins = [(0.0, x - limit, 0.0) for x in points]
    choices, _ = line([0.05, 0.55, 0.95])
    adviser = Adviser(method().acquisitions, categorical=[0, 1, 4])

    assert adviser.choose(rows, objectives, margins, choices, random.Random(1)) == chosen


def test_where_the_plain_form_sees_nothing_the_log_form_decides():
    """Every choice is as far beyond a limit, and one has the most to offer. No reason to draw."""
    rows, objectives = line([0.02 * i for i in range(20)])
    margins = [(0.0, 1.0 + 0.001 * row[2], 0.0) for row in rows]
    choices, _ = line([0.05, 0.95, 0.55])
    samplers = []

    def watched(*args, **terms):
        for form in QNEHVI().acquisitions(*args, **terms):
            samplers.append(form.sampler)
            yield form

    chosen = {
        Adviser(watched, categorical=[0, 1, 4]).choose(
            rows, objectives, margins, choices, random.Random(seed)
        )
        for seed in range(6)
    }

    assert chosen == {1}
    # Each form fits the draws to the points it keeps, and the two may keep different ones.
    assert len({id(one) for one in samplers}) == 2 * 6


def test_the_log_form_is_not_computed_where_the_plain_one_tells_the_choices_apart():
    built = []

    class Watched(QNEHVI):
        def acquisitions(self, *args, **terms):
            for form in super().acquisitions(*args, **terms):
                built.append(type(form).__name__)
                yield form

    run(Watched(), wide_world(), budget=START + 2, seed=1)

    assert built == ["qNoisyExpectedHypervolumeImprovement"] * 2


@pytest.mark.parametrize("method", BAYESIAN, ids=lambda one: one.name)
def test_with_nothing_to_trade_the_choice_is_drawn(method):
    adviser = Adviser(method().acquisitions, categorical=[0])
    rows = [[0.1 * i] * 9 for i in range(5)]
    flat = [(0.1 * i, 1.0, 1.0, 0.0) for i in range(5)]
    choices = [[0.0] * 9] * 7

    drawn = {
        adviser.choose(rows, flat, [(0.0, 0.0, 0.0)] * 5, choices, random.Random(seed))
        for seed in range(60)
    }

    assert drawn == set(range(7))


def fitted(adviser, points):
    rows, objectives = line(points)
    columns = torch.tensor([row[:2] for row in objectives], dtype=torch.double)
    model = adviser._fit(torch.tensor(rows, dtype=torch.double), columns)
    return {name: value.clone() for name, value in model.named_parameters()}


def test_a_fit_goes_on_from_where_the_last_one_stopped(monkeypatch):
    first, second = ([0.05 * i for i in range(size)] for size in (12, 13))
    adviser, fresh = (Adviser(None, categorical=[0, 1, 4]) for _ in range(2))
    before = fitted(adviser, first)
    asked = []

    monkeypatch.setattr("botorch.fit.fit_gpytorch_mll", lambda mll, **how: asked.append(how))
    after, cold = fitted(adviser, second), fitted(fresh, second)

    assert all(torch.equal(before[name], after[name]) for name in before)
    assert any(not torch.equal(before[name], cold[name]) for name in before)
    assert asked == [{"optimizer_kwargs": {"options": {"maxiter": 50}}}] * 2


def test_a_model_of_new_data_keeps_the_scale_of_the_new_data():
    """The model supposes data of mean zero and deviation one. The old scale would not give that."""
    adviser = Adviser(None, categorical=[0, 1, 4])
    rows, _ = line([0.05 * i for i in range(12)])
    seen = torch.tensor(rows, dtype=torch.double)
    small = torch.tensor([[row[2], 1 - row[2]] for row in rows], dtype=torch.double)
    large = 1000 * small + 5000

    adviser._fit(seen, small)
    model = adviser._fit(seen, large)

    scale = model.outcome_transform
    assert scale.means.squeeze().tolist() == pytest.approx(large.mean(dim=0).tolist())
    assert scale.stdvs.squeeze().tolist() == pytest.approx(large.std(dim=0).tolist())
    assert model.posterior(seen).mean.mean().item() == pytest.approx(large.mean().item(), rel=0.01)


def test_a_fit_that_fails_keeps_the_last_one_and_says_so(monkeypatch):
    adviser = Adviser(None, categorical=[0, 1, 4])
    before = fitted(adviser, [0.05 * i for i in range(12)])

    def fail(*args, **kwargs):
        raise ModelFittingError("all attempts failed")

    monkeypatch.setattr("botorch.fit.fit_gpytorch_mll", fail)
    with pytest.warns(UserWarning, match="a fit failed"):
        after = fitted(adviser, [0.05 * i for i in range(13)])

    assert all(torch.equal(before[name], after[name]) for name in before)


@pytest.mark.parametrize("method", BAYESIAN, ids=lambda one: one.name)
def test_a_run_leaves_the_library_as_it_found_it(method):
    """The random state and the threads belong to whoever runs the study."""
    torch.manual_seed(11)
    torch.set_num_threads(3)
    expected = torch.rand(1)
    torch.manual_seed(11)

    run(method(), wide_world(), budget=START + 1, seed=1)

    assert torch.get_num_threads() == 3
    assert torch.equal(torch.rand(1), expected)


@pytest.mark.parametrize("method", BAYESIAN, ids=lambda one: one.name)
def test_the_random_state_of_whoever_runs_the_study_does_not_change_a_run(method):
    torch.manual_seed(1)
    one = run(method(), wide_world(), budget=START + 3, seed=1)
    torch.manual_seed(2)
    other = run(method(), wide_world(), budget=START + 3, seed=1)

    assert path(one) == path(other)


def test_a_library_with_nothing_to_propose_ends_the_run():
    solver = PymooSolver(NSGA2().algorithm(), dimensions=9, seed=1)
    solver.algorithm.ask = lambda: None

    assert solver.ask() == []


def test_the_reference_point_comes_from_the_front_that_respects_the_limits():
    """Derived by hand: the feasible front spans 1 to 3 and 10 to 30, and a tenth goes beyond."""
    points = [(1.0, 30.0), (3.0, 10.0), (3.0, 30.0), (0.0, 90.0)]
    margins = [(-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0), (-9.0, 0.0, 2.0)]
    found = solvers.Outcomes(tuple(zip(*points, strict=True)), objectives=2, limits=())

    assert Adviser._reference(found, margins).tolist() == pytest.approx([-3.2, -32.0])


def test_while_nothing_is_feasible_the_reference_point_comes_from_everything_seen():
    found = solvers.Outcomes(((1.0, 3.0), (30.0, 10.0)), objectives=2, limits=())

    assert Adviser._reference(found, [(1.0, 0.0, 0.0)] * 2).tolist() == pytest.approx([-3.2, -32.0])


@pytest.mark.parametrize("method", BAYESIAN, ids=lambda one: one.name)
def test_only_the_parameters_without_an_order_are_modelled_as_categories(method, monkeypatch):
    import botorch.models

    asked, real = [], botorch.models.MixedSingleTaskGP

    def spy(rows, columns, cat_dims):
        asked.append([SEARCH_SPACE_V1.parameters[index].name for index in cat_dims])
        return real(rows, columns, cat_dims=cat_dims)

    monkeypatch.setattr(botorch.models, "MixedSingleTaskGP", spy)
    run(method(), wide_world(), budget=START + 1, seed=1)

    assert asked == [["model", "prompt_variant", "retriever"]]


def test_parego_weighs_the_objectives_anew_at_each_step():
    weights = []

    class Watched(ParEGO):
        def acquisitions(self, *args, **terms):
            for function in super().acquisitions(*args, **terms):
                weights.append(tuple(function.scalarization_weights.tolist()))
                yield function

    run(Watched(), wide_world(), budget=START + 3, seed=1)

    assert len(set(weights)) == 3
    assert all(sum(one) == pytest.approx(1.0) and len(one) == 4 for one in weights)


def test_no_fit_fails_on_the_table_of_these_tests():
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message="a fit failed")
        run(ParEGO(), wide_world(), budget=BUDGET, seed=7)
