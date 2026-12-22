"""Tests for the explorer: a page that replays what Python already decided.

Nothing here checks how the drawing looks. Every assertion is about a number Python computed and
the page carries, which is the whole point of ADR 0023: the browser does no arithmetic.
"""

import html
import json
import re
import xml.etree.ElementTree as ET

import pytest

from mollm_bench.explorer import (
    Explorer,
    Point,
    State,
    TooManyStates,
    explorer_for,
    front_indices,
    ladder,
    main,
    render,
    write_explorer,
)
from mollm_bench.problem import Measurement, Scenario, TabularProblem
from mollm_bench.release import Manifest, append_record, write_manifest
from mollm_bench.space import SEARCH_SPACE_V1, search_space
from tests.test_space import base_config


def measurement(error, cost, latency, instability, failure):
    return Measurement(
        error=error,
        cost_per_1k=cost,
        latency_p95=latency,
        instability=instability,
        failure_rate=failure,
    )


#: Four configurations, hand-picked. A dominates C on all four objectives; nobody else dominates
#: anybody. The front over the whole set is therefore A, B, D.
A = measurement(0.10, 1.0, 1.0, 0.01, 0.01)
B = measurement(0.20, 0.5, 3.0, 0.02, 0.02)
C = measurement(0.30, 2.0, 2.0, 0.03, 0.03)
D = measurement(0.05, 3.0, 5.0, 0.04, 0.04)

WORLD = {0.0: A, 0.1: B, 0.2: C, 0.3: D}


def problem_of(world=None, scenario=None, space=SEARCH_SPACE_V1, model=None):
    """A problem whose configurations differ only in temperature, so the keys stay simple."""
    world = WORLD if world is None else world
    extra = {} if model is None else {"model": model}
    records = {}
    for temperature, value in world.items():
        config = base_config(temperature=temperature, **extra)
        values = value if isinstance(value, tuple) else (value,)
        records[space.canonical_key(config)] = values
    return TabularProblem(
        records=records, space=space, scenario=scenario or Scenario(name="aberto")
    )


def built(**overrides):
    fields = {"title": "Explorador de ensaio", "steps": 4}
    fields.update(overrides)
    problem = fields.pop("problem", None) or problem_of()
    return explorer_for(problem, **fields)


def loosest(explorer: Explorer):
    return tuple(len(rung.steps) - 1 for rung in explorer.ladders)


# --------------------------------------------------------------------------------------- ladders


def test_a_ladder_keeps_the_extremes_and_sorts_its_steps():
    rung = ladder("latency_p95", "Latencia", [3.0, 1.0, 5.0, 2.0], steps=4)

    assert rung.steps == (1.0, 2.0, 3.0, 5.0)


def test_a_ladder_shorter_than_the_sample_spaces_its_steps():
    rung = ladder("latency_p95", "Latencia", [1.0, 2.0, 3.0, 5.0], steps=3)

    assert rung.steps == (1.0, 3.0, 5.0)


def test_a_ladder_drops_a_step_that_admits_exactly_who_the_last_one_admitted():
    """A rung that excludes nobody new is the decorative limit scenarios.py already refuses."""
    rung = ladder("latency_p95", "Latencia", [1.0, 1.0, 1.0, 2.0], steps=4)

    assert rung.steps == (1.0, 2.0)


def test_a_ladder_needs_a_sample():
    with pytest.raises(ValueError, match="at least one"):
        ladder("latency_p95", "Latencia", [], steps=3)


def test_a_ladder_needs_at_least_two_steps_to_be_a_control():
    with pytest.raises(ValueError, match="two"):
        ladder("latency_p95", "Latencia", [1.0, 2.0], steps=1)


def test_a_ladder_remembers_the_ceiling_the_published_scenario_fixed():
    scenario = Scenario(name="batch", max_latency_p95=30.0, max_failure_rate=0.05)

    explorer = built(problem=problem_of(scenario=scenario))

    assert explorer.ladders[0].published == 30.0
    assert explorer.ladders[1].published == 0.05
    assert explorer.ladders[2].published is None


# ----------------------------------------------------------------------------------------- front


def test_the_front_is_read_over_the_admitted_set_only():
    points = built().points

    assert front_indices(points, (0, 1, 2, 3)) == (0, 1, 3)
    assert front_indices(points, (0, 2)) == (0,)
    assert front_indices(points, ()) == ()


def test_two_configurations_that_measure_the_same_both_stay_on_the_front():
    """Collapsing them would hide one real configuration behind another."""
    explorer = built(problem=problem_of({0.0: A, 0.1: A}), steps=2)

    assert front_indices(explorer.points, (0, 1)) == (0, 1)


def test_a_point_carries_the_mean_of_its_repetitions_and_not_one_draw():
    world = {0.0: (measurement(0.0, 1.0, 1.0, 0.0, 0.0), measurement(0.4, 3.0, 3.0, 0.0, 0.2))}

    point = built(problem=problem_of(world), steps=2).points[0]

    assert point.objectives[0] == pytest.approx(0.2)
    assert point.latency_p95 == pytest.approx(2.0)
    assert point.failure_rate == pytest.approx(0.1)
    assert point.repetitions == 2


