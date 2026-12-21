"""The release format: a suite someone else can load, unchanged, a year from now.

A release is a directory with ``manifest.json`` and ``records.jsonl``. The manifest freezes what
was true at collection time, prices included, because prices move and an analysis that reads
today's price table would silently rewrite yesterday's experiment. The records file is append-only,
so a collection that stops halfway resumes instead of paying twice.

The reasoning is in ``docs/adr/0004-formato-de-release-e-coleta-retomavel.md``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.space import InactiveValue, SearchSpace, search_space

#: Bumped whenever the files on disk change shape. A reader refuses what it does not know.
#: Version 2 added ``price_basis``, because a free tier bills nothing and a price there is a list
#: price, not an amount charged.
SCHEMA_VERSION = 2

MANIFEST_NAME = "manifest.json"
RECORDS_NAME = "records.jsonl"

INACTIVE_TOKEN = "__inactive__"


class IncompatibleRelease(ValueError):
    """Raised for a release this version of the code must not interpret."""


@dataclass(frozen=True)
class Manifest:
    """What was true when the numbers were produced."""

    suite_version: str
    task: str
    space_version: str
    repetitions: int
    seeds: Sequence[int]
    models: Sequence[str]
    prices_usd: Mapping[str, float]
    collected_at: str
    #: ``billed`` when the prices are what the provider charged, ``list`` when nothing was charged
    #: (a free tier) and the prices come from the published table.
    price_basis: str = "billed"
    notes: str = ""
    schema_version: int = field(default=SCHEMA_VERSION)


def write_manifest(path: Path, manifest: Manifest) -> None:
    """Write the manifest, refusing one that would leave the analysis guessing."""
    if not manifest.prices_usd:
        raise ValueError("a release without its prices cannot be analysed later")
    if not manifest.models:
        raise ValueError("a release must name the models it measured")
    if manifest.repetitions < 1:
        raise ValueError("a release needs at least one repetition per configuration")
    if manifest.price_basis not in ("billed", "list"):
        raise ValueError(f"price_basis must be 'billed' or 'list', got {manifest.price_basis!r}")

    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    payload = asdict(manifest)
    payload["seeds"] = list(manifest.seeds)
    payload["models"] = list(manifest.models)
    payload["schema_version"] = SCHEMA_VERSION
    (path / MANIFEST_NAME).write_text(
        json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
    )


def read_manifest(path: Path) -> Mapping[str, Any]:
    stored = json.loads((Path(path) / MANIFEST_NAME).read_text(encoding="utf-8"))
    if stored.get("schema_version") != SCHEMA_VERSION:
        raise IncompatibleRelease(
            f"release uses schema {stored.get('schema_version')!r}, this reader knows "
            f"{SCHEMA_VERSION}"
        )
    return stored


def append_record(
    path: Path,
    config: Mapping[str, Any],
    measurements: Sequence[Measurement],
    space: SearchSpace | None = None,
) -> None:
    """Append one configuration and its repetitions.

    Pass ``space`` to refuse a configuration already in the file. Without it, the caller is saying
    it tracked that itself; :func:`already_collected` is the cheaper way to do so.
    """
    if not measurements:
        raise ValueError("a record needs at least one repetition")
    path = Path(path)
    if space is not None and space.canonical_key(config) in already_collected(path, space):
        raise ValueError("configuration already collected in this release")

    line = json.dumps(
        {
            "config": {name: encode_value(value) for name, value in dict(config).items()},
            "measurements": [asdict(measurement) for measurement in measurements],
        },
        sort_keys=True,
    )
    with (path / RECORDS_NAME).open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def already_collected(path: Path, space: SearchSpace) -> set[tuple[Any, ...]]:
    """The canonical keys a release already holds, so a stopped collection resumes."""
    return {space.canonical_key(config) for config, _ in _iter_records(path, space)}


def load_release(path: Path, space: SearchSpace, scenario: Scenario) -> TabularProblem:
    """Load a release as a problem, refusing one measured against another search space."""
    path = Path(path)
    manifest = read_manifest(path)
    expected = space.version
    if manifest.get("space_version") != expected:
        raise IncompatibleRelease(
            f"release was measured against space {manifest.get('space_version')!r}, "
            f"this code defines {expected!r}"
        )
    records = {
        space.canonical_key(config): measurements
        for config, measurements in _iter_records(path, space)
    }
    return TabularProblem(records=records, space=space, scenario=scenario)


def space_of(manifest: Mapping[str, Any]) -> SearchSpace:
    """The search space a release was measured against, model names included.

    Only the model domain varies between releases, and the manifest is where it was written. A
    release loaded against the wrong model domain would refuse every one of its own records.
    """
    return search_space(tuple(manifest["models"]), version=str(manifest["space_version"]))


def load_repetitions(path: Path, space: SearchSpace) -> tuple[tuple[Measurement, ...], ...]:
    """Every configuration's repetitions, without a scenario and without a problem.

    A scenario report asks what the limits do to the whole set, which is a question about the
    release and not about any single configuration, so it must not go through a problem that was
    already built against one scenario.
    """
    path = Path(path)
    manifest = read_manifest(path)
    if manifest.get("space_version") != space.version:
        raise IncompatibleRelease(
            f"release was measured against space {manifest.get('space_version')!r}, "
            f"this code defines {space.version!r}"
        )
    return tuple(tuple(measurements) for _, measurements in _iter_records(path, space))


def _iter_records(path: Path, space: SearchSpace) -> Iterable[tuple[dict, list[Measurement]]]:
    records_path = Path(path) / RECORDS_NAME
    if not records_path.exists():
        return
    with records_path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                stored = json.loads(line)
                config = {name: decode_value(value) for name, value in stored["config"].items()}
                measurements = [Measurement(**values) for values in stored["measurements"]]
            except (KeyError, TypeError, ValueError) as error:
                raise IncompatibleRelease(
                    f"{records_path.name} line {number} is not a readable record: {error}"
                ) from error
            yield config, measurements


def encode_value(value: Any) -> Any:
    """JSON spelling of one stored value; the inactive marker has no JSON of its own."""
    return INACTIVE_TOKEN if value is InactiveValue else value


def decode_value(value: Any) -> Any:
    """The inverse of :func:`encode_value`."""
    return InactiveValue if value == INACTIVE_TOKEN else value
