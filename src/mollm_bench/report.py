"""Every table and every figure of the paper, out of one function and one command.

The protocol promises that no number of the paper is typed by hand. This module is where that
promise is kept: it reads the runs of a study and the releases they searched, computes the
metrics, runs the tests, draws the figures, and writes a directory a reviewer can open. Nothing
here decides anything about the study; it only reports what the runs already say.

Algorithms are compared inside one task and one scenario, never across them. The main test of
every such group is corrected together with the others, and counts the ones still to come.

Two refusals are deliberate. The yardstick comes from the release and never from the fronts being
measured, so runs that were not made on the table given are refused. And a metric that is
undefined for some run is reported with its spread but never ranked, because a Friedman test over
a design with a hole compares algorithms on different blocks. For the same reason no effect size
is taken over the runs that survived.

Only the design of the protocol is called the main test. Any other budget, set of seeds or set of
methods gets the same numbers under a title that says it is outside (ADR 0052).

The reasoning is in ``docs/adr/0021-figuras-em-svg-escritas-aqui.md`` and
``docs/adr/0043-analise-por-tarefa-e-cenario.md``.
"""

from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mollm_bench.analysis import (
    Dispersion,
    FriedmanResult,
    a12,
    dispersion,
    friedman,
    holm,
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
from mollm_bench.metrics import budget_to_target, igd_plus, igd_plus_under_noise, nondominated
from mollm_bench.problem import TabularProblem
from mollm_bench.reevaluation import (
    ABLATION,
    METHOD,
    PLANNED_BUDGET,
    PLANNED_SEEDS,
    Paired,
    Verdict,
    judge,
)
from mollm_bench.release import IncompatibleRelease, load_release, read_manifest, space_of
from mollm_bench.scenarios import scenario
from mollm_bench.study import RunResult, check_run, deliveries, promises, read_results
from mollm_bench.yardstick import Yardstick, check_yardsticks, without_instability, yardstick_of

PRIMARY = "hypervolume"
"""The metric that carries the conclusion (ADR 0039). The others are secondary."""

ALPHA = 0.05

PLANNED_TESTS = 9
"""Three tasks times three scenarios, fixed in ADR 0039 before any comparison."""

PLANNED_METHODS = (
    "im_c_moead",
    METHOD,
    ABLATION,
    "nsga2",
    "nsga3",
    "parego",
    "qnehvi",
    "random_search",
    "reduced_grid",
    "sms_emoa",
)
"""The ten of the protocol (section 3), fixed before any of them searched a real table."""

TARGET = 0.95
"""The share of the true front's hypervolume a run has to deliver to have arrived."""


ASIDE = ("belief_error_without_instability", "igd_plus_under_noise")
"""Reported next to the verdict on the re-evaluation, and never part of it (protocol, section 6)."""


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
    "igd_plus": Metric("IGD+ contra a frente verdadeira", lower_is_better=True),
    "igd_plus_under_noise": Metric("IGD+ de quem escolhe pelo anuncio", lower_is_better=True),
    "feasibility": Metric("Taxa de entrega viavel", lower_is_better=False),
    "believed_hypervolume": Metric("Hipervolume acreditado", lower_is_better=False, ranked=False),
    "false_feasible": Metric("Parcela de falsos viaveis", lower_is_better=True, ranked=False),
    "belief_error": Metric("Erro de crenca", lower_is_better=False, ranked=False),
    "belief_error_without_instability": Metric(
        "Erro de crenca sem a instabilidade", lower_is_better=False, ranked=False
    ),
}


