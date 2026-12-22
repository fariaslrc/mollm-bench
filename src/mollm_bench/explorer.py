"""The interactive explorer: one page that replays what Python already decided.

Somebody who reads the paper has a ceiling of their own. The published scenarios fix three, and a
static figure shows one of them; neither answers "and with *my* latency budget?". This module
answers it, and does so without a second implementation of the two rules the whole suite rests on.

Every combination of ceilings is computed here, with the same feasibility test as
:class:`mollm_bench.problem.Scenario` and the same dominance as :mod:`mollm_bench.metrics`, and
the result is embedded in the page. The browser looks a state up by the position of three controls
and changes a class per mark. It computes nothing, so there is nothing in it the gate cannot see.

The reasoning is in ``docs/adr/0023-explorador-com-estado-pre-computado.md``.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mollm_bench.figures import AXIS_LEFT, AXIS_RIGHT, PLOT_BOTTOM, PLOT_TOP, scale, ticks
from mollm_bench.metrics import dominates
from mollm_bench.problem import Scenario, TabularProblem, mean_measurement
from mollm_bench.release import load_release, read_manifest, space_of
from mollm_bench.scenarios import scenario
from mollm_bench.space import InactiveValue

MAX_STATES = 512
"""How many ceiling combinations one page may carry.

