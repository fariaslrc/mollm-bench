"""Check the published experiments, or rebuild the package that runs one of them again.

``check`` compares every file under ``experiments/`` with the hash recorded when it was published,
and recomputes the numbers the documents quote from the raw files. ``prepare`` puts together what an
experiment needs to run on another machine: its script, the suite versions it measured, taken from
git, and the dataset, which is not distributed here. Standard library only.
"""

import argparse
import hashlib
import json
import lzma
import math
import re
import shutil
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The full collection is 286 MB of attempts, so the repository keeps them compressed (ADR 0051).
COLLECTION = "hotpotqa-01"
PACKED = "attempts.jsonl.xz"
OBJECTIVES = ("error", "cost_per_1k", "latency_p95", "instability")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def files_match(root: Path) -> Iterator[tuple[str, bool]]:
    recorded = read_json(root / "experiments/manifest.json")["files"]
    present = {
        path.relative_to(root).as_posix(): path
        for path in sorted((root / "experiments").rglob("*"))
        if path.is_file() and path.name != "manifest.json" and path.parent.name != "__pycache__"
    }
    for name in sorted(recorded.keys() | present.keys()):
        path = present.get(name)
        yield name, path is not None and digest(path) == recorded.get(name)


def machine_test(root: Path) -> Iterator[tuple[str, bool]]:
    models = read_json(root / "experiments/T01/saida/T01_resultado.json")["models"]
    attempts = [row for m in models for c in m["configurations"] for row in c["raw"]]
    yield (
        "T01: 240 attempts, 0 failures",
        (len(attempts) == 240 and not any(row["failed"] for row in attempts)),
    )


def short_answer(root: Path) -> Iterator[tuple[str, bool]]:
    """T02: every row of the published table, and its pooled line."""
    rows = read_json(root / "experiments/T02/saida/T02_resultado.json")["attempts"]
    text = (root / "docs/evidence/T04n-resposta-curta-medida.txt").read_text(encoding="utf-8")

    def mean(field: str, **where) -> float:
        return statistics.fmean(
            float(row[field]) for row in rows if all(row[k] == v for k, v in where.items())
        )

    yield (
        "T02: 1440 attempts, 0 failures",
        (len(rows) == 1440 and not any(row["failed"] for row in rows)),
    )
    published = re.findall(
        r"^(\S+:\S+) +(\S+) +(none|bm25) +\|([^|]+)\|([^|]+)\|(.+)$", text, flags=re.MULTILINE
    )
    yield "T02: the table has its 12 rows", len(published) == 12
    for model, variant, retriever, *cells in published:
        where = {"model": model, "prompt_variant": variant, "retriever": retriever}
        quoted = [float(number) for cell in cells for number in cell.split()]
        found = [
            round(mean(field, suite=suite, **where), places)
            for field, places in (("f1", 3), ("contains", 3), ("completion_tokens", 1))
            for suite in ("0.3.0", "0.4.0")
        ]
        yield f"T02: {model} {variant} {retriever}", quoted == found
    for label, field in (("F1", "f1"), ("contem", "contains"), ("palavras por resposta", "words")):
        old, new = (round(mean(field, suite=suite), 3) for suite in ("0.3.0", "0.4.0"))
        yield f"T02: pooled {field}", f"{label} {old:.3f} -> {new:.3f}" in text


