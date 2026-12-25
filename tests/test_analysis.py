"""The statistical analysis, tested against closed forms and cases derived by hand.

There is no scipy here to compare against, which is the point: every expected value in this file
comes from a closed form or from arithmetic a reader can redo on paper. See
``docs/adr/0020-analise-estatistica.md``.
"""

import math
import random

import pytest

from mollm_bench.analysis import (
    FriedmanResult,
    a12,
    average_ranks,
    chi_square_sf,
    dispersion,
    friedman,
    holm,
    mean_interval,
    metric_table,
    nemenyi_critical_difference,
    sign_flip_test,
)
from mollm_bench.study import RunResult

# --- ranks -------------------------------------------------------------------------------------


def test_ranks_go_from_the_best_to_the_worst():
    assert average_ranks([10.0, 20.0, 30.0]) == (1.0, 2.0, 3.0)


def test_ranks_can_read_a_metric_where_more_is_better():
    assert average_ranks([10.0, 20.0, 30.0], lower_is_better=False) == (3.0, 2.0, 1.0)


def test_a_tie_splits_the_ranks_it_occupies():
    """Positions two and three are tied, so both take 2.5 and the next one still takes 4."""
    assert average_ranks([10.0, 20.0, 20.0, 40.0]) == (1.0, 2.5, 2.5, 4.0)


def test_everything_tied_gives_everyone_the_middle_rank():
    assert average_ranks([7.0, 7.0, 7.0]) == (2.0, 2.0, 2.0)


# --- the chi-square tail -----------------------------------------------------------------------


def test_the_tail_with_two_degrees_of_freedom_is_the_closed_form():
    """For two degrees of freedom the survival function is exactly exp(-x/2)."""
    for x in (0.5, 2.0, 7.0, 20.0):
        assert chi_square_sf(x, 2) == pytest.approx(math.exp(-x / 2), rel=1e-12)


def test_the_tail_with_four_degrees_of_freedom_is_the_closed_form():
    for x in (0.5, 3.0, 11.0):
        assert chi_square_sf(x, 4) == pytest.approx(math.exp(-x / 2) * (1 + x / 2), rel=1e-12)


def test_the_tail_with_one_degree_of_freedom_is_the_error_function():
    for x in (0.004, 1.0, 3.841459, 10.0):
        assert chi_square_sf(x, 1) == pytest.approx(math.erfc(math.sqrt(x / 2)), rel=1e-10)


def test_a_statistic_of_zero_leaves_the_whole_mass_in_the_tail():
    assert chi_square_sf(0.0, 3) == 1.0


def test_the_tail_refuses_a_negative_statistic_and_an_empty_design():
    with pytest.raises(ValueError):
        chi_square_sf(-1.0, 2)
    with pytest.raises(ValueError):
        chi_square_sf(1.0, 0)


# --- Friedman ----------------------------------------------------------------------------------


def test_a_perfectly_consistent_table_gives_the_statistic_computed_by_hand():
    """Three algorithms, ten blocks, the same order every time.

    Mean ranks are 1, 2 and 3, so the statistic is 12N/(k(k+1)) * sum(R^2) - 3N(k+1), that is
    120/12 * 14 - 120 = 20. With two degrees of freedom the tail is exp(-10).
    """
    table = [[1.0, 2.0, 3.0]] * 10

    result = friedman(table)

    assert isinstance(result, FriedmanResult)
    assert result.blocks == 10
    assert result.treatments == 3
    assert result.degrees_of_freedom == 2
    assert result.mean_ranks == (1.0, 2.0, 3.0)
    assert result.statistic == pytest.approx(20.0, rel=1e-12)
    assert result.p_value == pytest.approx(math.exp(-10.0), rel=1e-12)
    assert result.significant(alpha=0.05)


def test_a_table_where_nothing_differs_has_no_evidence_against_the_null():
    table = [[5.0, 5.0, 5.0]] * 8

    result = friedman(table)

    assert result.mean_ranks == (2.0, 2.0, 2.0)
    assert result.statistic == pytest.approx(0.0, abs=1e-12)
    assert result.p_value == 1.0
    assert not result.significant(alpha=0.05)


