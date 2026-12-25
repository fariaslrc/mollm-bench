"""Structural checks the gate enforces, so that documented rules are not promises."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "mollm_bench"
ADRS = sorted((ROOT / "docs" / "adr").glob("*.md"))


def modules():
    return sorted(path for path in SOURCE.glob("*.py") if path.name != "__init__.py")


@pytest.mark.parametrize("module", modules(), ids=lambda path: path.stem)
def test_every_module_has_its_test_file(module):
    expected = ROOT / "tests" / f"test_{module.stem}.py"
    assert expected.exists(), f"{module.name} has no {expected.name}"


def commands():
    return [path for path in modules() if "\ndef main(" in path.read_text(encoding="utf-8")]


@pytest.mark.parametrize("module", commands(), ids=lambda path: path.stem)
def test_every_module_with_a_main_runs_as_the_command_the_documents_show(module):
    """Without its last two lines, ``python -m`` loads the module, does nothing and reports 0."""
    result = subprocess.run(
        [sys.executable, "-m", f"mollm_bench.{module.stem}", "--help"],
        cwd=SOURCE.parent,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("usage:")


@pytest.mark.parametrize("adr", ADRS, ids=lambda path: path.stem)
def test_every_path_an_adr_cites_exists(adr):
    """An ADR's 'Sustentado por' section must cite files that are really there."""
    text = adr.read_text(encoding="utf-8")
    section = text.split("## Sustentado por", 1)
    assert len(section) == 2, f"{adr.name} has no 'Sustentado por' section"

    cited = re.findall(r"^- `([^`]+)`", section[1], flags=re.MULTILINE)
    assert cited, f"{adr.name} cites no path"
    missing = [path for path in cited if not (ROOT / path).exists()]
    assert not missing, f"{adr.name} cites paths that do not exist: {missing}"


def test_the_adr_index_is_contiguous():
    numbers = [int(adr.name.split("-", 1)[0]) for adr in ADRS]
    assert numbers == list(range(1, len(numbers) + 1)), f"gaps in the ADR numbering: {numbers}"


GATE = ROOT / "scripts" / "gate.sh"
PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")


def test_the_gate_measures_coverage_and_refuses_a_run_below_the_floor():
    """A floor nobody checks is a promise, not a rule."""
    gate = GATE.read_text(encoding="utf-8")

    assert "coverage run" in gate
    assert "--fail-under" in gate or "fail_under" in PYPROJECT


def test_the_floor_is_declared_with_branch_coverage_and_two_decimals():
    """Without branches, a floor hides every untested path through a condition."""
    assert "branch = true" in PYPROJECT
    assert "precision = 2" in PYPROJECT
    assert "fail_under" in PYPROJECT


def test_every_module_has_its_own_floor_not_only_the_total():
    """A total hides one module at forty per cent behind fourteen at ninety-five."""
    gate = GATE.read_text(encoding="utf-8")

    assert "check_coverage.py" in gate
    assert (ROOT / "scripts" / "check_coverage.py").exists()


def test_the_gate_checks_the_style_of_the_code():
    gate = GATE.read_text(encoding="utf-8")

    assert "ruff" in gate


def test_the_tools_the_gate_needs_are_declared_as_development_dependencies():
    """A gate that runs only where someone installed the tool by hand is not a gate."""
    for tool in ("coverage", "ruff"):
        assert tool in PYPROJECT, f"{tool} is not declared in pyproject.toml"


def test_the_contributing_guide_no_longer_says_the_gate_skips_coverage_and_style():
    """The document is a contract. A rule the gate now enforces cannot read as absent."""
    section = CONTRIBUTING.split("## O teste vem primeiro", 1)[0]

    assert "não** verifica hoje: piso de cobertura e estilo" not in section


def test_a_module_the_gate_cannot_measure_is_held_to_the_floor_where_it_can_be():
    """Leaving a module out of the gate is honest only while something else measures it."""
    floor = (ROOT / "scripts" / "check_coverage.py").read_text(encoding="utf-8")
    command = (ROOT / "scripts" / "solvers.sh").read_text(encoding="utf-8")
    jobs = "".join(p.read_text(encoding="utf-8") for p in (ROOT / ".github").rglob("*.yml"))

    left_out = re.search(r"SPEAKS_TO_A_LIBRARY = \{(.*)\}", floor).group(1)
    assert left_out == '"solvers.py"'
    assert "check_coverage.py --libraries" in command
    assert "check_coverage.py --libraries" not in GATE.read_text(encoding="utf-8")
    assert "bash scripts/solvers.sh" in jobs


def test_the_libraries_of_the_baselines_have_one_exact_version():
    """The version of a library is part of a result, so an open range would change it unseen."""
    extra = re.search(r"^solvers = \[(.*)\]", PYPROJECT, flags=re.MULTILINE).group(1)
    pinned = (ROOT / "scripts" / "solvers-versions.txt").read_text(encoding="utf-8").splitlines()

    wanted = re.findall(r'"([^"]+)"', extra)
    assert len(wanted) == 2
    assert all("==" in one and one in pinned for one in wanted)


def test_no_coverage_report_is_versioned():
    """Reports belong to a run, not to the repository."""
    tracked = {path.name for path in ROOT.rglob("*") if ".git" not in path.parts}

    assert "coverage.json" not in tracked
    assert "htmlcov" not in tracked
