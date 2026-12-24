"""T03: does chain of thought reason again once it is asked to write the reasoning first?

Three published wordings of ``cot``, one wording in reserve and ``zero_shot`` as a reference answer
the same questions on the same local models. The rule that judges them is in ADR 0030 and was
written before any of this ran. Standard library only. Every attempt is saved at once, so running it
again resumes.
"""

import argparse
import datetime
import hashlib
import importlib
import json
import os
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
MODELS = ("qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b")
#: name: (suite version, prompt variant). The reserve differs from cot-0.5.0 in the wording alone.
ARMS = {
    "cot-0.3.0": ("0.3.0", "cot"),
    "cot-0.4.0": ("0.4.0", "cot"),
    "cot-0.5.0": ("0.5.0", "cot"),
    "cot-reserve": ("0.5.0", "cot"),
    "zero_shot": ("0.5.0", "zero_shot"),
}
RESERVE = (
    "First think step by step, writing out your reasoning. Only then, on the last line, write "
)
ANSWER = re.compile(r"answer\s*:", flags=re.IGNORECASE)
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
KEY_ENV = "MOLLM_LOCAL_KEY"
LINES = []


def say(text=""):
    LINES.append(str(text))
    print(str(text).encode("ascii", "replace").decode("ascii"), flush=True)


