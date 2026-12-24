"""T05: does the wording of ``cot`` make a model repeat itself without end?

Measures the wording of suite 0.6.0, the same wording with one more sentence, and ``zero_shot``, all
with the reply limited to 1,024 tokens. The rule is in ADR 0033 and was written before any of this
ran. Standard library only. Every attempt is saved at once, so running it again resumes.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import shutil
import statistics
import time
import traceback
import zipfile
from pathlib import Path

import comparar_prompts as t03

VERSION = "0.6.0"
#: model: how many of the questions it answers. llama3.1:8b is the one that repeats itself.
MODELS = {"qwen2.5:3b": 60, "qwen2.5:7b": 60, "llama3.1:8b": 300}
ARMS = {"cot-atual": "cot", "cot-firme": "cot", "zero_shot": "zero_shot"}
FIRM = "Never repeat a sentence, and if you are not sure, still give your best answer. "
LIMIT = 1024
say = t03.say


def prepare(work):
    """One copy of the suite per arm: the firm wording must not leak into the others."""
    work.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(t03.HERE / f"suite-{VERSION}.zip") as archive:
        archive.extractall(work / VERSION)
    suites = {arm: t03.load_suite(work / VERSION, VERSION) for arm in ARMS}
    firm = suites["cot-firme"].pipeline
    firm._REASONED_FORMAT = firm._REASONED_FORMAT.replace("Then finish with", FIRM + "Then finish with")
    asked = {a: suites[a].pipeline.build_prompt("Q?", (), v, False) for a, v in ARMS.items()}
    if (
        asked["cot-firme"].replace(FIRM, "") != asked["cot-atual"]
        or asked["cot-firme"].count(FIRM) != 1
        or "'Reasoning:'" not in asked["cot-atual"]
        or "'Reasoning:'" in asked["zero_shot"]
    ):
        raise RuntimeError(f"an arm does not ask what it should: {asked}")
    target = work / t03.DATASET
    if not target.exists() or target.stat().st_size != (t03.HERE / t03.DATASET).stat().st_size:
        shutil.copyfile(t03.HERE / t03.DATASET, target)
    found = hashlib.sha256(target.read_bytes()).hexdigest()
    if found != t03.DATASET_SHA256:
        raise RuntimeError(f"dataset is damaged or still syncing: sha256 {found}")
    return suites, target


def watch(suite, finishes):
    """Keep why each reply ended, and never take a call that got no reply for a failed attempt."""
    send = suite.providers._urllib_transport

    def transport(*request):
        try:
            reply = send(*request)
        except Exception as error:
            # Left alone, a dropped connection would be recorded as the model's own failure.
            raise suite.providers.ProviderUnavailable(repr(error)) from error
        finishes.append(reply["choices"][0].get("finish_reason"))
        return reply

    suite.providers._urllib_transport = transport


def check_limit(suite, model, host):
    """The whole test depends on the server obeying the limit, so ask it first."""
    generator = suite.providers.HTTPGenerator(
        base_url=host + "/v1", model=model, api_key_env=t03.KEY_ENV,
        pricing=suite.providers.Pricing(0.0, 0.0), timeout=300.0, max_output_tokens=5,
    )
    if generator.max_output_tokens != 5 or suite.providers.DEFAULT_MAX_OUTPUT_TOKENS != LIMIT:
        raise RuntimeError("the suite does not carry the expected limit")
    if not generator.generate("Count from 1 to 50.", temperature=0.0, seed=1).failed:
        raise RuntimeError("the server ignored the limit of the reply")


def repeats(text):
    """The end of the reply had already been written once before."""
    return len(text) > 40 and text.find(text[-40:]) < len(text) - 40


def difference(rows, new, old, field):
    """Mean of ``new`` minus ``old``, with an interval that resamples questions."""
    pairs = {}
    for row in rows:
        pairs.setdefault((row["item"], row["retriever"]), {})[row["arm"]] = float(row[field])
    by_item = {}
    for (item, _), arms in pairs.items():
        by_item.setdefault(item, []).append(arms[new] - arms[old])
    means = {item: statistics.fmean(values) for item, values in by_item.items()}
    return {"mean": round(statistics.fmean(means.values()), 4), "interval_95": t03.interval(means)}


def judge(rows, arm):
    """The rule of ADR 0033 for one wording on one model, on unrounded numbers."""
    mine = [r for r in rows if r["arm"] == arm]
    base = [r for r in rows if r["arm"] == "zero_shot"]
    words = [r["words"] for r in mine if r["output"] is not None]
    failures, reference = sum(r["failed"] for r in mine), sum(r["failed"] for r in base)
    return {
        "reasoned_at_least_0.90": sum(r["reasoning_words"] >= 10 for r in mine) >= 0.90 * len(mine),
        "answer_at_most_5_words": bool(words) and statistics.fmean(words) <= 5,
        "failures_rise_at_most_2_points": failures / len(mine) <= reference / len(base) + 0.02,
    }


def decide(rule):
    met = {arm: all(all(r.values()) for r in rule[arm].values()) for arm in rule}
    if met["cot-atual"]:
        return "cot-atual stays"
    return "cot-firme replaces it" if met["cot-firme"] else "neither: cot-atual stays"


def measure(model, items, suites, finishes, done, journal, rows, host):
    base_points = suites["cot-atual"].cli.pilot_configurations([model])
    order = list(ARMS)
    for base in (p for p in base_points if p["prompt_variant"] == "cot"):
        for index, item in enumerate(items):
            # Who goes first rotates, so a warm cache favours no arm.
            turn = index % len(order)
            for arm in order[turn:] + order[:turn]:
                key = (arm, model, base["retriever"], item.id)
                if key in done:
                    continue
                for tries in (1, 2, 3):
                    finishes.clear()
                    config = {**base, "prompt_variant": ARMS[arm]}
                    result = t03.attempt_one(suites[arm], config, item, host, 300.0)
                    if not result["error"]:
                        break
                    say(f"  try {tries} of {arm} broke: {result['error']}")
                    time.sleep(5)
                else:
                    # With a limited reply this is the machine, not the model: nothing is measured.
                    raise RuntimeError(f"attempt broke three times: {result['error']}")
                row = dict(zip(("arm", "model", "retriever", "item"), key))
                row.update(result, tries=tries, finishes=list(finishes))
                row["cut"] = "length" in finishes
                row["repeats"] = row["cut"] and repeats(result["texts"][-1])
                with journal.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows.append(row)
            if (index + 1) % 50 == 0:
                say(f"  {base['retriever']}: {index + 1} of {len(items)} questions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=t03.HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T05")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--items", type=int, help="fewer questions, only to try the program")
    args = parser.parse_args()
    os.environ[t03.KEY_ENV] = "local"  # Ollama ignores it; the suite insists on one
    counts = {m: min(n, args.items or n) for m, n in MODELS.items()}
    problems, rows, models, finishes = [], [], [], []
    report = {
        "task": "T05", "suite": VERSION, "limit": LIMIT, "questions": counts, "firm": FIRM.strip(),
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    try:
        suites, dataset = prepare(args.work)
        for suite in suites.values():
            watch(suite, finishes)
        used = set(json.loads((t03.HERE / "perguntas_ja_usadas.json").read_text("utf-8")))
        most = max(counts.values())
        drawn = suites["cot-atual"].hotpotqa.load_hotpot(dataset, limit=most + len(used), seed=5)
        items = [item for item in drawn if item.id not in used][:most]
        if len(items) != most:
            raise RuntimeError(f"{len(items)} new questions where {most} were expected")
        journal = args.work / "tentativas.jsonl"
        if journal.exists():
            rows = [json.loads(x) for x in journal.read_text("utf-8").splitlines() if x]
            say(f"resuming: {len(rows)} attempts already saved")
        done = {(r["arm"], r["model"], r["retriever"], r["item"]) for r in rows}
        report["machine"] = {
            "gpu": t03.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                            "--format=csv,noheader"])[1],
            "os": platform.platform(),
            "python": platform.python_version(),
            "ollama": t03.run(["ollama", "--version"])[1],
        }
        say(report["machine"])
        for model, count in counts.items():
            say(f"\n== {model}: {count} questions")
            for other in t03.api(args.host, "/api/ps")["models"]:
                t03.api(args.host, "/api/generate", {"model": other["name"], "keep_alive": 0})
            t03.api(args.host, "/api/generate",
                    {"model": model, "prompt": "Say ok.", "stream": False, "keep_alive": "30m"})
            loaded = next(m for m in t03.api(args.host, "/api/ps")["models"] if m["name"] == model)
            models.append({"model": model, "digest": loaded.get("digest"),
                           "gpu_share": round(loaded["size_vram"] / loaded["size"], 3),
                           "context_length": loaded.get("context_length")})
            check_limit(suites["cot-atual"], model, args.host)
            measure(model, items[:count], suites, finishes, done, journal, rows, args.host)
        expected = sum(counts.values()) * 2 * len(ARMS)
        if len(rows) != expected:
            raise RuntimeError(f"{len(rows)} attempts where {expected} were expected")
        report["by_model"], report["differences"] = {}, {}
        rule = {"cot-atual": {}, "cot-firme": {}}
        for model in counts:
            mine = [r for r in rows if r["model"] == model]
            report["by_model"][model] = {
                arm: {**t03.summary(part := [r for r in mine if r["arm"] == arm]),
                      "failures": sum(r["failed"] for r in part),
                      "cut": sum(r["cut"] for r in part),
                      "repeats": sum(r["repeats"] for r in part)}
                for arm in ARMS
            }
            report["differences"][model] = {
                f"{arm} minus zero_shot": {
                    field: difference(mine, arm, "zero_shot", field) for field in ("failed", "f1")
                }
                for arm in rule
            }
            for arm in rule:
                rule[arm][model] = judge(mine, arm)
            say(f"\n{model}")
            for arm, numbers in report["by_model"][model].items():
                say(f"  {arm:10} {json.dumps(numbers)}")
            say(f"  {json.dumps(report['differences'][model])}")
        report["rule"], report["decision"] = rule, decide(rule)
        say(f"\nrule of ADR 0033: {json.dumps(rule)}")
        say(f"decision: {report['decision']}")
    except Exception:
        problems.append(traceback.format_exc())
        say(problems[-1])
    report.update(models=models, problems=problems, attempts=rows,
                  finished=datetime.datetime.now().isoformat(timespec="seconds"))
    say(f"\n{'FAILED' if problems else 'OK'}: {len(rows)} attempts, {len(problems)} problem(s)")
    name = "T05_PARCIAL.json" if problems else "T05_resultado.json"
    t03.deliver(args.results, name, json.dumps(report, indent=1, ensure_ascii=False))
    t03.deliver(args.results, "T05_log.txt", "\n".join(t03.LINES) + "\n")
    if problems:
        t03.deliver(args.results, "T05_FALHOU.txt", "\n\n".join(problems) + "\n")
    else:
        for old in ("T05_FALHOU.txt", "T05_PARCIAL.json"):
            (args.results / old).unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
