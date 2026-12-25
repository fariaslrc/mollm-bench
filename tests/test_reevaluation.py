"""The verdict on the re-evaluation, as section 6 of the protocol wrote it before the data.

The differences are made by hand, so that every verdict is known before the test runs. A steady
difference has the smallest p there is; one that changes sign with the seed says nothing.
"""

import pytest

from mollm_bench.reevaluation import ABLATION, METHOD, Paired, judge
from mollm_bench.report import build_report
from tests.test_report import ROWS, Picks, level, study, world

SEEDS = tuple(range(1, 32))
LOWER, HIGHER = (-0.1,) * 31, (0.1,) * 31
MIXED = (0.1, -0.1) * 15 + (0.0,)


def paired(belief=MIXED, delivered=MIXED, seeds=SEEDS, budget=200):
    return Paired(seeds=seeds, budget=budget, belief=belief, delivered=delivered, aside={})


def tables(*beliefs, **changes):
    return {("task", f"s{i}"): paired(belief, **changes) for i, belief in enumerate(beliefs)}


def statuses(verdict):
    return [one.status for one in verdict.tables.values()]


def test_each_table_is_supported_contradicted_or_unresolved():
    verdict = judge(tables(LOWER, HIGHER, MIXED))
    assert statuses(verdict) == ["supported", "contradicted", "unresolved"]


def test_one_contradiction_is_enough_to_fail_however_many_support_it():
    assert judge(tables(*[LOWER] * 8, HIGHER)).outcome == "fails"


def test_nine_tables_that_say_nothing_fail_the_hypothesis():
    assert judge(tables(*[MIXED] * 9)).outcome == "fails"


def test_one_support_and_no_contradiction_keep_it_and_say_how_many():
    verdict = judge(tables(LOWER, *[MIXED] * 8))
    assert (verdict.outcome, verdict.supported) == ("stands", 1)


def test_until_the_nine_tables_exist_only_a_contradiction_decides():
    """Eight silent tables may still be followed by one that supports it."""
    assert judge(tables(*[MIXED] * 8)).outcome == "open"
    assert judge(tables(*[LOWER] * 8)).outcome == "open"
    assert judge(tables(HIGHER)).outcome == "fails"


def test_every_table_pays_for_the_nine_that_were_planned():
    """A p of 0.0145 passes alone, and nine times it does not."""
    weak = (0.1,) * 9 + (-0.1,) * 22
    (alone,) = judge(tables(weak)).tables.values()

    assert 0.01 < alone.p_value < 0.05
    assert alone.adjusted_p_value == pytest.approx(9 * alone.p_value)
    assert alone.status == "unresolved"


@pytest.mark.parametrize(
    "changes",
    [
        {"budget": 50},
        {"seeds": tuple(range(1, 31))},
        {"seeds": tuple(range(2, 33))},
        {"seeds": tuple(range(1, 63))},
    ],
)
def test_a_table_outside_the_design_is_described_and_never_judged(changes):
    """More seeds until it works is not the test that was written down."""
    size = len(changes.get("seeds", SEEDS))
    verdict = judge(tables(*[(0.1,) * size] * 9, delivered=(0.0,) * size, **changes))

    assert set(statuses(verdict)) == {"outside"}
    assert {one.adjusted_p_value for one in verdict.tables.values()} == {None}
    assert verdict.outcome == "open"


def test_the_delivery_is_the_price_and_never_the_verdict():
    dear = judge(tables(LOWER, *[MIXED] * 8, delivered=(-0.2,) * 31))

    assert dear.outcome == "stands"
    first = dear.tables["task", "s0"]
    assert (first.delivered, first.delivered_interval) == (
        pytest.approx(-0.2),
        (pytest.approx(-0.2), pytest.approx(-0.2)),
    )


# --- inside the report ----------------------------------------------------------------------------

#: The first row is steady. The second looks as good as 0.2 or as bad as 0.4, and is 0.3.
NOISY = ([level(0.3)], [level(0.2), level(0.4)], [level(0.9)])


class Twice(Picks):
    """Reads its row until it has seen it ``times`` times."""

    def __init__(self, name, row, times):
        super().__init__(name, row)
        self.times = times

    def search(self, oracle):
        config = oracle.candidates[self.rows[0]]
        for _ in range(self.times):
            oracle.evaluate(config)
        return [config]


def verdict_of(first, second, rows=NOISY, **design):
    problem = world(rows)
    design = {"seeds": 31, "budget": 200} | design
    return build_report(study([problem], algorithms=(first, second), **design), [problem])


def test_the_report_reads_the_method_minus_its_ablation_seed_by_seed():
    """The method announces a steady row, and the ablation one that the seed flatters or not."""
    report = verdict_of(Picks(METHOD, 0), Picks(ABLATION, 1))
    (group,) = report.groups.values()
    (table,) = report.reevaluation.tables.values()

    spreads = group.spreads["belief_error"]
    assert table.belief == pytest.approx(spreads[METHOD].mean - spreads[ABLATION].mean)
    assert spreads[METHOD].mean == 0.0
    assert spreads[ABLATION].mean > 0.0
    delivered = group.spreads["hypervolume"]
    assert table.delivered == pytest.approx(delivered[METHOD].mean - delivered[ABLATION].mean)
    assert set(table.aside) == {"belief_error_without_instability", "igd_plus_under_noise"}


def test_the_report_writes_the_verdict_and_that_it_is_not_final():
    tables = verdict_of(Picks(METHOD, 0), Picks(ABLATION, 1)).tables

    assert "## Hipotese da reavaliacao" in tables
    assert "Em aberto: 1 das nove tabelas" in tables


def test_two_equal_methods_leave_the_table_unresolved():
    report = verdict_of(Picks(METHOD, 1), Picks(ABLATION, 1))
    (table,) = report.reevaluation.tables.values()

    assert (table.belief, table.p_value, table.status) == (0.0, 1.0, "unresolved")


def test_the_report_says_which_tables_are_outside_the_design():
    report = verdict_of(Picks(METHOD, 0), Picks(ABLATION, 1), seeds=5)

    assert [one.status for one in report.reevaluation.tables.values()] == ["outside"]
    assert "fora do desenho" in report.tables


@pytest.mark.parametrize("names", [(METHOD, "other"), ("other", ABLATION)])
def test_without_the_pair_there_is_no_verdict_to_write(names):
    report = verdict_of(Picks(names[0], 0), Picks(names[1], 1), rows=ROWS)

    assert report.reevaluation is None
    assert "reavaliacao" not in report.tables


def test_the_names_are_those_of_the_methods_that_run():
    from mollm_bench.proposed import ProposedMethod

    assert ProposedMethod().name == METHOD
    assert ProposedMethod(reevaluate=False).name == ABLATION
