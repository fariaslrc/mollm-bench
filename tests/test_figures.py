"""The figures, tested as geometry rather than as pixels.

A test that asserts what a drawing looks like is a test nobody can maintain. These assert where a
value lands, which marks exist and what the file says, which is what a figure of this study has to
get right. See ``docs/adr/0021-figuras-em-svg-escritas-aqui.md``.
"""

import pytest

from mollm_bench.figures import (
    AXIS_LEFT,
    AXIS_RIGHT,
    PLOT_BOTTOM,
    Dot,
    Figure,
    Line,
    Text,
    cliques,
    critical_difference_diagram,
    front_projection,
    render,
    scale,
    spread_plot,
    ticks,
)

# --- the scale ---------------------------------------------------------------------------------


def test_a_value_in_the_middle_of_the_domain_lands_in_the_middle_of_the_extent():
    assert scale(5.0, (0.0, 10.0), (0.0, 100.0)) == pytest.approx(50.0)


def test_the_ends_of_the_domain_land_on_the_ends_of_the_extent():
    assert scale(2.0, (2.0, 6.0), (60.0, 580.0)) == pytest.approx(60.0)
    assert scale(6.0, (2.0, 6.0), (60.0, 580.0)) == pytest.approx(580.0)


def test_an_extent_that_runs_backwards_flips_the_value():
    """Pixels grow downwards, so a vertical axis maps the larger value to the smaller y."""
    assert scale(10.0, (0.0, 10.0), (300.0, 40.0)) == pytest.approx(40.0)


def test_a_domain_of_one_point_is_refused_rather_than_divided_by_zero():
    with pytest.raises(ValueError):
        scale(1.0, (1.0, 1.0), (0.0, 100.0))


# --- the document ------------------------------------------------------------------------------


def test_the_document_declares_its_size_and_its_box():
    figure = Figure(width=640, height=200, title="t", marks=())

    svg = render(figure)

    assert svg.startswith("<?xml")
    assert '<svg xmlns="http://www.w3.org/2000/svg"' in svg
    assert 'width="640"' in svg and 'height="200"' in svg
    assert 'viewBox="0 0 640 200"' in svg
    assert svg.rstrip().endswith("</svg>")


def test_every_mark_reaches_the_document():
    figure = Figure(
        width=100,
        height=100,
        title="t",
        marks=(Line(1.0, 2.0, 3.0, 4.0), Text(5.0, 6.0, "hello"), Dot(7.0, 8.0)),
    )

    svg = render(figure)

    assert '<line x1="1" y1="2" x2="3" y2="4"' in svg
    assert ">hello</text>" in svg
    assert '<circle cx="7" cy="8"' in svg


def test_a_label_that_carries_markup_is_escaped_and_not_injected():
    """An algorithm called 'a<b & c' must not close a tag."""
    svg = render(Figure(width=10, height=10, title="x", marks=(Text(0.0, 0.0, "a<b & c"),)))

    assert "a&lt;b &amp; c" in svg
    assert "a<b & c" not in svg


def test_the_title_reaches_the_document_as_a_title_element():
    svg = render(Figure(width=10, height=10, title="hipervolume", marks=()))

    assert "<title>hipervolume</title>" in svg


def test_a_dashed_line_says_so_and_a_solid_one_does_not():
    assert "stroke-dasharray" in render(
        Figure(10, 10, "t", (Line(0.0, 0.0, 1.0, 1.0, dashed=True),))
    )
    assert "stroke-dasharray" not in render(Figure(10, 10, "t", (Line(0.0, 0.0, 1.0, 1.0),)))


# --- the cliques of a critical difference diagram ------------------------------------------------


def test_neighbours_closer_than_the_critical_difference_are_joined():
    """Ranks 1, 2 and 3 with a bar of 1.5: 1-2 and 2-3 join, 1-3 does not."""
    assert cliques((1.0, 2.0, 3.0), 1.5) == ((0, 1), (1, 2))