@dataclass(frozen=True)
class Group:
    """One task and one scenario: the only place where algorithms are compared.

    ``adjusted_p_value`` is that of the main test, after Holm. ``critical_difference`` exists only
    where that test rejects. ``arrivals`` holds, per algorithm and in seed order, the evaluation
    where each run reached the target, or ``None``. ``stopped`` counts the runs of each algorithm
    that ended with budget to spend, and holds only those that have any. ``planned`` says whether
    this is the design of the protocol: the ten methods, its seeds and its budget, all spent.
    """

    task: str
    scenario: str
    budget: int
    yardstick: Yardstick
    spreads: Mapping[str, Mapping[str, Dispersion]]
    tests: Mapping[str, FriedmanResult]
    adjusted_p_value: float | None
    effect_sizes: Mapping[tuple[str, str], Mapping[str, float]]
    arrivals: Mapping[str, tuple[int | None, ...]]
    stopped: Mapping[str, int]
    planned: bool

    @property
    def rejected(self) -> bool:
        """Whether the corrected main test says the algorithms differ here."""
        return self.adjusted_p_value is not None and self.adjusted_p_value < ALPHA

    @property
    def critical_difference(self) -> float | None:
        if not self.rejected:
            return None
        test = self.tests[PRIMARY]
        return nemenyi_critical_difference(test.treatments, test.blocks, ALPHA)

    def effect_size(self, first: str, second: str, metric: str) -> float:
        """Â12 of ``first`` against ``second``, whichever order the caller asks in.

        The pairs are stored once, in the algorithms' own order; asking for the other direction
        returns the complement, so no caller has to remember which way they were stored.
        """
        if (first, second) in self.effect_sizes:
            return self.effect_sizes[(first, second)][metric]
        return 1.0 - self.effect_sizes[(second, first)][metric]


@dataclass(frozen=True)
class Report:
    """Everything the paper needs, computed once. ``groups`` is keyed by task and scenario.

    ``reevaluation`` is the verdict on the rule of the proposed method, and ``None`` when the
    method or its ablation did not run.
    """

    algorithms: tuple[str, ...]
    groups: Mapping[tuple[str, str], Group]
    tables: str
    figures: Mapping[str, Figure]
    reevaluation: Verdict | None


#: One value per run of a group, in the order of the runs. ``None`` is a metric that run does not
#: define: writing a zero there would reward it.
Values = Mapping[str, Sequence[float | None]]


def _values(runs: Sequence[RunResult], ruler: Yardstick, problem: TabularProblem) -> Values:
    """Every metric of every run of one group.

    IGD+ needs a front, and a run that delivered nothing feasible has none. The share of false
    feasible points needs an announcement, for the same reason. IGD+ under noise is always defined:
    a user left with nothing is counted at the reference, where volume ends (ADR 0048).
    """
    three = ruler.without_instability()
    target = ruler.scaled(ruler.front)
    values: dict[str, list[float | None]] = {name: [] for name in METRICS}
    for run in runs:
        believed, delivered = ruler.share(run.believed), ruler.share(run.truth)
        values["hypervolume"].append(delivered)
        values["believed_hypervolume"].append(believed)
        values["belief_error"].append(believed - delivered)
        values["belief_error_without_instability"].append(
            three.share(without_instability(run.believed))
            - three.share(without_instability(run.truth))
        )
        values["feasibility"].append(1.0 if run.truth else 0.0)
        values["false_feasible"].append(
            run.false_feasible / len(run.announced) if run.announced else None
        )
        values["igd_plus"].append(igd_plus(ruler.scaled(run.truth), target) if run.truth else None)
        pairs = promises(run, problem)
        values["igd_plus_under_noise"].append(
            igd_plus_under_noise(
                ruler.scaled([promised for promised, _ in pairs]),
                [None if actual is None else ruler.scaled([actual])[0] for _, actual in pairs],
                target,
                nothing=ruler.scaled([ruler.reference])[0],
            )
        )
    return values


def _samples(
    runs: Sequence[RunResult], algorithms: Sequence[str], column: Sequence[float | None]
) -> dict[str, list[float]]:
    """What each algorithm got, without the runs that do not define the metric."""
    samples: dict[str, list[float]] = {name: [] for name in algorithms}
    for run, value in zip(runs, column, strict=True):
        if value is not None:
            samples[run.algorithm].append(value)
    return {name: sample for name, sample in samples.items() if sample}


def _tests(
    runs: Sequence[RunResult], algorithms: Sequence[str], values: Values
) -> dict[str, FriedmanResult]:
    tests: dict[str, FriedmanResult] = {}
    for name, metric in METRICS.items():
        by_run = {
            (run.algorithm, run.seed): value for run, value in zip(runs, values[name], strict=True)
        }
        if not metric.ranked or None in by_run.values():
            continue
        table = metric_table(
            runs, lambda run, cells=by_run: cells[run.algorithm, run.seed], algorithms
        )
        if len(algorithms) > 1:
            tests[name] = friedman(table.rows, lower_is_better=metric.lower_is_better)
    return tests


