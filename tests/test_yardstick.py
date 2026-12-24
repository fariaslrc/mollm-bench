"""What the runs are measured against, fixed by the table alone and before any run.

Every expected number was worked out by hand from the small table below, and the comments say how.
"""

import json

import pytest

from mollm_bench.metrics import igd_plus
from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.release import IncompatibleRelease, append_record, write_manifest
from mollm_bench.scenarios import DegenerateScenario
from mollm_bench.space import SEARCH_SPACE_V1
from mollm_bench.yardstick import (
    REFERENCE_NAME,
    Yardstick,
    check_yardsticks,
    main,
    without_instability,
    write_yardsticks,
    yardstick_of,
)
from tests.test_release import manifest
from tests.test_space import base_config

VARIANTS = ("zero_shot", "few_shot_3", "cot", "cot_self_consistency")
LIMIT = Scenario(name="limit", max_latency_p95=5.0)


def point(error, cost, latency, instability):
    return Measurement(error, cost, latency, instability, failure_rate=0.0)


def world(*rows, scenario=LIMIT):
    """One configuration per row; a row is one measurement, or the list of its repetitions."""
    return TabularProblem(
        records={
            SEARCH_SPACE_V1.canonical_key(base_config(prompt_variant=name)): (
                row if isinstance(row, list) else [row]
            )
            for name, row in zip(VARIANTS, rows, strict=False)
        },
        space=SEARCH_SPACE_V1,
        scenario=scenario,
    )


#: Two points trade error for cost, one is dominated, and the best of all breaks the limit.
TABLE = (
    point(0.2, 3.0, 1.0, 0.1),
    point(0.6, 1.0, 1.0, 0.1),
    point(0.7, 3.0, 2.0, 0.2),
    point(0.1, 0.5, 9.0, 0.0),
)


def test_the_front_is_the_true_one_of_the_table_under_the_limits():
    ruler = yardstick_of(world(*TABLE))

    assert set(ruler.front) == {(0.2, 3.0, 1.0, 0.1), (0.6, 1.0, 1.0, 0.1)}
    assert ruler.ideal == (0.2, 1.0, 1.0, 0.1), "the point that breaks the limit sets nothing"


def test_the_reference_sits_a_tenth_of_the_range_beyond_the_worst_of_the_front():
    """Error goes from 0.2 to 0.6 and cost from 1 to 3: 0.6 + 0.04 and 3 + 0.2.

    The front does not vary in latency nor in instability. There the range is that of the feasible
    configurations, 1 to 2 and 0.1 to 0.2: 1 + 0.1 and 0.1 + 0.01.
    """
    assert yardstick_of(world(*TABLE)).reference == pytest.approx((0.64, 3.2, 1.1, 0.11))


def test_an_objective_that_never_varies_still_leaves_room_for_a_volume():
    """Without a step of its own, every hypervolume of this table would be zero."""
    ruler = yardstick_of(world(point(0.2, 1.0, 1.0, 0.0), point(0.4, 0.5, 1.0, 0.0)))

    assert ruler.reference == pytest.approx((0.42, 1.05, 1.1, 0.1))
    assert ruler.share(ruler.front) == 1.0


def test_the_table_is_read_by_the_mean_of_its_repetitions():
    ruler = yardstick_of(world([point(0.1, 1.0, 1.0, 0.0), point(0.5, 1.0, 1.0, 0.0)]))

    assert ruler.front == ((pytest.approx(0.3), 1.0, 1.0, 0.0),)


def test_a_scenario_nobody_satisfies_has_no_yardstick():
    with pytest.raises(DegenerateScenario, match="limit"):
        yardstick_of(world(point(0.1, 0.5, 9.0, 0.0)))


def test_the_share_is_one_for_the_whole_front_and_zero_for_nothing():
    ruler = yardstick_of(world(*TABLE))

    assert ruler.share(ruler.front) == 1.0
    assert ruler.share(()) == 0.0


def test_the_share_of_one_point_is_its_volume_over_that_of_the_front():
    """The last two objectives are equal, so their depths cancel and areas are enough.

    (0.64 - 0.2) * (3.2 - 3) = 0.088 for the first point, (0.64 - 0.6) * (3.2 - 1) = 0.088 for the
    second, and 0.04 * 0.2 = 0.008 counted in both.
    """
    ruler = yardstick_of(world(*TABLE))

    assert ruler.share([(0.2, 3.0, 1.0, 0.1)]) == pytest.approx(0.088 / 0.168)


def test_a_promise_can_be_worth_more_than_the_whole_table():
    """A lucky draw is better than anything true. The share says so instead of hiding it."""
    ruler = yardstick_of(world(*TABLE))

    assert ruler.share([(0.1, 0.5, 0.5, 0.0)]) > 1.0


