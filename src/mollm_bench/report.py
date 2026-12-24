"""Every table and every figure of the paper, out of one function and one command.

The protocol promises that no number of the paper is typed by hand. This module is where that
promise is kept: it reads the results of a study, computes the metrics, runs the tests, draws the
figures, and writes a directory a reviewer can open. Nothing here decides anything about the
study; it only reports what the runs already say.

Two refusals are deliberate. The reference point of the hypervolume is never derived from the
fronts being measured (ADR 0010), so it has to be given. And a metric that is undefined for some
run is reported with its spread but never ranked, because a Friedman test over a design with a
hole compares algorithms on different blocks.

The reasoning is in ``docs/adr/0021-figuras-em-svg-escritas-aqui.md``.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mollm_bench.analysis import (
    Dispersion,
    FriedmanResult,
    a12,
    dispersion,
    friedman,
    metric_table,
    nemenyi_critical_difference,
)
from mollm_bench.figures import (
    Figure,
    critical_difference_diagram,
    front_projection,
    render,
    spread_plot,
)
from mollm_bench.metrics import hypervolume, igd_plus, nondominated
from mollm_bench.study import RunResult, read_results


@dataclass(frozen=True)
class Metric:
    """One column of the results: what it is called, which way is better, and if it can be ranked.

    ``ranked`` is false where "better" is not defined. The belief error is signed: positive is
    optimism and negative is an unlucky draw, and ordering the two would invent a preference the
    study does not have. What a method believes, and the share of its promises that a limit
    breaks, describe the method; only what it delivers ranks it (ADR 0037).
    """

    label: str
    lower_is_better: bool
    ranked: bool = True


METRICS: Mapping[str, Metric] = {
    "hypervolume": Metric("Hipervolume entregue", lower_is_better=False),
    "igd_plus": Metric("IGD+ contra a melhor frente conhecida", lower_is_better=True),
    "feasibility": Metric("Taxa de entrega viavel", lower_is_better=False),
    "believed_hypervolume": Metric("Hipervolume acreditado", lower_is_better=False, ranked=False),
    "false_feasible": Metric("Parcela de falsos viaveis", lower_is_better=True, ranked=False),
    "belief_error": Metric("Erro de crenca", lower_is_better=False, ranked=False),
}


@dataclass(frozen=True)
class Report:
    """Everything the paper needs, computed once."""

    algorithms: tuple[str, ...]
    spreads: Mapping[str, Mapping[str, Dispersion]]
    tests: Mapping[str, FriedmanResult]
    critical_differences: Mapping[str, float]
    effect_sizes: Mapping[tuple[str, str], Mapping[str, float]]
    tables: str
    figures: Mapping[str, Figure]

    def effect_size(self, first: str, second: str, metric: str) -> float:
        """Â12 of ``first`` against ``second``, whichever order the caller asks in.

        The pairs are stored once, in the algorithms' own order; asking for the other direction
        returns the complement, so no caller has to remember which way they were stored.
        """
        if (first, second) in self.effect_sizes:
            return self.effect_sizes[(first, second)][metric]
        return 1.0 - self.effect_sizes[(second, first)][metric]


def _best_known_fronts(results: Sequence[RunResult]) -> dict[str, tuple[tuple[float, ...], ...]]:
    """Per scenario, the nondominated union of every true front: the IGD+ reference set."""
    gathered: dict[str, list[tuple[float, ...]]] = {}
    for result in results:
        gathered.setdefault(result.scenario, []).extend(result.truth)
    return {scenario: nondominated(points) for scenario, points in gathered.items()}


def _values(
    results: Sequence[RunResult], reference: Sequence[float]
) -> dict[str, dict[tuple[str, int, str], float | None]]:
    """Every metric of every run, keyed by scenario, seed and algorithm.

    ``None`` is a metric that run does not define. IGD+ needs a front and a reference set; a run
    that delivered nothing feasible has neither, and writing a zero there would reward it. The
    share of false feasible points needs an announcement, for the same reason.
    """
    best_known = _best_known_fronts(results)
    values: dict[str, dict[tuple[str, int, str], float | None]] = {name: {} for name in METRICS}
    for result in results:
        key = (result.scenario, result.seed, result.algorithm)
        believed = hypervolume(result.believed, reference)
        delivered = hypervolume(result.truth, reference)
        values["hypervolume"][key] = delivered
        values["believed_hypervolume"][key] = believed
        values["belief_error"][key] = believed - delivered
        values["feasibility"][key] = 1.0 if result.truth else 0.0
        values["false_feasible"][key] = (
            result.false_feasible / len(result.announced) if result.announced else None
        )
        target = best_known.get(result.scenario, ())
        values["igd_plus"][key] = (
            igd_plus(result.truth, target) if result.truth and target else None
        )
    return values


def build_report(results: Sequence[RunResult], reference: Sequence[float]) -> Report:
    """Compute every number and every figure of the study, from the runs alone."""
    if not results:
        raise ValueError("a report needs at least one run")
    if not reference:
        raise ValueError(
            "the hypervolume reference point has to be given; it belongs to the release, "
            "and deriving it from the fronts being measured would change every number"
        )
    width = len(results[0].believed[0]) if results[0].believed else len(reference)
    if len(reference) != width:
        raise ValueError(f"the reference point has {len(reference)} objectives, the fronts {width}")

    values = _values(results, reference)
    algorithms = tuple(sorted({result.algorithm for result in results}))

    spreads: dict[str, dict[str, Dispersion]] = {}
    tests: dict[str, FriedmanResult] = {}
    critical_differences: dict[str, float] = {}
    for name, metric in METRICS.items():
        column = values[name]
        spreads[name] = {}
        for algorithm in algorithms:
            sample = [
                value
                for (_, _, who), value in sorted(column.items())
                if who == algorithm and value is not None
            ]
            if sample:
                spreads[name][algorithm] = dispersion(sample)
        if not metric.ranked or any(value is None for value in column.values()):
            continue
        if len(algorithms) < 2:
            continue
        table = metric_table(
            results, lambda result, c=column: c[(result.scenario, result.seed, result.algorithm)]
        )
        tests[name] = friedman(table.rows, lower_is_better=metric.lower_is_better)
        critical_differences[name] = nemenyi_critical_difference(len(algorithms), len(table.rows))

    effect_sizes: dict[tuple[str, str], dict[str, float]] = {}
    for first in algorithms:
        for second in algorithms:
            if first >= second:
                continue
            pair: dict[str, float] = {}
            for name, metric in METRICS.items():
                if not metric.ranked:
                    continue
                left = [v for (_, _, who), v in sorted(values[name].items()) if who == first]
                right = [v for (_, _, who), v in sorted(values[name].items()) if who == second]
                left = [v for v in left if v is not None]
                right = [v for v in right if v is not None]
                if left and right:
                    pair[name] = (
                        a12(left, right) if not metric.lower_is_better else a12(right, left)
                    )
            effect_sizes[(first, second)] = pair

    figures = _figures(results, algorithms, values, spreads, tests, critical_differences)
    tables = _tables(algorithms, spreads, tests, critical_differences, effect_sizes, reference)
    return Report(
        algorithms=algorithms,
        spreads=spreads,
        tests=tests,
        critical_differences=critical_differences,
        effect_sizes=effect_sizes,
        tables=tables,
        figures=figures,
    )


def _figures(
    results: Sequence[RunResult],
    algorithms: Sequence[str],
    values: Mapping[str, Mapping[tuple[str, int, str], float | None]],
    spreads: Mapping[str, Mapping[str, Dispersion]],
    tests: Mapping[str, FriedmanResult],
    critical_differences: Mapping[str, float],
) -> dict[str, Figure]:
    figures: dict[str, Figure] = {}
    for name, result in tests.items():
        ordered = sorted(zip(algorithms, result.mean_ranks, strict=True), key=lambda pair: pair[1])
        figures[f"critical-difference-{name.replace('_', '-')}.svg"] = critical_difference_diagram(
            tuple(who for who, _ in ordered),
            tuple(rank for _, rank in ordered),
            critical_differences[name],
        )

    for name, metric in METRICS.items():
        samples = {
            algorithm: [
                value
                for (_, _, who), value in sorted(values[name].items())
                if who == algorithm and value is not None
            ]
            for algorithm in algorithms
        }
        samples = {who: sample for who, sample in samples.items() if sample}
        if samples:
            figures[f"spread-{name.replace('_', '-')}.svg"] = spread_plot(
                samples, label=metric.label
            )

    scenarios = sorted({result.scenario for result in results})
    for scenario in scenarios:
        fronts: dict[str, list[tuple[float, ...]]] = {}
        for result in results:
            if result.scenario == scenario and result.truth:
                fronts.setdefault(result.algorithm, []).extend(result.truth)
        fronts = {who: list(nondominated(points)) for who, points in fronts.items()}
        if fronts:
            figures[f"front-{scenario}.svg"] = front_projection(
                fronts, labels=("f1 (erro)", "f2 (custo por mil)")
            )
    return figures


def _number(value: float) -> str:
    return f"{value:.4f}"


def _tables(
    algorithms: Sequence[str],
    spreads: Mapping[str, Mapping[str, Dispersion]],
    tests: Mapping[str, FriedmanResult],
    critical_differences: Mapping[str, float],
    effect_sizes: Mapping[tuple[str, str], Mapping[str, float]],
    reference: Sequence[float],
) -> str:
    lines = [
        "# Resultados",
        "",
        "Gerado por `python -m mollm_bench.report`. Nenhum numero deste arquivo foi digitado a",
        "mao; para refazer qualquer um deles, rode o comando sobre o mesmo arquivo de execucoes.",
        "",
        f"Ponto de referencia do hipervolume: {', '.join(_number(v) for v in reference)}.",
        "",
    ]

    for name, metric in METRICS.items():
        if name not in spreads or not spreads[name]:
            continue
        lines += [
            f"## {metric.label}",
            "",
            "| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for algorithm in algorithms:
            spread = spreads[name].get(algorithm)
            if spread is None:
                continue
            lines.append(
                f"| {algorithm} | {spread.count} | {_number(spread.mean)} | "
                f"{_number(spread.stdev)} | {_number(spread.median)} | {_number(spread.iqr)} | "
                f"{_number(spread.minimum)} | {_number(spread.maximum)} |"
            )
        lines.append("")
        if name in tests:
            result = tests[name]
            lines += [
                f"Friedman: estatistica {_number(result.statistic)}, "
                f"{result.degrees_of_freedom} grau(s) de liberdade, "
                f"p = {_number(result.p_value)}, "
                f"{result.blocks} blocos, {result.tied_blocks} com todos empatados. "
                f"Diferenca critica de Nemenyi a 5%: "
                f"{_number(critical_differences[name])}.",
                "",
                "Postos medios: "
                + ", ".join(
                    f"{who} {rank:.2f}"
                    for who, rank in zip(algorithms, result.mean_ranks, strict=True)
                )
                + ".",
                "",
            ]
        elif metric.ranked:
            lines += [
                "Sem teste de Friedman: a metrica nao esta definida em toda execucao, e um "
                "desenho com buraco compararia algoritmos sobre blocos diferentes.",
                "",
            ]

    ranked = [name for name, metric in METRICS.items() if metric.ranked]
    if effect_sizes:
        lines += [
            "## Tamanho de efeito A12 de Vargha-Delaney",
            "",
            "Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que "
            "maior seja melhor em toda metrica.",
            "",
            "| Par | " + " | ".join(METRICS[name].label for name in ranked) + " |",
            "| --- |" + " --- |" * len(ranked),
        ]
        for (first, second), pair in sorted(effect_sizes.items()):
            cells = [_number(pair[name]) if name in pair else "-" for name in ranked]
            lines.append(f"| {first} vs {second} | " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines) + "\n"


def write_report(report: Report, directory: Path) -> tuple[Path, ...]:
    """Write the tables and every figure into ``directory``, creating it if needed."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    written = [directory / "tables.md"]
    written[0].write_text(report.tables, encoding="utf-8")
    for name, figure in sorted(report.figures.items()):
        path = directory / name
        path.write_text(render(figure), encoding="utf-8")
        written.append(path)
    return tuple(written)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m mollm_bench.report",
        description="Turn the results of a study into the tables and figures of the paper.",
    )
    parser.add_argument("results", type=Path, help="the JSONL written by study.write_results")
    parser.add_argument("--out", type=Path, required=True, help="directory to write into")
    parser.add_argument(
        "--reference",
        type=float,
        nargs="+",
        required=True,
        help="the hypervolume reference point declared by the release, one value per objective",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    report = build_report(read_results(arguments.results), reference=tuple(arguments.reference))
    for path in write_report(report, arguments.out):
        print(path)
    return 0
