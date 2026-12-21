"""The runnable example is part of the documentation, so the gate runs it."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_offline_example_runs_end_to_end():
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "offline_collection.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr
    assert "erro de referencia" in result.stdout


def test_the_ensaio_example_runs_the_same_path_the_real_run_takes():
    """The runbook promises a dry run that proves the setup. The gate keeps that promise true."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "ensaio_offline.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr
    assert "linhas no release: 4" in result.stdout
    assert "base do preco: list" in result.stdout
    assert "scenario realtime" in result.stdout