def reasoning(root: Path) -> Iterator[tuple[str, bool]]:
    """T03: the published table, and the rule of ADR 0030 applied to the raw replies."""
    rows = read_json(root / "experiments/T03/saida/T03_resultado.json")["attempts"]
    text = (root / "docs/evidence/T04o-cot-medido.txt").read_text(encoding="utf-8")
    pairs = {(row["arm"], row["model"], row["retriever"], row["item"]) for row in rows}
    failed = [row for row in rows if row["failed"]]
    yield (
        "T03: 1800 attempts, 8 failures, every one a timeout",
        (
            len(rows) == len(pairs) == 1800
            and len(failed) == 8
            and all("longer than" in (row["error"] or "") for row in failed)
        ),
    )

    def reasoned(row: dict) -> bool:
        """Ten words or more before the last answer line of the last reply."""
        reply = row["texts"][-1] if row["texts"] else ""
        marks = list(re.finditer(r"answer\s*:", reply, flags=re.IGNORECASE))
        return bool(marks) and len(reply[: marks[-1].start()].split()) >= 10

    def measure(mine: list[dict]) -> dict[str, float]:
        return {
            "f1": statistics.fmean(row["f1"] for row in mine),
            "reasoned": statistics.fmean(float(reasoned(row)) for row in mine),
            "words": statistics.fmean(
                len(row["output"].split()) for row in mine if row["output"] is not None
            ),
            "failed": sum(row["failed"] for row in mine),
            "tokens": statistics.fmean(float(row["completion_tokens"]) for row in mine),
            "attempts": len(mine),
        }

    arms = list(dict.fromkeys(row["arm"] for row in rows))
    models = list(dict.fromkeys(row["model"] for row in rows))
    measured = {}
    for model in (*models, "conjunto"):
        for arm in arms:
            found = measured[model, arm] = measure(
                [r for r in rows if r["arm"] == arm and model in (r["model"], "conjunto")]
            )
            line = (
                f"{model:12} {arm:11} | {found['f1']:.3f} |      {found['reasoned']:.3f} |"
                f"   {found['words']:6.2f} | {found['failed']:6d} | {found['tokens']:.1f}\n"
            )
            yield f"T03: {model} {arm}", line in text

    for arm in ("cot-0.5.0", "cot-reserve"):
        met = all(
            measured[model, arm]["reasoned"] >= 0.90
            and measured[model, arm]["words"] <= 5
            and measured[model, arm]["failed"] / measured[model, arm]["attempts"]
            <= measured[model, "cot-0.4.0"]["failed"] / measured[model, "cot-0.4.0"]["attempts"]
            + 0.02
            for model in models
        )
        verdict = "cumprida" if met else "nao cumprida"
        yield f"T03: rule of ADR 0030, {arm}", f"ADR 0030, {arm}: {verdict}\n" in text


def endless(root: Path) -> Iterator[tuple[str, bool]]:
    """T04: how many calls never ended, that they repeat themselves, and since when."""
    result = read_json(root / "experiments/T04/saida/T04_resultado.json")
    text = (root / "docs/evidence/T04q-repeticao-sem-fim.txt").read_text(encoding="utf-8")
    rows = result["attempts"]
    calls = [(row, call) for row in rows for calls in row["tries"] for call in calls]
    cut = [(row, call) for row, call in calls if call["kind"] == "runaway"]
    normal = sorted((c["chunks"] for _, c in calls if c["kind"] == "answered"), reverse=True)
    yield (
        "T04: 600 attempts, 665 calls, 25 without end, none silent or dropped",
        (
            len({(row["arm"], row["retriever"], row["item"]) for row in rows}) == len(rows) == 600
            and len(cut) == 25
            and len(normal) == 640
            and len(calls) == 665
        ),
    )
    for arm in dict.fromkeys(row["arm"] for row in rows):
        mine = [row for row in rows if row["arm"] == arm]
        hit = sum(any(c["kind"] == "runaway" for t in row["tries"] for c in t) for row in mine)
        endless_calls = sum(row["arm"] == arm for row, _ in cut)
        failed = sum(row["failed"] for row in mine)
        line = f"{arm:11} | {endless_calls} | {hit} | {failed} |\n"
        yield f"T04: {arm}", line in text

    # The last 40 characters of a reply that repeats itself were already written once before.
    onsets = []
    for _, call in cut:
        reply = call["text"]
        first = reply.find(reply[-40:])
        repeats = first < len(reply) - 40
        onsets.append(round((first + 40) / len(reply) * call["chunks"]) if repeats else None)
    yield "T04: every endless reply repeats itself", None not in onsets
    yield (
        "T04: where the repetition starts",
        (
            None not in onsets
            and f"termina em {max(onsets)}" in text
            and f"mediana {statistics.median(onsets)}" in text
        ),
    )
    yield "T04: the longest normal replies", f"{normal[0]}, {normal[1]} e {normal[2]}" in text


