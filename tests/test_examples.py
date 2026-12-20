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
