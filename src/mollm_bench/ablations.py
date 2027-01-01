"""The verdict on two components of the proposed method, by the rule written before the runs.

A component stays justified while the method with it delivers more than the same method without it.
The re-evaluation is the exception, and has its own criterion in ``reevaluation``. Here the
inverse model and the instability as an objective are judged by the delivered hypervolume, seed by
seed, and the protocol says what would refute each one.

    python -m mollm_bench.ablations runs-200.jsonl ablations-200.jsonl --release <release/> \\
        --out ablations.md

The first file may hold the ten methods of the study. Only the proposed one is read from it.

The reasoning is in ``docs/adr/0053-as-ablacoes-que-faltavam.md``.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from mollm_bench.problem import TabularProblem
from mollm_bench.reevaluation import METHOD, PLANNED_TABLES, Paired, Verdict, judge
from mollm_bench.release import IncompatibleRelease
from mollm_bench.report import load_tables
from mollm_bench.study import RunResult, check_run, read_results
from mollm_bench.yardstick import Yardstick, without_instability, yardstick_of

COMPONENTS: Mapping[str, str] = {
    "im_c_moead_mixed_no_inverse": "modelo inverso",
    "im_c_moead_mixed_no_instability": "instabilidade como objetivo",
}
"""Each ablation, by the name it signs its runs with, and what it goes without."""

STATUS = {
    "supported": "apoiado",
    "contradicted": "contrariado",
    "unresolved": "sem resposta",
    "outside": "fora do desenho",
}

Key = tuple[str, str, int]


def compare(results: Iterable[RunResult], problems: Iterable[TabularProblem]) -> dict[str, Verdict]:
    """The method against each ablation that ran, on every table both of them searched."""
    tables = {(one.task, one.scenario.name): one for one in problems}
    runs: dict[str, dict[Key, RunResult]] = {METHOD: {}, **{name: {} for name in COMPONENTS}}
    for run in results:
        if run.algorithm in runs:
            if run.evaluations != run.budget:
                raise ValueError(f"{run.algorithm!r} spent {run.evaluations} evaluations")
            check_run(run, tables[run.task, run.scenario])
            runs[run.algorithm][run.task, run.scenario, run.seed] = run

    rulers = {name: yardstick_of(problem) for name, problem in tables.items()}
    whole = runs.pop(METHOD)
    found = {name: _judge(whole, without, rulers) for name, without in runs.items() if without}
    if not found:
        raise ValueError("no ablation among the runs")
    return found


def _judge(
    whole: Mapping[Key, RunResult],
    without: Mapping[Key, RunResult],
    rulers: Mapping[tuple[str, str], Yardstick],
) -> Verdict:
    if whole.keys() != without.keys():
        raise ValueError("the method and its ablation ran on different tables or seeds")
    paired = {}
    for name in sorted({key[:2] for key in whole}):
        seeds = tuple(sorted(key[2] for key in whole if key[:2] == name))
        pairs = [(whole[(*name, seed)], without[(*name, seed)]) for seed in seeds]
        budgets = {run.budget for pair in pairs for run in pair}
        if len(budgets) > 1:
            raise ValueError(f"runs with different budgets are not comparable: {sorted(budgets)}")
        measured = [(_measures(a, rulers[name]), _measures(b, rulers[name])) for a, b in pairs]
        delivered, three, belief = (
            tuple(one[index] - other[index] for one, other in measured) for index in range(3)
        )
        paired[name] = Paired(
            seeds=seeds,
            budget=budgets.pop(),
            # ``judge`` supports what lowers the quantity it reads. A component has to lower what
            # the method fails to deliver, which is this difference with its sign turned.
            belief=tuple(-value for value in delivered),
            delivered=delivered,
            aside={"three": three, "belief_error": belief},
        )
    return judge(paired)


def _measures(run: RunResult, ruler: Yardstick) -> tuple[float, float, float]:
    """Delivered share, the same without the instability, and the belief error."""
    delivered = ruler.share(run.truth)
    three = ruler.without_instability().share(without_instability(run.truth))
    return delivered, three, ruler.share(run.believed) - delivered


def write_tables(verdicts: Mapping[str, Verdict]) -> str:
    lines = [
        "# Ablacoes do metodo proposto",
        "",
        "Gerado por `python -m mollm_bench.ablations`. Hipervolume entregue do metodo proposto "
        "menos o da versao sem o componente, semente a semente: permutacao de sinais, bilateral, "
        "e Holm a 5% sobre as nove tabelas do desenho, em uma familia por componente.",
        "",
    ]
    for name, verdict in verdicts.items():
        lines += [
            f"## Sem {COMPONENTS[name]}",
            "",
            _conclusion(verdict),
            "",
            "| Tarefa | Cenario | Pares | Entrega | Intervalo de 95% | p | p de Holm | "
            "Componente | Entrega sem a instabilidade | Erro de crenca |",
            "| --- |" + " --- |" * 9,
        ]
        for (task, scenario), one in verdict.tables.items():
            low, high = one.delivered_interval
            adjusted = "-" if one.adjusted_p_value is None else f"{one.adjusted_p_value:.4f}"
            lines.append(
                f"| {task} | {scenario} | {one.seeds} | {one.delivered:+.4f} | "
                f"{low:+.4f} a {high:+.4f} | {one.p_value:.4f} | {adjusted} | "
                f"{STATUS[one.status]} | {one.aside['three']:+.4f} | "
                f"{one.aside['belief_error']:+.4f} |"
            )
        lines.append("")
    return "\n".join(lines)


def _conclusion(verdict: Verdict) -> str:
    if verdict.outcome == "open":
        return (
            f"Em aberto: {verdict.judged} das {PLANNED_TABLES} tabelas do desenho foram julgadas, "
            f"{verdict.supported} a favor do componente e nenhuma contra."
        )
    if verdict.outcome == "stands":
        return f"Justificado: apoiado em {verdict.supported} tabelas e contrariado em nenhuma."
    contradicted = verdict.count("contradicted")
    why = f"contrariado em {contradicted}" if contradicted else "nao foi apoiado em nenhuma"
    return f"Nao se justifica: {why} das {verdict.judged} tabelas julgadas."


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--release", nargs="+", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args(argv)
    results = [run for path in arguments.results for run in read_results(path)]
    try:
        text = write_tables(compare(results, load_tables(arguments.release, results)))
    except IncompatibleRelease as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    arguments.out.write_text(text, encoding="utf-8", newline="\n")
    print(arguments.out)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
