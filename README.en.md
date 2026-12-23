# MOLLM-Bench

[![gate](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml/badge.svg)](https://github.com/fariaslrc/mollm-bench/actions/workflows/gate.yml)

[Português](README.md) | **English**

**Which LLM pipeline configuration should you pick when quality, cost, latency and stability pull in
different directions?**

Model, prompt, retrieval, temperature, number of steps: with five models there are 225,680 distinct
combinations, and measuring each one costs money. MOLLM-Bench treats that choice as an expensive,
constrained and noisy multi-objective optimization problem. The suite measures once against a real
provider, keeps every repetition on disk, and lets any search algorithm be evaluated afterwards at no
API cost.

![Pareto front explorer: cost per thousand runs against error, with three adjustable limits](docs/img/explorador-dados-ficticios.png)

*The interactive explorer, showing the example's **made-up data** (its interface is in Portuguese).
Filled marks are on the Pareto front; hollow marks are feasible but dominated.*

## Try it in a minute

All you need is Python 3.11 or newer. No dependencies, no API key, no cost.

```
git clone https://github.com/fariaslrc/mollm-bench.git
cd mollm-bench
python examples/explorer_demo.py
```

The command prints the path of an HTML page. Open it, move the latency, failure and cost limits, and
see which configurations stay on the front. Two more examples also run offline:

| Command | What it shows |
| --- | --- |
| `python examples/offline_collection.py` | a full collection, from measurement to a release on disk |
| `python examples/study_report.py` | a full study, from the algorithms to the tables, figures and statistical tests |

The numbers in the examples are made up. The code they go through is the same one a real collection
uses.

## How it works

```mermaid
flowchart LR
    A["Configuration<br/>model, prompt, retrieval..."] --> B["Collection<br/>real provider, once"]
    B --> C[("Release<br/>every repetition")]
    C --> D["Oracle<br/>draws one repetition"]
    D <--> E["Algorithm<br/>with a fixed budget"]
    C --> F["Reference truth<br/>mean of the repetitions"]
    E --> G["Evaluation<br/>and statistics"]
    F --> G
```

The algorithm sees one repetition drawn at random, with the noise an engineer would see. The mean of
all repetitions stays hidden and is used only for evaluation. That makes it possible to measure how
far a method **was fooled by noise**, not just how good its front looks.

Each configuration has four objectives, all minimized: error, cost per thousand runs, p95 latency,
and instability across seeds. Three scenarios set the limits:

| Scenario | p95 latency | Failure rate | Cost per thousand |
| --- | --- | --- | --- |
| `realtime` | up to 2 s | up to 2% | no limit |
| `batch` | up to 30 s | up to 5% | no limit |
| `low_budget` | up to 30 s | up to 5% | up to USD 1 |

## Evaluate your own algorithm

An algorithm is a class with a name, a version and a `search` method. It spends its budget on the
oracle and returns the configurations it believes in. From the repository root, after
`pip install -e .`:

```python
import sys

sys.path.insert(0, "examples")
from study_report import REFERENCE, build_problem  # a made-up world to start with

from mollm_bench.scenarios import SCENARIOS_V1
from mollm_bench.study import RandomSearch, run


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
for algorithm in (RandomSearch(), LookTwice()):
    runs = [run(algorithm, problem, budget=8, seed=seed) for seed in range(1, 32)]
    errors = [abs(result.belief_error(REFERENCE)) for result in runs]
    print(algorithm.name, round(sum(errors) / len(errors), 2))
```

```
random_search 7.23
look_twice 3.28
```

The number is the mean absolute **belief error**: the gap between the front a method believes it
found and what that front is really worth. In this made-up world, measuring twice cuts it by about
half. Whether that holds on real data is one of the questions the study asks.

## Where it stands

| Part | Status |
| --- | --- |
| Search space, tabular problem and scenarios | done |
| Resumable collection with a spending cap | done, and tried against a real provider in small trials |
| Metrics, statistical tests, tables and figures | done, checked against known values |
| Proposed method and its ablation | implemented, **no measured result yet** |
| Pilot collection on HotpotQA | in preparation: [plan and costs](docs/piloto.md) |
| Comparative study and paper | to do |

**There is no result to cite yet.** The trials so far use five questions per configuration: enough to
find defects, not to compare models. Numbers will appear here once the pilot has run.

## What holds the code up

- **No runtime dependencies.** From hypervolume to the Friedman and Nemenyi tests, it uses only the
  Python standard library.
- **Nothing is spent by accident.** The collection is a dry run unless it gets `--yes`, and it
  respects a cap in dollars.
- **An interrupted collection resumes where it stopped**, and refuses to mix measurements taken under
  different conditions.
- **Every decision is on record** in [docs/adr/](docs/adr/), with the alternatives rejected and why.
- **Every claim carries a label:** proven, observed or not measured.

One command checks style, tests and minimum coverage, and it is the same one CI runs:

```
pip install -e ".[dev]"
bash scripts/gate.sh
```

## Going deeper

These documents are in Portuguese.

| Document | What it answers |
| --- | --- |
| [docs/problema.md](docs/problema.md) | How the problem is formalized: space, objectives, constraints and noise |
| [docs/protocolo.md](docs/protocolo.md) | How the study will be run: questions, algorithms, metrics and statistics |
| [docs/coleta.md](docs/coleta.md) | What the collection guarantees, and the release format |
| [docs/piloto.md](docs/piloto.md) | The plan for the first collection with real data, with costs |
| [paper/](paper/) | The paper in preparation |
| [WORKPLAN.md](WORKPLAN.md) | Tasks, schedule and target journals |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute, and what the gate checks |

## Author and license

Lucas Rodolfo Celestino de Farias ([@fariaslrc](https://github.com/fariaslrc)).

The code is under the [MIT license](LICENSE). HotpotQA, used in the collection, has its own license
(CC BY-SA 4.0) and is not distributed here.
