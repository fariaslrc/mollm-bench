"""Confere as execuções da T17h sem olhar o desempenho de nenhum método.

    PYTHONPATH=src python docs/evidence/T17h-conferencia.py <pasta das execucoes>

Responde só se as regras da ADR 0052 valeram: orçamento gasto, mesmo começo, mesma resposta para a
mesma leitura, grade por toda a tabela. Nenhum objetivo, frente ou métrica é impresso.
"""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from mollm_bench.study import START, read_results

ALONE = {"random_search", "reduced_grid"}


def main(folder: Path) -> None:
    runs = [one for path in sorted(folder.glob("*/*/*.jsonl")) for one in read_results(path)]
    counted = Counter((run.algorithm, run.budget) for run in runs)
    print(f"{len(runs)} execucoes")
    for (name, budget), count in sorted(counted.items()):
        print(f"  {name}, {budget} avaliacoes: {count}")
    print("pararam antes do orcamento:", sum(run.evaluations != run.budget for run in runs))

    starts = defaultdict(set)
    answers: dict = {}
    shared = different = 0
    for run in runs:
        keys = [one.key for one in run.history]
        if run.algorithm not in ALONE:
            starts[run.seed].add(tuple(keys[:START]))
        times: Counter = Counter()
        for one in run.history:
            reading = (run.scenario, run.seed, one.key, times[one.key])
            times[one.key] += 1
            if reading in answers:
                shared += 1
                different += answers[reading] != one.objectives
            answers.setdefault(reading, one.objectives)
    print("comecos por semente, entre os que aprendem:", sorted({len(s) for s in starts.values()}))
    print("sementes com comeco proprio:", len({next(iter(s)) for s in starts.values()}))
    print(f"leituras repetidas entre execucoes: {shared}, com outra resposta: {different}")

    for budget in sorted({run.budget for run in runs}):
        grid = next(r for r in runs if r.algorithm == "reduced_grid" and r.budget == budget)
        models = Counter(one.key[0] for one in grid.history)
        print(f"grade com {budget}:", dict(sorted(models.items())))

    reread = defaultdict(list)
    for run in runs:
        reread[run.algorithm].append(run.evaluations - len({one.key for one in run.history}))
    print("maior numero de releituras em uma execucao:")
    for name, counts in sorted(reread.items()):
        print(f"  {name}: {max(counts)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
