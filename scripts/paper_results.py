"""Write the tables and the figure of the results section from the published reports.

    python -m scripts.paper_results

Each block of ``paper/sections/07-results.tex`` between ``% generated:begin NAME`` and
``% generated:end`` is replaced. No number inside them is typed by hand, and a test fails when the
section and ``docs/resultados`` disagree.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "docs" / "resultados"
SECTION = ROOT / "paper" / "sections" / "07-results.tex"
SCENARIOS = ("batch", "low_budget", "realtime")
METHODS = {
    "random_search": "Random search",
    "reduced_grid": "Reduced grid",
    "nsga2": "NSGA-II",
    "nsga3": "NSGA-III",
    "sms_emoa": "SMS-EMOA",
    "parego": "ParEGO",
    "qnehvi": "qNEHVI",
    "im_c_moead": "IM-C-MOEA/D",
    "im_c_moead_mixed": "Proposed",
    "im_c_moead_mixed_no_reeval": "Proposed, no re-eval.",
}
DELIVERED = "Hipervolume entregue"
BELIEF = "Erro de crenca"
ARRIVAL = "Orcamento ate 95% do hipervolume da frente verdadeira"
BLOCK = re.compile(r"(% generated:begin (\w+)\n).*?(% generated:end)", re.DOTALL)


def read_report(path: Path) -> dict[tuple[str, str, str], list[str]]:
    """Every row of a report, by scenario, metric and method; the mean ranks under ``rank``."""
    rows, scenario, metric = {}, None, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            scenario, metric = line.rsplit(", ", 1)[-1], None
        elif line.startswith("### "):
            metric = line[4:]
        elif metric and line.startswith("Postos medios"):
            for name, value in re.findall(r"(\w+) (\d+\.\d+)", line):
                rows[scenario, f"{metric}, rank", name] = [value]
        elif metric and line.startswith("| "):
            name, *cells = (cell.strip() for cell in line.strip("|").split("|"))
            if name in METHODS:
                rows[scenario, metric, name] = cells
    return rows


def read_gap(path: Path) -> float:
    found = re.search(r"Diferenca critica de Nemenyi a 5%: (\d+\.\d+)", path.read_text("utf-8"))
    return float(found[1])


def _lines(cells_of) -> str:
    return "".join(f"{label} & {' & '.join(cells_of(m))} \\\\\n" for m, label in METHODS.items())


def delivered_table(report) -> str:
    def cells(method):
        for scenario in SCENARIOS:
            mean, deviation = report[scenario, DELIVERED, method][1:3]
            yield f"{mean} ({deviation})"
            yield report[scenario, f"{DELIVERED}, rank", method][0]

    return _lines(cells)


def belief_table(report, short) -> str:
    """Percentage points of the true hypervolume, with the standard deviation."""

    def cells(method):
        for source in (report, short):
            for scenario in SCENARIOS:
                mean, deviation = source[scenario, BELIEF, method][1:3]
                yield f"{100 * float(mean):.2f} ({100 * float(deviation):.2f})"

    return _lines(cells)


def early_table(report, short) -> str:
    def cells(method):
        for scenario in SCENARIOS:
            yield short[scenario, DELIVERED, method][1]
            yield short[scenario, f"{DELIVERED}, rank", method][0]
            yield report[scenario, ARRIVAL, method][1].replace("mais de 200", "$>$200")

    return _lines(cells)


def _signed(cell: str) -> str:
    return f"${cell}$"


def component_table(report: Path, ablations: Path) -> str:
    """The three components: what each changes, its interval where it has one, and Holm's p."""
    body = ""
    text = ablations.read_text(encoding="utf-8")
    parts = (("Inverse model", "Sem modelo inverso"), ("Instability", "Sem instabilidade"))
    sources = [(label, text.split(f"## {title}")[1].split("\n## ")[0]) for label, title in parts]
    sources.append(("Re-evaluation", report.read_text("utf-8").split("## Hipotese")[1]))
    for label, part in sources:
        for scenario in SCENARIOS:
            row = re.search(rf"^\| [\w-]+ \| {scenario} \| 31 \| (.+) \|$", part, re.MULTILINE)
            cells = [cell.strip() for cell in row[1].split("|")]
            if label == "Re-evaluation":
                belief, _, holm, _, delivery, interval = cells[:6]
            else:
                delivery, interval, _, holm, _, _, belief = cells[:7]
            low, high = interval.split(" a ")
            name = label if scenario == SCENARIOS[0] else ""
            escaped = scenario.replace("_", "\\_")
            body += f"{name} & \\texttt{{{escaped}}} & {_signed(delivery)} & "
            body += f"$[{low}, {high}]$ & {_signed(belief)} & {holm} \\\\\n"
    return body


def rank_figure(report, gap: float) -> str:
    """One panel per scenario. Two methods differ when their bars, one gap wide, do not overlap."""
    order = list(METHODS)
    body = "\\begin{tikzpicture}[x=0.265cm, y=0.46cm, font=\\footnotesize]\n"
    for row, method in enumerate(order):
        body += "\\node[left, text height=1.5ex, text depth=0.3ex] "
        body += f"at (-0.3,{-row}) {{{METHODS[method]}}};\n"
    for panel, scenario in enumerate(SCENARIOS):
        left = panel * 12
        name = scenario.replace("_", "\\_")
        body += f"\\node at ({left + 5.5},1.3) {{\\texttt{{{name}}}}};\n"
        body += f"\\draw ({left},-9.7) -- ({left + 11},-9.7);\n"
        for tick in (1, 4, 7, 10):
            body += f"\\draw ({left + tick},-9.7) -- +(0,-0.2) node[below] {{{tick}}};\n"
        ranks = {m: float(report[scenario, f"{DELIVERED}, rank", m][0]) for m in order}
        mine = ranks["im_c_moead_mixed"]
        for edge in (mine - gap / 2, mine + gap / 2):
            body += f"\\draw[densely dotted, gray] ({left + edge:.3f},0.5) -- +(0,-10.2);\n"
        for row, method in enumerate(order):
            x = left + ranks[method]
            style = "very thick" if method == "im_c_moead_mixed" else "thin"
            body += f"\\draw[{style}] ({x - gap / 2:.3f},{-row}) -- ({x + gap / 2:.3f},{-row});\n"
            body += f"\\fill ({x:.3f},{-row}) circle (1.6pt);\n"
    return body + "\\end{tikzpicture}\n"


def blocks() -> dict[str, str]:
    long, short = REPORTS / "hotpotqa-01-200.md", REPORTS / "hotpotqa-01-50.md"
    report, early = read_report(long), read_report(short)
    return {
        "delivered": delivered_table(report),
        "ranks": rank_figure(report, read_gap(long)),
        "belief": belief_table(report, early),
        "components": component_table(long, REPORTS / "hotpotqa-01-ablacoes.md"),
        "early": early_table(report, early),
    }


def render(section: str) -> str:
    """The section with every block written again. A block that is missing is an error."""
    made = blocks()
    names = [match[2] for match in BLOCK.finditer(section)]
    if sorted(names) != sorted(made):
        raise ValueError(f"the section has the blocks {names}, and not {list(made)}")
    return BLOCK.sub(lambda match: match[1] + made[match[2]] + match[3], section)


if __name__ == "__main__":
    SECTION.write_text(render(SECTION.read_text(encoding="utf-8")), "utf-8", newline="\n")