Three ladders of ``k`` rungs are ``k³`` states, and each state costs one character per
configuration. The ceiling is here so that a wide ladder is a refusal and not a surprise.
"""

OBJECTIVE_LABELS = ("Erro", "Custo por mil (USD)", "Latência p95 (s)", "Instabilidade")
"""The four objectives, in the order fixed by ``docs/problema.md``."""

CONSTRAINT_FIELDS = (
    ("latency_p95", "Teto de latência p95 (s)"),
    ("failure_rate", "Teto de taxa de falha"),
    ("cost_per_1k", "Teto de custo por mil (USD)"),
)
"""The three movable ceilings, in the order of ``g1``, ``g2``, ``g3``."""

WIDTH = 640
HEIGHT = 480


class TooManyStates(ValueError):
    """Raised when the ladders would produce a page nobody can open.

    Refusing is the point: the alternative is a file of hundreds of megabytes that looks like it
    worked until somebody tries to open it.
    """


@dataclass(frozen=True)
class Ladder:
    """One constraint's declared rungs, ascending.

    ``published`` is the ceiling the scenario of the release fixes, or ``None`` when that scenario
    leaves the limit open. It is carried so the page can say where the published study sits.
    """

    name: str
    label: str
    steps: tuple[float, ...]
    published: float | None = None


@dataclass(frozen=True)
class Point:
    """One measured configuration, read at its reference mean."""

    index: int
    config: Mapping[str, Any]
    objectives: tuple[float, float, float, float]
    latency_p95: float
    failure_rate: float
    cost_per_1k: float
    repetitions: int


@dataclass(frozen=True)
class State:
    """What one combination of ceilings does to the measured set."""

    ceilings: tuple[int, int, int]
    feasible: tuple[int, ...]
    front: tuple[int, ...]


@dataclass(frozen=True)
class Explorer:
    """Everything the page needs, decided here."""

    title: str
    points: tuple[Point, ...]
    ladders: tuple[Ladder, Ladder, Ladder]
    states: Mapping[tuple[int, int, int], State]
    positions: tuple[tuple[float, float], ...]
    axes: tuple[int, int]

    def classes(self, state: State) -> str:
        """One character per point: ``f`` on the front, ``v`` admitted, ``x`` excluded.

        This is the whole protocol between Python and the browser. Keeping it to one character
        per point is what lets every state travel inside the page.
        """
        front = set(state.front)
        admitted = set(state.feasible)
        return "".join(
            "f" if point.index in front else "v" if point.index in admitted else "x"
            for point in self.points
        )

    def state_order(self) -> tuple[State, ...]:
        """The states in the order the page indexes them: latency outermost, cost innermost."""
        sizes = self.sizes
        return tuple(
            self.states[(first, second, third)]
            for first in range(sizes[0])
            for second in range(sizes[1])
            for third in range(sizes[2])
        )

    @property
    def sizes(self) -> tuple[int, int, int]:
        return tuple(len(rung.steps) for rung in self.ladders)  # type: ignore[return-value]


def ladder(
    name: str,
    label: str,
    values: Sequence[float],
    steps: int = 4,
    published: float | None = None,
) -> Ladder:
    """The declared rungs for one constraint, drawn from the values that were measured.

    A rung is a measured value, so every rung admits a different set: a ceiling between two
    measurements excludes exactly who the lower one excludes, and a control whose movement changes
    nothing is the decorative limit ``mollm_bench.scenarios`` already refuses in a scenario.
    """
    sample = [float(value) for value in values]
    if not sample:
        raise ValueError(f"a ladder over {name} needs at least one measured value")
    if steps < 2:
        raise ValueError(f"a control needs at least two steps to move, got {steps}")

    unique = sorted(set(sample))
    if len(unique) <= steps:
        chosen = unique
    else:
        # More unique values than steps, so these indices are strictly increasing and the
        # rungs cannot repeat. Spacing is on the index, not on the value: the rungs are
        # measurements, and a ceiling between two measurements excludes exactly who the lower
        # one excludes.
        last = len(unique) - 1
        chosen = [unique[int(position * last / (steps - 1) + 0.5)] for position in range(steps)]
    return Ladder(name=name, label=label, steps=tuple(chosen), published=published)


def front_indices(points: Sequence[Point], admitted: Sequence[int]) -> tuple[int, ...]:
    """The nondominated subset of ``admitted``, by index, over the four objectives.

    Indices rather than points, and duplicates kept: two configurations that measured the same are
    two real answers, and collapsing them would hide one behind the other on the page.
    """
    chosen = tuple(admitted)
    return tuple(
        index
        for index in chosen
        if not any(
            dominates(points[other].objectives, points[index].objectives)
            for other in chosen
            if other != index
        )
    )


def explorer_for(
    problem: TabularProblem,
    *,
    title: str,
    steps: int = 4,
    axes: tuple[int, int] = (0, 1),
    max_states: int = MAX_STATES,
) -> Explorer:
    """Build the explorer of a measured problem: the points, the ladders and every state."""
    points = _points_of(problem)
    limits = problem.scenario
    published = (limits.max_latency_p95, limits.max_failure_rate, limits.max_cost_per_1k)
    ladders = tuple(
        ladder(
            name,
            label,
            [getattr(point, name) for point in points],
            steps=steps,
            published=limit,
        )
        for (name, label), limit in zip(CONSTRAINT_FIELDS, published, strict=True)
    )

    total = 1
    for rung in ladders:
        total *= len(rung.steps)
    if total > max_states:
        raise TooManyStates(
            f"{total} estados passam do teto de {max_states}; reduza --steps ou levante o teto"
        )

    states: dict[tuple[int, int, int], State] = {}
    for first, latency in enumerate(ladders[0].steps):
        for second, failure in enumerate(ladders[1].steps):
            for third, cost in enumerate(ladders[2].steps):
                admitted = tuple(
                    point.index
                    for point in points
                    if point.latency_p95 <= latency
                    and point.failure_rate <= failure
                    and point.cost_per_1k <= cost
                )
                states[(first, second, third)] = State(
                    ceilings=(first, second, third),
                    feasible=admitted,
                    front=front_indices(points, admitted),
                )

    return Explorer(
        title=title,
        points=points,
        ladders=ladders,  # type: ignore[arg-type]
        states=states,
        positions=_positions(points, axes),
        axes=axes,
    )


def _points_of(problem: TabularProblem) -> tuple[Point, ...]:
    points = []
    for index, config in enumerate(problem.catalogue()):
        repetitions = problem.repetitions(config)
        mean = mean_measurement(repetitions)
        points.append(
            Point(
                index=index,
                config=dict(config),
                objectives=mean.objectives,
                latency_p95=mean.latency_p95,
                failure_rate=mean.failure_rate,
                cost_per_1k=mean.cost_per_1k,
                repetitions=len(repetitions),
            )
        )
    return tuple(points)


def _domain(values: Sequence[float]) -> tuple[float, float]:
    """A drawable domain, widened so that no mark sits on the axis itself."""
    low, high = min(values), max(values)
    if low == high:
        pad = abs(low) * 0.1 or 0.5
        return (low - pad, high + pad)
    span = high - low
    return (low - span * 0.05, high + span * 0.05)


def _positions(points: Sequence[Point], axes: tuple[int, int]) -> tuple[tuple[float, float], ...]:
    """Where each mark sits, computed once for every state.

    The ceilings change which class a mark carries, never where it is. A point that moved when a
    control moved would read as a different measurement.
    """
    horizontal = _domain([point.objectives[axes[0]] for point in points])
    vertical = _domain([point.objectives[axes[1]] for point in points])
    return tuple(
        (
            scale(point.objectives[axes[0]], horizontal, (AXIS_LEFT, AXIS_RIGHT)),
            scale(point.objectives[axes[1]], vertical, (PLOT_BOTTOM, PLOT_TOP)),
        )
        for point in points
    )


def _number(value: float) -> str:
    """A coordinate, trimmed. Precision matters here: it decides where a mark lands."""
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def _label(value: float) -> str:
    """A number a person reads, by the rule ADR 0021 already fixed: three significant digits.

    Without it an axis shows ``0.3494`` and a control shows ``3.4000000000000004``, which is what
    binary addition really produced and not what anybody wants to read off a page.
    """
    return f"{float(value):.3g}"


def _drawing(explorer: Explorer) -> str:
    """The scatter, with one identified mark per configuration and numbers on both axes.

    No ``xmlns``: the SVG is inline in HTML, and the attribute would put a URL in a page whose
    whole promise is that it asks the network for nothing.
    """
    parts = [f'<svg id="plot" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">']
    parts.append(f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#fff"/>')
    parts.append(
        f'<line x1="{AXIS_LEFT}" y1="{PLOT_BOTTOM}" x2="{AXIS_RIGHT}" y2="{PLOT_BOTTOM}" '
        'class="axis"/>'
    )
    parts.append(
        f'<line x1="{AXIS_LEFT}" y1="{PLOT_TOP}" x2="{AXIS_LEFT}" y2="{PLOT_BOTTOM}" class="axis"/>'
    )

    horizontal = _domain([point.objectives[explorer.axes[0]] for point in explorer.points])
    vertical = _domain([point.objectives[explorer.axes[1]] for point in explorer.points])
    for value in ticks(horizontal):
        x = scale(value, horizontal, (AXIS_LEFT, AXIS_RIGHT))
        parts.append(f'<text x="{_number(x)}" y="440" class="tick">{_label(value)}</text>')
    for value in ticks(vertical):
        y = scale(value, vertical, (PLOT_BOTTOM, PLOT_TOP))
        parts.append(f'<text x="72" y="{_number(y + 4)}" class="tick end">{_label(value)}</text>')

    parts.append(
        f'<text x="{(AXIS_LEFT + AXIS_RIGHT) / 2}" y="468" class="label">'
        f"{html.escape(OBJECTIVE_LABELS[explorer.axes[0]])}</text>"
    )
    parts.append(
        f'<text x="{AXIS_LEFT}" y="40" class="label start">'
        f"{html.escape(OBJECTIVE_LABELS[explorer.axes[1]])}</text>"
    )

    for point, (x, y) in zip(explorer.points, explorer.positions, strict=True):
        parts.append(
            f'<circle id="p{point.index}" cx="{_number(x)}" cy="{_number(y)}" r="5" '
            f'class="mark f" tabindex="0"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _payload(value: Any) -> str:
    """JSON safe to embed in a page: no ``<`` survives, so no payload can close a tag."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True).replace("<", "\\u003c")