def test_the_order_of_the_blocks_cannot_change_the_statistic():
    table = [[1.0, 3.0, 2.0], [2.0, 1.0, 3.0], [3.0, 2.0, 1.0], [1.0, 2.0, 3.0]]

    assert friedman(table).statistic == pytest.approx(friedman(table[::-1]).statistic, rel=1e-12)


def test_friedman_refuses_a_design_it_cannot_read():
    with pytest.raises(ValueError):
        friedman([[1.0], [2.0]])  # one treatment compares with nothing
    with pytest.raises(ValueError):
        friedman([])
    with pytest.raises(ValueError):
        friedman([[1.0, 2.0], [1.0, 2.0, 3.0]])  # a block missing a treatment


# --- Nemenyi -----------------------------------------------------------------------------------


def test_the_critical_difference_is_the_published_constant_times_the_design():
    """k=3 and N=10: 2.343 * sqrt(3*4 / (6*10)) = 2.343 * sqrt(0.2)."""
    expected = 2.343 * math.sqrt(0.2)

    assert nemenyi_critical_difference(3, 10) == pytest.approx(expected, rel=1e-12)


def test_more_blocks_narrow_the_critical_difference():
    assert nemenyi_critical_difference(5, 31) < nemenyi_critical_difference(5, 10)


def test_a_looser_alpha_narrows_the_critical_difference():
    assert nemenyi_critical_difference(5, 10, alpha=0.10) < nemenyi_critical_difference(5, 10)


def test_the_critical_difference_refuses_what_the_table_does_not_cover():
    with pytest.raises(ValueError):
        nemenyi_critical_difference(11, 10)
    with pytest.raises(ValueError):
        nemenyi_critical_difference(1, 10)
    with pytest.raises(ValueError):
        nemenyi_critical_difference(3, 0)
    with pytest.raises(ValueError):
        nemenyi_critical_difference(3, 10, alpha=0.01)


# --- effect size -------------------------------------------------------------------------------