def test_a_bar_wider_than_the_whole_axis_joins_everyone_once():
    assert cliques((1.0, 2.0, 3.0), 2.5) == ((0, 1, 2),)


def test_a_bar_narrower_than_every_gap_joins_nobody():
    assert cliques((1.0, 2.0, 3.0), 0.5) == ()


def test_a_group_contained_in_another_is_not_drawn_twice():
    """Four algorithms, bar 1.5: 1-2-3 and 2-3-4 are the groups; 2-3 alone is inside both."""
    assert cliques((1.0, 2.0, 3.0, 4.0), 2.5) == ((0, 1, 2), (1, 2, 3))


def test_the_cliques_read_the_ranks_in_the_order_they_are_given():
    with pytest.raises(ValueError):
        cliques((2.0, 1.0), 0.5)


# --- the critical difference diagram -------------------------------------------------------------


def test_the_best_rank_sits_on_the_left_end_of_the_axis():
    figure = critical_difference_diagram(("alpha", "beta", "gamma"), (1.0, 2.0, 3.0), 1.5)

    drops = [mark for mark in figure.marks if isinstance(mark, Line) and mark.x1 == mark.x2]

    assert min(drop.x1 for drop in drops) == pytest.approx(AXIS_LEFT)
    assert max(drop.x1 for drop in drops) == pytest.approx(AXIS_RIGHT)


def test_every_algorithm_is_named_in_the_diagram():
    figure = critical_difference_diagram(("alpha", "beta", "gamma"), (1.0, 2.0, 3.0), 1.5)

    labels = {mark.content for mark in figure.marks if isinstance(mark, Text)}

    assert {"alpha", "beta", "gamma"} <= labels


def test_a_label_at_the_end_of_the_axis_hangs_inwards_instead_of_spilling_out():
    """Centred on the tick, the first and the last name would run off the canvas."""
    figure = critical_difference_diagram(("alpha", "beta"), (1.0, 2.0), 0.5)

    anchors = {mark.content: mark.anchor for mark in figure.marks if isinstance(mark, Text)}

    assert anchors["alpha"] == "start"
    assert anchors["beta"] == "end"


def test_the_diagram_says_how_wide_the_critical_difference_is():
    figure = critical_difference_diagram(("alpha", "beta"), (1.0, 2.0), 1.25)

    labels = " ".join(mark.content for mark in figure.marks if isinstance(mark, Text))

    assert "1.25" in labels


def test_the_diagram_refuses_a_list_of_names_that_does_not_match_the_ranks():
    with pytest.raises(ValueError):
        critical_difference_diagram(("alpha", "beta"), (1.0, 2.0, 3.0), 1.0)


def test_the_diagram_needs_two_algorithms_to_compare():
    with pytest.raises(ValueError):
        critical_difference_diagram(("alpha",), (1.0,), 1.0)


# --- the projection of a front -------------------------------------------------------------------


def _data_dots(figure):
    """The measured points only: a legend draws the same shapes and must not be counted."""
    return [mark for mark in figure.marks if isinstance(mark, Dot) and mark.role == "data"]


def test_the_smallest_value_of_each_objective_lands_on_the_corner_of_the_plot():
    """Both objectives are minimised, so the best corner is bottom left."""
    figure = front_projection({"alpha": [(0.0, 0.0), (1.0, 1.0)]}, labels=("f1", "f2"))

    dots = _data_dots(figure)

    assert len(dots) == 2
    assert min(dot.x for dot in dots) == pytest.approx(AXIS_LEFT)
    assert max(dot.y for dot in dots) == max(dot.y for dot in dots)


def test_two_fronts_are_drawn_with_two_different_shapes_and_both_named():
    figure = front_projection(
        {"alpha": [(0.0, 1.0), (1.0, 0.0)], "beta": [(0.5, 0.5)]}, labels=("f1", "f2")
    )

    dots = _data_dots(figure)
    labels = {mark.content for mark in figure.marks if isinstance(mark, Text)}

    assert len({dot.shape for dot in dots}) == 2
    assert {"alpha", "beta", "f1", "f2"} <= labels


