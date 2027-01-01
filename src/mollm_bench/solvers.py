"""The five baselines that run from their own published libraries: pymoo and BoTorch.

Nothing here searches. Each class hands the problem to a library, in the terms the library asks
for, and hands the answers back. What is chosen here, and why, is a table in
``docs/adr/0046-metodos-das-bibliotecas.md``, written before any method was compared. Whatever is
not in it stays at the default of the library.

The libraries come with the optional extra ``solvers`` and are imported when a run starts. The gate
installs none of them, so what touches a library is tested by a second command,
``bash scripts/solvers.sh``, against the real thing.
"""

from __future__ import annotations

import random
import warnings
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import metadata
from typing import Any

from mollm_bench.external import AskTellAdapter, encode, require
from mollm_bench.metrics import nondominated
from mollm_bench.study import START, Oracle

FIT_STEPS = 50
"""Ceiling on the iterations of one fit. The next one, an evaluation later, goes on from there."""

SAMPLES = 128
"""Draws from the model behind each acquisition value, the default of the library."""

ROWS_AT_ONCE = 64
"""Configurations scored in one go. It bounds the memory and changes no value."""


def _version(*libraries: str) -> str:
    for library in libraries:
        require(library)
    return ", ".join(["2", *(f"{library} {metadata.version(library)}" for library in libraries)])


class _Evolutionary:
    """A pymoo algorithm, new for every run."""

    name: str

    @property
    def version(self) -> str:
        return _version("pymoo")

    def algorithm(self) -> Any:
        raise NotImplementedError

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        require("pymoo")
        solver = PymooSolver(
            self.algorithm(), len(oracle.space.parameters), seed=oracle.rng.getrandbits(32)
        )
        return AskTellAdapter(solver, self.name, self.version, start=START).search(oracle)


class NSGA2(_Evolutionary):
    name = "nsga2"

    def algorithm(self) -> Any:
        return require("pymoo.algorithms.moo.nsga2").NSGA2(pop_size=START)


class NSGA3(_Evolutionary):
    """Three divisions of four objectives give twenty directions, one for each member."""

    name = "nsga3"

    def algorithm(self) -> Any:
        directions = require("pymoo.util.ref_dirs").get_reference_directions(
            "das-dennis", 4, n_partitions=3
        )
        tournament = require("pymoo.operators.selection.tournament").TournamentSelection
        return require("pymoo.algorithms.moo.nsga3").NSGA3(
            directions, pop_size=START, selection=tournament(func_comp=_less_violation)
        )


def _less_violation(pop: Any, pairs: Any, random_state: Any = None, **_: Any) -> Any:
    """The tournament of NSGA-III: who violates less, and a tie is drawn.

    The rule is the one of pymoo 0.6.2. Its own version forgets to pass the generator when two
    infeasible members tie, and draws from one without a seed: the same seed gave other runs.
    """
    compare = require("pymoo.operators.selection.tournament").compare
    winners = [
        compare(a, pop[a].CV, b, pop[b].CV, "smaller_is_better", True, random_state=random_state)
        for a, b in pairs
    ]
    return require("numpy").array(winners, dtype=int)[:, None]


class SMSEMOA(_Evolutionary):
    """One child at a time, as the method was published. pymoo would make a whole population."""

    name = "sms_emoa"

    def algorithm(self) -> Any:
        return require("pymoo.algorithms.moo.sms").SMSEMOA(pop_size=START, n_offsprings=1)


class PymooSolver:
    """A pymoo algorithm in the shape of ``external.AskTell``.

    The library trades in populations. The one it handed out is the one it has to get back, with
    the answers written on it, and with the position each answer really came from.
    """

    def __init__(self, algorithm: Any, dimensions: int, seed: int) -> None:
        problem = require("pymoo.core.problem").Problem(
            n_var=dimensions, n_obj=4, n_ieq_constr=3, xl=0.0, xu=1.0
        )
        forever = require("pymoo.core.termination").NoTermination()
        self.algorithm = algorithm.setup(problem, termination=forever, seed=seed)
        self._asked: Any = None

    def ask(self) -> list[list[float]]:
        self._asked = self.algorithm.ask()
        return [] if self._asked is None else self._asked.get("X").tolist()

    def tell(
        self,
        vectors: Sequence[Sequence[float]],
        objectives: Sequence[Sequence[float]],
        constraints: Sequence[Sequence[float]],
    ) -> None:
        array = require("numpy").array
        answered = self._asked[: len(vectors)]
        answered.set("X", array(vectors), "F", array(objectives), "G", array(constraints))
        self.algorithm.tell(infills=answered)