def firm_wording(root: Path) -> Iterator[tuple[str, bool]]:
    """T05: the published table, the intervals of the result file, and the rule of ADR 0033."""
    result = read_json(root / "experiments/T05/saida/T05_resultado.json")
    text = (root / "docs/evidence/T04r-cot-firme-medido.txt").read_text(encoding="utf-8")
    used = set(read_json(root / "experiments/T05/perguntas_ja_usadas.json"))
    rows = result["attempts"]
    pairs = {(row["arm"], row["model"], row["retriever"], row["item"]) for row in rows}
    failed = [row for row in rows if row["failed"]]
    yield "T05: 2520 attempts, none repeated", len(rows) == len(pairs) == 2520
    yield "T05: no question of an earlier test", not used & {row["item"] for row in rows}

    def repeats(reply: str) -> bool:
        return reply.find(reply[-40:]) < len(reply) - 40

    yield (
        "T05: 14 failures, every one a cut reply that repeats itself",
        (
            len(failed) == 14
            and all("length" in row["finishes"] and repeats(row["texts"][-1]) for row in failed)
        ),
    )

    def reasoned(row: dict) -> bool:
        reply = row["texts"][-1]
        marks = list(re.finditer(r"answer\s*:", reply, flags=re.IGNORECASE))
        return bool(marks) and len(reply[: marks[-1].start()].split()) >= 10

    models = list(dict.fromkeys(row["model"] for row in rows))
    met = {"cot-atual": True, "cot-firme": True}
    for model in models:
        failures = {}
        for arm in ("zero_shot", "cot-atual", "cot-firme"):
            mine = [row for row in rows if row["model"] == model and row["arm"] == arm]
            failures[arm] = sum(row["failed"] for row in mine) / len(mine)
            reasoning_rate = statistics.fmean(float(reasoned(row)) for row in mine)
            words = statistics.fmean(
                len(row["output"].split()) for row in mine if row["output"] is not None
            )
            line = (
                f"{model:12} {arm:10} | {len(mine)} | {sum(r['failed'] for r in mine):3d} |"
                f" {reasoning_rate:.3f} | {words:.2f} |"
                f" {statistics.fmean(row['f1'] for row in mine):.3f} |"
                f" {statistics.fmean(row['completion_tokens'] for row in mine):.1f} |\n"
            )
            yield f"T05: {model} {arm}", line in text
            if arm in met:
                met[arm] &= (
                    reasoning_rate >= 0.90
                    and words <= 5
                    and failures[arm] <= failures["zero_shot"] + 0.02
                )

        for arm in met:
            found = result["differences"][model][f"{arm} minus zero_shot"]
            cells = (
                f"{100 * found[k]['mean']:.1f} ({100 * found[k]['interval_95'][0]:.1f}"
                f" a {100 * found[k]['interval_95'][1]:.1f})"
                for k in ("failed", "f1")
            )
            line = f"{model:12} {arm:10} | {' | '.join(cells)} |\n"
            yield f"T05: intervals of {model} {arm}", line in text

    for arm, right in met.items():
        verdict = "cumprida" if right else "nao cumprida"
        yield f"T05: rule of ADR 0033, {arm}", f"ADR 0033, {arm}: {verdict}\n" in text
    stays = met["cot-atual"] or not met["cot-firme"]
    decision = "cot-atual" if stays else "cot-firme"
    yield "T05: decision", f"decisao: {decision}" in text


def official_score(root: Path) -> Iterator[tuple[str, bool]]:
    """What the correction of T04t changes: the F1 recorded, and the F1 of the current suite."""
    sys.path.insert(0, str(ROOT / "src"))
    from mollm_bench.hotpotqa import exact_match, token_f1

    text = (root / "docs/evidence/T04t-f1-oficial.txt").read_text(encoding="utf-8")
    groups: dict[tuple[str, str], list[dict]] = {}
    for name, arm in (("T01", None), ("T02", "suite"), ("T03", "arm"), ("T05", "arm")):
        result = read_json(root / f"experiments/{name}/saida/{name}_resultado.json")
        rows = (
            result["attempts"]
            if arm
            else [row for m in result["models"] for c in m["configurations"] for row in c["raw"]]
        )
        for row in rows:
            groups.setdefault((name, str(row[arm]) if arm else "0.3.0"), []).append(row)
    exact = 0
    for (name, label), rows in groups.items():
        now = [0.0 if r["output"] is None else token_f1(r["output"], r["reference"]) for r in rows]
        # The raw files keep the F1 with three or four decimals.
        changed = sum(abs(new - row["f1"]) > 0.001 for new, row in zip(now, rows, strict=True))
        exact += sum(
            "em" in r
            and r["output"] is not None
            and exact_match(r["output"], r["reference"]) != r["em"]
            for r in rows
        )
        line = (
            f"{name} {label:11} | {len(rows)} | {statistics.fmean(r['f1'] for r in rows):.3f} |"
            f" {statistics.fmean(now):.3f} | {changed} |\n"
        )
        yield f"T04t: {name} {label}", line in text
    yield "T04t: no exact match changes", exact == 0


