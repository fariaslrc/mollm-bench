"""The search space of an LLM pipeline configuration.

The space is mixed: categorical parameters without a natural order, ordinal ones, and one
continuous parameter. Some parameters cannot act under certain settings of others; two
configurations that differ only in inactive parameters denote the same point, and the canonical
form collapses them so that the space is not inflated by replicas.

The domains below are the version 1 domains documented in ``docs/problema.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence


class _Inactive:
    """Marker for a parameter that cannot act under the rest of the configuration."""

    _instance: "_Inactive | None" = None

    def __new__(cls) -> "_Inactive":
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

    def contains(self, value: Any) -> bool:
        if self.kind == "continuous":
            low, high = self.domain
            return isinstance(value, (int, float)) and low <= float(value) <= high
        return value in self.domain


def _retrieval_is_on(config: Mapping[str, Any]) -> bool:
    return config.get("retriever") != "none"


def _sampling_is_on(config: Mapping[str, Any]) -> bool:
    return float(config.get("temperature", 0.0)) > 0.0


class SearchSpace:
    """An ordered set of parameters, with validation and a canonical form."""

    def __init__(self, parameters: Sequence[Parameter]) -> None:
        self._parameters = tuple(parameters)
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
                config[parameter.name]
                if self.is_active(parameter.name, config)
                else InactiveValue
            )
            for parameter in self._parameters
        }

    def canonical_key(self, config: Mapping[str, Any]) -> tuple[Any, ...]:
        """A hashable identity of the point, independent of dictionary insertion order."""
        canonical = self.canonical(config)
        return tuple(canonical[parameter.name] for parameter in self._parameters)


SEARCH_SPACE_V1 = SearchSpace(
    [
        Parameter("model", "categorical", MODELS_V1),
        Parameter(
            "prompt_variant",
            "categorical",
            ("zero_shot", "few_shot_3", "cot", "cot_self_consistency"),
        ),
        Parameter("temperature", "continuous", (0.0, 1.0)),
        Parameter("samples", "ordinal", (1, 3, 5), active_when=_sampling_is_on),
        Parameter("retriever", "categorical", ("none", "bm25", "dense", "hybrid")),
        Parameter("top_k", "ordinal", (1, 3, 5, 10, 20), active_when=_retrieval_is_on),
        Parameter("chunk_size", "ordinal", (256, 512, 1024), active_when=_retrieval_is_on),
        Parameter("reranker", "binary", (0, 1), active_when=_retrieval_is_on),
        Parameter("max_steps", "ordinal", (1, 2, 4, 8)),
    ]
)
