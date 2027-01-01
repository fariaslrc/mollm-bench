"""Runs a program a model wrote against the tests of its problem.

**This is not a sandbox.** It limits time and hides the environment, and nothing else: the program
can read, write and call whatever this process can. It belongs inside a disposable container with
no network and no credential, and refuses to run unless :data:`PERMISSION` says it is in one. See
``docs/adr/0054-finqa-e-mbpp.md``.

Grading takes two steps, because only the first may not happen on a computer that matters:

1. ``run`` and ``references`` execute programs, inside the container, and print one verdict a line;
2. ``apply`` reads those verdicts anywhere and writes the graded release next to the other one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import os
import platform
import secrets
import signal
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

from mollm_bench.collect import summarise
from mollm_bench.mbpp import Reference, read_references
from mollm_bench.release import (
    ATTEMPTS_NAME,
    PARTIAL_NAME,
    IncompatibleRelease,
    Manifest,
    append_attempts,
    append_record,
    check_attempts,
    load_attempts,
    read_configurations_of,
    read_manifest,
    space_of,
    write_manifest,
)

#: Set to ``1`` only by the workflow that isolates the run, and by the tests of this module.
PERMISSION = "MOLLM_BENCH_ISOLATED"
TIMEOUT_S = 10.0

#: The name is not ``__main__``, so that a demonstration at the end of the program does not run.
_DRIVER = """\
import sys
try:
    import resource
except ImportError:
    pass
else:
    resource.setrlimit(resource.RLIMIT_AS, (2**30, 2**30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2**26, 2**26))
with open("program.py", encoding="utf-8") as file:
    source = file.read()