def calibration(root: Path) -> Iterator[tuple[str, bool]]:
    """The calibration table of the pilot plan, against the release it came from."""
    text = (root / "docs/piloto.md").read_text(encoding="utf-8")
    records = read_lines(root / "releases/calibracao-03/records.jsonl")
    yield "calibration: 8 configurations", len(records) == 8
    for record in records:
        config, (measured,) = record["config"], record["measurements"]
        retrieval = "sem recuperação" if config["retriever"] == "none" else "`bm25`"
        cells = (
            f"`{config['model'].removeprefix('gemini-')}`",
            f"`{config['prompt_variant']}`, {retrieval}",
            f"{measured['error']:.2f}".replace(".", ","),
            f"{measured['failure_rate']:.0%}",
            f"{measured['cost_per_1k']:.3f}".replace(".", ","),
            f"{measured['latency_p95']:.1f} s".replace(".", ","),
        )
        label = f"{config['model']} {config['prompt_variant']} {config['retriever']}"
        yield f"calibration: {label}", f"| {' | '.join(cells)} |" in text


def pilot_collection(root: Path) -> Iterator[tuple[str, bool]]:
    """The results table of the pilot, against the release it came from."""
    text = (root / "docs/piloto.md").read_text(encoding="utf-8")
    records = read_lines(root / "releases/piloto/records.jsonl")
    repetitions = [len(record["measurements"]) for record in records]
    yield "pilot: 8 configurations, 3 repetitions each", repetitions == [3] * 8
    total = 0.0
    for record in records:
        config, measured = record["config"], record["measurements"]
        error, failed, cost, latency = (
            [one[name] for one in measured]
            for name in ("error", "failure_rate", "cost_per_1k", "latency_p95")
        )
        total += sum(cost) * 90 / 1000
        retrieval = "sem recuperação" if config["retriever"] == "none" else "`bm25`"
        numbers = (
            f"{statistics.fmean(error):.3f} ({min(error):.3f} a {max(error):.3f})",
            f"{statistics.fmean(failed):.0%}",
            f"{statistics.fmean(cost):.3f}",
            f"{min(latency):.1f} a {max(latency):.1f} s",
        )
        row = (
            f"| `{config['model'].removeprefix('gemini-')}`"
            f" | `{config['prompt_variant']}`, {retrieval}"
            f" | {' | '.join(numbers).replace('.', ',')} |"
        )
        label = f"{config['model']} {config['prompt_variant']} {config['retriever']}"
        yield f"pilot: {label}", row in text
    yield "pilot: total cost", f"USD {total:.2f}".replace(".", ",") in text


def kept_attempts(root: Path) -> Iterator[tuple[str, bool]]:
    """Every release that keeps its attempts: its numbers have to follow from them.

    A collection still running keeps a partial file and is not published yet.
    """
    sys.path.insert(0, str(ROOT / "src"))
    from mollm_bench.release import ATTEMPTS_SINCE, check_attempts, space_of

    for path in sorted((root / "releases").glob("*/manifest.json")):
        manifest = read_json(path)
        if manifest["schema_version"] < ATTEMPTS_SINCE or (path.parent / "partial.jsonl").exists():
            continue
        if path.parent.name == COLLECTION:
            packed = (path.parent / PACKED).exists()
            yield f"release {COLLECTION} keeps its attempts, read by full_collection", packed
            continue
        problems = check_attempts(path.parent, space_of(manifest))
        label = f"release {path.parent.name}: its numbers follow from its attempts"
        yield "; ".join([label, *problems]), not problems


