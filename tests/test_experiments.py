"""Published experiments: the files are the ones that ran, and the numbers come out of them."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from scripts import experiments

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "experiments.py"
SCREENING = "docs/adr/0024-o-artigo-mora-aqui-e-sai-do-papernization.md"
INPUTS = ("experiments", "docs/evidence", "docs/piloto.md", SCREENING, "paper", "releases")


def check(root, *options):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "check", "--root", str(root), *options],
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

    done = check(copy_of_the_inputs, "--quick")

    assert done.returncode == 1
    assert "DIFFERS experiments/T02/saida/T02_log.txt" in done.stdout


def test_a_file_the_manifest_does_not_list_is_noticed(copy_of_the_inputs):
    (copy_of_the_inputs / "experiments/T02/extra.json").write_text("{}", encoding="utf-8")

    done = check(copy_of_the_inputs, "--quick")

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
        ("docs/evidence/T04v-coleta-local.txt", "| 75 de 80 |", "| 76 de 80 |", "T06"),
        ("docs/evidence/T04v-coleta-local.txt", "em 1 das 12", "em 2 das 12", "T06"),
        ("docs/evidence/T15b-ruido-medido.txt", "| 0.0129 |", "| 0.0130 |", "T07"),
        ("docs/evidence/T15b-ruido-medido.txt", "0.7: entra", "0.7: fica fora", "T07"),
        ("docs/evidence/T15b-ruido-medido.txt", "usa 0, 0.3, 0.7", "usa 0, 0.7", "T07"),
        ("docs/evidence/T15b-ruido-medido.txt", "em 4 das 12", "em 3 das 12", "T07"),
        ("docs/evidence/T15b-ruido-medido.txt", "em 16 de 300", "em 15 de 300", "T07"),
        ("docs/piloto.md", "| 0,578 |", "| 0,579 |", "calibration"),
        ("paper/prisma.md", "incluídos: 100", "incluídos: 101", "screening"),
        (SCREENING, "**289 incluídos", "**290 incluídos", "second search"),
        (SCREENING, "segunda busca | 0,62", "segunda busca | 0,63", "second search"),
        (SCREENING, "| Kappa de Cohen | 0,44 |", "| Kappa de Cohen | 0,45 |", "screening"),
        (
            "docs/evidence/T12d-triagem-wos.jsonl",
            '"mode": "individual"',
            '"mode": "batch"',
            "second search",
        ),
    ],
)
def test_a_number_that_the_data_does_not_give_is_noticed(
    copy_of_the_inputs, document, old, new, claim
):
    path = copy_of_the_inputs / document
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")

    done = check(copy_of_the_inputs, "--quick")

    assert done.returncode == 1
    assert [x for x in done.stdout.splitlines() if x.startswith("DIFFERS") and claim in x]


def test_an_attempt_lost_from_a_published_release_is_noticed(copy_of_the_inputs):
    path = copy_of_the_inputs / "releases/local-01/attempts.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8", newline="")

    done = check(copy_of_the_inputs, "--quick")

    assert done.returncode == 1
    differs = [line for line in done.stdout.splitlines() if line.startswith("DIFFERS")]
    assert any("local-01 has 480 attempts" in line for line in differs)
    assert any("release local-01: its numbers follow" in line for line in differs)


def test_numbers_the_full_collection_does_not_give_are_noticed(copy_of_the_inputs):
    """One run for all of them, because each run reads 216,000 attempts."""
    evidence = "docs/evidence/T15c-coleta-completa.txt"
    records = "releases/hotpotqa-01/records.jsonl"
    edits = (
        (evidence, "| 0.0096 |", "| 0.0097 |", "T08: noise of qwen2.5:7b at 0.3"),
        (evidence, "llama3.1:8b | 80 |", "llama3.1:8b | 81 |", "T08: failures of llama3.1:8b"),
        (evidence, "batch | 432 |", "batch | 431 |", "T08: scenario batch"),
        (evidence, "43 das 432", "44 das 432", "T08: configurations nobody dominates"),
        (evidence, "a97e2e56", "a97e2e57", "T08: the attempts are the ones delivered"),
        (records, '"failure_rate": 0.01,', '"failure_rate": 0.02,', "T08: every record follows"),
    )
    for document, old, new, _ in edits:
        path = copy_of_the_inputs / document
        text = path.read_text(encoding="utf-8")
        assert old in text
        path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")

    done = check(copy_of_the_inputs, "--only", "full_collection")

    assert done.returncode == 1
    differs = [line for line in done.stdout.splitlines() if line.startswith("DIFFERS")]
    assert len(differs) == len(edits), done.stdout
    for *_, claim in edits:
        assert any(claim in line for line in differs), claim


def test_a_full_collection_without_its_attempts_is_noticed(copy_of_the_inputs):
    (copy_of_the_inputs / "releases/hotpotqa-01/attempts.jsonl.xz").unlink()

    done = check(copy_of_the_inputs, "--quick")

    assert done.returncode == 1
    assert "DIFFERS release hotpotqa-01 keeps its attempts" in done.stdout


def test_every_experiment_says_which_code_and_which_rule_it_used():
    manifest = json.loads((ROOT / "experiments/manifest.json").read_text(encoding="utf-8"))

    folders = {path.name for path in (ROOT / "experiments").iterdir() if path.is_dir()}
    assert set(manifest["experiments"]) == folders
    for name, entry in manifest["experiments"].items():
        assert entry["question"] and entry["status"], name
        assert entry["suites"] and all(len(c) == 40 for c in entry["suites"].values()), name
        assert (ROOT / entry["rule"]).exists(), name


def test_every_packaged_experiment_can_be_prepared_again():
    """A name missing from the command would only be found by whoever tries to repeat it."""
    manifest = json.loads((ROOT / "experiments/manifest.json").read_text(encoding="utf-8"))
    packaged = [
        name
        for name, entry in manifest["experiments"].items()
        if all(package.endswith(".zip") for package in entry["suites"])
    ]

    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/experiments.py"), "prepare", "--help"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert "T07" in packaged and "piloto" not in packaged
    assert "{" + ",".join(packaged) + "}" in done.stdout


@pytest.fixture
def two_datasets(tmp_path, monkeypatch):
    """A root with one experiment that needs two files of its own."""
    files = [tmp_path / "first.json", tmp_path / "second.json"]
    for path in files:
        path.write_text(path.name, encoding="utf-8")
    folder = tmp_path / "root/experiments/T99"
    folder.mkdir(parents=True)
    (folder / "README_START_HERE.md").write_text("start", encoding="utf-8")
    manifest = {
        "dataset": {"file": "hotpot.json", "sha256": "0" * 64},
        "experiments": {
            "T99": {"suites": {}, "datasets": {p.name: experiments.digest(p) for p in files}}
        },
    }
    (folder.parent / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(experiments, "ROOT", tmp_path / "root")
    return files


def test_an_experiment_gets_every_dataset_it_declares(two_datasets, tmp_path):
    target = tmp_path / "package"

    assert experiments.prepare("T99", two_datasets[::-1], target) == 0

    assert {p.name for p in target.iterdir()} == {
        "README_START_HERE.md",
        "first.json",
        "second.json",
    }
    assert (target / "first.json").read_text(encoding="utf-8") == "first.json"


@pytest.mark.parametrize("problem", ["missing", "changed"])
def test_a_package_without_the_measured_datasets_is_not_built(
    two_datasets, tmp_path, capsys, problem
):
    if problem == "changed":
        two_datasets[1].write_text("edited", encoding="utf-8")
    given = two_datasets[:1] if problem == "missing" else two_datasets

    assert experiments.prepare("T99", given, tmp_path / "package") == 1

    assert "second.json is missing or is not the file" in capsys.readouterr().out
    assert not (tmp_path / "package").exists()
