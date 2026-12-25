"""Tests for the metrics, each against a value derived by hand.

"Looks reasonable" is not a test for a metric. Every number below was computed on paper first, and
the comment says how.
"""

import random

import pytest

from mollm_bench.metrics import (
    belief_error,
    budget_to_target,
    dominates,
    hypervolume,
    igd_plus,
    igd_plus_under_noise,
    nadir,
    nondominated,
    same_points,
)

# The classic two-objective front, with reference point (4, 4).
FRONT = ((1.0, 3.0), (2.0, 2.0), (3.0, 1.0))
REFERENCE = (4.0, 4.0)


def test_domination_is_better_or_equal_everywhere_and_better_somewhere():
    assert dominates((1.0, 1.0), (2.0, 2.0))
    assert dominates((1.0, 2.0), (1.0, 3.0))
    assert not dominates((1.0, 3.0), (3.0, 1.0)), "a trade-off dominates nothing"
    assert not dominates((1.0, 1.0), (1.0, 1.0)), "an equal point does not dominate"


def test_the_nondominated_filter_keeps_the_trade_offs_and_drops_the_rest():
    points = FRONT + ((2.5, 2.5), (3.0, 3.0))

    assert set(nondominated(points)) == set(FRONT)


def test_duplicates_collapse_into_one_point():
    assert nondominated(((1.0, 1.0), (1.0, 1.0))) == ((1.0, 1.0),)


def test_the_hypervolume_of_the_classic_front_is_six():
    """By inclusion and exclusion: 3 + 4 + 3 - 2 - 1 - 2 + 1 = 6."""
    assert hypervolume(FRONT, REFERENCE) == pytest.approx(6.0)


def test_a_single_point_covers_its_own_box():
    assert hypervolume(((2.0, 2.0),), REFERENCE) == pytest.approx(4.0)


def test_an_empty_front_covers_nothing():
    assert hypervolume((), REFERENCE) == 0.0


def test_a_point_outside_the_reference_contributes_nothing():
    assert hypervolume(((5.0, 5.0),), REFERENCE) == 0.0


def test_a_dominated_point_adds_nothing_to_the_hypervolume():
    assert hypervolume(FRONT + ((3.0, 3.0),), REFERENCE) == pytest.approx(6.0)


def test_the_hypervolume_works_in_three_dimensions():
    """One box of 1 x 1 x 1 plus a disjoint box of 1 x 1 x 1 inside the unit cube reference."""
    points = ((0.0, 1.0, 1.0), (1.0, 0.0, 1.0))

    assert hypervolume(points, (2.0, 2.0, 2.0)) == pytest.approx(3.0)


def test_a_better_front_has_the_larger_hypervolume():
    better = tuple((a - 0.5, b - 0.5) for a, b in FRONT)

    assert hypervolume(better, REFERENCE) > hypervolume(FRONT, REFERENCE)


def test_igd_plus_is_zero_when_the_front_reaches_every_reference_point():
    assert igd_plus(FRONT, FRONT) == pytest.approx(0.0)


def test_igd_plus_ignores_being_better_than_the_reference():
    """The plus in IGD+ means only the shortfall counts, never the surplus."""
    better = ((0.0, 0.0),)

    assert igd_plus(better, ((1.0, 1.0),)) == pytest.approx(0.0)


def test_igd_plus_measures_the_shortfall_by_hand():
    """One reference point at (1, 1), one front point at (2, 2): the gap is sqrt(2)."""
    assert igd_plus(((2.0, 2.0),), ((1.0, 1.0),)) == pytest.approx(2**0.5)


def test_igd_plus_averages_over_the_reference_set():
    """Gaps of 1 and 0 over two reference points average to 0.5."""
    front = ((1.0, 2.0),)
    reference_set = ((1.0, 1.0), (1.0, 2.0))

    assert igd_plus(front, reference_set) == pytest.approx(0.5)


def test_igd_plus_needs_a_reference_set():
    with pytest.raises(ValueError, match="reference"):
        igd_plus(FRONT, ())


# --- IGD+ under noise: who picks by the promise gets the truth ------------------------------------

NOTHING = (1.0, 1.0)