def local_collection(root: Path) -> Iterator[tuple[str, bool]]:
    """T06: the kept attempts are whole, survived the interruption, and how much they repeat.

    The means are recomputed by ``kept_attempts``. This reads the files alone, without the suite.
    """
    result = read_json(root / "experiments/T06/saida/T06_resultado.json")
    text = (root / "docs/evidence/T04v-coleta-local.txt").read_text(encoding="utf-8")
    kept = {}
    for name, count in (("local-01", 480), ("local-01-corte", 8)):
        rows = read_lines(root / "releases" / name / "attempts.jsonl")
        by_key = {
            (json.dumps(r["config"], sort_keys=True), r["repetition"], r["seed"], r["item"]): r
            for r in rows
        }
        yield f"T06: {name} has {count} attempts, none repeated", len(rows) == len(by_key) == count
        calls = [call for row in rows for call in row["calls"]]
        yield (
            f"T06: {name}, every reply says its text, its end and its tokens",
            all(c["text"] and c["finish_reason"] and c["output_tokens"] for c in calls),
        )
        kept[name] = by_key

    before = result["interruption"]
    written = (root / "releases/local-01/attempts.jsonl").read_bytes()[: before["bytes"]]
    yield (
        "T06: what was kept before the interruption did not change",
        hashlib.sha256(written).hexdigest() == before["sha256"],
    )
    cut = [
        row
        for row in kept["local-01-corte"].values()
        if row["calls"][-1]["finish_reason"] == "length"
    ]
    yield (
        "T06: a cut reply is a failure",
        bool(cut)
        and all(row["failed"] for row in cut)
        and f"{len(cut)} das 8 tentativas foram cortadas" in text,
    )

    rows = kept["local-01"]
    repeated = [
        (key[0], row["output"] == rows.get((key[0], 2, key[2], key[3]), {}).get("output"))
        for key, row in rows.items()
        if key[1] == 1
    ]
    for model in result["models"]:
        name = model["model"]
        same = [equal for config, equal in repeated if json.loads(config)["model"] == name]
        line = f"{name:12} | {sum(same)} de {len(same)} |\n"
        yield f"T06: {name}, same answer when measured again", line in text
    records = read_lines(root / "releases/local-01/records.jsonl")
    moved = sum(len({m["error"] for m in record["measurements"]}) > 1 for record in records)
    yield (
        "T06: configurations whose error changed between repetitions",
        f"O erro mudou entre as repeticoes em {moved} das {len(records)} configuracoes" in text,
    )


def noise_test(root: Path) -> Iterator[tuple[str, bool]]:
    """T07: the noise of each model and temperature, and the rule of ADR 0042, recomputed."""
    result = read_json(root / "experiments/T07/saida/T07_resultado.json")
    text = (root / "docs/evidence/T15b-ruido-medido.txt").read_text(encoding="utf-8")
    rows = read_lines(root / "releases/local-02/attempts.jsonl")
    draws: dict[tuple, dict[tuple, dict]] = {}
    for row in rows:
        config = row["config"]
        case = config["temperature"], config["model"], config["prompt_variant"], row["item"]
        draws.setdefault(case, {})[row["repetition"], row["seed"]] = row
    yield (
        "T07: 4800 attempts, four draws of each question, 1 failure",
        len(rows) == 4800
        and len(draws) == 1200
        and all(len(drawn) == 4 for drawn in draws.values())
        and sum(row["failed"] for row in rows) == 1,
    )

    enough: dict[float, list[bool]] = {}
    unresolved = 0
    for line in result["noise"]:
        spread = [
            statistics.variance(row["score"] for row in drawn.values())
            for case, drawn in draws.items()
            if case[:2] == (line["temperature"], line["model"])
        ]
        noise = math.sqrt(statistics.fmean(spread) / 100)
        low, high = line["interval_95"]
        unresolved += low <= 0.01 <= high
        enough.setdefault(line["temperature"], []).append(noise >= 0.01)
        written = (
            f"{line['temperature']} {line['model']:12} | {noise:.4f} | {low:.4f} a {high:.4f} |"
            f" {'sim' if noise >= 0.01 else 'nao'} |\n"
        )
        yield f"T07: noise of {line['model']} at {line['temperature']}", written in text
    yield "T07: intervals that hold 0.01", f"inclui 0,01 em {unresolved} das 12 linhas" in text

    enter = [0]
    for temperature in (0.3, 0.7, 1.0):
        right = len(enough[temperature]) == 3 and all(enough[temperature])
        enter += [temperature] * right
        verdict = "entra" if right else "fica fora"
        line = f"ADR 0042, temperatura {temperature}: {verdict}\n"
        yield f"T07: rule of ADR 0042, {temperature}", line in text
    chosen = f"{', '.join(map(str, enter[:-1]))} e {enter[-1]}"
    yield "T07: decision", f"decisao: o catalogo usa {chosen}\n" in text

    cold = [drawn.values() for case, drawn in draws.items() if case[0] == 0]
    answers = sum(len({row["output"] for row in drawn}) > 1 for drawn in cold)
    scores = sum(len({row["score"] for row in drawn}) > 1 for drawn in cold)
    yield (
        "T07: what temperature zero still changes",
        f"em {answers} de {len(cold)} casos" in text and f"a nota mudou em {scores}." in text,
    )


