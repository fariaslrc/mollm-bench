"""Runs a program a model wrote against the tests of its problem.

**This is not a sandbox.** It limits time and hides the environment, and nothing else: the program
can read, write and call whatever this process can. It belongs inside a disposable container with
no network and no credential, and refuses to run unless :data:`PERMISSION` says it is in one. See
``docs/adr/0054-finqa-e-mbpp.md``.
"""

from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

#: Set to ``1`` only by the workflow that isolates the run, and by the tests of this module.
PERMISSION = "MOLLM_BENCH_ISOLATED"
TIMEOUT_S = 10.0

#: The name is not ``__main__``, so that a demonstration at the end of the program does not run.
_DRIVER = """\
import sys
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