def test_the_effect_size_of_a_sample_against_itself_is_a_half():
    assert a12([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(0.5)


def test_the_effect_size_is_one_when_every_value_is_larger():
    assert a12([4.0, 5.0], [1.0, 2.0, 3.0]) == 1.0


def test_the_effect_size_counts_a_tie_as_half_a_win():
    """Pairs (1,2), (1,3), (2,2), (2,3): one tie and three losses, so (0 + 0.5) / 4."""
    assert a12([1.0, 2.0], [2.0, 3.0]) == pytest.approx(0.125)


def test_the_effect_size_needs_both_samples():
    with pytest.raises(ValueError):
        a12([], [1.0])
    with pytest.raises(ValueError):
        a12([1.0], [])


# --- dispersion --------------------------------------------------------------------------------


def test_the_dispersion_carries_the_spread_next_to_the_centre():
    """A table that shows only a mean hides the thirty-one runs behind it."""
    spread = dispersion([1.0, 2.0, 3.0, 4.0])

    assert spread.count == 4
    assert spread.mean == pytest.approx(2.5)
    assert spread.median == pytest.approx(2.5)
    assert spread.stdev == pytest.approx(math.sqrt(5.0 / 3.0))


def test_the_interquartile_range_is_the_distance_between_the_quartiles():
    """Nine values put the quartiles on real observations, so 3 and 7 under any convention."""
    assert dispersion([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]).iqr == pytest.approx(4.0)


def test_a_single_run_has_a_centre_but_no_spread():
    spread = dispersion([3.0])

    assert spread.mean == 3.0
    assert spread.stdev == 0.0
    assert spread.iqr == 0.0


def test_the_dispersion_refuses_an_empty_sample():
    with pytest.raises(ValueError):
        dispersion([])


# --- from the study's results to a table ---------------------------------------------------------


def _result(algorithm, scenario, seed, believed, task="qa"):
    return RunResult(
        algorithm=algorithm,
        version="1",
        task=task,
        scenario=scenario,
        seed=seed,
        budget=4,
        evaluations=4,
        believed=tuple(believed),
        truth=tuple(believed),
        feasible_believed=len(believed),
        infeasible_believed=0,
        history=(),
        announced=(),
        false_feasible=0,
    )


def test_a_table_blocks_by_seed_and_columns_by_algorithm():
    results = [
        _result("alpha", "batch", 1, [(0.1, 0.1)]),
        _result("beta", "batch", 1, [(0.2, 0.2)]),
        _result("alpha", "batch", 2, [(0.3, 0.3)]),
        _result("beta", "batch", 2, [(0.4, 0.4)]),
    ]

    table = metric_table(results, lambda result: result.believed[0][0])

    assert table.algorithms == ("alpha", "beta")
    assert table.blocks == (1, 2)
    assert table.rows == ((0.1, 0.2), (0.3, 0.4))


def test_an_unbalanced_design_is_refused_rather_than_averaged_away():
    """Friedman needs every algorithm in every block. A missing run is a fact, not a gap to fill."""
    results = [
        _result("alpha", "batch", 1, [(0.1, 0.1)]),
        _result("beta", "batch", 1, [(0.2, 0.2)]),
        _result("alpha", "batch", 2, [(0.3, 0.3)]),
    ]

    with pytest.raises(ValueError, match="beta"):
        metric_table(results, lambda result: result.believed[0][0])


def test_two_runs_of_the_same_algorithm_in_one_block_are_refused():
    results = [
        _result("alpha", "batch", 1, [(0.1, 0.1)]),
        _result("alpha", "batch", 1, [(0.9, 0.9)]),
    ]

    with pytest.raises(ValueError, match="twice"):
        metric_table(results, lambda result: result.believed[0][0])


def test_the_table_feeds_friedman_straight():
    results = []
    for seed in (1, 2, 3, 4):
        results.append(_result("alpha", "batch", seed, [(0.1, 0.1)]))
        results.append(_result("beta", "batch", seed, [(0.2, 0.2)]))
        results.append(_result("gamma", "batch", seed, [(0.3, 0.3)]))

    table = metric_table(results, lambda result: result.believed[0][0])
    result = friedman(table.rows)

    assert result.mean_ranks == (1.0, 2.0, 3.0)
    assert result.blocks == 4


def test_a_column_is_the_paired_sample_of_one_algorithm():
    """Â12 compares two algorithms over the same blocks; the column is what it reads."""
    results = [
        _result("alpha", "batch", 1, [(0.1, 0.1)]),
        _result("beta", "batch", 1, [(0.2, 0.2)]),
        _result("alpha", "batch", 2, [(0.3, 0.3)]),
        _result("beta", "batch", 2, [(0.4, 0.4)]),
    ]

    table = metric_table(results, lambda result: result.believed[0][0])

    assert table.column("alpha") == (0.1, 0.3)
    assert table.column("beta") == (0.2, 0.4)


def test_a_table_with_no_runs_at_all_is_refused():
    with pytest.raises(ValueError, match="at least one run"):
        metric_table([], lambda result: 0.0)


def test_a_metric_where_more_is_better_reverses_the_ranks():
    """Hypervolume is maximised; IGD+ is minimised. The test has to be told which it is reading."""
    table = [[1.0, 2.0, 3.0]] * 6

    minimising = friedman(table)
    maximising = friedman(table, lower_is_better=False)

    assert minimising.mean_ranks == (1.0, 2.0, 3.0)
    assert maximising.mean_ranks == (3.0, 2.0, 1.0)
    assert maximising.statistic == pytest.approx(minimising.statistic, rel=1e-12)


def test_the_summary_keeps_the_five_numbers_a_box_plot_draws():
    """Nine values put the quartiles on observations: 3 and 7, between 1 and 9."""
    spread = dispersion([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0])

    assert spread.minimum == 1.0
    assert spread.lower_quartile == pytest.approx(3.0)
    assert spread.median == pytest.approx(5.0)
    assert spread.upper_quartile == pytest.approx(7.0)
    assert spread.maximum == 9.0


def test_a_single_run_puts_every_one_of_the_five_numbers_on_the_same_value():
    spread = dispersion([3.0])

    assert (spread.minimum, spread.lower_quartile, spread.median) == (3.0, 3.0, 3.0)
    assert (spread.upper_quartile, spread.maximum) == (3.0, 3.0)


# --- Friedman with ties ------------------------------------------------------------------------


def test_ties_between_two_algorithms_give_the_mcnemar_statistic():
    """Six blocks where only one succeeds, and twenty-five where both do the same.

    With two treatments the test is McNemar's: (6 - 0)^2 / (6 + 0) = 6, and the tail with one
    degree of freedom is erfc(sqrt(3)). Read without the ties it would be 36/31, not significant.
    """
    table = [[1.0, 0.0]] * 6 + [[1.0, 1.0]] * 20 + [[0.0, 0.0]] * 5

    result = friedman(table, lower_is_better=False)

    assert result.statistic == pytest.approx(6.0, rel=1e-12)
    assert result.p_value == pytest.approx(math.erfc(math.sqrt(3.0)), rel=1e-10)
    assert result.significant()


def test_a_table_of_successes_gives_the_cochran_statistic():
    """Columns add to 5, 3 and 1, rows to 1, 1, 2, 2 and 3, and nine successes in all.

    Cochran's Q is (k-1)(k * sum(G^2) - T^2) / (kT - sum(L^2)), that is
    2 * (3 * 35 - 81) / (27 - 19) = 6, and the tail is exp(-3).
    """
    table = [[1, 0, 0], [1, 0, 0], [1, 1, 0], [1, 1, 0], [1, 1, 1]]

    result = friedman(table, lower_is_better=False)

    assert result.statistic == pytest.approx(6.0, rel=1e-12)
    assert result.p_value == pytest.approx(math.exp(-3.0), rel=1e-12)


def test_a_partial_tie_is_corrected_by_hand():
    """Ranks (1, 2.5, 2.5) in all four blocks: totals 4, 10 and 10, around an expected 8.

    2 * (16 + 4 + 4) / (4 * 13.5 - 48) = 48 / 6 = 8, the most that four blocks of three allow.
    """
    result = friedman([[1.0, 2.0, 2.0]] * 4)

    assert result.statistic == pytest.approx(8.0, rel=1e-12)
    assert result.p_value == pytest.approx(math.exp(-4.0), rel=1e-12)


def test_a_block_where_everything_ties_adds_no_evidence_and_is_counted():
    table = [[1.0, 2.0, 3.0], [2.0, 1.0, 3.0], [1.0, 2.0, 2.0]]

    alone = friedman(table)
    with_ties = friedman([*table, *[[5.0, 5.0, 5.0]] * 7])

    assert with_ties.statistic == pytest.approx(alone.statistic, rel=1e-12)
    assert (alone.blocks, alone.tied_blocks) == (3, 0)
    assert (with_ties.blocks, with_ties.tied_blocks) == (10, 7)


# --- one task and one scenario at a time ----------------------------------------------------------


@pytest.mark.parametrize("other", [("realtime", "qa"), ("batch", "code")])
def test_a_table_never_mixes_scenarios_nor_tasks(other):
    """A seed draws the same noise in every scenario: two of them are not two blocks (ADR 0039)."""
    scenario, task = other
    results = [
        _result("alpha", "batch", 1, [(0.1, 0.1)]),
        _result("alpha", scenario, 2, [(0.1, 0.1)], task=task),
    ]

    with pytest.raises(ValueError, match="one task and one scenario"):
        metric_table(results, lambda result: result.believed[0][0])


def test_an_algorithm_missing_from_the_whole_table_is_noticed_when_it_is_expected():
    """Without the list, a method that failed on one scenario would vanish from its test."""
    results = [_result("alpha", "batch", 1, [(0.1, 0.1)])]

    with pytest.raises(ValueError, match="beta"):
        metric_table(results, lambda result: 0.0, algorithms=("alpha", "beta"))


# --- Holm -----------------------------------------------------------------------------------------


def test_holm_by_hand():
    """0.005 * 4, 0.01 * 3, 0.03 * 2, and 0.04 * 1, which cannot be below the one before it."""
    assert holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx((0.03, 0.06, 0.06, 0.02))


def test_tests_still_to_come_are_counted_as_if_they_said_nothing():
    """One test of a planned nine pays for the nine: 0.005 * 9, and then 0.01 * 8."""
    assert holm([0.01, 0.005], family=9) == pytest.approx((0.08, 0.045))
    assert holm([0.01, 0.005], family=9) == pytest.approx(holm([0.01, 0.005, *[1.0] * 7])[:2])


def test_a_later_test_never_takes_back_an_earlier_rejection():
    """This is what lets the first task be reported before the third is collected."""
    rng = random.Random(9)
    rejected = 0
    for _ in range(500):
        first = [rng.random() ** 6 for _ in range(3)]
        later = [rng.random() ** rng.choice((1, 6)) for _ in range(6)]
        early, final = holm(first, family=9), holm(first + later)[:3]
        assert all(after <= before + 1e-12 for before, after in zip(early, final, strict=True))
        rejected += sum(p < 0.05 for p in early)
    assert rejected > 100, "the cases must hold rejections to take back"


def test_nine_tests_of_nothing_accuse_something_one_time_in_twenty():
    """Independent uniform p-values: 1 - (1 - 0.05 / 9) ** 9 = 0.0489, against 0.37 uncorrected."""
    rng = random.Random(5)
    worlds = 20_000

    accused = sum(min(holm([rng.random() for _ in range(9)])) < 0.05 for _ in range(worlds))

    assert accused / worlds == pytest.approx(1 - (1 - 0.05 / 9) ** 9, abs=0.005)


def test_an_adjusted_p_value_is_still_a_probability():
    assert holm([0.9, 0.8]) == (1.0, 1.0)
    assert holm([]) == ()


def test_a_family_smaller_than_its_tests_is_refused():
    with pytest.raises(ValueError, match="family"):
        holm([0.1, 0.2, 0.3], family=2)


# --- paired differences ---------------------------------------------------------------------------


def test_flipping_signs_agrees_with_counting_every_flip():
    """Five equal differences: only all plus or all minus is as far out, 2 of 32."""
    assert sign_flip_test([1.0] * 5) == pytest.approx(2 / 32, abs=0.01)
    assert sign_flip_test([-1.0] * 5) == pytest.approx(2 / 32, abs=0.01)


def test_flipping_signs_reads_the_mean_and_not_only_who_won():
    """Four small wins and one large loss add up to -4, and every flip is at least that far out.

    The 8 always outweighs the rest: against it, the four can only leave 12, 10, 8, 6 or 4.
    """
    assert sign_flip_test([1.0, 1.0, 1.0, 1.0, -8.0]) == 1.0


def test_no_difference_is_no_evidence():
    assert sign_flip_test([0.0] * 31) == 1.0


def test_the_smallest_tail_can_still_pay_for_nine_tests():
    assert sign_flip_test([1.0] * 31) == pytest.approx(1 / 10_001)
    assert holm([sign_flip_test([1.0] * 31)], family=9)[0] < 0.05


def test_flipping_signs_gives_the_same_answer_twice():
    sample = [0.3, -0.1, 0.4, 0.2, -0.2, 0.1]
    assert sign_flip_test(sample) == sign_flip_test(sample)


def test_the_interval_of_a_mean_holds_it_and_shrinks_to_a_constant():
    assert mean_interval([0.5] * 31) == (0.5, 0.5)
    # The mean of a hundred signs has a deviation of 0.1, so 95% is about 0.196 to each side.
    low, high = mean_interval([-1.0, 1.0] * 50)
    assert low == pytest.approx(-0.196, abs=0.03)
    assert high == pytest.approx(0.196, abs=0.03)


def test_a_paired_comparison_needs_a_pair():
    with pytest.raises(ValueError, match="at least one"):
        sign_flip_test([])
    with pytest.raises(ValueError, match="at least one"):
        mean_interval([])
