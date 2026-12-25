"""The metrics the study reports.

All objectives are minimized, so a point dominates another when it is no worse everywhere and
better somewhere. Every function here is pure: no state, no clock, no input or output, which is
what lets each one be tested against a value derived by hand.

The reasoning behind the choices is in ``docs/adr/0010-metricas-do-estudo.md``.
"""

from __future__ import annotations

import math
import operator
import statistics
from bisect import bisect_left
from collections.abc import Sequence

Point = Sequence[float]


def _check_width(points: Sequence[Point], width: int | None = None) -> int:
    widths = {len(point) for point in points}
    if len(widths) > 1:
        raise ValueError(
            f"points must all have the same number of objectives, got {sorted(widths)}"
        )
    found = widths.pop() if widths else (width or 0)
    if width is not None and found != width:
        raise ValueError(f"points have {found} objectives but the reference point has {width}")
    return found


def dominates(a: Point, b: Point) -> bool:
    """True when ``a`` is no worse than ``b`` everywhere and better somewhere."""
    return all(x <= y for x, y in zip(a, b, strict=False)) and any(
        x < y for x, y in zip(a, b, strict=False)
    )


def nondominated(points: Sequence[Point]) -> tuple[tuple[float, ...], ...]:
    """The Pareto front of a set, with duplicates collapsed, in first-seen order."""
    if not points:
        return ()
    _check_width(points)
    unique = list(dict.fromkeys(tuple(map(float, point)) for point in points))
    return tuple(
        point
        for point in unique
        if not any(_covers(other, point) and other != point for other in unique)
    )


def nadir(points: Sequence[Point]) -> tuple[float, ...]:
    """The worst value observed on each objective, the usual starting point for a reference."""
    if not points:
        raise ValueError("a nadir needs at least one point")
    _check_width(points)
    return tuple(max(point[index] for point in points) for index in range(len(points[0])))


def hypervolume(points: Sequence[Point], reference: Point) -> float:
    """The volume dominated by ``points`` and bounded by ``reference``.

    Computed by slicing objectives: the set is cut along the last objective, and each slice is the
    hypervolume of a projection one dimension smaller, multiplied by the slice's depth. Exact, and
    fast enough for the fronts this study produces, which hold tens of points, not thousands.

    A point that is not better than the reference on every objective contributes nothing, which is
    why the reference must be chosen once and written into the release: changing it changes every
    number.
    """
    if not points:
        return 0.0
    _check_width(points, len(reference))
    inside = [
        tuple(float(value) for value in point)
        for point in points
        if all(value < limit for value, limit in zip(point, reference, strict=False))
    ]
    return _hypervolume(inside, tuple(float(value) for value in reference))


def _hypervolume(points: Sequence[tuple[float, ...]], reference: tuple[float, ...]) -> float:
    """The volume of points already inside the box. A dominated one adds nothing."""
    if not points:
        return 0.0
    if len(reference) == 1:
        return reference[0] - min(point[0] for point in points)
    if len(reference) == 2:
        return _area(points, reference)

    total = 0.0
    front: list[tuple[float, ...]] = []
    ordered = sorted(points, key=lambda point: point[-1])
    for index, point in enumerate(ordered):
        projected = point[:-1]
        if not any(_covers(other, projected) for other in front):
            front = [other for other in front if not _covers(projected, other)]
            front.append(projected)
        upper = ordered[index + 1][-1] if index + 1 < len(ordered) else reference[-1]
        if upper > point[-1]:
            total += _hypervolume(front, reference[:-1]) * (upper - point[-1])
    return total


def _area(points: Sequence[tuple[float, ...]], reference: tuple[float, ...]) -> float:
    """Two objectives need no slices: one pass from the left, keeping the lowest edge so far."""
    total, edge = 0.0, reference[1]
    for x, y in sorted(points):
        if y < edge:
            total += (reference[0] - x) * (edge - y)
            edge = y
    return total


def _covers(a: Point, b: Point) -> bool:
    return all(map(operator.le, a, b))


