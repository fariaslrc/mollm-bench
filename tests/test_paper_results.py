"""The results section says what the published reports say."""

import re

import pytest
from scripts import paper_results as paper


def test_every_table_and_figure_of_the_section_matches_the_reports():
    section = paper.SECTION.read_text(encoding="utf-8")
    assert paper.render(section) == section


def test_a_number_changed_by_hand_is_noticed():
    section = paper.SECTION.read_text(encoding="utf-8")
    changed = section.replace("0.9906 (0.0069)", "0.9996 (0.0069)")
    assert changed != section
    assert paper.render(changed) == section


def test_a_missing_block_is_refused():
    with pytest.raises(ValueError, match="blocks"):
        paper.render("no block here")


def test_every_method_has_a_row_in_every_table():
    made = paper.blocks()
    for name in ("delivered", "belief", "early"):
        assert len(made[name].splitlines()) == len(paper.METHODS) == 10
    assert len(made["components"].splitlines()) == 9


def test_bars_of_the_figure_overlap_exactly_when_the_test_does_not_separate():
    report = paper.REPORTS / "hotpotqa-01-200.md"
    rows, gap = paper.read_report(report), paper.read_gap(report)
    figure = paper.rank_figure(rows, gap)
    bars = re.findall(r"\((\d+\.\d+),-?\d+\) -- \((\d+\.\d+),-?\d+\)", figure)
    assert len(bars) == 30
    ranks = [float(rows["batch", "Hipervolume entregue, rank", m][0]) for m in paper.METHODS]
    for (low, high), rank in zip(bars[:10], ranks, strict=True):
        assert float(high) - float(low) == pytest.approx(gap, abs=0.002)
        assert (float(high) + float(low)) / 2 == pytest.approx(rank, abs=0.002)
