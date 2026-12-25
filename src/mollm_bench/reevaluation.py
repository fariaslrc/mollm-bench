"""The verdict on the re-evaluation of the leader, by the rule written before the data.

The hypothesis is that the rule reduces the belief error of the proposed method and does not raise
what it delivers. Section 6 of ``docs/protocolo.md`` says what would refute it, and this module
only applies that. It reads paired differences, the method minus the same method without the rule,
seed by seed.

A table outside the design is described and never judged. Another budget answers another question,
and more seeds until one table passes is not the test that was written down.

The reasoning is in ``docs/adr/0047-o-que-a-reavaliacao-custa-e-rende.md`` and
``docs/adr/0049-o-veredito-da-reavaliacao.md``.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping
from dataclasses import dataclass

from mollm_bench.analysis import holm, mean_interval, sign_flip_test

METHOD = "im_c_moead_mixed"
ABLATION = "im_c_moead_mixed_no_reeval"

ALPHA = 0.05
PLANNED_TABLES = 9
PLANNED_BUDGET = 200
PLANNED_SEEDS = tuple(range(1, 32))


@dataclass(frozen=True)
class Paired:
    """One table: the method minus its ablation on each seed. ``aside`` informs, never decides."""

    seeds: tuple[int, ...]
    budget: int
    belief: tuple[float, ...]
    delivered: tuple[float, ...]
    aside: Mapping[str, tuple[float, ...]]

    @property
    def planned(self) -> bool:
        return self.seeds == PLANNED_SEEDS and self.budget == PLANNED_BUDGET


@dataclass(frozen=True)
class TableVerdict:
    """What one table says: ``supported``, ``contradicted``, ``unresolved`` or ``outside``.

    ``belief``, ``delivered`` and ``aside`` are mean differences. ``adjusted_p_value`` is that of
    the belief error after Holm, and ``None`` for a table outside the design.
    """

    status: str
    seeds: int
    belief: float
    p_value: float
    adjusted_p_value: float | None
    delivered: float
    delivered_interval: tuple[float, float]
    aside: Mapping[str, float]


@dataclass(frozen=True)
class Verdict:
    """The hypothesis as a whole: it ``fails``, it ``stands``, or it is still ``open``."""

    outcome: str
    tables: Mapping[tuple[str, str], TableVerdict]

    def count(self, status: str) -> int:
        return sum(one.status == status for one in self.tables.values())

    @property
    def supported(self) -> int:
        return self.count("supported")

    @property
    def judged(self) -> int:
        return len(self.tables) - self.count("outside")


def judge(tables: Mapping[tuple[str, str], Paired]) -> Verdict:
    """Apply the criterion. The tables still to come count, for Holm, as if they said nothing."""
    p_values = {name: sign_flip_test(one.belief) for name, one in tables.items()}
    planned = [name for name, one in tables.items() if one.planned]
    corrected = holm([p_values[name] for name in planned], max(PLANNED_TABLES, len(planned)))
    adjusted = dict(zip(planned, corrected, strict=True))

    judged = {name: _table(one, p_values[name], adjusted.get(name)) for name, one in tables.items()}
    verdict = Verdict(outcome="open", tables=judged)
    return Verdict(outcome=_outcome(verdict), tables=judged)


def _table(one: Paired, p_value: float, adjusted: float | None) -> TableVerdict:
    belief = statistics.fmean(one.belief)
    if adjusted is None:
        status = "outside"
    elif adjusted >= ALPHA:
        status = "unresolved"
    else:
        status = "supported" if belief < 0 else "contradicted"
    return TableVerdict(
        status=status,
        seeds=len(one.seeds),
        belief=belief,
        p_value=p_value,
        adjusted_p_value=adjusted,
        delivered=statistics.fmean(one.delivered),
        delivered_interval=mean_interval(one.delivered),
        aside={name: statistics.fmean(values) for name, values in one.aside.items()},
    )


def _outcome(verdict: Verdict) -> str:
    """One contradiction settles it at once: a later table cannot undo what Holm rejected."""
    if verdict.count("contradicted"):
        return "fails"
    if verdict.judged < PLANNED_TABLES:
        return "open"
    return "stands" if verdict.supported else "fails"