def igd_plus(front: Sequence[Point], reference_set: Sequence[Point]) -> float:
    """Mean modified distance from each reference point to the nearest point of the front.

    The modification is the plus: only the shortfall counts. Being better than a reference point
    on an objective adds nothing to the distance, which is what makes IGD+ agree with Pareto
    dominance where plain IGD does not.
    """
    if not reference_set:
        raise ValueError("IGD+ needs a non-empty reference set")
    if not front:
        return math.inf
    _check_width(front)
    _check_width(reference_set, len(front[0]))

    total = 0.0
    for target in reference_set:
        total += min(_shortfall(point, target) for point in front)
    return total / len(reference_set)


def _shortfall(point: Point, target: Point) -> float:
    """How far ``point`` falls short of ``target``. Being better on an objective adds nothing."""
    return math.sqrt(sum(max(a - z, 0.0) ** 2 for a, z in zip(point, target, strict=True)))


def igd_plus_under_noise(
    promised: Sequence[Point],
    actual: Sequence[Point | None],
    reference_set: Sequence[Point],
    nothing: Point,
) -> float:
    """What a user falls short of when they pick by the promise and get the truth.

    This is the noise-aware IGD+ of Branke (doi 10.1109/TEVC.2024.3438115), averaged over the
    reference set. Every reference point stands for a user who wants it. That user takes the
    announced point that promises to fall short of it by the least, and is charged the shortfall of
    its actual values. Without noise this is plain IGD+, and no promise does better than the truth.

    Three conventions are ours. A point whose ``actual`` is ``None`` breaks a limit, and picking it
    is worth ``nothing``. So is an empty announcement. And promises that serve the user
    equally well are averaged, since nothing sets them apart.
    """
    if not reference_set:
        raise ValueError("IGD+ under noise needs a non-empty reference set")
    if len(promised) != len(actual):
        raise ValueError(f"{len(promised)} promises need one truth each, got {len(actual)}")
    got = [nothing if one is None else one for one in actual]
    total = 0.0
    for target in reference_set:
        promised_loss = [_shortfall(point, target) for point in promised]
        least = min(promised_loss, default=0.0)
        picks = [one for one, loss in zip(got, promised_loss, strict=True) if loss == least]
        total += statistics.fmean(_shortfall(one, target) for one in picks or [nothing])
    return total / len(reference_set)


def budget_to_target(
    delivered: Sequence[Sequence[Point]], target: float, reference: Point
) -> int | None:
    """How many evaluations it took to deliver ``target`` hypervolume, counted from one.

    ``delivered`` holds one front per evaluation: what the run would have handed over had it
    stopped there. A target reached and then lost to a later draw was reached.

    ``None`` when the target was never reached, which is itself a result and must not be reported
    as the budget: a run that never arrived has no time to average.
    """
    if target <= 0:
        raise ValueError(f"the target must be positive, got {target!r}")

    def within_reach(count: int) -> bool:
        together = nondominated([point for front in delivered[:count] for point in front])
        return hypervolume(together, reference) >= target

    # Everything delivered so far, put together, only grows and bounds each single front. The
    # evaluations before it is enough cannot be the answer, and are most of them.
    counts = range(1, len(delivered) + 1)
    first = counts[bisect_left(counts, True, key=within_reach) :]
    return next(
        (count for count in first if hypervolume(delivered[count - 1], reference) >= target), None
    )


def belief_error(believed: Sequence[Point], truth: Sequence[Point], reference: Point) -> float:
    """How much the noise flattered the front the algorithm reported.

    ``believed`` holds the objective values the search actually saw; ``truth`` holds the same
    configurations re-evaluated against the reference means of the suite, in the same order.

    Positive means optimism: the reported front looked better than those configurations really
    are. Negative means an unlucky draw hid a front that was in fact better. Only a suite that
    keeps its repetitions can compute this at all.
    """
    if len(believed) != len(truth):
        raise ValueError(
            "believed and true fronts must describe the same configurations, in the same order"
        )
    return hypervolume(believed, reference) - hypervolume(truth, reference)


def same_points(one: Sequence[Point], other: Sequence[Point]) -> bool:
    """The same points in any order, up to the last digits.

    A mean may differ there between versions of Python, whose ``sum`` rounds differently.
    """
    return len(one) == len(other) and all(
        math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
        for left, right in zip(sorted(one), sorted(other), strict=True)
        for a, b in zip(left, right, strict=True)
    )