# ---------------------------------------------------------------------------------------- states


def test_every_combination_of_ceilings_becomes_a_state():
    explorer = built()

    expected = 1
    for rung in explorer.ladders:
        expected *= len(rung.steps)
    assert len(explorer.states) == expected


def test_the_loosest_state_admits_everybody_and_shows_the_whole_front():
    explorer = built()

    state = explorer.states[loosest(explorer)]

    assert state.feasible == (0, 1, 2, 3)
    assert state.front == (0, 1, 3)


def test_the_tightest_state_can_admit_nobody():
    """The lowest latency is A's and the lowest cost is B's, so no configuration meets both."""
    explorer = built()

    state = explorer.states[(0, 0, 0)]

    assert state.feasible == ()
    assert state.front == ()


def test_a_ceiling_that_excludes_the_dominator_promotes_who_it_was_hiding():
    """Latency 2.0 admits A and C only, and A dominates C, so the front is A alone."""
    explorer = built()

    assert explorer.ladders[0].steps == (1.0, 2.0, 3.0, 5.0)
    state = explorer.states[(1, 3, 3)]

    assert state.feasible == (0, 2)
    assert state.front == (0,)


def test_the_classes_tell_the_front_from_the_admitted_from_the_excluded():
    explorer = built()

    assert explorer.classes(explorer.states[loosest(explorer)]) == "ffvf"
    assert explorer.classes(explorer.states[(0, 0, 0)]) == "xxxx"


def test_every_state_says_one_class_for_each_point():
    explorer = built(steps=2)

    for state in explorer.states.values():
        assert len(explorer.classes(state)) == len(explorer.points)


def test_the_explorer_refuses_more_states_than_it_was_allowed():
    with pytest.raises(TooManyStates, match="64"):
        built(max_states=10)


# ------------------------------------------------------------------------------------------ page


def test_the_page_is_one_file_and_asks_the_network_for_nothing():
    page = render(built(steps=2))

    assert page.lower().startswith("<!doctype html>")
    assert page.rstrip().endswith("</html>")
    for forbidden in ("http://", "https://", "<script src", "<link ", "@import"):
        assert forbidden not in page.lower(), forbidden


def test_the_page_escapes_what_came_from_the_data():
    space = search_space(("a<b",))
    explorer = built(
        problem=problem_of(space=space, model="a<b"),
        title="um <script> no titulo",
    )

    page = render(explorer)

    assert "<script> no titulo" not in page
    assert html.escape("um <script> no titulo") in page
    assert "a<b" not in page.replace(html.escape("a<b"), "")


def test_the_page_carries_the_configuration_behind_every_point():
    explorer = built()

    payload = _embedded(render(explorer), "points")

    assert len(payload) == len(explorer.points)
    assert [entry["config"]["temperature"] for entry in payload] == [0.0, 0.1, 0.2, 0.3]
    assert all(entry["repetitions"] == 1 for entry in payload)


def test_the_page_carries_one_class_string_for_every_state():
    explorer = built(steps=2)

    payload = _embedded(render(explorer), "states")

    assert len(payload) == len(explorer.states)
    assert set(payload[0]) <= set("fvx")


def test_the_drawing_parses_as_xml_and_has_one_mark_for_each_point():
    page = render(built())

    root = ET.fromstring(_svg(page))

    circles = [element for element in root.iter() if element.tag == "circle"]
    assert len(circles) == 4
    assert [circle.get("id") for circle in circles] == ["p0", "p1", "p2", "p3"]


def test_both_axes_carry_numbers():
    """ADR 0021: a drawing nobody can read a value off is not a figure."""
    root = ET.fromstring(_svg(render(built())))

    texts = [element for element in root.iter() if element.tag == "text"]
    numeric = [element for element in texts if _is_number(element.text)]
    horizontal = [element for element in numeric if float(element.get("y")) > 420.0]
    vertical = [element for element in numeric if float(element.get("x")) < 80.0]
    assert len(horizontal) >= 2
    assert len(vertical) >= 2


def test_the_page_says_that_the_ceilings_are_the_ones_it_precomputed():
    """The limitation ADR 0023 accepts has to be visible to whoever reads the page."""
    page = render(built(steps=2))

    assert "pré-computou" in page
    assert "cada degrau é um valor que foi medido" in page
    assert "o navegador não calcula nada" in page
    assert "pede outra geração da página" in page


def test_write_explorer_writes_exactly_one_file(tmp_path):
    path = write_explorer(built(steps=2), tmp_path / "explorador.html")

    assert path.read_text(encoding="utf-8").lower().startswith("<!doctype html>")
    assert list(tmp_path.iterdir()) == [path]


# ------------------------------------------------------------------------------------------- cli


def seeded_release(path):
    model = SEARCH_SPACE_V1.parameter("model").domain[0]
    write_manifest(
        path,
        Manifest(
            suite_version="0.1.0",
            task="ensaio",
            space_version="v1",
            repetitions=1,
            seeds=(1,),
            models=(model,),
            prices_usd={model: 0.0},
            collected_at="2026-12-22",
            price_basis="list",
        ),
    )
    for temperature, value in WORLD.items():
        append_record(path, base_config(temperature=temperature), [value])
    return path