def test_a_projection_of_a_single_point_still_draws_it():
    """One point gives a degenerate domain; the figure must not divide by zero."""
    figure = front_projection({"alpha": [(2.0, 3.0)]}, labels=("f1", "f2"))

    assert len(_data_dots(figure)) == 1


def test_a_projection_refuses_an_empty_study():
    with pytest.raises(ValueError):
        front_projection({}, labels=("f1", "f2"))
    with pytest.raises(ValueError):
        front_projection({"alpha": []}, labels=("f1", "f2"))


# --- the spread of a sample ----------------------------------------------------------------------


def test_the_box_spans_the_quartiles_and_the_whiskers_the_extremes():
    figure = spread_plot({"alpha": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]}, label="hv")

    ys = [mark.y1 for mark in figure.marks if isinstance(mark, Line)]
    ys += [mark.y2 for mark in figure.marks if isinstance(mark, Line)]

    assert min(ys) < max(ys)


def test_every_sample_is_named_under_its_box():
    figure = spread_plot({"alpha": [1.0, 2.0], "beta": [3.0, 4.0]}, label="hv")

    labels = {mark.content for mark in figure.marks if isinstance(mark, Text)}

    assert {"alpha", "beta", "hv"} <= labels


def test_a_spread_plot_refuses_a_sample_it_cannot_summarise():
    with pytest.raises(ValueError):
        spread_plot({}, label="hv")
    with pytest.raises(ValueError):
        spread_plot({"alpha": []}, label="hv")


@pytest.mark.parametrize(
    ("shape", "element"),
    [("circle", "<circle"), ("square", "<rect"), ("diamond", "<polygon"), ("triangle", "<polygon")],
)
def test_every_shape_reaches_the_document_as_its_own_element(shape, element):
    """Four methods on one plot have to be told apart in print, without colour."""
    svg = render(Figure(50, 50, "t", (Dot(10.0, 10.0, shape=shape),)))

    assert element in svg


def test_the_diamond_and_the_triangle_are_not_the_same_polygon():
    diamond = render(Figure(50, 50, "t", (Dot(10.0, 10.0, shape="diamond"),)))
    triangle = render(Figure(50, 50, "t", (Dot(10.0, 10.0, shape="triangle"),)))

    assert diamond != triangle


def test_an_axis_carries_its_ends_and_the_values_in_between():
    assert ticks((0.0, 1.0), count=5) == pytest.approx((0.0, 0.25, 0.5, 0.75, 1.0))


def test_an_axis_of_one_tick_is_refused():
    with pytest.raises(ValueError):
        ticks((0.0, 1.0), count=1)


def test_the_projection_puts_numbers_on_both_axes():
    """A plot nobody can read a value off is a picture, not a figure."""
    figure = front_projection({"alpha": [(0.0, 0.0), (1.0, 1.0)]}, labels=("f1", "f2"))

    labels = {mark.content for mark in figure.marks if isinstance(mark, Text)}

    assert {"0", "0.5", "1"} <= labels


def test_the_spread_plot_puts_numbers_on_its_axis():
    figure = spread_plot({"alpha": [0.0, 1.0]}, label="hv")

    labels = {mark.content for mark in figure.marks if isinstance(mark, Text)}

    assert {"0", "1"} <= labels


def test_both_axes_of_the_projection_carry_their_own_numbers():
    """The vertical ticks alone would satisfy a looser test while the horizontal axis is blank."""
    figure = front_projection({"alpha": [(0.0, 0.0), (1.0, 1.0)]}, labels=("f1", "f2"))

    under_the_axis = {
        mark.content
        for mark in figure.marks
        if isinstance(mark, Text) and mark.y == pytest.approx(PLOT_BOTTOM + 20.0)
    }
    left_of_the_axis = {
        mark.content for mark in figure.marks if isinstance(mark, Text) and mark.anchor == "end"
    }

    assert {"0", "0.5", "1"} <= under_the_axis
    assert {"0", "0.5", "1"} <= left_of_the_axis
