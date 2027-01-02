<div align="center">
<img src="docs/img/banner.en.svg" width="100%" alt="MOLLM-Bench. Which LLM pipeline configuration should you pick? Quality, cost, latency and stability.">
</div>

# MOLLM-Bench

[![gate](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml/badge.svg)](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml)

**English** | [Português](README.pt-BR.md)

Choosing a model, a prompt, retrieval, a temperature and a number of steps means trading off quality,
cost, latency and stability. With five models there are 225,680 distinct configurations, and measuring
each one costs money. MOLLM-Bench treats that choice as an expensive, constrained and noisy
multi-objective optimization problem: it measures once with real models, keeps every
repetition, and lets any search algorithm be evaluated afterwards at no API cost.

> **Status:** the suite works end to end and the first of the three tasks is measured. There are
> [results for that task](docs/resultados/README.md), in Portuguese, and **the conclusions of the study wait for the other two**. See [what has been measured](#what-has-been-measured).

## Quick start

You need Python 3.11 or newer. There are no dependencies, no API key and no cost.

1. Get the repository:

   ```sh
   git clone https://github.com/fariaslrc/mollm-bench.git
   cd mollm-bench
   ```

2. Run `python examples/explorer_demo.py`. It prints the path of an HTML page.
3. Open the page, move the latency, failure and cost limits, and see which configurations stay on the
   Pareto front.

![Pareto front explorer: cost per thousand runs against error, with three adjustable limits](docs/img/explorador-dados-ficticios.png)

*The explorer with the example's **made-up data** (its interface is in Portuguese). Filled marks are
on the Pareto front; hollow marks are feasible but dominated.*

| Command | Effect |
| --- | --- |
| `python examples/explorer_demo.py` | Builds the interactive explorer |
| `python examples/offline_collection.py` | Runs a full collection, from measurement to a release on disk |
| `python examples/study_report.py` | Runs a full study, from the algorithms to the tables, figures and statistical tests |
| `python scripts/experiments.py check` | Recomputes the published numbers from the raw data |
| `bash scripts/gate.sh` | Checks style, tests and minimum coverage, as CI does. First: `pip install -e ".[dev]"` |

The examples run offline on made-up numbers, through the same code as a real collection. To measure a
real provider, follow the [collection guide](docs/coleta.md) (in Portuguese).

## Architecture

```mermaid
flowchart LR
    A["Configuration<br/>model, prompt, retrieval"] --> B["① Collection<br/>real models, once"]
    B --> C[("② Release<br/>every repetition")]
    C --> D["③ Oracle<br/>draws one repetition"]
    D <--> E["④ Algorithm<br/>with a fixed budget"]
    C --> F["Reference truth<br/>mean of the repetitions"]
    E --> G["⑤ Evaluation<br/>metrics and statistics"]
    F --> G
```

1. **Collection.** Runs each configuration over the same questions, with several seeds and
   repetitions. It is the only step that spends money. [Command](src/mollm_bench/cli.py) ·
   [Provider](src/mollm_bench/providers.py)
2. **Release.** A directory with the manifest, which freezes prices and conditions, and every
   repetition. [Format](src/mollm_bench/release.py)
3. **Oracle.** Returns one repetition drawn at random, with the noise an engineer would see, and
   counts the budget. [Study](src/mollm_bench/study.py)
4. **Algorithm.** Decides what to measure and returns the configurations it believes in.
   [Proposed method](src/mollm_bench/proposed.py) · [Library methods](src/mollm_bench/solvers.py) ·
   [Adapters](src/mollm_bench/external.py)
5. **Evaluation.** Compares what the algorithm believes with the mean of all repetitions. That is how
   the suite measures how far it **was fooled by noise**. [Metrics](src/mollm_bench/metrics.py) ·
   [Statistics](src/mollm_bench/analysis.py)

### Objectives and scenarios

Each configuration has four objectives, all minimized: error, cost per thousand runs, p95 latency and
instability across seeds. Three scenarios set the limits:

| Scenario | p95 latency | Failure rate | Cost per thousand |
| --- | --- | --- | --- |
| `realtime` | up to 2 s | up to 2% | no limit |
| `batch` | up to 30 s | up to 5% | no limit |
| `low_budget` | up to 30 s | up to 5% | up to USD 1 |

The full formalization is in [docs/problema.md](docs/problema.md).

## What makes the measurement trustworthy

Each guarantee points to the code that delivers it, the test that protects it and the decision that
explains it.

| Guarantee | Goal | How it works | Code · Test · Decision |
| --- | --- | --- | --- |
| **Dry run by default** | Never spend by accident | Without `--yes`, the command only shows the plan and the estimated cost. | [code](src/mollm_bench/cli.py) · [test](tests/test_cli.py) · [ADR 0008](docs/adr/0008-comando-de-coleta.md) |
| **Spending cap** | Bound every run | At the dollar limit, the collection stops and keeps the repetitions already finished. | [code](src/mollm_bench/providers.py) · [test](tests/test_cli.py) · [ADR 0007](docs/adr/0007-gerador-teto-de-gasto-e-repeticao.md) |
| **Condition lock** | Never mix measurements | A resume is refused if models, prices, questions, seeds, the reply limit or the suite version changed. | [code](src/mollm_bench/release.py) · [test](tests/test_cli.py) · [ADR 0027](docs/adr/0027-retomada-so-nas-mesmas-condicoes.md) |
| **Saved per repetition** | Lose little to a crash | Each repetition is saved as it finishes. Only the one in progress is lost. | [code](src/mollm_bench/release.py) · [test](tests/test_cli.py) · [ADR 0028](docs/adr/0028-cada-repeticao-e-gravada-ao-terminar.md) |
| **A refusal is not a failure** | Do not blame the model for the provider | An exhausted quota, an overload, a timeout or a dropped connection stops the collection and is never recorded as a model error. | [code](src/mollm_bench/providers.py) · [test](tests/test_providers.py) · [ADR 0017](docs/adr/0017-recusa-do-provedor-nao-e-falha-do-modelo.md) |
| **Hidden truth** | Evaluate without leakage | The algorithm only receives repetitions drawn at random. The reference mean is out of the oracle's reach. | [code](src/mollm_bench/study.py) · [test](tests/test_study.py) · [ADR 0012](docs/adr/0012-execucao-do-estudo.md) |
| **Delivery counts** | Do not reward a promise | An algorithm is ranked by the front it announced, read against the reference mean and under the same limits. | [code](src/mollm_bench/study.py) · [test](tests/test_delivered.py) · [ADR 0037](docs/adr/0037-vale-a-frente-anunciada.md) |
| **Same noise for everyone** | Compare in pairs | Under the same seed, two algorithms that measure the same point meet the same noise. | [code](src/mollm_bench/study.py) · [test](tests/test_study.py) · [ADR 0012](docs/adr/0012-execucao-do-estudo.md) |
| **Repeating is a decision** | Spend no budget by accident | A proposal lands among the least read configurations. Only a method with a rule for it reads a point again. | [code](src/mollm_bench/study.py) · [test](tests/test_external.py) · [ADR 0045](docs/adr/0045-uma-regra-para-pontos-ja-lidos.md) |
| **Checked scenarios** | Constraints that constrain | After a collection, the suite warns if a scenario accepts or rejects every configuration. | [code](src/mollm_bench/scenarios.py) · [test](tests/test_scenarios.py) · [ADR 0011](docs/adr/0011-cenarios-nomeados.md) |
| **Checked statistics** | Get the arithmetic right | Friedman, Holm, Nemenyi and effect size are tested against known values. | [code](src/mollm_bench/analysis.py) · [test](tests/test_analysis.py) · [ADR 0020](docs/adr/0020-analise-estatistica.md) |
| **A yardstick outside the race** | Not measure a method by the others | The reference point and the true front come from the release, before any run. | [code](src/mollm_bench/yardstick.py) · [test](tests/test_yardstick.py) · [ADR 0043](docs/adr/0043-analise-por-tarefa-e-cenario.md) |
| **Nothing typed by hand** | Trace every number | The study's tables and figures come out of one command, from the recorded results. | [code](src/mollm_bench/report.py) · [test](tests/test_report.py) · [ADR 0021](docs/adr/0021-figuras-em-svg-escritas-aqui.md) |

## Evaluate your own algorithm

An algorithm is a class with a name, a version and a `search` method. It spends its budget on the
oracle and returns the configurations it believes in. From the repository root, after
`pip install -e .`:

```python
import sys

sys.path.insert(0, "examples")
from study_report import build_problem  # a made-up world to start with

from mollm_bench.scenarios import SCENARIOS_V1
from mollm_bench.study import RandomSearch, run
from mollm_bench.yardstick import yardstick_of


class LookTwice:
    """Look at half as many configurations, twice each."""

    name = "look_twice"
    version = "1"

    def search(self, oracle):
        chosen = oracle.rng.sample(oracle.candidates, oracle.budget // 2)
        for config in chosen * 2:
            oracle.evaluate(config)
        return chosen


problem = build_problem(SCENARIOS_V1["realtime"])
ruler = yardstick_of(problem)
for algorithm in (RandomSearch(), LookTwice()):
    runs = [run(algorithm, problem, budget=8, seed=seed) for seed in range(1, 1001)]
    errors = [abs(ruler.share(one.believed) - ruler.share(one.truth)) for one in runs]
    print(algorithm.name, round(sum(errors) / len(errors), 2))
```

```text
random_search 0.49
look_twice 0.15
```

The number is the mean absolute **belief error**: the gap between the front a method believes it
found and what that front is really worth, as a share of the most the table allows. In this made-up
world, where a single configuration is the best at everything, measuring twice cuts it from 49% to
15%. Whether that holds on real data is one of the questions the study asks.

If your algorithm proposes vectors, snap them to `oracle.least_read()`, as the methods of the study
that propose vectors do: those are the configurations the run has read the fewest times.

## What has been measured

| Part | Status |
| --- | --- |
| Search space, tabular problem and scenarios | done |
| First task, HotpotQA | measured in full, finished on 2026-12-31: 432 configurations of three local models, 50 questions, 2 seeds and 5 repetitions, in 216,000 attempts with every reply kept ([`hotpotqa-01`](releases/README.md)) |
| Comparison of the ten methods | done on the first task: 1,860 runs, with 31 seeds. The top-ranked method changes with the scenario ([results](docs/resultados/README.md)) |
| Resumable collection with a spending cap | done, and used against a real provider |
| Metrics, statistical tests, tables and figures | done, checked against known values |
| Proposed method | ahead of random search and the grid in all three scenarios, and **not distinguishable** from ParEGO, qNEHVI, NSGA-II, NSGA-III and SMS-EMOA at 200 evaluations. At 50, a regime that only describes, ParEGO and qNEHVI are ahead ([results](docs/resultados/README.md)) |
| Ablations of the proposed method | measured on the first task: the inverse model helps in all three scenarios; instability as an objective and re-evaluation are still unanswered. By the rule of the study, all three stay open until the other tasks are measured ([ablations](docs/resultados/hotpotqa-01-ablacoes.md)) |
| IM-C-MOEA/D, the method it starts from | ported from MATLAB and checked: it proposes the same points as the published code ([ADR 0041](docs/adr/0041-porte-do-im-c-moead.md)) |
| NSGA-II, NSGA-III, SMS-EMOA, ParEGO and qNEHVI | run from the published libraries, pymoo and BoTorch, and complete the budget of the study ([ADR 0046](docs/adr/0046-metodos-das-bibliotecas.md)) |
| Effect of asking for a short answer | measured on three local models: F1 from 0.274 to 0.459 over 60 questions ([experiment T02](experiments/README.md)) |
| Reasoning written before the answer (`cot`) | measured on three local models: present in 99% to 100% of attempts, against 0% to 11% in the previous version ([experiment T03](experiments/README.md)) |
| Replies that never end | observed on one local model: 25 of 665 calls repeated themselves without end; the suite now limits the reply and counts a cut as a failure ([experiment T04](experiments/README.md)) |
| `cot` wording in the face of that repetition | kept: on the model that repeated itself, 4 failures in 600 attempts, against 1 in 600 for `zero_shot` ([experiment T05](experiments/README.md)) |
| Collection that keeps every reply | checked on three local models: 480 attempts, with one deliberate interruption, and none lost ([experiment T06](experiments/README.md)) |
| Pilot with two hosted models | finished on 2 January 2027, with 2,160 attempts; it belongs to the early phase and stays out of the paper ([numbers, in Portuguese](docs/piloto.md#o-que-o-piloto-mostrou)) |
| Second and third tasks, FinQA and MBPP | pilot collected on 2 January 2027; both tasks met the acceptance rule written before the data; the full collections are next ([ADR 0054](docs/adr/0054-finqa-e-mbpp.md)) |
| Paper | being written: the results section for the first task is drafted; the discussion and the conclusion are missing ([draft](paper)) |

The suite keeps every repetition because the same configuration does not always have the same error. In the
full collection, at temperature 0, the error changed across the 5 repetitions in 48 of 96 configurations
([evidence](docs/evidence/T15c-coleta-completa.txt)).

<details>
<summary>Limits of what is being measured</summary>

- **One task of three:** the three scenarios use the same table of measurements and are not independent
  confirmations of each other.
- **Models:** `qwen2.5:3b`, `qwen2.5:7b` and `llama3.1:8b`, open and run locally. No larger or commercial
  model took part in the comparison.
- **Cost:** it is computed from the size of the model, not paid
  ([ADR 0040](docs/adr/0040-custo-do-modelo-local.md)).
- **Latency:** it was measured on a single machine, with an RTX 3060, and does not represent that of a
  hosted service.
- **Scenarios:** of the 432 configurations, 432 fit the limits of `batch`, 395 those of `low_budget` and
  259 those of `realtime`. So `batch` constrains nothing on this task, and the limits do not move after
  seeing the data ([ADR 0052](docs/adr/0052-todos-partem-do-mesmo-lugar.md)).
- **Budget:** 200 evaluations are almost half of the table, which leaves little room to separate the
  methods.

</details>

## Repository

| Path | What lives there |
| --- | --- |
| [`src/mollm_bench/`](src/mollm_bench) | The suite, on the Python standard library alone |
| [`examples/`](examples) | Offline demonstrations with made-up data |
| [`tests/`](tests) | One test file per module, plus the tests of the structure and of this README |
| [`tests_solvers/`](tests_solvers) | The library methods against the real libraries, in a [command of their own](CONTRIBUTING.md) |
| [`releases/`](releases) | Measurements recorded with real models. `hotpotqa-01` is the complete collection; the others are trials, calibrations and checks |
| [`experiments/`](experiments/README.md) | Experiments as they ran, with script, instructions and raw outputs |
| [`docs/adr/`](docs/adr) | Every decision, with the alternatives rejected and why |
| [`docs/evidence/`](docs/evidence) | Saved outputs that back the claims |
| [`paper/`](paper) | The paper in preparation |

These documents are in Portuguese.

| Document | What it answers |
| --- | --- |
| [docs/problema.md](docs/problema.md) | How the problem is formalized: space, objectives, constraints and noise |
| [docs/protocolo.md](docs/protocolo.md) | How the study will be run: questions, algorithms, metrics and statistics |
| [docs/coleta.md](docs/coleta.md) | What the collection guarantees, and the release format |
| [docs/piloto.md](docs/piloto.md) | The plan of the pilot collection, with calibration and costs |
| [docs/reproducibilidade.md](docs/reproducibilidade.md) | Where each number comes from, how to check it and how to repeat it |
| [docs/ensaio.md](docs/ensaio.md) | The script for the first run against a provider |
| [WORKPLAN.md](WORKPLAN.md) | Tasks, schedule and target journals |

## Contributing

Every change covers one concern, starts with a failing test and ends with the gate passing. The
[contributing guide](CONTRIBUTING.md) describes the flow, and [CI](.github/workflows/gate.yml) runs
the same command you run locally.

Documents are in Portuguese. Code, commits and tool messages are in English.

## Author and license

Lucas Rodolfo Celestino de Farias ([@fariaslrc](https://github.com/fariaslrc)).

The code is under the [MIT license](LICENSE). HotpotQA, used in the collection, has its own license
(CC BY-SA 4.0) and is not distributed here.