def _is_planned(runs: Sequence[RunResult]) -> bool:
    """Whether these are the runs the protocol fixed: none missing, none extra, none cut short."""
    return sorted((run.algorithm, run.seed) for run in runs) == [
        (name, seed) for name in PLANNED_METHODS for seed in PLANNED_SEEDS
    ] and all(run.evaluations == run.budget == PLANNED_BUDGET for run in runs)


def _effect_sizes(
    algorithms: Sequence[str], samples: Mapping[str, Mapping[str, Sequence[float]]]
) -> dict[tuple[str, str], dict[str, float]]:
    sizes: dict[tuple[str, str], dict[str, float]] = {}
    for position, first in enumerate(algorithms):
        for second in algorithms[position + 1 :]:
            pair: dict[str, float] = {}
            for name, metric in METRICS.items():
                left, right = samples[name].get(first), samples[name].get(second)
                # Whoever has no value there failed there. Leaving it out would reward it.
                whole = [len(samples[PRIMARY][who]) for who in (first, second)]
                if metric.ranked and [len(left or ()), len(right or ())] == whole:
                    pair[name] = a12(right, left) if metric.lower_is_better else a12(left, right)
            sizes[(first, second)] = pair
    return sizes


def _tables_by_name(problems: Iterable[TabularProblem]) -> dict[tuple[str, str], TabularProblem]:
    found: dict[tuple[str, str], TabularProblem] = {}
    for problem in problems:
        name = (problem.task, problem.scenario.name)
        if name in found:
            raise ValueError(f"two tables for task {name[0]!r}, scenario {name[1]!r}")
        found[name] = problem
    return found


def build_report(results: Sequence[RunResult], problems: Iterable[TabularProblem]) -> Report:
    """Compute every number and every figure of the study, from its runs and their tables."""
    if not results:
        raise ValueError("a report needs at least one run")
    budgets = sorted({result.budget for result in results})
    if len(budgets) > 1:
        raise ValueError(f"runs with different budgets are not comparable: {budgets}")
    tables = _tables_by_name(problems)
    algorithms = tuple(sorted({result.algorithm for result in results}))
    names = sorted({(result.task, result.scenario) for result in results})

    runs_of: dict[tuple[str, str], list[RunResult]] = {name: [] for name in names}
    for result in sorted(results, key=lambda result: (result.algorithm, result.seed)):
        runs_of[result.task, result.scenario].append(result)

    parts = {}
    for name, runs in runs_of.items():
        if name not in tables:
            raise ValueError(f"no table given for task {name[0]!r}, scenario {name[1]!r}")
        for run in runs:
            check_run(run, tables[name])
        ruler = yardstick_of(tables[name])
        values = _values(runs, ruler, tables[name])
        parts[name] = (ruler, values, _tests(runs, algorithms, values))

    tested = [name for name in names if PRIMARY in parts[name][2]]
    corrected = holm(
        [parts[name][2][PRIMARY].p_value for name in tested], max(PLANNED_TESTS, len(tested))
    )
    adjusted = dict(zip(tested, corrected, strict=True))

    groups: dict[tuple[str, str], Group] = {}
    figures: dict[str, Figure] = {}
    for name, (ruler, values, tests) in parts.items():
        runs = runs_of[name]
        samples = {metric: _samples(runs, algorithms, column) for metric, column in values.items()}
        groups[name] = Group(
            task=name[0],
            scenario=name[1],
            budget=budgets[0],
            yardstick=ruler,
            spreads={
                metric: {who: dispersion(sample) for who, sample in of.items()}
                for metric, of in samples.items()
            },
            tests=tests,
            adjusted_p_value=adjusted.get(name),
            effect_sizes=_effect_sizes(algorithms, samples),
            arrivals=_arrivals(runs, algorithms, tables[name], ruler),
            stopped=Counter(run.algorithm for run in runs if run.evaluations != run.budget),
            planned=_is_planned(runs),
        )
        figures.update(_figures(groups[name], runs, algorithms, samples))
    verdict = None
    if {METHOD, ABLATION} <= set(algorithms):
        verdict = judge(
            {name: _paired(runs_of[name], parts[name][1], budgets[0]) for name in names}
        )
    return Report(
        algorithms=algorithms,
        groups=groups,
        tables=_tables(algorithms, groups, max(PLANNED_TESTS, len(tested)), verdict),
        figures=figures,
        reevaluation=verdict,
    )


