"""What can be said of the library baselines with no library installed.

The gate installs none, so here are the refusals, the names and the arithmetic that decides what is
worth modelling. The methods themselves run in ``tests_solvers/``, against the real libraries.
"""

import random
import subprocess
import sys
from pathlib import Path

import pytest

from mollm_bench.external import MissingSolver
from mollm_bench.problem import Scenario
from mollm_bench.solvers import (
    NSGA2,
    NSGA3,
    QNEHVI,
    SMSEMOA,
    Outcomes,
    ParEGO,
    best_of,
    outcomes,
)
from mollm_bench.study import run
from tests.test_proposed import measurement, wide_world

SOURCE = Path(__file__).resolve().parent.parent / "src"
METHODS = {"pymoo": (NSGA2, NSGA3, SMSEMOA), "torch": (ParEGO, QNEHVI)}
ABSENT = [(library, method) for library, methods in METHODS.items() for method in methods]


@pytest.mark.parametrize(("library", "method"), ABSENT, ids=lambda one: getattr(one, "name", one))
def test_a_run_without_the_library_is_refused_with_the_extra_that_installs_it(
    library, method, monkeypatch
):
    monkeypatch.setitem(sys.modules, library, None)

    with pytest.raises(MissingSolver, match="solvers"):
        run(method(), wide_world(), budget=1, seed=1)


@pytest.mark.parametrize("method", [NSGA2, ParEGO], ids=lambda one: one.name)
def test_a_version_is_never_reported_for_a_library_that_is_absent(method, monkeypatch):
    for library in ("pymoo", "botorch"):
        monkeypatch.setitem(sys.modules, library, None)

    with pytest.raises(MissingSolver):
        _ = method().version


def test_naming_the_methods_imports_no_library():
    """Whoever lists the methods of the study, or reads its results, needs none of them."""
    code = (
        "import sys; from mollm_bench import solvers as s; "
        "s.NSGA2(), s.NSGA3(), s.SMSEMOA(), s.ParEGO(), s.QNEHVI(); "
        "print({'pymoo', 'numpy', 'torch', 'botorch', 'gpytorch'} & set(sys.modules))"
    )

    done = subprocess.run(
        [sys.executable, "-c", code], cwd=SOURCE, capture_output=True, text=True, check=True
    )

    assert done.stdout.strip() == "set()"


def test_the_five_methods_have_five_names():
    names = [method.name for methods in METHODS.values() for method in methods]

    assert names == ["nsga2", "nsga3", "sms_emoa", "parego", "qnehvi"]


def test_what_never_varied_is_not_modelled():
    """The second objective and the first and last limits are the same in every answer."""
    found = outcomes(
        [(0.1, 5.0, 2.0, 0.3), (0.2, 5.0, 1.0, 0.1)],
        [(0.0, 0.01, -3.0), (0.0, -0.02, -3.0)],
    )

    assert found == Outcomes(
        columns=((0.1, 0.2), (2.0, 1.0), (0.3, 0.1), (0.01, -0.02)),
        objectives=3,
        limits=((3, 0.0),),
    )


def test_a_limit_on_an_objective_shares_its_model():
    """Under the limits of the study: latency up to 30, failures up to 5%, cost up to 1."""
    scenario = Scenario("low", max_latency_p95=30.0, max_failure_rate=0.05, max_cost_per_1k=1.0)
    readings = [
        measurement(0.1, latency=31.7, cost=0.3, failure=0.0, instability=0.1),
        measurement(0.2, latency=0.013, cost=1.9, failure=0.1, instability=0.0),
        measurement(0.4, latency=7.1, cost=0.7, failure=0.05, instability=0.3),
    ]

    found = outcomes([r.objectives for r in readings], [scenario.margins(r) for r in readings])

    assert found.objectives == 4 and len(found.columns) == 5
    assert found.limits == (
        (2, pytest.approx(-30.0)),
        (4, 0.0),
        (1, pytest.approx(-1.0)),
    )


def test_a_limit_that_only_resembles_an_objective_has_its_own_model():
    """Twice the slope is another quantity, however well the two agree."""
    found = outcomes(
        [(1.0, 0.0, 0.0, 0.0), (2.0, 1.0, 0.0, 0.0), (3.0, 0.0, 0.0, 0.0)],
        [(2.0, 0.0, 0.0), (4.0, 0.0, 0.0), (6.0, 0.0, 0.0)],
    )

    assert found.limits == ((2, 0.0),)
    assert found.columns[2] == (2.0, 4.0, 6.0)


def test_a_limit_broken_by_one_answer_is_broken_where_its_sum_is_positive():
    """The sign is the whole meaning of a limit: turned around, it would forbid what is allowed."""
    latencies, limit = (1.0, 2.0, 3.0), 2.5
    found = outcomes(
        [(0.0, 0.0, value, 0.0) for value in latencies],
        [(value - limit, 0.0, 0.0) for value in latencies],
    )
    ((column, offset),) = found.limits

    assert [value + offset > 0 for value in found.columns[column]] == [False, False, True]


def test_the_largest_value_wins_and_a_tie_is_drawn():
    """In the order of the table, a tie would sweep it like a grid."""
    assert best_of([0.1, 0.9, 0.3], random.Random(1)) == 1

    drawn = [best_of([0.0, 0.7, 0.0, 0.7], random.Random(seed)) for seed in range(200)]

    assert set(drawn) == {1, 3}
    assert 70 < drawn.count(1) < 130


def test_a_clear_winner_costs_no_draw():
    """The stream of the algorithm moves only when there is something to draw."""
    rng = random.Random(5)
    before = rng.getstate()

    best_of([0.0, 1.0], rng)

    assert rng.getstate() == before
