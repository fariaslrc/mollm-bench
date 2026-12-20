"""The named scenarios and the check that keeps them honest.

A scenario is a published contract: the same three limits for everyone, so two papers that say
``realtime`` mean the same thing. The check exists because a limit that excludes nothing, or
everything, looks like a constraint in the text and is not one in the data.
"""

import pytest

from mollm_bench.problem import Measurement, Scenario, mean_measurement
from mollm_bench.scenarios import (
    SCENARIOS_V1,
    SCENARIOS_VERSION,
    DegenerateScenario,
    ScenarioCheck,
    UnknownScenario,
    check_scenario,
    check_scenarios,
    scenario,
)


def make(error=0.3, cost=0.5, latency=1.0, instability=0.05, failure=0.01):
    return Measurement(
        error=error,
        cost_per_1k=cost,
        latency_p95=latency,
        instability=instability,
        failure_rate=failure,
    )


def test_the_three_named_scenarios_exist_and_are_versioned():
    assert SCENARIOS_VERSION == "v1"
    assert set(SCENARIOS_V1) == {"realtime", "batch", "low_budget"}
    for name, defined in SCENARIOS_V1.items():
        assert defined.name == name


def test_every_scenario_limits_the_failure_rate():
    """A pipeline that answers nothing is cheap and fast. No scenario may reward that."""
    for defined in SCENARIOS_V1.values():
        assert defined.max_failure_rate is not None


def test_realtime_is_stricter_than_batch_on_latency():
    assert SCENARIOS_V1["realtime"].max_latency_p95 < SCENARIOS_V1["batch"].max_latency_p95


def test_only_low_budget_caps_the_cost():
    assert SCENARIOS_V1["low_budget"].max_cost_per_1k is not None
    assert SCENARIOS_V1["realtime"].max_cost_per_1k is None
    assert SCENARIOS_V1["batch"].max_cost_per_1k is None


def test_a_scenario_is_fetched_by_name():
    assert scenario("realtime") is SCENARIOS_V1["realtime"]


def test_an_unknown_scenario_name_is_an_error_not_a_silent_default():
    with pytest.raises(UnknownScenario):
        scenario("whatever")


def test_the_registry_cannot_be_edited_in_place():
    """A scenario changed at runtime would make two runs of the same study incomparable."""
    with pytest.raises(TypeError):
        SCENARIOS_V1["realtime"] = SCENARIOS_V1["batch"]


def test_feasibility_is_judged_against_the_mean_not_against_one_draw():
    """A scenario is a property of the configuration, so it is read off the reference truth.

    Both directions have to hold, or a check that simply read the first repetition would pass: a
    configuration whose first draw is lucky and whose mean fails is infeasible, and one whose
    first draw is unlucky and whose mean passes is feasible.
    """
    limited = Scenario(name="t", max_latency_p95=2.0)
    lucky_first = [make(latency=0.5), make(latency=9.5)]
    unlucky_first = [make(latency=3.5), make(latency=0.5)]

    assert mean_measurement(lucky_first).latency_p95 == 5.0
    assert mean_measurement(unlucky_first).latency_p95 == 2.0

    assert check_scenario(limited, [lucky_first]).feasible == 0
    assert check_scenario(limited, [unlucky_first]).feasible == 1


def test_a_configuration_that_changes_side_between_repetitions_is_borderline():
    limited = Scenario(name="t", max_latency_p95=2.0)
    check = check_scenario(limited, [[make(latency=0.5), make(latency=3.5)]])
    assert check.borderline == 1


def test_a_configuration_feasible_in_every_repetition_is_not_borderline():
    limited = Scenario(name="t", max_latency_p95=2.0)
    check = check_scenario(limited, [[make(latency=0.5), make(latency=0.6)]])
    assert check.borderline == 0
    assert check.feasible == 1


def test_the_feasibility_rate_is_the_share_of_configurations_that_pass():
    limited = Scenario(name="t", max_latency_p95=2.0)
    groups = [[make(latency=0.5)], [make(latency=0.5)], [make(latency=9.0)], [make(latency=9.0)]]
    check = check_scenario(limited, groups)
    assert check.configurations == 4
    assert check.feasible == 2
    assert check.feasibility_rate == 0.5


def test_a_limit_that_excludes_nothing_is_reported_as_not_binding():
    """Decorative constraint: it is in the text of the paper and does nothing to the data."""
    limited = Scenario(name="t", max_latency_p95=100.0, max_failure_rate=1.0)
    check = check_scenario(limited, [[make(latency=1.0)], [make(latency=2.0)]])
    assert check.binding == (False, False, False)
    assert check.degenerate


def test_a_scenario_that_excludes_everything_is_degenerate():
    limited = Scenario(name="t", max_latency_p95=0.001)
    check = check_scenario(limited, [[make(latency=1.0)], [make(latency=2.0)]])
    assert check.feasible == 0
    assert check.degenerate


def test_a_scenario_that_cuts_the_set_in_two_is_healthy():
    limited = Scenario(name="t", max_latency_p95=2.0)
    check = check_scenario(limited, [[make(latency=1.0)], [make(latency=9.0)]])
    assert check.binding[0] is True
    assert not check.degenerate
    assert check.problems == ()


def test_a_degenerate_scenario_says_why_in_words():
    limited = Scenario(name="t", max_latency_p95=0.001)
    check = check_scenario(limited, [[make(latency=1.0)]])
    assert check.problems
    assert all(isinstance(reason, str) for reason in check.problems)


def test_raising_is_a_choice_of_the_caller_not_of_the_check():
    """A collection in progress may well be degenerate; a published release may not."""
    limited = Scenario(name="t", max_latency_p95=0.001)
    check = check_scenario(limited, [[make(latency=1.0)]])
    assert isinstance(check, ScenarioCheck)
    with pytest.raises(DegenerateScenario):
        check.raise_if_degenerate()


def test_a_healthy_check_raises_nothing():
    limited = Scenario(name="t", max_latency_p95=2.0)
    check = check_scenario(limited, [[make(latency=1.0)], [make(latency=9.0)]])
    assert check.raise_if_degenerate() is None


def test_the_check_refuses_an_empty_set_of_configurations():
    with pytest.raises(ValueError):
        check_scenario(Scenario(name="t"), [])


def test_the_check_refuses_a_configuration_with_no_repetition():
    with pytest.raises(ValueError):
        check_scenario(Scenario(name="t"), [[]])


def test_all_three_scenarios_are_checked_at_once_and_keep_their_names():
    groups = [[make(latency=0.5, cost=0.1)], [make(latency=9.0, cost=5.0)]]
    checks = check_scenarios(groups)
    assert set(checks) == set(SCENARIOS_V1)
    assert checks["realtime"].name == "realtime"


def test_the_check_counts_every_configuration_it_was_given():
    groups = [[make()] for _ in range(7)]
    assert check_scenario(Scenario(name="t", max_latency_p95=2.0), groups).configurations == 7
