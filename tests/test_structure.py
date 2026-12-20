"""Structural checks the gate enforces, so that documented rules are not promises."""

import re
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