def _paired(runs: Sequence[RunResult], values: Values, budget: int) -> Paired:
    """The proposed method minus its ablation, on each seed of one table."""

    def difference(metric: str) -> tuple[float, ...]:
        of = {
            (run.algorithm, run.seed): value
            for run, value in zip(runs, values[metric], strict=True)
        }
        return tuple(of[METHOD, seed] - of[ABLATION, seed] for seed in seeds)

    seeds = tuple(sorted(run.seed for run in runs if run.algorithm == METHOD))
    return Paired(
        seeds=seeds,
        budget=budget,
        belief=difference("belief_error"),
        delivered=difference(PRIMARY),
        aside={name: difference(name) for name in ASIDE},
    )


def _arrivals(
    runs: Sequence[RunResult],
    algorithms: Sequence[str],
    problem: TabularProblem,
    ruler: Yardstick,
) -> dict[str, tuple[int | None, ...]]:
    goal = TARGET * ruler.worth
    return {
        name: tuple(
            budget_to_target(deliveries(run, problem), goal, ruler.reference)
            for run in runs
            if run.algorithm == name
        )
        for name in algorithms
    }


def _figures(
    group: Group,
    runs: Sequence[RunResult],
    algorithms: Sequence[str],
    samples: Mapping[str, Mapping[str, Sequence[float]]],
) -> dict[str, Figure]:
    prefix = "-".join(_slug(name) for name in (group.task, group.scenario) if name)
    figures: dict[str, Figure] = {}
    if group.critical_difference is not None:
        ranks = group.tests[PRIMARY].mean_ranks
        ordered = sorted(zip(algorithms, ranks, strict=True), key=lambda pair: pair[1])
        figures[f"{prefix}-critical-difference-{_slug(PRIMARY)}.svg"] = critical_difference_diagram(
            tuple(who for who, _ in ordered),
            tuple(rank for _, rank in ordered),
            group.critical_difference,
        )

    for name, metric in METRICS.items():
        if samples[name]:
            figures[f"{prefix}-spread-{_slug(name)}.svg"] = spread_plot(
                samples[name], label=metric.label
            )

    fronts: dict[str, list[tuple[float, ...]]] = {}
    for run in runs:
        if run.truth:
            fronts.setdefault(run.algorithm, []).extend(run.truth)
    if fronts:
        figures[f"{prefix}-front.svg"] = front_projection(
            {who: list(nondominated(points)) for who, points in fronts.items()},
            labels=("f1 (erro)", "f2 (custo por mil)"),
        )
    return figures


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _number(value: float) -> str:
    return f"{value:.4f}"


def _probability(value: float) -> str:
    """A tail smaller than the last digit shown is not zero, and is not written as zero."""
    return "< 0.0001" if value < 0.0001 else _number(value)


def _equals(value: float) -> str:
    """The same probability inside a sentence, after its name."""
    shown = _probability(value)
    return shown if shown.startswith("<") else f"= {shown}"