def test_the_unit_of_an_objective_changes_no_share_and_no_distance():
    """Latency in milliseconds instead of seconds is the same table."""
    rows = (point(0.2, 3.0, 2.0, 0.1), point(0.6, 1.0, 1.0, 0.1), point(0.3, 2.5, 3.0, 0.2))
    slow = [point(r.error, r.cost_per_1k, 1000 * r.latency_p95, r.instability) for r in rows]
    seconds = yardstick_of(world(*rows))
    millis = yardstick_of(world(*slow, scenario=Scenario("limit", max_latency_p95=5000.0)))
    mine, same = [rows[2].objectives], [slow[2].objectives]

    assert seconds.share(mine) == pytest.approx(millis.share(same))
    assert igd_plus(seconds.scaled(mine), seconds.scaled(seconds.front)) == pytest.approx(
        igd_plus(millis.scaled(same), millis.scaled(millis.front))
    )


def test_scaling_puts_the_ideal_at_zero_and_the_reference_at_one():
    ruler = yardstick_of(world(*TABLE))

    assert ruler.scaled([ruler.ideal, ruler.reference]) == ((0.0,) * 4, (1.0,) * 4)


def test_leaving_instability_out_keeps_the_front_of_the_other_three():
    """The second row is on the front only because it never varies. Without that it is dominated."""
    steady, varies = point(0.3, 1.0, 1.0, 0.0), point(0.2, 1.0, 1.0, 0.1)
    ruler = yardstick_of(world(varies, steady))

    three = ruler.without_instability()

    assert set(ruler.front) == {varies.objectives, steady.objectives}
    assert three.front == ((0.2, 1.0, 1.0),)
    assert three.reference == ruler.reference[:3]
    assert three.share(without_instability([varies.objectives])) == 1.0


# --- written into the release ---------------------------------------------------------------------


def release(path):
    """Everything fits ``batch``, one row fits ``low_budget`` and none fits ``realtime``."""
    write_manifest(path, manifest())
    for name, row in zip(VARIANTS, TABLE[:3], strict=False):
        slower = point(row.error, row.cost_per_1k, 3.0 * row.latency_p95, row.instability)
        append_record(path, base_config(prompt_variant=name), [slower, slower])
    return path


def test_the_release_carries_one_reference_per_published_scenario(tmp_path):
    write_yardsticks(release(tmp_path))
    stored = json.loads((tmp_path / REFERENCE_NAME).read_text(encoding="utf-8"))

    assert set(stored["scenarios"]) == {"batch", "low_budget", "realtime"}
    assert stored["scenarios"]["batch"]["reference"] == pytest.approx([0.64, 3.2, 3.3, 0.11])
    assert stored["scenarios"]["batch"]["front"] == 2
    assert stored["scenarios"]["low_budget"]["feasible"] == 1
    assert stored["scenarios"]["realtime"] is None
    assert check_yardsticks(tmp_path) == ()


def test_a_release_without_its_reference_says_how_to_write_it(tmp_path):
    (found,) = check_yardsticks(release(tmp_path))

    assert REFERENCE_NAME in found
    assert "mollm_bench.yardstick" in found


def test_a_reference_that_does_not_follow_from_the_records_is_reported(tmp_path):
    """Edited by hand, or left behind by a table that grew: either way it measures another table."""
    write_yardsticks(release(tmp_path))
    append_record(tmp_path, base_config(prompt_variant=VARIANTS[3]), [point(0.9, 0.1, 3.0, 0.1)])

    found = check_yardsticks(tmp_path)

    assert [problem.split(":")[0] for problem in found] == ["batch", "low_budget"]


@pytest.mark.parametrize("name", ["ideal", "reference"])
def test_a_number_edited_by_hand_is_reported(tmp_path, name):
    write_yardsticks(release(tmp_path))
    file = tmp_path / REFERENCE_NAME
    stored = json.loads(file.read_text(encoding="utf-8"))
    stored["scenarios"]["batch"][name][1] += 0.01
    file.write_text(json.dumps(stored), encoding="utf-8")

    (found,) = check_yardsticks(tmp_path)

    assert found.startswith("batch:")


def test_rounding_in_the_last_digit_is_not_another_table(tmp_path):
    """Python 3.12 adds floats more precisely than 3.11, and both have to read one release."""
    write_yardsticks(release(tmp_path))
    file = tmp_path / REFERENCE_NAME
    stored = json.loads(file.read_text(encoding="utf-8"))
    stored["scenarios"]["batch"]["reference"][0] *= 1 + 1e-15
    file.write_text(json.dumps(stored), encoding="utf-8")

    assert check_yardsticks(tmp_path) == ()


def test_an_unreadable_reference_is_refused_by_name(tmp_path):
    (release(tmp_path) / REFERENCE_NAME).write_text('{"scenarios": []}', encoding="utf-8")

    with pytest.raises(IncompatibleRelease, match=REFERENCE_NAME):
        check_yardsticks(tmp_path)


def test_the_command_writes_the_reference_and_shows_it(tmp_path, capsys):
    assert main([str(release(tmp_path))]) == 0

    printed = capsys.readouterr().out
    assert (tmp_path / REFERENCE_NAME).exists()
    assert "batch: 3 of 3 feasible, 2 on the front" in printed
    assert "realtime: no configuration is feasible" in printed


def test_a_yardstick_is_a_value():
    ruler = yardstick_of(world(*TABLE))

    assert ruler == Yardstick(ruler.ideal, ruler.reference, ruler.front)
