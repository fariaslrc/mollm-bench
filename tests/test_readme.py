"""The front page makes promises: its links resolve, its example runs, its two languages agree."""

import itertools
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from mollm_bench.space import search_space

ROOT = Path(__file__).resolve().parents[1]
READMES = ("README.pt-BR.md", "README.md")
#: The language switch and the banner are the only targets that differ on purpose.
PER_LANGUAGE = {"README.md", "README.pt-BR.md", "docs/img/banner.svg", "docs/img/banner.en.svg"}


def text_of(name):
    return (ROOT / name).read_text(encoding="utf-8")


def local_targets(name):
    text = text_of(name)
    found = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text)
    return {target.split("#")[0] for target in found if "://" not in target} - {""}


def example_and_output(name):
    """The Python block and the block right after it, which shows what it prints."""
    pattern = r"^```python\n(.*?)^```\n+```\w*\n(.*?)^```"
    return re.search(pattern, text_of(name), re.S | re.M).groups()


def test_the_page_github_shows_first_is_in_english():
    assert "\n**English** | [Português](README.pt-BR.md)\n" in text_of("README.md")


@pytest.mark.parametrize("name", READMES)
def test_every_local_link_of_the_front_page_exists(name):
    assert [target for target in local_targets(name) if not (ROOT / target).exists()] == []


@pytest.mark.parametrize("name", READMES)
def test_every_command_of_the_front_page_names_a_file_that_exists(name):
    commands = re.findall(r"(?:python|bash) ((?:examples|scripts)/\S+?)[`\s]", text_of(name))
    assert commands
    assert [path for path in commands if not (ROOT / path).exists()] == []


def test_the_two_languages_point_to_the_same_places():
    portuguese, english = (local_targets(name) - PER_LANGUAGE for name in READMES)
    assert portuguese == english


def test_the_two_languages_have_the_same_sections():
    portuguese, english = (re.findall(r"^#+ ", text_of(name), re.M) for name in READMES)
    assert portuguese == english


@pytest.mark.parametrize("name", READMES)
def test_the_example_prints_what_the_front_page_says(name):
    example, output = example_and_output(name)
    result = subprocess.run(
        [sys.executable, "-c", example],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == output.split()


def count_configurations(space):
    """Distinct canonical configurations, counted by independent groups."""
    retrieval = {"retriever", "top_k", "chunk_size", "reranker"}
    sampling = {"temperature", "samples"}
    first = {p.name: p.domain[0] for p in space.parameters}
    total = 1
    rest = [{p.name} for p in space.parameters if p.name not in retrieval | sampling]
    for group in (retrieval, sampling, *rest):
        domains = [
            [(p.name, v) for v in p.grid or p.domain] for p in space.parameters if p.name in group
        ]
        keys = {space.canonical_key({**first, **dict(c)}) for c in itertools.product(*domains)}
        total *= len(keys)
    return total


@pytest.mark.parametrize("name", READMES)
def test_the_size_of_the_space_is_the_one_the_code_counts(name):
    quoted = re.search(r"\d{3}[.,]\d{3}", text_of(name)).group()
    models = [f"model-{number}" for number in range(5)]
    assert int(re.sub(r"\D", "", quoted)) == count_configurations(search_space(models))
