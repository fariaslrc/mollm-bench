"""Letting a third-party solver search the measured set, without the package depending on it.

Reimplementing a baseline is a known source of bias in favour of the proposed method, so the
study runs the published libraries. The package, though, must keep no runtime dependency and the
gate must stay offline. The two are reconciled here: the import happens when a solver is actually
asked for, the library version goes into the result, and everything the adapter guarantees is
tested against a stand-in solver, with no library installed.

Two things stand between a continuous solver and this suite. The space is mixed and partly
inactive, so a point has to be encoded as a vector; and the suite does not interpolate (ADR 0003),
so a proposed vector has to be snapped onto a configuration that was really measured. Snapping
folds nearby vectors into one point, so it only looks among the configurations read the fewest
times: a solver never pays twice for a point it did not know it was repeating.

The reasoning is in ``docs/adr/0013-adaptadores-de-solvers.md`` and
``docs/adr/0045-uma-regra-para-pontos-ja-lidos.md``.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from mollm_bench.space import InactiveValue, SearchSpace
from mollm_bench.study import Oracle

INSTALL_HINT = "install the optional extra: pip install 'mollm-bench[solvers]'"

INACTIVE_COORDINATE = 0.0
"""Where a parameter that cannot act sits in the encoded vector.

It shares the coordinate with the lowest active value, which distorts the distance a little.
Keeping the width fixed matters more: a solver cannot be handed vectors of varying length, and
nothing is ever decoded from a vector, so the collision costs geometry and never identity.
"""

TIE = 1e-12
"""Two distances closer than this are the same one.

A clamped vector sits on the edge of the cube, where many configurations are equally far, and the
last bit of a sum is not the same in every version of Python. Without this, it would decide.
"""


class MissingSolver(ImportError):
    """Raised when a study asks for a library that is not installed."""


class AskTell(Protocol):
    """The shape pymoo already speaks, and the only one an adapter needs.

    ``constraints`` are signed margins, as pymoo writes them: a value above zero breaks the limit.
    """

    def ask(self) -> Sequence[Sequence[float]]: ...

    def tell(
        self,
        vectors: Sequence[Sequence[float]],
        objectives: Sequence[Sequence[float]],
        constraints: Sequence[Sequence[float]],
    ) -> None: ...


def require(name: str) -> Any:
    """Import a solver library, or say which extra installs it."""
    try:
        return importlib.import_module(name)
    except ImportError as error:
        raise MissingSolver(f"{name} is not installed; {INSTALL_HINT}") from error


def encode(config: Mapping[str, Any], space: SearchSpace) -> tuple[float, ...]:
    """A configuration as a vector in the unit cube, in the order of the space's parameters.

    The canonical form comes first, so two configurations that differ only where nothing acts
    encode to the same vector, exactly as they share a key.
    """
    canonical = space.canonical(config)
    vector = []
    for parameter in space.parameters:
        value = canonical[parameter.name]
        if value is InactiveValue:
            vector.append(INACTIVE_COORDINATE)
        elif parameter.kind == "continuous":
            low, high = parameter.domain
            vector.append(0.0 if high == low else (float(value) - low) / (high - low))
        else:
            index = parameter.domain.index(value)
            span = len(parameter.domain) - 1
            vector.append(0.0 if span == 0 else index / span)
    return tuple(vector)


def nearest(
    vector: Sequence[float],
    catalogue: Sequence[Mapping[str, Any]],
    space: SearchSpace,
) -> Mapping[str, Any]:
    """The measured configuration closest to ``vector``, ties going to the earlier one.

    Coordinates outside the unit cube are brought back to its edge: solvers overshoot their bounds
    and that is no reason to lose an evaluation. Ties are broken by the order of the catalogue, so
    the same seed gives the same run, on any version of Python.
    """
    if len(vector) != len(space.parameters):
        raise ValueError(
            f"expected a vector of {len(space.parameters)} coordinates, got {len(vector)}"
        )
    if not catalogue:
        raise ValueError("there is nothing to snap to: the catalogue is empty")
    clamped = [min(1.0, max(0.0, float(value))) for value in vector]

    best: Mapping[str, Any] | None = None
    best_distance = float("inf")
    for config in catalogue:
        encoded = encode(config, space)
        distance = sum((a - b) ** 2 for a, b in zip(clamped, encoded, strict=False))
        if distance < best_distance - TIE:
            best, best_distance = config, distance
    assert best is not None
    return best


class AskTellAdapter:
    """Any ask and tell solver, searching the measured set under the suite's budget.

    The budget belongs to the oracle, not to the solver: whatever it asks for, the run stops when
    the budget is gone. A solver that asks for nothing stops the run early, and the budget it did
    not spend stays unspent rather than being handed to someone else.

    With ``measured_vectors`` the solver is told the encoding of the configuration that answered,
    not the vector it proposed. A solver that learns where a value comes from needs it, and the
    more so as the run goes on: with the nearest points already read, a proposal lands farther.
    """

    def __init__(
        self, solver: AskTell, name: str, version: str, measured_vectors: bool = False
    ) -> None:
        self.solver = solver
        self.name = name
        self.version = version
        self.measured_vectors = measured_vectors

    def search(self, oracle: Oracle) -> Sequence[Mapping[str, Any]]:
        believed: list[Mapping[str, Any]] = []
        seen: set[tuple[Any, ...]] = set()
        space = _space_of(oracle)
        while oracle.remaining > 0:
            proposals = list(self.solver.ask() or [])
            if not proposals:
                break
            vectors, objectives, constraints = [], [], []
            for proposal in proposals:
                if oracle.remaining <= 0:
                    break
                config = nearest(proposal, oracle.least_read(), space)
                evaluation = oracle.evaluate(config)
                told = encode(config, space) if self.measured_vectors else proposal
                vectors.append(tuple(float(value) for value in told))
                objectives.append(evaluation.objectives)
                constraints.append(evaluation.margins)
                key = space.canonical_key(config)
                if key not in seen:
                    seen.add(key)
                    believed.append(config)
            if vectors:
                self.solver.tell(vectors, objectives, constraints)
        return believed


def pymoo_adapter(solver: AskTell, name: str) -> AskTellAdapter:
    """Wrap a pymoo algorithm, recording the version of the library that produced the baseline."""
    module = require("pymoo")
    version = getattr(module, "__version__", "unknown")
    return AskTellAdapter(solver, name=name, version=f"pymoo {version}")


def _space_of(oracle: Oracle) -> SearchSpace:
    """The space of the problem behind the oracle, without widening what an algorithm may touch."""
    return oracle.space