def _controls(explorer: Explorer) -> str:
    rows = []
    for position, rung in enumerate(explorer.ladders):
        published = ""
        if rung.published is not None:
            published = (
                f'<span class="published">cenário publicado: {_label(rung.published)}</span>'
            )
        rows.append(
            f'<div class="control"><label for="c{position}">{html.escape(rung.label)}</label>'
            f'<input type="range" id="c{position}" min="0" max="{len(rung.steps) - 1}" step="1" '
            f'value="{len(rung.steps) - 1}">'
            f'<output id="v{position}"></output>{published}</div>'
        )
    return "".join(rows)


STYLE = """
/* The page fixes its own colours on purpose. Following the reader's theme would invert the
   drawing: a front in near-black disappears on a dark background and the dominated marks, drawn
   hollow, become the brightest thing on the page. It also prints as it shows. */
html { background: #fff; }
body { background: #fff; color: #222; max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
  font-family: system-ui, sans-serif; line-height: 1.5; }
h1 { font-size: 1.4rem; }
.lead, .note, .published { color: #555; }
.note { font-size: .9rem; border-top: 1px solid #ccc; padding-top: .8rem; margin-top: 2rem; }
.control { display: grid; grid-template-columns: 15rem 11rem 4.5rem auto; align-items: center;
  gap: .8rem; margin: .4rem 0; }
.control output { font-variant-numeric: tabular-nums; text-align: right; }
.published { font-size: .85rem; }
svg { width: 100%; height: auto; border: 1px solid #ddd; background: #fff; }
.axis { stroke: #333; stroke-width: 1; }
.tick, .label { font-family: system-ui, sans-serif; font-size: 12px; fill: #333;
  text-anchor: middle; }
.end { text-anchor: end; }
.start { text-anchor: start; }
.mark { cursor: pointer; }
.mark.f { fill: #111; stroke: #111; stroke-width: 1; }
.mark.v { fill: #fff; stroke: #111; stroke-width: 1.5; }
.mark.x { fill: #fff; stroke: #c8c8c8; stroke-width: 1; }
.mark:focus { outline: 2px solid #0a60c2; outline-offset: 2px; }
#summary { font-weight: 600; }
#detail { background: #f6f6f6; color: #222; padding: .8rem; border-radius: 4px;
  white-space: pre-wrap; font-family: ui-monospace, monospace; font-size: .85rem;
  min-height: 3rem; }
"""