def summary_of(attempts: list[tuple]) -> dict[str, float]:
    """The five numbers of one repetition, written again from their definitions."""
    seeds, scores, costs, waits, failed = zip(*attempts, strict=True)
    by_seed = defaultdict(list)
    for seed, score in zip(seeds, scores, strict=True):
        by_seed[seed].append(score)
    return {
        "error": 1 - statistics.fmean(scores),
        "cost_per_1k": 1000 * statistics.fmean(costs),
        "latency_p95": sorted(waits)[math.ceil(0.95 * len(waits)) - 1],
        "instability": statistics.pstdev(statistics.fmean(drawn) for drawn in by_seed.values()),
        "failure_rate": statistics.fmean(failed),
    }


def full_collection(root: Path) -> Iterator[tuple[str, bool]]:
    """T08: every record from the compressed attempts, and every number of its evidence."""
    text = (root / "docs/evidence/T15c-coleta-completa.txt").read_text(encoding="utf-8")
    release = root / "releases" / COLLECTION
    kept: dict[tuple[str, int], dict[tuple, tuple]] = defaultdict(dict)
    failures: Counter[str] = Counter()
    seen, cut, content = 0, 0, hashlib.sha256()
    with lzma.open(release / PACKED) as lines:
        for line in lines:
            content.update(line)
            row = json.loads(line)
            seen += 1
            case = json.dumps(row["config"], sort_keys=True), row["repetition"]
            kept[case][row["seed"], row["item"]] = (
                row["seed"],
                row["score"],
                row["cost_usd"],
                row["latency_s"],
                row["failed"],
            )
            failures[row["config"]["model"]] += row["failed"]
            cut += row["failed"] and row["calls"][-1]["finish_reason"] == "length"
    yield "T08: the attempts are the ones delivered", content.hexdigest() in text
    yield (
        "T08: 216000 attempts, none repeated, 100 in each repetition",
        seen == 216_000 and len(kept) == 2160 and all(len(drawn) == 100 for drawn in kept.values()),
    )

    records = read_lines(release / "records.jsonl")
    differ = 0
    for record in records:
        config = json.dumps(record["config"], sort_keys=True)
        for repetition, recorded in enumerate(record["measurements"], start=1):
            again = summary_of(list(kept[config, repetition].values()))
            differ += again.keys() != recorded.keys() or any(
                not math.isclose(again[name], recorded[name], abs_tol=1e-9) for name in again
            )
    yield (
        "T08: every record follows from its attempts",
        len(records) == 432 and all(len(r["measurements"]) == 5 for r in records) and not differ,
    )

    for model in ("qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b"):
        yield f"T08: failures of {model}", f"\n{model} | {failures[model]} |\n" in text
    yield "T08: every failure is a cut reply", cut == failures.total()
    worst = max(sum(m["failure_rate"] for m in r["measurements"]) for r in records) * 100
    yield "T08: the most failures of one configuration", f"tem {worst:.0f} em 500" in text

    means = [
        (r["config"], [statistics.fmean(m[name] for m in r["measurements"]) for name in OBJECTIVES])
        for r in records
    ]
    for model in failures:
        columns = zip(
            *(values for config, values in means if config["model"] == model), strict=True
        )
        cells = " | ".join(f"{min(column):.3f} a {max(column):.3f}" for column in columns)
        yield f"T08: ranges of {model}", f"\n{model} | {cells} |\n" in text
    points = [values for _, values in means]
    front = sum(
        not any(q != p and all(a <= b for a, b in zip(q, p, strict=True)) for q in points)
        for p in points
    )
    yield "T08: configurations nobody dominates", f"domina {front} das 432," in text

    noise: dict[tuple[float, str], list[float]] = defaultdict(list)
    for record in records:
        case = record["config"]["temperature"], record["config"]["model"]
        noise[case].append(statistics.variance(m["error"] for m in record["measurements"]))
    for (temperature, model), spread in noise.items():
        line = (
            f"\n{temperature} {model} | {len(spread)} | {math.sqrt(statistics.fmean(spread)):.4f} |"
            f" {sum(value > 0 for value in spread)} |\n"
        )
        yield f"T08: noise of {model} at {temperature}", line in text
    yield from scenarios_of(release, text)