def run(command, timeout=60):
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return done.returncode, (done.stdout or "").strip(), (done.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, "", repr(error)


def api(host, path, payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        host + path, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class Power(threading.Thread):
    """Samples the card every second, only between start and finish."""

    def __init__(self):
        super().__init__(daemon=True)
        self.watts, self._end, self._from = [], threading.Event(), time.perf_counter()

    def run(self):
        while not self._end.is_set():
            code, out, _ = run(
                ["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
                timeout=15,
            )
            if code == 0:
                try:
                    self.watts.append(float(out.splitlines()[0]))
                except (ValueError, IndexError):
                    pass
            self._end.wait(1)

    def finish(self):
        seconds = time.perf_counter() - self._from
        self._end.set()
        self.join(timeout=20)
        mean = statistics.mean(self.watts) if self.watts else None
        return {
            "seconds": round(seconds, 1),
            "samples": len(self.watts),
            "watts_mean": None if mean is None else round(mean, 1),
        }


def load_suite(folder, version):
    """Import one version of the suite without letting the other one answer for it."""
    for name in [n for n in sys.modules if n.split(".")[0] == "mollm_bench"]:
        del sys.modules[name]
    sys.path.insert(0, str(folder / "src"))
    try:
        importlib.invalidate_caches()
        names = ("cli", "hotpotqa", "pipeline", "providers")
        suite = SimpleNamespace(**{n: importlib.import_module(f"mollm_bench.{n}") for n in names})
        found = sys.modules["mollm_bench"].__version__
    finally:
        sys.path.pop(0)
    if found != version:
        raise RuntimeError(f"expected suite {version}, loaded {found}")
    return suite


def check_prompts(suites):
    """Refuse to measure for an hour if an arm does not ask what its name says."""
    asked = {
        arm: suites[arm].pipeline.build_prompt("Q?", (), variant, False)
        for arm, (_, variant) in ARMS.items()
    }
    expected = {
        "cot-0.3.0": "Think step by step before answering." in asked["cot-0.3.0"]
        and "never a full sentence" not in asked["cot-0.3.0"],
        "cot-0.4.0": "Think step by step before answering." in asked["cot-0.4.0"]
        and "never a full sentence" in asked["cot-0.4.0"],
        "cot-0.5.0": "'Reasoning:'" in asked["cot-0.5.0"],
        "cot-reserve": RESERVE in asked["cot-reserve"]
        and "'Reasoning:'" not in asked["cot-reserve"],
        "zero_shot": "step" not in asked["zero_shot"],
    }
    if not all(expected.values()) or len(set(asked.values())) != len(ARMS):
        raise RuntimeError(f"an arm does not ask what it should: {expected}")


def words_before_answer(text):
    """Words written before the last answer line; none when there is no answer line."""
    marks = list(ANSWER.finditer(text or ""))
    return len(text[: marks[-1].start()].split()) if marks else 0


def prepare(work):
    work.mkdir(parents=True, exist_ok=True)
    suites = {}
    for arm, (version, _) in ARMS.items():
        with zipfile.ZipFile(HERE / f"suite-{version}.zip") as archive:
            archive.extractall(work / version)
        suites[arm] = load_suite(work / version, version)
    reserve = suites["cot-reserve"].pipeline
    reserve._REASONED_FORMAT = RESERVE + reserve._ANSWER_LINE
    check_prompts(suites)
    target = work / DATASET
    if not target.exists() or target.stat().st_size != (HERE / DATASET).stat().st_size:
        shutil.copyfile(HERE / DATASET, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != DATASET_SHA256:
        raise RuntimeError(f"dataset is damaged or still syncing: sha256 {digest}")
    return suites, target


def attempt_one(suite, config, item, host, timeout):
    usages, texts = [], []

    def transport(url, payload, headers, limit):
        reply = suite.providers._urllib_transport(url, payload, headers, limit)
        usages.append(reply.get("usage") or {})
        texts.append(((reply.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
        return reply

    generator = suite.providers.HTTPGenerator(
        base_url=host + "/v1",
        model=config["model"],
        api_key_env=KEY_ENV,
        pricing=suite.providers.Pricing(0.0, 0.0),
        transport=transport,
        timeout=timeout,
    )
    error = None
    try:
        done = suite.pipeline.PipelineRunner(generator).run(config, item, seed=1)
        output, latency, failed = done.output, done.latency_s, done.failed
    except Exception as problem:  # recorded, never hidden
        output, latency, failed, error = None, None, True, repr(problem)
    normal = suite.hotpotqa.normalize_answer
    reference = normal(item.reference)
    said = normal(output or "")
    return {
        "output": output,
        "reference": item.reference,
        "failed": failed,
        "error": error,
        "f1": 0.0 if output is None else suite.hotpotqa.token_f1(output, item.reference),
        "em": float(said == reference),
        "contains": float(f" {reference} " in f" {said} "),
        "words": len((output or "").split()),
        "latency_s": latency,
        "calls": len(usages),
        "reasoning_words": words_before_answer(texts[-1]) if texts else 0,
        "texts": texts,
        "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usages),
        "completion_tokens": sum(u.get("completion_tokens", 0) for u in usages),
        "longest_call_tokens": max((u.get("total_tokens", 0) for u in usages), default=0),
    }


def interval(by_item, draws=4000):
    """95% bootstrap interval of a mean difference, resampling questions."""
    values = list(by_item.values())
    rng = random.Random(1)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(draws))
    return [round(means[int(draws * 0.025)], 3), round(means[int(draws * 0.975)], 3)]


def summary(rows):
    """One arm: means over its attempts."""
    answered = [r["words"] for r in rows if r["output"] is not None]
    out = {"attempts": len(rows)}
    for name in ("f1", "em", "contains", "failed", "completion_tokens", "reasoning_words"):
        out[name] = round(statistics.fmean(float(r[name]) for r in rows), 3)
    out["reasoned"] = round(statistics.fmean(float(r["reasoning_words"] >= 10) for r in rows), 3)
    out["answer_words"] = round(statistics.fmean(answered), 3) if answered else None
    timed = [r["latency_s"] for r in rows if r["latency_s"] is not None]
    out["latency_median_s"] = round(statistics.median(timed), 2) if timed else None
    return out


def by_arm(rows):
    return {arm: summary(mine) for arm in ARMS if (mine := [r for r in rows if r["arm"] == arm])}


def f1_difference(rows, new, old):
    """Mean F1 of ``new`` minus ``old`` over the same (model, retriever, question)."""
    paired = {}
    for row in rows:
        paired.setdefault((row["model"], row["retriever"], row["item"]), {})[row["arm"]] = row["f1"]
    by_item = {}
    for key, arms in paired.items():
        if new in arms and old in arms:
            by_item.setdefault(key[2], []).append(arms[new] - arms[old])
    means = {item: statistics.fmean(values) for item, values in by_item.items()}
    if not means:
        return None
    return {"mean": round(statistics.fmean(means.values()), 3), "interval_95": interval(means)}


def verdict(by_model, arm):
    """The rule of ADR 0030, which every model has to meet on its own."""
    out = {}
    for model, arms in by_model.items():
        new, old = arms[arm], arms["cot-0.4.0"]
        out[model] = {
            "reasoned_at_least_0.90": new["reasoned"] >= 0.90,
            "answer_at_most_5_words": new["answer_words"] is not None and new["answer_words"] <= 5,
            "failures_rise_at_most_2_points": new["failed"] <= old["failed"] + 0.02,
        }
    return {"met": all(all(rules.values()) for rules in out.values()), "by_model": out}


def deliver(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / (name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, folder / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T03")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--items", type=int, default=60)
    parser.add_argument("--idle-seconds", type=float, default=30.0)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    os.environ[KEY_ENV] = "local"  # Ollama ignores it; the suite insists on one

    problems, rows, models = [], [], []
    report = {"task": "T03", "started": datetime.datetime.now().isoformat(timespec="seconds")}
    try:
        suites, dataset = prepare(args.work)
        used = set(json.loads((HERE / "perguntas_ja_usadas.json").read_text(encoding="utf-8")))
        drawn = suites["cot-0.5.0"].hotpotqa.load_hotpot(
            dataset, limit=args.items + len(used), seed=3
        )
        items = [item for item in drawn if item.id not in used][: args.items]
        journal = args.work / "tentativas.jsonl"
        if journal.exists():
            rows = [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines() if x]
            say(f"resuming: {len(rows)} attempts already saved")
        key_of = lambda r: (r["arm"], r["model"], r["retriever"], r["item"])  # noqa: E731
        done = {key_of(row) for row in rows}
        report["machine"] = {
            "gpu": run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader",
                ]
            )[1],
            "os": platform.platform(),
            "python": platform.python_version(),
            "ollama": run(["ollama", "--version"])[1],
        }
        say(report["machine"])
        say(f"{len(items)} questions, none used before")

        for model in args.models:
            say(f"\n== {model}")
            try:
                installed = {m["name"] for m in api(args.host, "/api/tags")["models"]}
                if model not in installed:
                    say("  downloading ...")
                    code, _, error = run(["ollama", "pull", model], timeout=3 * 3600)
                    if code != 0:
                        raise RuntimeError(f"ollama pull failed: {error[-500:]}")
                for other in api(args.host, "/api/ps")["models"]:
                    api(args.host, "/api/generate", {"model": other["name"], "keep_alive": 0})
                time.sleep(min(10, args.idle_seconds))
                idle = Power()
                idle.start()
                time.sleep(args.idle_seconds)
                idle = idle.finish()
                api(
                    args.host,
                    "/api/generate",
                    {"model": model, "prompt": "Say ok.", "stream": False, "keep_alive": "30m"},
                )
                loaded = next(m for m in api(args.host, "/api/ps")["models"] if m["name"] == model)
                fresh = 0
                busy = Power()
                busy.start()
                try:
                    points = suites["cot-0.5.0"].cli.pilot_configurations([model])
                    timeouts = 0
                    for base in (p for p in points if p["prompt_variant"] == "cot"):
                        for index, item in enumerate(items):
                            # Who goes first rotates, so a warm cache favours no arm.
                            turn = index % len(ARMS)
                            for arm in list(ARMS)[turn:] + list(ARMS)[:turn]:
                                config = {**base, "prompt_variant": ARMS[arm][1]}
                                row = {
                                    "arm": arm,
                                    "model": model,
                                    "retriever": config["retriever"],
                                    "item": item.id,
                                }
                                if key_of(row) in done:
                                    continue
                                for tries in (1, 2):
                                    result = attempt_one(
                                        suites[arm], config, item, args.host, args.timeout
                                    )
                                    if not result["error"]:
                                        break
                                    say(f"  try {tries} of {arm} broke: {result['error']}")
                                row.update(result, tries=tries)
                                if row["error"]:
                                    # Twice too slow is the model's own failure; three in a row, or
                                    # anything else, is the machine's, and nothing is measured then.
                                    timeouts += 1
                                    if "longer than" not in row["error"] or timeouts == 3:
                                        raise RuntimeError(f"attempt broke: {row['error']}")
                                else:
                                    timeouts = 0
                                with journal.open("a", encoding="utf-8") as file:
                                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                                rows.append(row)
                                fresh += 1
                        say(f"  finished {base['retriever']}")
                finally:
                    busy = busy.finish()
                context = loaded.get("context_length")
                mine = [r for r in rows if r["model"] == model]
                if (
                    context
                    and max((r["longest_call_tokens"] for r in mine), default=0) >= 0.95 * context
                ):
                    problems.append(f"{model}: a call came close to the context limit")
                per_attempt = None
                if fresh and busy["watts_mean"]:
                    per_attempt = round(busy["watts_mean"] * busy["seconds"] / fresh, 1)
                models.append(
                    {
                        "model": model,
                        "digest": loaded.get("digest"),
                        "gpu_share": round(loaded["size_vram"] / loaded["size"], 3),
                        "context_length": context,
                        "attempts_this_run": fresh,
                        "idle": idle,
                        "busy": busy,
                        "gpu_joules_per_attempt": per_attempt,
                    }
                )
                say(
                    f"  idle {idle['watts_mean']} W, busy {busy['watts_mean']} W, "
                    f"{per_attempt} J per attempt"
                )
            except Exception:
                problems.append(f"{model}: {traceback.format_exc()}")
                say(f"  FAILED\n{traceback.format_exc()}")

        report["by_model"] = {
            model: by_arm([r for r in rows if r["model"] == model]) for model in args.models
        }
        report["by_model_and_retriever"] = {
            f"{model} {kind}": by_arm(
                [r for r in rows if r["model"] == model and r["retriever"] == kind]
            )
            for model in args.models
            for kind in ("none", "bm25")
        }
        report["pooled"] = by_arm(rows)
        report["f1_differences"] = {
            f"cot-0.5.0 minus {old}": f1_difference(rows, "cot-0.5.0", old)
            for old in ("cot-0.4.0", "zero_shot", "cot-reserve")
        }
        for model, arms in report["by_model"].items():
            say(f"\n{model}")
            for arm, numbers in arms.items():
                say(f"  {arm:12} {json.dumps(numbers)}")
        say(f"\nF1, reported and not judged: {json.dumps(report['f1_differences'])}")
        expected = len(args.models) * 2 * len(items) * len(ARMS)
        if not problems and len(rows) != expected:
            problems.append(f"{len(rows)} attempts where {expected} were expected")
        if not problems:
            report["rule"] = {
                a: verdict(report["by_model"], a) for a in ("cot-0.5.0", "cot-reserve")
            }
            for arm, judged in report["rule"].items():
                say(f"rule of ADR 0030, {arm}: {json.dumps(judged)}")
    except Exception:
        problems.append(traceback.format_exc())
        say(f"FAILED\n{traceback.format_exc()}")

    report.update(
        models=models,
        problems=problems,
        attempts=rows,
        finished=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    say(f"\n{'FAILED' if problems else 'OK'}: {len(rows)} attempts, {len(problems)} problem(s)")
    for problem in problems:
        say(f"- {problem}")
    name = "T03_PARCIAL.json" if problems else "T03_resultado.json"
    deliver(args.results, name, json.dumps(report, indent=1, ensure_ascii=False))
    deliver(args.results, "T03_log.txt", "\n".join(LINES) + "\n")
    if problems:
        deliver(args.results, "T03_FALHOU.txt", "\n\n".join(problems) + "\n")
    else:
        (args.results / "T03_FALHOU.txt").unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