SCRIPT = """
const points = JSON.parse(document.getElementById("points").textContent);
const states = JSON.parse(document.getElementById("states").textContent);
const meta = JSON.parse(document.getElementById("meta").textContent);
const sliders = [0, 1, 2].map((i) => document.getElementById("c" + i));
const outputs = [0, 1, 2].map((i) => document.getElementById("v" + i));
const marks = points.map((p) => document.getElementById("p" + p.index));
const summary = document.getElementById("summary");
const detail = document.getElementById("detail");
let chosen = null;

function current() {
  const at = sliders.map((s) => Number(s.value));
  return (at[0] * meta.sizes[1] + at[1]) * meta.sizes[2] + at[2];
}

function describe(point) {
  const lines = Object.keys(point.config).sort().map(
    (k) => "  " + k + ": " + String(point.config[k])
  );
  return [
    "configura\u00e7\u00e3o #" + point.index
      + " (" + point.repetitions + " repeti\u00e7\u00f5es)",
    lines.join("\\n"),
    "",
    meta.objectives.map((name, i) => "  " + name + ": " + point.objectives[i]).join("\\n"),
  ].join("\\n");
}

function paint() {
  const classes = states[current()];
  let front = 0;
  let admitted = 0;
  for (let i = 0; i < marks.length; i += 1) {
    marks[i].setAttribute("class", "mark " + classes[i]);
    if (classes[i] === "f") { front += 1; admitted += 1; }
    else if (classes[i] === "v") { admitted += 1; }
  }
  sliders.forEach((s, i) => { outputs[i].textContent = meta.labels[i][Number(s.value)]; });
  summary.textContent = admitted + " de " + points.length
    + " configura\u00e7\u00f5es vi\u00e1veis, " + front + " na frente";
  if (chosen !== null) { detail.textContent = describe(points[chosen]); }
}

marks.forEach((mark, index) => {
  const show = () => { chosen = index; detail.textContent = describe(points[index]); };
  mark.addEventListener("click", show);
  mark.addEventListener("focus", show);
});
sliders.forEach((slider) => slider.addEventListener("input", paint));
paint();
"""


