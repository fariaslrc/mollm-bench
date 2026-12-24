"""The search space of an LLM pipeline configuration.

The space is mixed: categorical parameters without a natural order, ordinal ones, and one
continuous parameter. Some parameters cannot act under certain settings of others; two
configurations that differ only in inactive parameters denote the same point, and the canonical
form collapses them so that the space is not inflated by replicas.

The domains below are the version 1 domains documented in ``docs/problema.md``.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from numbers import Real
from typing import Any


class _Inactive:
    """Marker for a parameter that cannot act under the rest of the configuration."""

    _instance: _Inactive | None = None

    def __new__(cls) -> _Inactive:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "INACTIVE"

    def __reduce__(self):
        return (_Inactive, ())


#: Singleton written into every inactive slot of a canonical configuration.
InactiveValue = _Inactive()

MODELS_V1: tuple[str, ...] = (
    "model-a-small",
    "model-a-medium",
    "model-a-large",
    "model-b-small",
    "model-b-large",
)
"""Stand-in names, for the tests and the offline example.

A real release measures the provider's own model identifiers, which this package cannot know
before someone points it at an account. They are declared per collection and written into the
manifest; :func:`search_space` is how they enter the space.
"""


class OffGrid(ValueError):
    """Raised for a continuous value that is not one of the declared grid points.

    The suite is tabular and does not interpolate. Projecting a proposal onto the nearest
    collected point is a service of its own, with the distance recorded, planned as T06; doing it
    silently here would hide from the study how often an algorithm proposed a point that was never
    measured.
    """


@dataclass(frozen=True)
class Parameter:
    """One decision of the pipeline.

    ``kind`` is one of ``categorical``, ``ordinal``, ``binary`` or ``continuous``. For the first
    three, ``domain`` is the tuple of admissible values; for ``continuous`` it is the closed
    interval ``(low, high)``. ``active_when`` decides, from the whole configuration, whether this
    parameter can act; ``None`` means always active.
    """

    name: str
    kind: str
    domain: tuple[Any, ...]
    active_when: Callable[[Mapping[str, Any]], bool] | None = None
    grid: tuple[float, ...] | None = None

    def contains(self, value: Any) -> bool:
        if self.kind == "continuous":
            low, high = self.domain
            return _is_number(value) and low <= float(value) <= high
        if self.kind == "binary" and isinstance(value, bool):
            return False
        return value in self.domain

    def quantize(self, value: Any) -> Any:
        """Snap a continuous value to its grid point, or raise :class:`OffGrid`.

        Floating point makes raw equality useless as an identity: ``0.1 * 3`` and ``0.3`` are the
        same measured point and must produce the same key.
        """
        if self.kind != "continuous" or self.grid is None:
            return value
        number = float(value)
        for point in self.grid:
            if math.isclose(number, point, rel_tol=1e-9, abs_tol=1e-12):
                return point
        raise OffGrid(
            f"{self.name}={value!r} is not on the declared grid of {self.name}: {self.grid}"
        )


def _is_number(value: Any) -> bool:
    """A bool is not a number here: ``True`` must not pass as ``1.0``."""
    return isinstance(value, Real) and not isinstance(value, bool)


def _retrieval_is_on(config: Mapping[str, Any]) -> bool:
    return config.get("retriever") != "none"


def _sampling_is_on(config: Mapping[str, Any]) -> bool:
    return float(config.get("temperature", 0.0)) > 0.0


class SearchSpace:
    """An ordered set of parameters, with validation and a canonical form."""

    def __init__(self, parameters: Sequence[Parameter], version: str = "v1") -> None:
        self._parameters = tuple(parameters)
        self.version = version
        self._by_name = {parameter.name: parameter for parameter in self._parameters}

    @property
    def parameters(self) -> tuple[Parameter, ...]:
        return self._parameters

    def parameter(self, name: str) -> Parameter:
        return self._by_name[name]

    def validate(self, config: Mapping[str, Any]) -> None:
        """Raise ``ValueError`` naming the first parameter that is missing or out of its domain.

        Inactive parameters are validated too when present: a configuration carries a full
        assignment, and the canonical form, not validation, is what collapses what cannot act.
        """
        unknown = set(config) - set(self._by_name)
        if unknown:
            raise ValueError(f"unknown parameter(s): {sorted(unknown)}")

        for parameter in self._parameters:
            if parameter.name not in config:
                raise ValueError(f"missing parameter: {parameter.name}")
            value = config[parameter.name]
            if value is InactiveValue:
                if self.is_active(parameter.name, config):
                    raise ValueError(
                        f"{parameter.name} is active under this configuration "
                        "and cannot be inactive"
                    )
                continue
            if not parameter.contains(value):
                raise ValueError(
                    f"value {value!r} is outside the domain of {parameter.name}: {parameter.domain}"
                )

    def is_active(self, name: str, config: Mapping[str, Any]) -> bool:
        parameter = self._by_name[name]
        return parameter.active_when is None or parameter.active_when(config)

    def canonical(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Return the configuration with every inactive slot replaced by ``InactiveValue``."""
        self.validate(config)
        return {
            parameter.name: (
                parameter.quantize(config[parameter.name])
                if self.is_active(parameter.name, config)
                else InactiveValue
            )
            for parameter in self._parameters
        }

    def canonical_key(self, config: Mapping[str, Any]) -> tuple[Any, ...]:
        """A hashable identity of the point, independent of dictionary insertion order."""
        canonical = self.canonical(config)
        return tuple(canonical[parameter.name] for parameter in self._parameters)

    def describe(self, config: Mapping[str, Any]) -> str:
        """One line that tells this point from every other, without what cannot act in it."""
        canonical = self.canonical(config)
        return " / ".join(
            str(canonical[parameter.name])
            if parameter.kind == "categorical"
            else f"{parameter.name}={canonical[parameter.name]}"
            for parameter in self._parameters
            if canonical[parameter.name] is not InactiveValue
        )


def search_space(models: Sequence[str], version: str = "v1") -> SearchSpace:
    """The space of version ``version``, over the model names a release really measured.

    Only the model domain changes between releases. Everything else is the structure the version
    names, which is why the version does not move when the models do: the manifest records which
    models were measured, and :func:`mollm_bench.release.space_of` reads them back.
    """
    names = tuple(models)
    if not names:
        raise ValueError("a release measures at least one model")
    return SearchSpace(
        [
            Parameter("model", "categorical", names),
            Parameter(
                "prompt_variant",
                "categorical",
                ("zero_shot", "few_shot_3", "cot", "cot_self_consistency"),
            ),
            Parameter(
                "temperature",
                "continuous",
                (0.0, 1.0),
                grid=tuple(round(0.1 * step, 1) for step in range(11)),
            ),
            Parameter("samples", "ordinal", (1, 3, 5), active_when=_sampling_is_on),
            Parameter("retriever", "categorical", ("none", "bm25", "dense", "hybrid")),
            Parameter("top_k", "ordinal", (1, 3, 5, 10, 20), active_when=_retrieval_is_on),
            Parameter("chunk_size", "ordinal", (256, 512, 1024), active_when=_retrieval_is_on),
            Parameter("reranker", "binary", (0, 1), active_when=_retrieval_is_on),
            Parameter("max_steps", "ordinal", (1, 2, 4, 8)),
        ],
        version=version,
    )


SEARCH_SPACE_V1 = search_space(MODELS_V1)
