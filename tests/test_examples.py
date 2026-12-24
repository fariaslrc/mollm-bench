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


def test_the_report_example_goes_from_runs_to_tables_and_figures():
    """The last stretch of the pipeline, proved end to end and without a provider."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "study_report.py")],
        capture_output=True,
        text=True,
        timeout=300,
    )

    assert result.returncode == 0, result.stderr
    assert "execucoes: 30" in result.stdout
    assert "friedman hypervolume em batch: 5 blocos" in result.stdout
    assert "friedman hypervolume em realtime: 5 blocos" in result.stdout
    assert "arquivos escritos: 17" in result.stdout, "the tables, and eight figures per scenario"


def test_the_explorer_example_writes_one_self_contained_page():
    """The explorer is a deliverable, so the gate runs the command that produces it."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "explorer_demo.py")],
        capture_output=True,
        text=True,
        timeout=300,
    )

    assert result.returncode == 0, result.stderr
    assert "configuracoes: 16" in result.stdout
    assert "estados: 64" in result.stdout

    written = Path(result.stdout.rsplit("escrito: ", 1)[1].strip())
    page = written.read_text(encoding="utf-8")
    assert page.lower().startswith("<!doctype html>")
    assert "http" not in page.lower()