def scenarios_of(release: Path, text: str) -> Iterator[tuple[str, bool]]:
    sys.path.insert(0, str(ROOT / "src"))
    from mollm_bench.release import load_repetitions, read_manifest, space_of
    from mollm_bench.scenarios import check_scenarios

    space = space_of(read_manifest(release))
    for name, found in check_scenarios(load_repetitions(release, space)).items():
        names = ("latencia", "falha", "custo")
        active = [label for label, binds in zip(names, found.binding, strict=True) if binds]
        limits = ", ".join(active) or "nenhum"
        line = f"\n{name} | {found.feasible} | {found.borderline} | {limits} |\n"
        yield f"T08: scenario {name}", line in text


def screening(root: Path) -> Iterator[tuple[str, bool]]:
    evidence = root / "docs/evidence"
    first = {
        row["doi"]: row["recommendation"]
        for row in read_lines(evidence / "T12-triagem-recomendacao.jsonl")
    }
    second = {
        row["doi"]: row["decision"] for row in read_lines(evidence / "T12-triagem-codex.jsonl")
    }
    ties = {
        row["doi"]: row["autor"] for row in read_lines(evidence / "T12-triagem-divergencias.jsonl")
    }
    final = {row["doi"]: row["decision"] for row in read_lines(root / "paper/triagem.jsonl")}
    adr = next((root / "docs/adr").glob("0024-*.md"), None)
    log = (root / "paper/prisma.md").read_text(encoding="utf-8")

    agreed = {doi for doi in first if first[doi] == second[doi]}
    included = [doi for doi, decision in final.items() if decision == "incluir"]
    yield "screening: both screeners saw the same works", first.keys() == second.keys()
    yield (
        "screening: the author settled every disagreement and nothing else",
        (ties.keys() == first.keys() - agreed),
    )
    yield (
        "screening: the final file follows from the three",
        all(final[doi] == ties.get(doi, first[doi]) for doi in first),
    )
    yield (
        "screening: the log has its counts",
        (
            f"incluídos: {len(included)}\n" in log
            and f"excluídos: {len(final) - len(included)}\n" in log
        ),
    )
    works = len(first)
    observed = len(agreed) / works
    rates = [sum(d == "incluir" for d in side.values()) / works for side in (first, second)]
    by_chance = rates[0] * rates[1] + (1 - rates[0]) * (1 - rates[1])
    kappa = (observed - by_chance) / (1 - by_chance)
    if adr is not None:
        text = adr.read_text(encoding="utf-8")
        yield (
            "screening: agreement and kappa",
            (
                f"{len(agreed)} de {works} ({observed:.2f})".replace("0.", "0,") in text
                and f"| Kappa de Cohen | {kappa:.2f} |".replace("0.", "0,") in text
            ),
        )