def _tables(
    algorithms: Sequence[str],
    groups: Mapping[tuple[str, str], Group],
    family: int,
    verdict: Verdict | None,
) -> str:
    lines = [
        "# Resultados",
        "",
        "Gerado por `python -m mollm_bench.report`. Nenhum numero deste arquivo foi digitado a",
        "mao; para refazer qualquer um deles, rode o comando sobre as mesmas execucoes e releases.",
        "",
        "Hipervolumes e erros de crenca sao fracoes do hipervolume da frente verdadeira da tabela:",
        "1 e tudo o que ela permite.",
        "",
    ]
    if any(group.adjusted_p_value is not None for group in groups.values()):
        planned = "nove" if family == PLANNED_TESTS else str(family)
        if all(group.planned for group in groups.values()):
            lines += ["## Teste principal: hipervolume entregue", ""]
        else:
            lines += [
                "## Hipervolume entregue, fora do desenho",
                "",
                f"Nao e o teste principal do estudo, que pede os dez metodos, as sementes "
                f"{PLANNED_SEEDS[0]} a {PLANNED_SEEDS[-1]} e {PLANNED_BUDGET} avaliacoes gastas "
                "por inteiro. Os numeros abaixo descrevem, e nao sustentam conclusao.",
                "",
            ]
        lines += [
            f"Friedman em cada tarefa e cenario, com as sementes como blocos. Holm a {ALPHA:.0%} "
            f"sobre os {planned} testes planejados, e os que faltam contam como se nada dissessem. "
            "Rejeitar diz que algum metodo difere de outro. So a diferenca critica diz quais.",
            "",
            "| Tarefa | Cenario | Blocos | Empatados | Estatistica | p | p de Holm | Decisao |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for group in groups.values():
            if group.adjusted_p_value is None:
                continue
            test = group.tests[PRIMARY]
            lines.append(
                f"| {group.task} | {group.scenario} | {test.blocks} | {test.tied_blocks} | "
                f"{_number(test.statistic)} | {_probability(test.p_value)} | "
                f"{_probability(group.adjusted_p_value)} | "
                f"{'rejeita' if group.rejected else 'nao rejeita'} |"
            )
        lines.append("")
    if verdict is not None:
        lines += _verdict_table(verdict)
    for group in groups.values():
        lines += _group_tables(algorithms, group)
    return "\n".join(lines) + "\n"


STATUS = {
    "supported": "apoiada",
    "contradicted": "contrariada",
    "unresolved": "sem resposta",
    "outside": "fora do desenho",
}


def _conclusion(verdict: Verdict) -> str:
    if verdict.outcome == "open":
        return (
            f"Em aberto: {verdict.judged} das nove tabelas do desenho foram julgadas, e nenhuma "
            "contraria a hipotese."
        )
    if verdict.outcome == "stands":
        return (
            f"A hipotese se sustenta: apoiada em {verdict.supported} de {verdict.judged} tabelas "
            "e contrariada em nenhuma."
        )
    contradicted = verdict.count("contradicted")
    why = f"contrariada em {contradicted}" if contradicted else "nao foi apoiada em nenhuma tabela"
    return f"A hipotese cai: {why}. A reavaliacao nao se justifica."


def _verdict_table(verdict: Verdict) -> list[str]:
    lines = [
        "## Hipotese da reavaliacao",
        "",
        "A reavaliacao reduz o erro de crenca e nao aumenta a entrega. Diferencas entre o metodo "
        "proposto e a versao sem ela, semente a semente: permutacao de sinais, bilateral, e Holm "
        f"a {ALPHA:.0%} sobre as nove tabelas do desenho. So o erro de crenca decide.",
        "",
        _conclusion(verdict),
        "",
        "| Tarefa | Cenario | Pares | Erro de crenca | p | p de Holm | Hipotese | "
        "Entrega (preco) | Intervalo de 95% | "
        + " | ".join(METRICS[name].label for name in ASIDE)
        + " |",
        "| --- |" + " --- |" * (8 + len(ASIDE)),
    ]
    for (task, scenario_name), one in verdict.tables.items():
        adjusted = "-" if one.adjusted_p_value is None else _probability(one.adjusted_p_value)
        low, high = one.delivered_interval
        aside = " | ".join(f"{one.aside[name]:+.4f}" for name in ASIDE)
        lines.append(
            f"| {task} | {scenario_name} | {one.seeds} | {one.belief:+.4f} | "
            f"{_probability(one.p_value)} | {adjusted} | {STATUS[one.status]} | "
            f"{one.delivered:+.4f} | {low:+.4f} a {high:+.4f} | {aside} |"
        )
    lines += [
        "",
        "Uma diferenca de entrega que nao se distingue de zero nao prova que a entrega e igual.",
        "",
    ]
    return lines


def _group_tables(algorithms: Sequence[str], group: Group) -> list[str]:
    ruler = group.yardstick
    lines = [
        f"## {', '.join(name for name in (group.task, group.scenario) if name)}",
        "",
        f"Ponto de referencia: {', '.join(_number(value) for value in ruler.reference)}. "
        f"Frente verdadeira: {len(ruler.front)} pontos. "
        f"Orcamento: {group.budget} avaliacoes.",
        "",
    ]
    if group.stopped:
        early = ", ".join(
            f"{who} ({count} de {group.spreads[PRIMARY][who].count})"
            for who, count in sorted(group.stopped.items())
        )
        lines += [f"Pararam antes de gastar o orcamento: {early}.", ""]
    for name, metric in METRICS.items():
        if group.spreads[name]:
            lines += _metric_table(algorithms, group, name, metric)

    lines += [
        f"### Orcamento ate {TARGET:.0%} do hipervolume da frente verdadeira",
        "",
        "Quem nao chegou entra na mediana como mais tarde do que qualquer avaliacao.",
        "",
        "| Algoritmo | Chegaram | Mediana |",
        "| --- | --- | --- |",
    ]
    for algorithm in algorithms:
        arrivals = group.arrivals[algorithm]
        middle = statistics.median([math.inf if one is None else one for one in arrivals])
        reached = sum(one is not None for one in arrivals)
        shown = f"mais de {group.budget}" if math.isinf(middle) else f"{middle:g}"
        lines.append(f"| {algorithm} | {reached} de {len(arrivals)} | {shown} |")
    lines.append("")

    if group.effect_sizes:
        ranked = [name for name, metric in METRICS.items() if metric.ranked]
        lines += [
            "### Tamanho de efeito A12 de Vargha-Delaney",
            "",
            "Valor acima de 0,5 favorece o primeiro algoritmo do par, ja orientado para que "
            "maior seja melhor em toda metrica.",
            "",
            "| Par | " + " | ".join(METRICS[name].label for name in ranked) + " |",
            "| --- |" + " --- |" * len(ranked),
        ]
        for (first, second), pair in group.effect_sizes.items():
            cells = [_number(pair[name]) if name in pair else "-" for name in ranked]
            lines.append(f"| {first} vs {second} | " + " | ".join(cells) + " |")
        lines.append("")
    return lines


def _metric_table(algorithms: Sequence[str], group: Group, name: str, metric: Metric) -> list[str]:
    lines = [
        f"### {metric.label}",
        "",
        "| Algoritmo | n | Media | Desvio | Mediana | IIQ | Minimo | Maximo |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for algorithm in algorithms:
        spread = group.spreads[name].get(algorithm)
        if spread is None:
            continue
        lines.append(
            f"| {algorithm} | {spread.count} | {_number(spread.mean)} | "
            f"{_number(spread.stdev)} | {_number(spread.median)} | {_number(spread.iqr)} | "
            f"{_number(spread.minimum)} | {_number(spread.maximum)} |"
        )
    lines.append("")
    if name in group.tests:
        test = group.tests[name]
        if name == PRIMARY:
            verdict = f"p de Holm {_equals(group.adjusted_p_value)}"
        else:
            verdict = (
                f"p sem correcao {_equals(test.p_value)}; metrica secundaria, "
                "nao sustenta conclusao sozinha"
            )
        lines += [
            f"Friedman: estatistica {_number(test.statistic)}, "
            f"{test.degrees_of_freedom} grau(s) de liberdade, "
            f"{test.blocks} blocos, {test.tied_blocks} com todos empatados; {verdict}.",
            "",
            "Postos medios: "
            + ", ".join(
                f"{who} {rank:.2f}" for who, rank in zip(algorithms, test.mean_ranks, strict=True)
            )
            + ".",
            "",
        ]
        if name == PRIMARY and group.critical_difference is not None:
            lines += [
                f"Diferenca critica de Nemenyi a {ALPHA:.0%}: "
                f"{_number(group.critical_difference)}.",
                "",
            ]
    elif metric.ranked and len(algorithms) > 1:
        lines += [
            "Sem teste de Friedman: a metrica nao esta definida em toda execucao, e um "
            "desenho com buraco compararia algoritmos sobre blocos diferentes.",
            "",
        ]
    return lines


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
    parser.add_argument(
        "--release",
        type=Path,
        nargs="+",
        required=True,
        help="the releases that were searched, one per task, each with its reference written",
    )
    parser.add_argument("--out", type=Path, required=True, help="directory to write into")
    return parser


def load_tables(releases: Sequence[Path], results: Sequence[RunResult]) -> list[TabularProblem]:
    """The tables the runs need, out of releases whose reference follows from their records."""
    problems = []
    for release in releases:
        broken = check_yardsticks(release)
        if broken:
            raise IncompatibleRelease("; ".join(broken))
        manifest = read_manifest(release)
        wanted = {one.scenario for one in results if one.task == manifest["task"]}
        problems += [
            load_release(release, space_of(manifest), scenario(name)) for name in sorted(wanted)
        ]
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    results = read_results(arguments.results)
    try:
        report = build_report(results, load_tables(arguments.release, results))
    except IncompatibleRelease as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    for path in write_report(report, arguments.out):
        print(path)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