def test_under_noise_a_swapped_promise_costs_what_plain_igd_plus_cannot_see():
    """Two perfect points, each announced with the values of the other.

    Whoever wants (0, 1) is sent to (1, 0) and falls one short, and the same the other way round.
    """
    truth = ((0.0, 1.0), (1.0, 0.0))
    promise = ((1.0, 0.0), (0.0, 1.0))

    assert igd_plus(truth, truth) == 0.0
    assert igd_plus_under_noise(promise, truth, truth, NOTHING) == pytest.approx(1.0)


def test_under_noise_an_honest_promise_of_the_whole_front_costs_nothing():
    front = ((0.0, 1.0), (1.0, 0.0))
    assert igd_plus_under_noise(front, front, front, NOTHING) == 0.0


def test_under_noise_without_noise_it_is_igd_plus():
    """Branke's Property 3, on a pair where the plain distance would pick the wrong point.

    From (0, 0), the first point is nearer, 0.5 against 10, but it falls short by more.
    """
    points = ((0.5, 0.0), (0.4, -10.0))
    target = ((0.0, 0.0),)

    assert igd_plus(points, target) == pytest.approx(0.4)
    assert igd_plus_under_noise(points, points, target, NOTHING) == pytest.approx(0.4)


def test_under_noise_no_promise_beats_the_truth():
    """Branke's Property 2, over random sets: a false promise never pays."""
    rng = random.Random(7)

    def cloud(size):
        return tuple(tuple(rng.random() for _ in range(4)) for _ in range(size))

    dearer = 0
    for _ in range(300):
        truth, target = cloud(6), cloud(5)
        promise = tuple(tuple(v + rng.uniform(-0.3, 0.3) for v in one) for one in truth)
        honest = igd_plus_under_noise(truth, truth, target, (1.0,) * 4)
        misled = igd_plus_under_noise(promise, truth, target, (1.0,) * 4)

        assert honest == pytest.approx(igd_plus(truth, target))
        assert misled >= honest - 1e-12
        dearer += misled > honest + 1e-9
    assert dearer > 150, "the noise has to mislead someone, or this proves nothing"


def test_under_noise_a_pick_that_breaks_a_limit_is_worth_nothing():
    value = igd_plus_under_noise(((0.0, 0.0),), (None,), ((0.0, 0.0),), NOTHING)
    assert value == pytest.approx(2**0.5)


def test_under_noise_announcing_nothing_is_worth_nothing():
    assert igd_plus_under_noise((), (), ((0.0, 0.0),), NOTHING) == pytest.approx(2**0.5)


def test_under_noise_equal_promises_are_averaged_and_not_taken_in_order():
    """The user cannot tell them apart: 0 and 5, whichever comes first."""
    promise = ((0.0, 0.0), (0.0, 0.0))
    truth = ((0.0, 0.0), (3.0, 4.0))

    for one in (truth, truth[::-1]):
        assert igd_plus_under_noise(promise, one, ((0.0, 0.0),), NOTHING) == pytest.approx(2.5)


def test_under_noise_every_promise_needs_its_truth_and_a_target():
    with pytest.raises(ValueError, match="one truth"):
        igd_plus_under_noise(FRONT, FRONT[:1], FRONT, NOTHING)
    with pytest.raises(ValueError, match="reference set"):
        igd_plus_under_noise(FRONT, FRONT, (), NOTHING)


def test_the_nadir_is_the_worst_value_seen_on_each_objective():
    assert nadir(FRONT) == (3.0, 3.0)


def test_the_budget_to_target_is_the_first_evaluation_that_delivers_it():
    """The third evaluation completes the front and takes the hypervolume to 6."""
    delivered = [FRONT[:1], FRONT[:2], FRONT]

    assert budget_to_target(delivered, target=6.0, reference=REFERENCE) == 3


def test_the_budget_to_target_counts_from_one():
    assert budget_to_target([[(1.0, 1.0)]], target=9.0, reference=REFERENCE) == 1


def test_a_target_never_reached_is_reported_as_missing():
    assert budget_to_target([(), [(3.0, 3.0)]], target=6.0, reference=REFERENCE) is None
    assert budget_to_target([], target=6.0, reference=REFERENCE) is None


def test_a_target_reached_and_lost_was_reached():
    """Under noise a method may withdraw a good point. The first arrival is the budget."""
    delivered = [(), FRONT, FRONT[:1], FRONT]

    assert budget_to_target(delivered, target=6.0, reference=REFERENCE) == 2