def second_search(root: Path) -> Iterator[tuple[str, bool]]:
    rows = read_lines(root / "docs/evidence/T12d-triagem-wos.jsonl")
    adr = next((root / "docs/adr").glob("0024-*.md")).read_text(encoding="utf-8")
    pairs = [(row["first"]["decision"], row["second"]["decision"]) for row in rows]
    works = len(rows)
    agreed = sum(first == second for first, second in pairs)
    included = sum(row["decision"] == "incluir" for row in rows)

    yield "second search: no work appears twice", len({row["wos"] for row in rows}) == works
    yield (
        "second search: only agreements were approved in batch, and as recommended",
        all(
            (row["mode"] == "batch") == (first == second)
            and (first != second or row["decision"] == first)
            for row, (first, second) in zip(rows, pairs, strict=True)
        ),
    )
    yield (
        "second search: included and excluded",
        f"**{included} incluídos e {works - included} excluídos**" in adr,
    )
    rates = [sum(side == "incluir" for side in sides) / works for sides in zip(*pairs, strict=True)]
    by_chance = rates[0] * rates[1] + (1 - rates[0]) * (1 - rates[1])
    kappa = (agreed / works - by_chance) / (1 - by_chance)
    yield (
        "second search: agreement and kappa",
        f"| {agreed} de {works} ({agreed / works:.2f}) |".replace("0.", "0,") in adr
        and f"| Kappa de Cohen, segunda busca | {kappa:.2f} |".replace("0.", "0,") in adr,
    )


CHECKS = (
    files_match,
    machine_test,
    short_answer,
    reasoning,
    endless,
    firm_wording,
    official_score,
    calibration,
    pilot_collection,
    kept_attempts,
    local_collection,
    noise_test,
    full_collection,
    screening,
    second_search,
)


def check(root: Path, steps: tuple = CHECKS) -> int:
    results = [found for step in steps for found in step(root)]
    for name, right in results:
        print("OK" if right else "DIFFERS", name)
    wrong = sum(not right for _, right in results)
    print(f"\n{len(results)} checks, {wrong} differ")
    return 1 if wrong else 0


def packaged() -> list[str]:
    """The experiments that run from a package; the pilot ran from a checkout."""
    experiments = read_json(ROOT / "experiments/manifest.json")["experiments"]
    return [
        name
        for name, entry in experiments.items()
        if all(package.endswith(".zip") for package in entry["suites"])
    ]


def prepare(name: str, datasets: list[Path], target: Path) -> int:
    manifest = read_json(ROOT / "experiments/manifest.json")
    first = {manifest["dataset"]["file"]: manifest["dataset"]["sha256"]}
    expected = manifest["experiments"][name].get("datasets", first)
    given = {digest(path): path for path in datasets}
    for file, sha256 in expected.items():
        if sha256 not in given:
            print(f"{file} is missing or is not the file that was measured: sha256 {sha256}")
            return 1
    if target.exists():
        print(f"{target} already exists")
        return 1
    shutil.copytree(
        ROOT / "experiments" / name, target, ignore=shutil.ignore_patterns("saida", "__pycache__")
    )
    for package, commit in manifest["experiments"][name]["suites"].items():
        subprocess.run(
            ["git", "archive", "--format=zip", "-o", str(target.resolve() / package), commit],
            cwd=ROOT,
            check=True,
        )
    for file, sha256 in expected.items():
        shutil.copy(given[sha256], target / file)
    print(f"ready: {target}. Follow its README_START_HERE.md; use --results to say where to write.")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", help="compare hashes and recompute published numbers")
    checking.add_argument("--root", type=Path, default=ROOT)
    names = [step.__name__ for step in CHECKS]
    subset = checking.add_mutually_exclusive_group()
    subset.add_argument("--only", choices=names, help="run one step")
    subset.add_argument("--quick", action="store_true", help="leave the full collection out")
    preparing = commands.add_parser("prepare", help="rebuild the package of one experiment")
    preparing.add_argument("name", choices=packaged())
    preparing.add_argument("--dataset", type=Path, nargs="+", required=True)
    preparing.add_argument("--to", type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.command == "check":
        left_out = full_collection.__name__ if arguments.quick else None
        steps = tuple(
            step
            for step in CHECKS
            if step.__name__ != left_out and arguments.only in (None, step.__name__)
        )
        return check(arguments.root, steps)
    return prepare(arguments.name, arguments.dataset, arguments.to)


if __name__ == "__main__":
    raise SystemExit(main())
