"""The statistical analysis of a study: ranks, Friedman, Nemenyi, effect size and spread.

The protocol in ``docs/protocolo.md`` fixes what has to be computed; this module computes it with
the standard library alone, so the gate that checks the analysis never needs a scientific stack and
never disagrees with it by a version. Every expected value in ``tests/test_analysis.py`` comes from
a closed form or from arithmetic a reader can redo by hand.

Two habits of this project survive here. A conclusion is never carried by a mean alone, so
:func:`dispersion` is what a table reports. And a design that Friedman cannot legitimately read is
refused rather than patched: :func:`metric_table` raises instead of filling a missing run.

The reasoning is in ``docs/adr/0020-analise-estatistica.md``.
"""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

RESAMPLES = 10_000
"""How many random draws a paired comparison takes, fixed in the protocol, section 6."""

NEMENYI_Q = {
    0.05: (1.960, 2.343, 2.569, 2.728, 2.850, 2.949, 3.031, 3.102, 3.164),
    0.10: (1.645, 2.052, 2.291, 2.459, 2.589, 2.693, 2.780, 2.855, 2.920),
}
"""Critical values of the studentized range over sqrt(2), for two and up to ten treatments.

The constants are the published ones (Demšar, 2006, table 5), indexed from two treatments. They
are a table, not a computation: deriving them would mean integrating the studentized range
distribution, and a table a reviewer can check against the paper is worth more here than a
quadrature nobody will verify.
"""


@dataclass(frozen=True)
class FriedmanResult:
    """One Friedman test: the statistic, its tail, and the ranks it was computed from.

    ``tied_blocks`` counts the blocks where every treatment tied. They say nothing about which one
    is better, so ``blocks - tied_blocks`` is the evidence the test really had.
    """

    statistic: float
    degrees_of_freedom: int
    p_value: float
    mean_ranks: tuple[float, ...]
    blocks: int
    treatments: int
    tied_blocks: int

    def significant(self, alpha: float = 0.05) -> bool:
        """Whether the null of equal mean ranks is rejected at ``alpha``."""
        return self.p_value < alpha


@dataclass(frozen=True)
class Dispersion:
    """A centre and the spread around it, because a mean alone hides the runs behind it.

    The quartiles are kept, not only the distance between them: a box plot draws the edges, and a
    summary that stored only the width could not be drawn without going back to the sample.
    """

    count: int
    mean: float
    median: float
    stdev: float
    lower_quartile: float
    upper_quartile: float
    minimum: float
    maximum: float

    @property
    def iqr(self) -> float:
        """The distance between the quartiles."""
        return self.upper_quartile - self.lower_quartile


@dataclass(frozen=True)
class MetricTable:
    """A balanced block design: one row per block, one column per algorithm.

    A block is a seed. ``rows`` is exactly what :func:`friedman` reads, and ``algorithms`` says
    what each column is.
    """

    algorithms: tuple[str, ...]
    blocks: tuple[int, ...]
    rows: tuple[tuple[float, ...], ...]

    def column(self, algorithm: str) -> tuple[float, ...]:
        """Every block's value for one algorithm, in block order: a paired sample."""
        index = self.algorithms.index(algorithm)
        return tuple(row[index] for row in self.rows)


def average_ranks(values: Sequence[float], lower_is_better: bool = True) -> tuple[float, ...]:
    """Rank one block, best first, splitting the positions a tie occupies.

    Ties take the mean of the positions they cover, which is what keeps the sum of the ranks in a
    block equal to k(k+1)/2 whatever the ties are. It does not keep their variance, which a tie
    shrinks: :func:`friedman` accounts for that.
    """
    if not values:
        raise ValueError("a block needs at least one value to rank")

    ordered = sorted(
        range(len(values)), key=lambda index: values[index], reverse=not lower_is_better
    )
    ranks = [0.0] * len(values)
    position = 0
    while position < len(ordered):
        last = position
        while last + 1 < len(ordered) and values[ordered[last + 1]] == values[ordered[position]]:
            last += 1
        shared = (position + last) / 2 + 1
        for index in ordered[position : last + 1]:
            ranks[index] = shared
        position = last + 1
    return tuple(ranks)


def chi_square_sf(x: float, degrees_of_freedom: int) -> float:
    """The chi-square upper tail: the probability of a statistic at least as large as ``x``.

    This is the regularized upper incomplete gamma Q(k/2, x/2), by the series below the transition
    and by the continued fraction above it. Both are the textbook forms, and the tests pin them to
    the closed forms that exist for one, two and four degrees of freedom.
    """
    if x < 0:
        raise ValueError(f"a chi-square statistic is never negative, got {x!r}")
    if degrees_of_freedom < 1:
        raise ValueError(f"a test needs at least one degree of freedom, got {degrees_of_freedom!r}")
    if x == 0:
        return 1.0
    return _gamma_q(degrees_of_freedom / 2.0, x / 2.0)