exec(compile(source, "program.py", "exec"), {"__name__": "program"})
"""


class NotIsolated(RuntimeError):
    """Raised instead of running generated code on a computer nobody said was disposable."""


def passes(
    program: str, tests: Sequence[str], imports: Sequence[str] = (), timeout_s: float = TIMEOUT_S
) -> bool:
    """Whether the program gets through every test in time.

    Reaching the end is what counts: after the last test the run writes down a word drawn for it.
    A program that exits early with success, or silences the output, has not written it.
    """
    if os.environ.get(PERMISSION) != "1":
        raise NotIsolated(
            f"refusing to run generated code: set {PERMISSION}=1 only inside a disposable "
            f"container without network"
        )
    if not tests:
        raise ValueError("a program without tests cannot be graded")

    word = secrets.token_hex(16)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        proof = Path(folder) / "proof"
        last = f"open({str(proof)!r}, 'x').write({word!r})"
        source = "\n".join([program, *imports, *tests, f"__import__('io').{last}", ""])
        # A lone surrogate cannot be written, and a program with one cannot run either.
        Path(folder, "program.py").write_bytes(source.encode("utf-8", errors="replace"))
        _run(folder, timeout_s)
        return proof.is_file() and proof.read_text(encoding="utf-8", errors="replace") == word


def _run(folder: str, timeout_s: float) -> None:
    kept = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
    process = subprocess.Popen(
        [sys.executable, "-s", "-B", "-c", _DRIVER],
        cwd=folder,
        # A fixed hash seed gives sets one order, and the same program the same grade.
        env={**kept, "PYTHONHASHSEED": "0", "TMPDIR": folder, "TEMP": folder},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        pass
    finally:
        _stop(process)


def _stop(process: subprocess.Popen[bytes]) -> None:
    """End the program and, where the system has groups, whatever it started."""
    if hasattr(os, "killpg"):  # pragma: no cover - not on Windows
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    elif process.poll() is None:  # pragma: no cover - only on Windows
        process.kill()
    process.wait()


#: Times each program runs. Verdicts that differ would be noise of the grader inside the error.
RUNS = 2


def program_key(item: str, program: str) -> str:
    """One name for a program on a problem, so that equal answers are graded once."""
    return hashlib.sha256(f"{item}\0{program}".encode("utf-8", "surrogatepass")).hexdigest()


def _attempt_lines(release: Path) -> Iterator[dict[str, Any]]:
    """The attempts of a release one by one, compressed or not."""
    plain = Path(release) / ATTEMPTS_NAME
    packed = plain.with_name(f"{ATTEMPTS_NAME}.xz")
    opened = (
        plain.open(encoding="utf-8")
        if plain.exists()
        else lzma.open(packed, "rt", encoding="utf-8")
    )
    with opened as lines:
        for line in lines:
            if line.strip():
                yield json.loads(line)


def ungraded_programs(release: Path) -> dict[str, tuple[str, str]]:
    """Every different program that waits for a grade: its key, its problem and its text."""
    return {
        program_key(one["item"], one["output"]): (one["item"], one["output"])
        for one in _attempt_lines(release)
        if one["score"] is None
    }


def verdicts(
    programs: dict[str, tuple[str, str]],
    references: dict[str, Reference],
    runs: int = RUNS,
    workers: int = 2,
    shard: tuple[int, int] = (0, 1),
) -> Iterator[dict[str, Any]]:
    """Run the programs of one shard, and say how each run of each one went."""
    index, shards = shard
    mine = sorted(key for key in programs if int(key[:8], 16) % shards == index)

    def one(key: str) -> dict[str, Any]:
        item, program = programs[key]
        known = references[item]
        passed = [passes(program, known.tests, known.imports) for _ in range(runs)]
        return {"item": item, "program": key, "passed": passed}

    with ThreadPoolExecutor(workers) as pool:
        yield from pool.map(one, mine)


def read_verdicts(paths: Iterable[Path]) -> tuple[dict[str, bool], str]:
    """The grades of every shard, and how they were given. Refuses what does not agree."""
    grades: dict[str, bool] = {}
    unstable: set[str] = set()
    graders: set[str] = set()
    for path in paths:
        header, *lines = Path(path).read_text(encoding="utf-8").splitlines()
        graders.add(json.loads(header)["grader"])
        for line in lines:
            one = json.loads(line)
            seen = {bool(result) for result in one["passed"]}
            if one["program"] in grades:
                seen.add(grades[one["program"]])
            if len(seen) != 1:
                unstable.add(f"{one['item']}/{one['program'][:12]}")
            grades[one["program"]] = all(seen)
    if unstable:
        raise IncompatibleRelease(
            f"{len(unstable)} programs did not get the same grade every time: "
            f"{', '.join(sorted(unstable)[:10])}"
        )
    if len(graders) != 1:
        raise IncompatibleRelease(f"the verdicts come from different graders: {sorted(graders)}")
    return grades, graders.pop()


def apply_verdicts(release: Path, paths: Iterable[Path], out: Path) -> None:
    """Write ``release`` again in ``out`` with its grades, leaving the original as it is."""
    release, out = Path(release), Path(out)
    stored = read_manifest(release)
    if stored["graded"]:
        raise IncompatibleRelease(f"{release} is already graded")
    if (release / PARTIAL_NAME).exists():
        raise IncompatibleRelease(f"{release} is not finished: some configurations are partial")
    if out.exists():
        raise IncompatibleRelease(f"{out} already exists")
    space = space_of(stored)
    problems = check_attempts(release, space)
    if problems:
        raise IncompatibleRelease(f"{release} does not add up: {problems[0]}")
    grades, grader = read_verdicts(paths)
    attempts = load_attempts(release, space)

    def graded(one: Any) -> Any:
        if one.score is not None:
            return one
        return replace(one, score=float(grades[program_key(one.item, one.attempt.output)]))

    waiting = {
        program_key(one.item, one.attempt.output)
        for found in attempts.values()
        for one in found
        if one.score is None
    }
    missing = len(waiting - set(grades))
    if missing:
        raise IncompatibleRelease(f"{missing} of {len(waiting)} programs have no grade")

    fields = {name: value for name, value in stored.items() if name != "schema_version"}
    write_manifest(out, Manifest(**{**fields, "graded": True, "graded_with": grader}))
    for config, repetitions in read_configurations_of(release, space):
        measurements = []
        for repetition in range(1, repetitions + 1):
            found = [graded(one) for one in attempts[space.canonical_key(config), repetition]]
            append_attempts(out, config, repetition, found)
            measurements.append(summarise(found))
        append_record(out, config, measurements)


def _shard(text: str) -> tuple[int, int]:
    index, _, shards = text.partition("/")
    try:
        found = int(index), int(shards)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected INDEX/SHARDS, got {text!r}") from None
    if not 0 <= found[0] < found[1]:
        raise argparse.ArgumentTypeError(f"the index goes from 0 to SHARDS - 1, got {text!r}")
    return found


def main(argv: Sequence[str] | None = None, printer: Callable[[str], None] = print) -> int:
    """Grade the programs of a release."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run every program of a release; only in a container")
    run.add_argument("release", type=Path)
    references = commands.add_parser(
        "references", help="run the solutions of the dataset; only in a container"
    )
    for command in (run, references):
        command.add_argument("--questions", required=True, type=Path, help="sanitized-mbpp.json")
        command.add_argument("--image", default="no container", help="recorded with the grades")
        command.add_argument("--shard", type=_shard, default=(0, 1), metavar="INDEX/SHARDS")
        command.add_argument("--workers", type=int, default=2)
    apply = commands.add_parser("apply", help="write the graded release; runs no program")
    apply.add_argument("release", type=Path)
    apply.add_argument("verdicts", nargs="+", type=Path)
    apply.add_argument("--out", required=True, type=Path)
    given = parser.parse_args(argv)

    if given.command == "apply":
        try:
            apply_verdicts(given.release, given.verdicts, given.out)
        except IncompatibleRelease as error:
            print(f"refused: {error}", file=sys.stderr)
            return 2
        printer(f"graded release in {given.out}")
        return 0

    known = read_references(given.questions)
    if given.command == "run":
        programs = ungraded_programs(given.release)
    else:
        programs = {
            program_key(item, one.solution): (item, one.solution) for item, one in known.items()
        }
    grader = f"Python {platform.python_version()}, {given.image}, {RUNS} runs, {TIMEOUT_S:g} s"
    printer(json.dumps({"grader": grader}))
    for one in verdicts(programs, known, workers=given.workers, shard=given.shard):
        printer(json.dumps(one))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