def render(explorer: Explorer) -> str:
    """The whole page: markup, style, data and the lookup that joins them."""
    if not explorer.points:
        raise ValueError("an explorer with no measured configuration has nothing to show")
    title = html.escape(explorer.title)
    points = [
        {
            "index": point.index,
            "config": {name: _jsonable(value) for name, value in dict(point.config).items()},
            "objectives": list(point.objectives),
            "repetitions": point.repetitions,
        }
        for point in explorer.points
    ]
    states = [explorer.classes(state) for state in explorer.state_order()]
    meta = {
        "sizes": list(explorer.sizes),
        "steps": [list(rung.steps) for rung in explorer.ladders],
        "labels": [[_label(step) for step in rung.steps] for rung in explorer.ladders],
        "objectives": list(OBJECTIVE_LABELS),
    }

    return (
        "<!doctype html>\n"
        '<html lang="pt-br">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title}</title>\n<style>{STYLE}</style>\n</head>\n<body>\n"
        f"<h1>{title}</h1>\n"
        '<p class="lead">Mova os tetos e veja quem continua viável e quem forma a frente. '
        "Clique numa marca para ler a configuração por trás dela. Marca cheia está na frente, "
        "marca vazia é viável e dominada, marca apagada foi excluída por algum teto.</p>\n"
        f'<div class="controls">{_controls(explorer)}</div>\n'
        f"{_drawing(explorer)}\n"
        '<p id="summary"></p>\n<div id="detail">Clique numa marca para ler a configuração.</div>\n'
        '<p class="note">Os tetos desta página são os que ela pré-computou: cada degrau é um '
        "valor que foi medido, e o navegador não calcula nada, apenas mostra o estado que o "
        "Python já decidiu. Um teto fora da escada pede outra geração da página. As posições "
        "mostram dois dos quatro objetivos; a viabilidade e a dominância usam os quatro.</p>\n"
        f'<script type="application/json" id="points">{_payload(points)}</script>\n'
        f'<script type="application/json" id="states">{_payload(states)}</script>\n'
        f'<script type="application/json" id="meta">{_payload(meta)}</script>\n'
        f"<script>{SCRIPT}</script>\n</body>\n</html>\n"
    )


def _jsonable(value: Any) -> Any:
    """What the page shows for one parameter value.

    An inactive parameter is a fact about the configuration, not an internal token: ``top_k`` has
    no value when there is no retriever, and the page says so in the language it is written in.
    """
    if value is InactiveValue:
        return "inativo"
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def write_explorer(explorer: Explorer, path: Path) -> Path:
    """Write the page. One file, which is the whole point."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(explorer), encoding="utf-8")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m mollm_bench.explorer",
        description="Escreve o explorador interativo de um release, em um arquivo só.",
    )
    parser.add_argument("release", type=Path, help="diretório do release medido")
    parser.add_argument("--out", type=Path, required=True, help="arquivo HTML a escrever")
    parser.add_argument("--scenario", default=None, help="cenário publicado a marcar na escada")
    parser.add_argument("--steps", type=int, default=4, help="degraus por teto")
    parser.add_argument("--max-states", type=int, default=MAX_STATES, help="teto de estados")
    parser.add_argument("--title", default=None, help="título da página")
    args = parser.parse_args(argv)

    manifest = read_manifest(args.release)
    space = space_of(manifest)
    limits = scenario(args.scenario) if args.scenario else Scenario(name="aberto")
    problem = load_release(args.release, space=space, scenario=limits)
    title = args.title or f"MOLLM-Bench: {manifest['task']}"

    try:
        built = explorer_for(problem, title=title, steps=args.steps, max_states=args.max_states)
    except TooManyStates as error:
        print(str(error), file=sys.stderr)
        return 2

    path = write_explorer(built, args.out)
    print(f"configuracoes: {len(built.points)}")
    print(f"estados: {len(built.states)}")
    print(f"escrito: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