def _gamma_q(a: float, x: float) -> float:
    if x < a + 1.0:
        return 1.0 - _gamma_p_series(a, x)
    return _gamma_q_fraction(a, x)


def _gamma_p_series(a: float, x: float) -> float:
    term = 1.0 / a
    total = term
    index = a
    for _ in range(1000):
        index += 1.0
        term *= x / index
        total += term
        if abs(term) < abs(total) * 1e-16:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gamma_q_fraction(a: float, x: float) -> float:
    tiny = 1e-300
    b = x + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / b
    h = d
    for index in range(1, 1000):
        an = -index * (index - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return h * math.exp(-x + a * math.log(x) - math.lgamma(a))


def friedman(table: Sequence[Sequence[float]], lower_is_better: bool = True) -> FriedmanResult:
    """The Friedman test over a balanced block design.

    Each row is one block (here, one seed on one task and scenario) and each column one treatment
    (one algorithm). The ranks are taken inside each block: only the order there carries
    information, never how hard a seed was.

    The statistic is corrected for ties: the spread of the rank totals over the variance the ranks
    really have, and not over the one they would have if no value ever repeated. Without ties it is
    the usual formula. With two treatments it is McNemar's statistic, and over successes and
    failures it is Cochran's Q. When every block is fully tied there is no evidence at all, and the
    result is a statistic of zero. The reasoning is in
    ``docs/adr/0038-friedman-com-correcao-de-empates.md``.
    """
    if not table:
        raise ValueError("Friedman needs at least one block")
    widths = {len(row) for row in table}
    if len(widths) > 1:
        raise ValueError(f"every block must hold every treatment, got widths {sorted(widths)}")
    treatments = widths.pop()
    if treatments < 2:
        raise ValueError(f"a comparison needs at least two treatments, got {treatments}")

    blocks = len(table)
    middle = (treatments + 1) / 2
    totals = [0.0] * treatments
    variation = 0.0
    tied_blocks = 0
    for row in table:
        ranks = average_ranks(row, lower_is_better=lower_is_better)
        for index, rank in enumerate(ranks):
            totals[index] += rank
            variation += (rank - middle) ** 2
        tied_blocks += all(rank == middle for rank in ranks)
    mean_ranks = tuple(total / blocks for total in totals)

    between = sum((total - blocks * middle) ** 2 for total in totals)
    statistic = (treatments - 1) * between / variation if variation else 0.0
    degrees_of_freedom = treatments - 1
    return FriedmanResult(
        statistic=statistic,
        degrees_of_freedom=degrees_of_freedom,
        p_value=chi_square_sf(statistic, degrees_of_freedom),
        mean_ranks=mean_ranks,
        blocks=blocks,
        treatments=treatments,
        tied_blocks=tied_blocks,
    )


def nemenyi_critical_difference(treatments: int, blocks: int, alpha: float = 0.05) -> float:
    """How far two mean ranks must sit before the post hoc test calls them different.

    ``q * sqrt(k(k+1) / (6N))``, with ``q`` from :data:`NEMENYI_Q`. The whole design enters: more
    blocks narrow it, more treatments widen it. It is the width of the bar in a critical
    difference diagram, and the only legitimate way to read one.

    It takes the ranks as if no value repeated. Ties only shrink their variance, so with many ties
    the bar is wider than it needs to be: it may miss a difference, and it does not invent one.
    """
    if alpha not in NEMENYI_Q:
        raise ValueError(f"no published constants for alpha={alpha!r}; have {sorted(NEMENYI_Q)}")
    table = NEMENYI_Q[alpha]
    if not 2 <= treatments <= len(table) + 1:
        raise ValueError(f"the table covers 2 to {len(table) + 1} treatments, got {treatments!r}")
    if blocks < 1:
        raise ValueError(f"a design needs at least one block, got {blocks!r}")
    return table[treatments - 2] * math.sqrt(treatments * (treatments + 1) / (6.0 * blocks))


def holm(p_values: Sequence[float], family: int | None = None) -> tuple[float, ...]:
    """Holm's step-down adjustment, in the order the p-values came in.

    Rejecting where the result is below ``alpha`` keeps the chance of any false rejection in the
    whole family below ``alpha``, whatever the dependence between the tests.

    ``family`` is how many tests were planned, when some are still to come. Those count as if
    they had said nothing. Adding them later can only lower a value reported today, so what was
    rejected stays rejected.
    """
    planned = len(p_values) if family is None else family
    if planned < len(p_values):
        raise ValueError(f"a family of {planned} cannot hold {len(p_values)} tests")
    adjusted = [0.0] * len(p_values)
    highest = 0.0
    for position, index in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        highest = max(highest, (planned - position) * p_values[index])
        adjusted[index] = min(1.0, highest)
    return tuple(adjusted)


def sign_flip_test(differences: Sequence[float]) -> float:
    """Two-sided p of the mean of paired differences, by flipping their signs at random.

    If neither side of a pair did better, each difference could as well have had the other sign.
    The p is the share of :data:`RESAMPLES` random flips whose mean is at least as far from zero
    as the one seen, counting the one seen, so it is never zero. The draws are fixed: the same
    sample always gets the same answer.
    """
    if not differences:
        raise ValueError("a paired comparison needs at least one pair")
    rng = random.Random(0)
    # The hair of slack keeps a flip that ties with what was seen from losing to rounding.
    seen = abs(math.fsum(differences)) * (1 - 1e-12)
    beyond = sum(
        abs(math.fsum(one if rng.random() < 0.5 else -one for one in differences)) >= seen
        for _ in range(RESAMPLES)
    )
    return (beyond + 1) / (RESAMPLES + 1)


def mean_interval(values: Sequence[float]) -> tuple[float, float]:
    """The 95% interval of a mean: the middle of the means of :data:`RESAMPLES` resamples."""
    if not values:
        raise ValueError("an interval needs at least one value")
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(RESAMPLES))
    tail = round(RESAMPLES * 0.025)
    return means[tail], means[-tail - 1]