def test_pieces_that_were_never_delivered_together_do_not_reach_the_target():
    """Everything ever delivered is worth 6, and no single moment was worth more than 4."""
    delivered = [[point] for point in FRONT]

    assert budget_to_target(delivered, target=5.0, reference=REFERENCE) is None


def test_a_target_of_nothing_is_refused():
    with pytest.raises(ValueError, match="target"):
        budget_to_target([FRONT], target=0.0, reference=REFERENCE)


def test_the_budget_to_target_agrees_with_a_search_step_by_step():
    """The shipped one skips evaluations that cannot be enough. The answer must not change."""
    rng = random.Random(16)
    found = set()
    for _ in range(300):
        delivered = [
            [(rng.random(), rng.random()) for _ in range(rng.randint(0, 3))] for _ in range(8)
        ]
        target = rng.uniform(0.3, 1.1)
        volumes = [hypervolume(front, (1.0, 1.0)) for front in delivered]
        expected = next((n for n, v in enumerate(volumes, start=1) if v >= target), None)

        assert budget_to_target(delivered, target, (1.0, 1.0)) == expected
        found.add(expected)
    assert {None, 1, 8} <= found, "the cases must cover never, at once and only at the end"


def test_the_same_points_are_the_same_in_any_order_and_up_to_rounding():
    assert same_points(FRONT, FRONT[::-1])
    assert same_points([(0.3,)], [(0.1 + 0.2,)])
    assert not same_points([(0.3,)], [(0.300001,)])
    assert not same_points(FRONT, FRONT[:2])


def test_the_belief_error_is_positive_when_the_algorithm_was_optimistic():
    """Believed (1, 1) but truly (2, 2): believed hypervolume 9, true 4, optimism 5."""
    believed = ((1.0, 1.0),)
    truth = ((2.0, 2.0),)

    assert belief_error(believed, truth, REFERENCE) == pytest.approx(5.0)


def test_the_belief_error_is_zero_when_the_noise_did_not_mislead():
    assert belief_error(FRONT, FRONT, REFERENCE) == pytest.approx(0.0)


def test_the_belief_error_can_be_negative_when_the_draw_was_unlucky():
    believed = ((3.0, 3.0),)
    truth = ((2.0, 2.0),)

    assert belief_error(believed, truth, REFERENCE) < 0


def test_the_belief_error_needs_the_two_sides_to_match():
    with pytest.raises(ValueError, match="same"):
        belief_error(FRONT, ((1.0, 1.0),), REFERENCE)


def test_points_of_different_width_are_refused():
    with pytest.raises(ValueError, match="objectives"):
        hypervolume(((1.0, 2.0), (1.0, 2.0, 3.0)), REFERENCE)


def _inclusion_exclusion(points, reference):
    """An independent, obviously-correct hypervolume: slow, exponential, and not the one shipped."""
    from itertools import combinations

    inside = [p for p in points if all(a < b for a, b in zip(p, reference, strict=False))]
    total = 0.0
    for size in range(1, len(inside) + 1):
        for combination in combinations(inside, size):
            corner = [max(p[i] for p in combination) for i in range(len(reference))]
            volume = 1.0
            for index, value in enumerate(corner):
                volume *= max(0.0, reference[index] - value)
            total += volume * (-1) ** (size + 1)
    return total


@pytest.mark.parametrize("objectives", [1, 2, 3, 4, 5])
def test_the_shipped_hypervolume_agrees_with_an_independent_implementation(objectives):
    """Slicing is fast but subtle; inclusion and exclusion is slow but obvious. They must agree."""
    rng = random.Random(20261220 + objectives)
    reference = tuple(1.0 for _ in range(objectives))

    for number in range(50):
        digits = 1 if number % 2 else 3  # one digit makes ties, duplicates and points on the edge
        points = tuple(
            tuple(round(rng.random(), digits) for _ in range(objectives))
            for _ in range(rng.randint(1, 7))
        )
        assert hypervolume(points, reference) == pytest.approx(
            _inclusion_exclusion(points, reference), abs=1e-9
        )


def test_a_point_outside_the_reference_box_contributes_nothing():
    """A point worse than the reference on one objective is as good as absent."""
    reference = (4.0, 4.0)
    inside = ((1.0, 1.0),)
    with_outsider = ((1.0, 1.0), (5.0, 0.5))
    assert hypervolume(inside, reference) == 9.0
    assert hypervolume(with_outsider, reference) == hypervolume(inside, reference)
