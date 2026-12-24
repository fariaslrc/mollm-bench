"""Published experiments: the files are the ones that ran, and the numbers come out of them."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "experiments.py"
INPUTS = ("experiments", "docs/evidence", "docs/piloto.md", "paper", "releases")


def check(root):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "check", "--root", str(root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


@pytest.fixture
def copy_of_the_inputs(tmp_path):
    for name in INPUTS:
        source, target = ROOT / name, tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        # The pilot is written while it runs and is not published yet.
        ignore = shutil.ignore_patterns("piloto") if name == "releases" else None
        if source.is_dir():
            shutil.copytree(source, target, ignore=ignore)
        else:
            shutil.copy(source, target)
    return tmp_path


def test_every_published_number_is_recomputed_from_the_raw_files():
    done = check(ROOT)

    assert done.returncode == 0, done.stdout + done.stderr
    assert "DIFFERS" not in done.stdout


def test_an_edited_output_is_noticed(copy_of_the_inputs):
    log = copy_of_the_inputs / "experiments/T02/saida/T02_log.txt"
    log.write_bytes(log.read_bytes() + b" ")

    done = check(copy_of_the_inputs)

    assert done.returncode == 1
    assert "DIFFERS experiments/T02/saida/T02_log.txt" in done.stdout


def test_a_file_the_manifest_does_not_list_is_noticed(copy_of_the_inputs):
    (copy_of_the_inputs / "experiments/T02/extra.json").write_text("{}", encoding="utf-8")

    done = check(copy_of_the_inputs)

    assert done.returncode == 1
    assert "DIFFERS experiments/T02/extra.json" in done.stdout


@pytest.mark.parametrize(
    ("document", "old", "new", "claim"),
    [
        ("docs/evidence/T04n-resposta-curta-medida.txt", "0.459", "0.460", "T02"),
        ("docs/evidence/T04o-cot-medido.txt", "| 0.526 |", "| 0.527 |", "T03"),
        (
            "docs/evidence/T04o-cot-medido.txt",
            "cot-reserve: nao cumprida",
            "cot-reserve: cumprida",
            "T03",
        ),
        ("docs/evidence/T04q-repeticao-sem-fim.txt", "| 20 |", "| 19 |", "T04"),
        ("docs/evidence/T04q-repeticao-sem-fim.txt", "termina em 462", "termina em 461", "T04"),
        ("docs/evidence/T04r-cot-firme-medido.txt", "|   9 |", "|   8 |", "T05"),
        ("docs/evidence/T04r-cot-firme-medido.txt", "0.5 (-0.2 a 1.3)", "0.5 (-0.2 a 2.3)", "T05"),
        (
            "docs/evidence/T04r-cot-firme-medido.txt",
            "decisao: cot-atual",
            "decisao: cot-firme",
            "T05",
        ),
        ("docs/evidence/T04t-f1-oficial.txt", "| 0.274 | 19 |", "| 0.279 | 19 |", "T04t"),
        ("docs/piloto.md", "| 0,578 |", "| 0,579 |", "calibration"),
        ("paper/prisma.md", "incluídos: 100", "incluídos: 101", "screening"),
    ],
)
def test_a_number_that_the_data_does_not_give_is_noticed(
    copy_of_the_inputs, document, old, new, claim
):
    path = copy_of_the_inputs / document
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")

    done = check(copy_of_the_inputs)

    assert done.returncode == 1
    assert [x for x in done.stdout.splitlines() if x.startswith("DIFFERS") and claim in x]


def test_every_experiment_says_which_code_and_which_rule_it_used():
    manifest = json.loads((ROOT / "experiments/manifest.json").read_text(encoding="utf-8"))

    assert set(manifest["experiments"]) == {"T01", "T02", "T03", "T04", "T05", "piloto"}
    for name, entry in manifest["experiments"].items():
        assert entry["question"] and entry["status"], name
        assert entry["suites"] and all(len(c) == 40 for c in entry["suites"].values()), name
        assert (ROOT / entry["rule"]).exists(), name