@dataclass(frozen=True)
class Outcomes:
    """What there is to model in the answers of a run, one column for each quantity.

    The first ``objectives`` columns are to be minimised. A limit is a column and an offset, and it
    is broken where their sum is above zero.
    """

    columns: tuple[tuple[float, ...], ...]
    objectives: int
    limits: tuple[tuple[int, float], ...]


def outcomes(objectives: Sequence[Sequence[float]], margins: Sequence[Sequence[float]]) -> Outcomes:
    """Leave out what never varied, and model once what is the same quantity.

    A model of a constant would only add noise, and a limit that does not apply is a constant zero.
    The margin of latency is the latency itself minus the limit, so it needs no model of its own.
    """
    columns = [column for column in zip(*objectives, strict=True) if _varies(column)]
    kept = len(columns)
    limits = []
    for margin in zip(*margins, strict=True):
        if not _varies(margin):
            continue
        for index, column in enumerate(columns[:kept]):
            offsets = [a - b for a, b in zip(margin, column, strict=True)]
            if max(offsets) - min(offsets) <= 1e-9 * (max(column) - min(column)):
                limits.append((index, offsets[0]))
                break
        else:
            limits.append((len(columns), 0.0))
            columns.append(margin)
    return Outcomes(columns=tuple(columns), objectives=kept, limits=tuple(limits))


def _varies(column: Sequence[float]) -> bool:
    return max(column) > min(column)


def best_of(values: Sequence[float], rng: random.Random) -> int:
    """Where the largest value is. A tie is drawn, or the order of the table would decide it."""
    best = max(values)
    tied = [index for index, value in enumerate(values) if value == best]
    return tied[0] if len(tied) == 1 else rng.choice(tied)


class _Bayesian:
    """A BoTorch acquisition function over a model of everything read so far, new for every run.

    The measured set is finite, so there is never anything to snap: the function is
    evaluated on every configuration that may be read, and the best one is read.
    """

    name: str

    @property
    def version(self) -> str:
        return _version("botorch", "gpytorch", "torch")

    def acquisitions(self, model: Any, seen: Any, seed: int, **terms: Any) -> Iterator[Any]:
        """The functions to try, in order, until one tells the choices apart."""
        raise NotImplementedError

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        torch, space = require("torch"), oracle.space
        require("botorch")
        start = oracle.start()
        adviser = Adviser(
            self.acquisitions,
            [i for i, one in enumerate(space.parameters) if one.kind == "categorical"],
        )
        chosen: list[Mapping[str, Any]] = []
        rows, objectives, margins = [], [], []
        with _one_thread(torch):
            while oracle.remaining > 0:
                if len(chosen) < len(start):
                    config = start[len(chosen)]
                else:
                    choices = oracle.least_read()
                    encoded = [encode(one, space) for one in choices]
                    config = choices[adviser.choose(rows, objectives, margins, encoded, oracle.rng)]
                answer = oracle.evaluate(config)
                chosen.append(config)
                rows.append(encode(config, space))
                objectives.append(answer.objectives)
                margins.append(answer.margins)
        return chosen


class ParEGO(_Bayesian):
    """Improvement on one random weighing of the objectives, another at each step."""

    name = "parego"

    def acquisitions(self, model: Any, seen: Any, seed: int, **terms: Any) -> Iterator[Any]:
        terms.pop("ref_point")
        yield require("botorch.acquisition.multi_objective.parego").qLogNParEGO(
            model=model, X_baseline=seen, prune_baseline=True, sampler=_draws(seed), **terms
        )


class QNEHVI(_Bayesian):
    """Improvement on the hypervolume of a front that is itself uncertain.

    The library recommends the log form, which takes several times as long. It comes in where the
    plain one is zero for every choice, and there it still says which is the nearest to improving.
    """

    name = "qnehvi"

    def acquisitions(self, model: Any, seen: Any, seed: int, **terms: Any) -> Iterator[Any]:
        library = "botorch.acquisition.multi_objective"
        for form in (
            require(f"{library}.monte_carlo").qNoisyExpectedHypervolumeImprovement,
            require(f"{library}.logei").qLogNoisyExpectedHypervolumeImprovement,
        ):
            yield form(
                model=model, X_baseline=seen, prune_baseline=True, sampler=_draws(seed), **terms
            )


