"""The figures of the study, drawn as SVG by this module and by nothing else.

The protocol promises that every figure and every table of the paper comes out of a versioned
script, with no number typed by hand. A figure is therefore built here as a list of marks in
figure coordinates and only then written out, which is what lets a test assert where a value
landed instead of what the drawing looks like.

SVG is text. Two versions of a figure differ by a diff a reviewer can read, which a PNG never
does. The reasoning is in ``docs/adr/0021-figuras-em-svg-escritas-aqui.md``.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from mollm_bench.analysis import dispersion

WIDTH = 640
"""Width of every figure, in figure units. A single column of a two-column paper, scaled."""

AXIS_LEFT = 80.0
AXIS_RIGHT = 600.0
"""Where a horizontal axis starts and ends. The margin on the left holds the vertical labels."""

PLOT_TOP = 60.0
PLOT_BOTTOM = 420.0
"""Where a vertical axis ends and starts. Pixels grow downwards; the plot does not."""

SHAPES = ("circle", "square", "diamond", "triangle")
"""The marks a reader can tell apart on paper, in print, and without colour."""


@dataclass(frozen=True)
class Line:
    """A straight segment. ``dashed`` is for a guide, never for data."""

    x1: float
    y1: float
    x2: float
    y2: float
    width: float = 1.0
    dashed: bool = False


@dataclass(frozen=True)
class Text:
    """A label. Its content is escaped on the way out, whatever it holds."""

    x: float
    y: float
    content: str
    anchor: str = "middle"
    size: float = 12.0


@dataclass(frozen=True)
class Dot:
    """One point, drawn as one of :data:`SHAPES`.

    ``role`` separates a measurement from the same shape repeated in a legend. Without it, a count
    of the points on a plot would include the key, and no test could tell them apart.
    """

    x: float
    y: float
    shape: str = "circle"
    radius: float = 3.0
    role: str = "data"


Mark = Line | Text | Dot


@dataclass(frozen=True)
class Figure:
    """A finished drawing: its size, its title, and the marks that make it up."""

    width: int
    height: int
    title: str
    marks: tuple[Mark, ...]


def scale(value: float, domain: tuple[float, float], extent: tuple[float, float]) -> float:
    """Map ``value`` from the data's range onto the figure's.

    The extent may run backwards, and for a vertical axis it does: a larger value has to land on a
    smaller y, because pixels grow downwards and plots do not.
    """
    low, high = domain
    if low == high:
        raise ValueError(f"a domain needs two different ends, got {domain!r}")
    start, stop = extent
    return start + (value - low) / (high - low) * (stop - start)


def _number(value: float) -> str:
    rounded = round(float(value), 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:g}"


def render(figure: Figure) -> str:
    """Write the figure out as a standalone SVG document."""
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{figure.width}" '
        f'height="{figure.height}" viewBox="0 0 {figure.width} {figure.height}">',
        f"<title>{html.escape(figure.title)}</title>",
        f'<rect width="{figure.width}" height="{figure.height}" fill="#ffffff"/>',
    ]
    parts.extend(_mark(mark) for mark in figure.marks)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _mark(mark: Mark) -> str:
    if isinstance(mark, Line):
        dash = ' stroke-dasharray="4 3"' if mark.dashed else ""
        return (
            f'<line x1="{_number(mark.x1)}" y1="{_number(mark.y1)}" '
            f'x2="{_number(mark.x2)}" y2="{_number(mark.y2)}" '
            f'stroke="#222222" stroke-width="{_number(mark.width)}"{dash}/>'
        )
    if isinstance(mark, Text):
        return (
            f'<text x="{_number(mark.x)}" y="{_number(mark.y)}" '
            f'text-anchor="{mark.anchor}" font-family="serif" '
            f'font-size="{_number(mark.size)}" fill="#222222">'
            f"{html.escape(mark.content)}</text>"
        )
    return _dot(mark)


def _dot(mark: Dot) -> str:
    x, y, r = mark.x, mark.y, mark.radius
    if mark.shape == "square":
        return (
            f'<rect x="{_number(x - r)}" y="{_number(y - r)}" '
            f'width="{_number(2 * r)}" height="{_number(2 * r)}" '
            'fill="none" stroke="#222222"/>'
        )
    if mark.shape == "diamond":
        points = f"{_number(x)},{_number(y - r)} {_number(x + r)},{_number(y)} " + (
            f"{_number(x)},{_number(y + r)} {_number(x - r)},{_number(y)}"
        )
        return f'<polygon points="{points}" fill="none" stroke="#222222"/>'
    if mark.shape == "triangle":
        points = (
            f"{_number(x)},{_number(y - r)} {_number(x + r)},{_number(y + r)} "
            f"{_number(x - r)},{_number(y + r)}"
        )
        return f'<polygon points="{points}" fill="none" stroke="#222222"/>'
    return f'<circle cx="{_number(x)}" cy="{_number(y)}" r="{_number(r)}" fill="#222222"/>'


def cliques(mean_ranks: Sequence[float], critical_difference: float) -> tuple[tuple[int, ...], ...]:
    """The groups a critical difference diagram joins with a bar.

    A group is a run of algorithms whose mean ranks all sit within the critical difference of each
    other, as wide as it can be, and a group contained in another is not drawn: the bar would say
    nothing the wider one does not already say.

    The ranks must arrive sorted, best first. Sorting them here would silently renumber the
    algorithms and draw bars over the wrong names.
    """
    ranks = [float(rank) for rank in mean_ranks]
    if any(later < earlier for earlier, later in zip(ranks, ranks[1:], strict=False)):
        raise ValueError("the mean ranks must arrive sorted, best first")

    found: list[tuple[int, ...]] = []
    for start in range(len(ranks)):
        stop = start
        while stop + 1 < len(ranks) and ranks[stop + 1] - ranks[start] <= critical_difference:
            stop += 1
        if stop > start:
            found.append(tuple(range(start, stop + 1)))
    return tuple(
        group
        for group in found
        if not any(other != group and set(group) <= set(other) for other in found)
    )


def _anchor(x: float) -> str:
    """Keep a label inside the canvas: at the ends it hangs from the tick, not around it."""
    if x <= AXIS_LEFT + 40.0:
        return "start"
    if x >= AXIS_RIGHT - 40.0:
        return "end"
    return "middle"


def critical_difference_diagram(
    algorithms: Sequence[str], mean_ranks: Sequence[float], critical_difference: float
) -> Figure:
    """The Nemenyi diagram: mean ranks on an axis, with what cannot be told apart joined.

    Best on the left. The axis spans one to the number of algorithms, not the ranks observed, so
    two diagrams of the same study stay comparable.
    """
    if len(algorithms) != len(mean_ranks):
        raise ValueError(
            f"{len(algorithms)} algorithms against {len(mean_ranks)} ranks; they must match"
        )
    if len(algorithms) < 2:
        raise ValueError("a diagram compares at least two algorithms")

    count = len(algorithms)
    domain = (1.0, float(count))
    extent = (AXIS_LEFT, AXIS_RIGHT)
    axis_y = 90.0
    marks: list[Mark] = [Line(AXIS_LEFT, axis_y, AXIS_RIGHT, axis_y, width=1.5)]

    for position in range(1, count + 1):
        x = scale(float(position), domain, extent)
        marks.append(Line(x, axis_y - 6.0, x, axis_y))
        marks.append(Text(x, axis_y - 12.0, str(position), size=11.0))

    for index, (name, rank) in enumerate(zip(algorithms, mean_ranks, strict=True)):
        x = scale(float(rank), domain, extent)
        drop = axis_y + 24.0 + index * 18.0
        marks.append(Line(x, axis_y, x, drop))
        marks.append(Text(x, drop + 14.0, name, anchor=_anchor(x), size=12.0))

    bar_y = axis_y + 24.0 + count * 18.0 + 24.0
    for offset, group in enumerate(cliques(mean_ranks, critical_difference)):
        y = bar_y + offset * 10.0
        left = scale(float(mean_ranks[group[0]]), domain, extent)
        right = scale(float(mean_ranks[group[-1]]), domain, extent)
        marks.append(Line(left, y, right, y, width=4.0))

    legend_y = bar_y + max(1, len(cliques(mean_ranks, critical_difference))) * 10.0 + 24.0
    width_in_units = scale(1.0 + critical_difference, domain, extent) - AXIS_LEFT
    marks.append(Line(AXIS_LEFT, legend_y, AXIS_LEFT + width_in_units, legend_y, width=2.0))
    marks.append(
        Text(
            AXIS_LEFT,
            legend_y + 16.0,
            f"CD = {critical_difference:.2f}",
            anchor="start",
            size=11.0,
        )
    )
    return Figure(
        width=WIDTH,
        height=int(legend_y + 34.0),
        title="Diagrama de diferenca critica",
        marks=tuple(marks),
    )


def _tick_label(value: float) -> str:
    """A number a reader can read, not the full float: three significant digits."""
    return f"{value:.3g}"


def ticks(domain: tuple[float, float], count: int = 5) -> tuple[float, ...]:
    """``count`` values spread evenly across the domain, ends included.

    An axis without numbers is a picture, not a figure: nobody can read a value off it, and the
    protocol asks for figures a reviewer can check against the tables.
    """
    if count < 2:
        raise ValueError(f"an axis needs at least its two ends, got {count!r}")
    low, high = domain
    step = (high - low) / (count - 1)
    return tuple(low + step * index for index in range(count))


def _padded(values: Sequence[float]) -> tuple[float, float]:
    """A domain that is never a single point, so a degenerate front still draws."""
    low, high = min(values), max(values)
    if low == high:
        return (low - 0.5, high + 0.5)
    return (low, high)


def front_projection(
    fronts: Mapping[str, Sequence[Sequence[float]]],
    labels: tuple[str, str],
    axes: tuple[int, int] = (0, 1),
) -> Figure:
    """Two objectives of every front, on one plot, one shape per method.

    Both objectives are minimised, so the good corner is the bottom left. The projection hides the
    other objectives, and the paper has to say so wherever it shows one.
    """
    if not fronts:
        raise ValueError("a projection needs at least one front")
    points = [(point[axes[0]], point[axes[1]]) for front in fronts.values() for point in front]
    if not points:
        raise ValueError("every front is empty; there is nothing to project")

    horizontal = _padded([point[0] for point in points])
    vertical = _padded([point[1] for point in points])
    marks: list[Mark] = [
        Line(AXIS_LEFT, PLOT_BOTTOM, AXIS_RIGHT, PLOT_BOTTOM),
        Line(AXIS_LEFT, PLOT_TOP, AXIS_LEFT, PLOT_BOTTOM),
        Text((AXIS_LEFT + AXIS_RIGHT) / 2, PLOT_BOTTOM + 40.0, labels[0]),
        Text(AXIS_LEFT - 60.0, PLOT_TOP - 20.0, labels[1], anchor="start"),
    ]
    for value in ticks(horizontal):
        x = scale(value, horizontal, (AXIS_LEFT, AXIS_RIGHT))
        marks.append(Line(x, PLOT_BOTTOM, x, PLOT_BOTTOM + 5.0))
        marks.append(Text(x, PLOT_BOTTOM + 20.0, _tick_label(value), size=10.0))
    for value in ticks(vertical):
        y = scale(value, vertical, (PLOT_BOTTOM, PLOT_TOP))
        marks.append(Line(AXIS_LEFT - 5.0, y, AXIS_LEFT, y))
        marks.append(Text(AXIS_LEFT - 9.0, y + 4.0, _tick_label(value), anchor="end", size=10.0))

    for index, (name, front) in enumerate(sorted(fronts.items())):
        shape = SHAPES[index % len(SHAPES)]
        for point in front:
            marks.append(
                Dot(
                    scale(point[axes[0]], horizontal, (AXIS_LEFT, AXIS_RIGHT)),
                    scale(point[axes[1]], vertical, (PLOT_BOTTOM, PLOT_TOP)),
                    shape=shape,
                )
            )
        legend_y = PLOT_TOP + index * 18.0
        marks.append(Dot(AXIS_RIGHT - 110.0, legend_y, shape=shape, role="legend"))
        marks.append(Text(AXIS_RIGHT - 100.0, legend_y + 4.0, name, anchor="start", size=11.0))

    return Figure(width=WIDTH, height=480, title="Frentes projetadas", marks=tuple(marks))


def spread_plot(samples: Mapping[str, Sequence[float]], label: str) -> Figure:
    """One box per method: the quartiles, the median, and the extremes as whiskers.

    The whiskers reach the smallest and the largest value, with no outlier rule. A rule that hides
    a run behind a dot would hide exactly the run a reviewer wants to see.
    """
    if not samples:
        raise ValueError("a spread plot needs at least one sample")
    summaries = {name: dispersion(values) for name, values in sorted(samples.items())}

    everything = [value for values in samples.values() for value in values]
    domain = _padded(everything)
    extent = (PLOT_BOTTOM, PLOT_TOP)
    marks: list[Mark] = [
        Line(AXIS_LEFT, PLOT_TOP, AXIS_LEFT, PLOT_BOTTOM),
        Text(AXIS_LEFT - 60.0, PLOT_TOP - 20.0, label, anchor="start"),
    ]
    for value in ticks(domain):
        y = scale(value, domain, extent)
        marks.append(Line(AXIS_LEFT - 5.0, y, AXIS_LEFT, y))
        marks.append(Text(AXIS_LEFT - 9.0, y + 4.0, _tick_label(value), anchor="end", size=10.0))

    step = (AXIS_RIGHT - AXIS_LEFT) / (len(summaries) + 1)
    half = min(step / 3.0, 40.0)
    for index, (name, spread) in enumerate(summaries.items()):
        x = AXIS_LEFT + step * (index + 1)
        low = scale(spread.minimum, domain, extent)
        high = scale(spread.maximum, domain, extent)
        bottom = scale(spread.lower_quartile, domain, extent)
        top = scale(spread.upper_quartile, domain, extent)
        middle = scale(spread.median, domain, extent)

        marks.append(Line(x, low, x, high))
        marks.append(Line(x - half / 2, low, x + half / 2, low))
        marks.append(Line(x - half / 2, high, x + half / 2, high))
        marks.append(Line(x - half, bottom, x + half, bottom))
        marks.append(Line(x - half, top, x + half, top))
        marks.append(Line(x - half, bottom, x - half, top))
        marks.append(Line(x + half, bottom, x + half, top))
        marks.append(Line(x - half, middle, x + half, middle, width=2.0))
        marks.append(Text(x, PLOT_BOTTOM + 20.0, name, size=11.0))

    return Figure(width=WIDTH, height=480, title=f"Dispersao de {label}", marks=tuple(marks))