def test_main_writes_a_page_from_a_release(tmp_path, capsys):
    release = seeded_release(tmp_path / "release")
    out = tmp_path / "explorador.html"

    assert main([str(release), "--out", str(out), "--steps", "2"]) == 0

    assert out.read_text(encoding="utf-8").lower().startswith("<!doctype html>")
    printed = capsys.readouterr().out
    assert "configuracoes: 4" in printed
    assert str(out) in printed


def test_main_refuses_to_run_without_an_output_path(tmp_path):
    with pytest.raises(SystemExit):
        main([str(tmp_path)])


def test_main_reports_a_release_it_cannot_explore(tmp_path, capsys):
    release = seeded_release(tmp_path / "release")

    assert main([str(release), "--out", str(tmp_path / "e.html"), "--max-states", "2"]) == 2

    assert "estados" in capsys.readouterr().err


# --------------------------------------------------------------------------------------- helpers


def _embedded(page, name):
    match = re.search(
        rf'<script type="application/json" id="{name}">(.*?)</script>', page, flags=re.DOTALL
    )
    assert match, f"the page carries no {name} payload"
    return json.loads(match.group(1))


def _svg(page):
    start = page.index("<svg")
    end = page.index("</svg>") + len("</svg>")
    return page[start:end]


def _is_number(text):
    if not text:
        return False
    try:
        float(text.replace(",", "."))
    except ValueError:
        return False
    return True


# ------------------------------------------------- what only looking at the page in a browser saw


def test_the_control_shows_a_number_a_person_can_read():
    """0.8 + 1.4 + 1.2 is 3.4000000000000004 in binary, and nobody reads that off a control.

    The payload keeps the measured value untouched; only the label is rounded, so what the page
    shows is readable and what it computes is still the measurement.
    """
    world = {
        0.0: measurement(0.1, 1.0, 0.8, 0.01, 0.01),
        0.1: measurement(0.2, 2.0, 0.8 + 1.4 + 1.2, 0.02, 0.02),
    }

    page = render(built(problem=problem_of(world), steps=2))
    meta = _embedded(page, "meta")

    assert meta["labels"][0] == ["0.8", "3.4"]
    assert meta["steps"][0][1] == 3.4000000000000004
    assert "3.4000000000000004" not in page[: page.index('id="points"')]


def test_the_page_does_not_follow_the_theme_of_whoever_opens_it():
    """In a dark theme a front drawn in near-black vanishes and the dominated marks stand out."""
    page = render(built(steps=2))

    assert "color-scheme" not in page
    assert "background: #fff" in page


def test_the_summary_is_written_in_the_language_of_the_page():
    page = render(built(steps=2))

    assert "configurações viáveis" in page
    assert "configuracoes viaveis" not in page


def test_an_inactive_parameter_reads_as_a_word_and_not_as_an_internal_token():
    explorer = built(problem=problem_of({0.0: A}), steps=2)

    page = render(explorer)

    assert "INACTIVE" not in page
    assert "inativo" in page


def test_the_axis_numbers_carry_three_significant_digits_like_every_other_figure():
    """ADR 0021 fixed the rule once; a second rule here would be a second thing to keep true."""
    root = ET.fromstring(_svg(render(built())))

    numeric = [element.text for element in root.iter() if _is_number(element.text)]
    assert numeric
    for text in numeric:
        assert text == f"{float(text):.3g}", text


def test_the_page_names_the_ceiling_the_published_scenario_fixed():
    """Somebody moving a control needs to know where the published study sat."""
    scenario = Scenario(name="batch", max_latency_p95=30.0, max_failure_rate=0.05)

    page = render(built(problem=problem_of(scenario=scenario), steps=2))

    assert "cenário publicado: 30" in page
    assert "cenário publicado: 0.05" in page
    assert page.count("cenário publicado") == 2


def test_a_parameter_value_that_is_not_a_plain_number_still_reaches_the_page():
    """The page shows what the configuration says, whatever the space grows into later."""
    reference = built(steps=2)
    odd = Point(
        index=0,
        config={"schedule": (1, 2, 3)},
        objectives=(0.1, 1.0, 1.0, 0.01),
        latency_p95=1.0,
        failure_rate=0.01,
        cost_per_1k=1.0,
        repetitions=1,
    )
    explorer = Explorer(
        title="t",
        points=(odd,),
        ladders=reference.ladders,
        states={key: State(key, (0,), (0,)) for key in reference.states},
        positions=((100.0, 100.0),),
        axes=(0, 1),
    )

    payload = _embedded(render(explorer), "points")

    assert payload[0]["config"]["schedule"] == "(1, 2, 3)"


def test_a_page_with_no_measurement_is_a_refusal_and_not_an_empty_drawing():
    empty = Explorer(title="t", points=(), ladders=(), states={}, positions=(), axes=(0, 1))

    with pytest.raises(ValueError, match="nothing to show"):
        render(empty)
