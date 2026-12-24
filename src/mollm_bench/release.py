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
#: price, not an amount charged. Version 3 added ``item_ids`` and ``output_prices_usd``.
#: Version 4 added ``max_output_tokens``.
SCHEMA_VERSION = 4

#: Older versions are still read: each one only added fields, and their absence is reported on
#: resume.
READABLE_SCHEMAS = (2, 3, 4)

#: What decides a measured number. A release is resumed only when all of it matches; the date, the
#: notes, the budget and the pace may change from one day to the next.
CONDITIONS = (
    "suite_version",
    "space_version",
    "task",
    "item_ids",
    "seeds",
    "repetitions",
    "models",
    "prices_usd",
    "output_prices_usd",
    "price_basis",
    "max_output_tokens",
)
#: Conditions whose order carries no meaning.
_UNORDERED = ("item_ids", "seeds", "models")

MANIFEST_NAME = "manifest.json"
RECORDS_NAME = "records.jsonl"
#: Repetitions of configurations still being measured. It is not part of a finished release: no
#: reader of the analysis opens it, and the collection removes it once every record is whole.
PARTIAL_NAME = "partial.jsonl"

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
    #: The items measured, by id. ``None`` when the producer did not record them.
    item_ids: Sequence[str] | None = None
    #: Price per 1k output tokens; ``prices_usd`` is the input price.
    output_prices_usd: Mapping[str, float] | None = None
    #: The longest reply allowed. ``None`` when no limit was sent or nobody recorded it.
    max_output_tokens: int | None = None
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
    if manifest.item_ids is not None:
        payload["item_ids"] = list(manifest.item_ids)
    payload["schema_version"] = SCHEMA_VERSION
    (path / MANIFEST_NAME).write_text(
        json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
    )


def read_manifest(path: Path) -> Mapping[str, Any]:
    stored = json.loads((Path(path) / MANIFEST_NAME).read_text(encoding="utf-8"))
    if stored.get("schema_version") not in READABLE_SCHEMAS:
        raise IncompatibleRelease(
            f"release uses schema {stored.get('schema_version')!r}, this reader knows "
            f"{', '.join(str(version) for version in READABLE_SCHEMAS)}"
        )
    return stored


def has_records(path: Path) -> bool:
    """Whether anything was measured into this release yet, a lone repetition included."""
    files = (Path(path) / name for name in (RECORDS_NAME, PARTIAL_NAME))
    return any(file.exists() and file.read_text(encoding="utf-8").strip() for file in files)


def check_resume(path: Path, manifest: Manifest) -> tuple[str, ...]:
    """Refuse to add ``manifest``'s measurements to a release made under other conditions.

    Returns the conditions the stored manifest never recorded, which therefore went unchecked.
    """
    if not (Path(path) / MANIFEST_NAME).exists():
        raise IncompatibleRelease(
            f"{path} has records and no manifest, so nobody knows how they were measured"
        )
    stored = read_manifest(path)
    asked = asdict(manifest)
    unrecorded = tuple(name for name in CONDITIONS if stored.get(name) is None)
    differences = [
        f"{name} was {_brief(stored[name])}, now {_brief(asked[name])}"
        for name in CONDITIONS
        if name not in unrecorded
        and _comparable(name, stored[name]) != _comparable(name, asked[name])
    ]
    if differences:
        raise IncompatibleRelease(
            f"{path} was measured under other conditions: {'; '.join(differences)}. "
            "Use another release directory, or repeat the original conditions"
        )
    return unrecorded


def _comparable(name: str, value: Any) -> Any:
    return sorted(value) if name in _UNORDERED and value is not None else value


def _brief(value: Any) -> str:
    """A value short enough for one line of an error."""
    if isinstance(value, (list, tuple)) and len(value) > 4:
        return f"{len(value)} values starting with {value[0]!r}"
    return repr(list(value) if isinstance(value, tuple) else value)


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

    _append_line(path / RECORDS_NAME, config, measurements)


def append_repetition(path: Path, config: Mapping[str, Any], measurement: Measurement) -> None:
    """Keep one finished repetition of a configuration that is not whole yet."""
    _append_line(Path(path) / PARTIAL_NAME, config, [measurement])


def kept_repetitions(
    path: Path, config: Mapping[str, Any], space: SearchSpace
) -> tuple[Measurement, ...]:
    """The repetitions an interrupted collection already paid for, in the order they ran."""
    key = space.canonical_key(config)
    return tuple(
        measurement
        for stored, measurements in _iter_records(path, space, PARTIAL_NAME)
        if space.canonical_key(stored) == key
        for measurement in measurements
    )


def discard_partial(path: Path, space: SearchSpace) -> None:
    """Remove the kept repetitions, once every one of them is inside a record."""
    kept = {space.canonical_key(config) for config, _ in _iter_records(path, space, PARTIAL_NAME)}
    if kept <= already_collected(path, space):
        (Path(path) / PARTIAL_NAME).unlink(missing_ok=True)


def _append_line(
    file: Path, config: Mapping[str, Any], measurements: Sequence[Measurement]
) -> None:
    line = json.dumps(
        {
            "config": {name: encode_value(value) for name, value in dict(config).items()},
            "measurements": [asdict(measurement) for measurement in measurements],
        },
        sort_keys=True,
    )
    with file.open("a", encoding="utf-8") as handle:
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


def _iter_records(
    path: Path, space: SearchSpace, name: str = RECORDS_NAME
) -> Iterable[tuple[dict, list[Measurement]]]:
    records_path = Path(path) / name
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