def a12(a: Sequence[float], b: Sequence[float]) -> float:
    """Vargha-Delaney Â12: the chance a value drawn from ``a`` beats one drawn from ``b``.

    A tie counts half. One half means no effect; the distance from one half is the effect, and it
    is reported next to a p-value because significance is not size.
    """
    if not a or not b:
        raise ValueError("an effect size needs both samples")
    wins = sum(1.0 if x > y else 0.5 if x == y else 0.0 for x in a for y in b)
    return wins / (len(a) * len(b))


def dispersion(values: Sequence[float]) -> Dispersion:
    """The centre and the spread of a sample, as every table of this study has to report it."""
    if not values:
        raise ValueError("a sample needs at least one value")
    sample = [float(value) for value in values]
    if len(sample) == 1:
        only = sample[0]
        return Dispersion(1, only, only, 0.0, only, only, only, only)
    lower, _, upper = statistics.quantiles(sample, n=4, method="inclusive")
    return Dispersion(
        count=len(sample),
        mean=statistics.fmean(sample),
        median=statistics.median(sample),
        stdev=statistics.stdev(sample),
        lower_quartile=lower,
        upper_quartile=upper,
        minimum=min(sample),
        maximum=max(sample),
    )


def metric_table(
    results: Sequence[Any],
    value_of: Callable[[Any], float],
    algorithms: Sequence[str] | None = None,
) -> MetricTable:
    """Turn the runs of one task and one scenario into the block design Friedman reads.

    One block per seed, one column per algorithm, and a refusal when the design is not balanced.
    A missing run means one algorithm was compared on fewer blocks than another; averaging over
    that would answer a question nobody asked.

    Two scenarios do not go into one table: the same seed draws the same noise in both, and the
    same evidence would count twice (ADR 0039). ``algorithms`` names the columns expected, so
    that one missing from every block is noticed too.
    """
    if not results:
        raise ValueError("a table needs at least one run")
    if len({(result.task, result.scenario) for result in results}) > 1:
        raise ValueError("a table holds one task and one scenario, where a block is a seed")
    names = tuple(sorted(algorithms or {result.algorithm for result in results}))
    blocks = tuple(sorted({result.seed for result in results}))
    scenario = results[0].scenario

    cells: dict[tuple[int, str], float] = {}
    for result in results:
        key = (result.seed, result.algorithm)
        if key in cells:
            raise ValueError(
                f"{result.algorithm!r} ran twice on {scenario!r} seed {result.seed}; "
                "a block holds one run per algorithm"
            )
        cells[key] = float(value_of(result))

    rows = []
    for block in blocks:
        missing = [name for name in names if (block, name) not in cells]
        if missing:
            raise ValueError(
                f"the design is not balanced: {scenario!r} seed {block} is missing "
                f"{', '.join(repr(name) for name in missing)}"
            )
        rows.append(tuple(cells[(block, name)] for name in names))
    return MetricTable(algorithms=names, blocks=blocks, rows=tuple(rows))