class Adviser:
    """What to read next, given everything read so far. It remembers only where its fit stopped."""

    def __init__(self, acquisitions: Any, categorical: Sequence[int]) -> None:
        self.acquisitions = acquisitions
        self.categorical = list(categorical)
        self._fitted: dict[str, Any] = {}
        self._width = 0

    def choose(
        self,
        rows: Sequence[Sequence[float]],
        objectives: Sequence[Sequence[float]],
        margins: Sequence[Sequence[float]],
        choices: Sequence[Sequence[float]],
        rng: random.Random,
    ) -> int:
        """The index of the choice worth reading, or one at random while there is no trade-off."""
        found = outcomes(objectives, margins)
        if found.objectives < 2:
            return rng.randrange(len(choices))
        torch, seed = require("torch"), rng.getrandbits(32)
        with require("botorch.utils.sampling").manual_seed(seed):
            seen = torch.tensor(rows, dtype=torch.double)
            model = self._fit(seen, torch.tensor(found.columns, dtype=torch.double).T)
            functions = self.acquisitions(
                model,
                seen,
                seed,
                objective=require(
                    "botorch.acquisition.multi_objective.objective"
                ).WeightedMCMultiOutputObjective(
                    weights=-torch.ones(found.objectives, dtype=torch.double),
                    outcomes=list(range(found.objectives)),
                ),
                constraints=[_limit(*one) for one in found.limits] or None,
                ref_point=self._reference(found, margins),
            )
            with torch.no_grad():
                points = torch.tensor(choices, dtype=torch.double).unsqueeze(-2)
                for function in functions:
                    values = [
                        value
                        for some in points.split(ROWS_AT_ONCE)
                        for value in function(some).tolist()
                    ]
                    if _varies(values):
                        break
        return best_of(values, rng)

    def _fit(self, seen: Any, columns: Any) -> Any:
        """A Gaussian process for each column, its fit going on from where the last one stopped."""

        def model() -> Any:
            made = require("botorch.models").MixedSingleTaskGP(
                seen, columns, cat_dims=self.categorical
            )
            if self._width == columns.shape[-1]:
                made.load_state_dict(self._fitted, strict=False)
            return made

        fitted = model()
        try:
            require("botorch.fit").fit_gpytorch_mll(
                require("gpytorch.mlls").ExactMarginalLogLikelihood(fitted.likelihood, fitted),
                optimizer_kwargs={"options": {"maxiter": FIT_STEPS}},
            )
        except require("botorch.exceptions").ModelFittingError as error:
            warnings.warn(f"a fit failed and the previous one was kept: {error}", stacklevel=2)
            return model()
        # The scale of the data belongs to the data, and the next model brings its own.
        self._fitted = {
            name: value.clone()
            for name, value in fitted.state_dict().items()
            if not name.startswith("outcome_transform")
        }
        self._width = columns.shape[-1]
        return fitted

    @staticmethod
    def _reference(found: Outcomes, margins: Sequence[Sequence[float]]) -> Any:
        """A tenth of the range beyond the worst of the front seen so far, by the library's rule.

        The front of the feasible answers, or of all of them while none is feasible.
        """
        torch = require("torch")
        points = list(zip(*found.columns[: found.objectives], strict=True))
        feasible = [p for p, m in zip(points, margins, strict=True) if max(m) <= 0]
        front = torch.tensor(nondominated(feasible or points), dtype=torch.double)
        return require("botorch.utils.multi_objective.hypervolume").infer_reference_point(-front)


def _draws(seed: int) -> Any:
    """The same draws for every choice. A function keeps the ones it is given to itself."""
    size = require("torch").Size([SAMPLES])
    return require("botorch.sampling").SobolQMCNormalSampler(size, seed=seed)


def _limit(column: int, offset: float) -> Any:
    """A limit as the library reads it: a function of the outcomes, met where it is negative."""
    return lambda values: values[..., column] + offset


@contextmanager
def _one_thread(torch: Any) -> Iterator[None]:
    """Sums split among threads round differently, and a run has to be the same every time."""
    before = torch.get_num_threads()
    torch.set_num_threads(1)
    try:
        yield
    finally:
        torch.set_num_threads(before)
