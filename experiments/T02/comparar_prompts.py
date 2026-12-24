"""T02: does asking for a short answer lower the error, or only shorten the text?

Suite 0.3.0 and suite 0.4.0 answer the same questions, on the same local models, one right after the
other. The rule that judges the change is in ADR 0029 and was written before any of this ran.
Standard library only. Every attempt is saved at once, so running it again resumes.
"""

import argparse
import datetime
import hashlib
import importlib
import json
import os
import platform
import random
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
ARMS = ("0.3.0", "0.4.0")
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
KEY_ENV = "MOLLM_LOCAL_KEY"
LINES = []


def say(text=""):
    LINES.append(str(text))
    print(str(text).encode("ascii", "replace").decode("ascii"), flush=True)


def run(command, timeout=60):
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
        return done.returncode, (done.stdout or "").strip(), (done.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, "", repr(error)


def api(host, path, payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        host + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class Power(threading.Thread):
    """Samples the card every second, only between start and finish."""

    def __init__(self):
        super().__init__(daemon=True)
        self.watts, self._end, self._from = [], threading.Event(), time.perf_counter()

    def run(self):
        while not self._end.is_set():
            code, out, _ = run(["nvidia-smi", "--query-gpu=power.draw",
                                "--format=csv,noheader,nounits"], timeout=15)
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
        return {"seconds": round(seconds, 1), "samples": len(self.watts),
                "watts_mean": None if mean is None else round(mean, 1)}


def load_suite(folder, version):
    """Import one version of the suite without letting the other one answer for it."""
    for name in [n for n in sys.modules if n.split(".")[0] == "mollm_bench"]:
        del sys.modules[name]
    sys.path.insert(0, str(folder / "src"))
    try:
        importlib.invalidate_caches()
        names = ("cli", "hotpotqa", "pipeline", "providers")
        suite = SimpleNamespace(
            **{n: importlib.import_module(f"mollm_bench.{n}") for n in names})
        found = sys.modules["mollm_bench"].__version__
    finally:
        sys.path.pop(0)
    if found != version:
        raise RuntimeError(f"expected suite {version}, loaded {found}")
    return suite


def prepare(work):
    work.mkdir(parents=True, exist_ok=True)
    suites = {}
    for version in ARMS:
        with zipfile.ZipFile(HERE / f"suite-{version}.zip") as archive:
            archive.extractall(work / version)
        suites[version] = load_suite(work / version, version)
    target = work / DATASET
    if not target.exists() or target.stat().st_size != (HERE / DATASET).stat().st_size:
        shutil.copyfile(HERE / DATASET, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != DATASET_SHA256:
        raise RuntimeError(f"dataset is damaged or still syncing: sha256 {digest}")
    return suites, target


def attempt_one(suite, config, item, host, timeout):
    usages = []

    def transport(url, payload, headers, limit):
        reply = suite.providers._urllib_transport(url, payload, headers, limit)
        usages.append(reply.get("usage") or {})
        return reply

    generator = suite.providers.HTTPGenerator(
        base_url=host + "/v1", model=config["model"], api_key_env=KEY_ENV,
        pricing=suite.providers.Pricing(0.0, 0.0), transport=transport, timeout=timeout)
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
        "output": output, "reference": item.reference, "failed": failed, "error": error,
        "f1": 0.0 if output is None else suite.hotpotqa.token_f1(output, item.reference),
        "em": float(said == reference),
        "contains": float(f" {reference} " in f" {said} "),
        "words": len(said.split()), "latency_s": latency, "calls": len(usages),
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


def compare(rows):
    """Both arms over the same (model, configuration, question) triples."""
    paired = {}
    for row in rows:
        key = (row["model"], row["prompt_variant"], row["retriever"], row["item"])
        paired.setdefault(key, {})[row["suite"]] = row
    paired = {k: v for k, v in paired.items() if len(v) == len(ARMS)}
    if not paired:
        return None
    out = {"pairs": len(paired)}
    for name in ("f1", "em", "contains", "failed", "words", "completion_tokens"):
        out[name] = {arm: round(statistics.fmean(float(v[arm][name]) for v in paired.values()), 3)
                     for arm in ARMS}
    for name in ("f1", "contains"):
        by_item = {}
        for key, both in paired.items():
            by_item.setdefault(key[3], []).append(both["0.4.0"][name] - both["0.3.0"][name])
        means = {item: statistics.fmean(values) for item, values in by_item.items()}
        out[name]["difference"] = round(out[name]["0.4.0"] - out[name]["0.3.0"], 3)
        out[name]["difference_95"] = interval(means)
    return out


def verdict(total):
    """The rule of ADR 0029, applied to the pooled models."""
    return {
        "f1_rises": total["f1"]["0.4.0"] > total["f1"]["0.3.0"],
        "contains_falls_at_most_0.05":
            total["contains"]["0.4.0"] >= total["contains"]["0.3.0"] - 0.05,
        "failures_rise_at_most_2_points":
            total["failed"]["0.4.0"] <= total["failed"]["0.3.0"] + 0.02,
    }


def deliver(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / (name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, folder / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T02")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--items", type=int, default=60)
    parser.add_argument("--idle-seconds", type=float, default=30.0)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    os.environ[KEY_ENV] = "local"  # Ollama ignores it; the suite insists on one

    problems, rows, models = [], [], []
    report = {"task": "T02", "started": datetime.datetime.now().isoformat(timespec="seconds")}
    try:
        suites, dataset = prepare(args.work)
        used = set(json.loads((HERE / "perguntas_ja_usadas.json").read_text(encoding="utf-8")))
        drawn = suites["0.4.0"].hotpotqa.load_hotpot(dataset, limit=args.items + len(used), seed=2)
        items = [item for item in drawn if item.id not in used][: args.items]
        journal = args.work / "tentativas.jsonl"
        if journal.exists():
            rows = [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines() if x]
            say(f"resuming: {len(rows)} attempts already saved")
        key_of = lambda r: (r["suite"], r["model"], r["prompt_variant"], r["retriever"], r["item"])  # noqa: E731
        done = {key_of(row) for row in rows}
        report["machine"] = {
            "gpu": run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                        "--format=csv,noheader"])[1],
            "os": platform.platform(), "python": platform.python_version(),
            "ollama": run(["ollama", "--version"])[1]}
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
                api(args.host, "/api/generate",
                    {"model": model, "prompt": "Say ok.", "stream": False, "keep_alive": "30m"})
                loaded = next(m for m in api(args.host, "/api/ps")["models"]
                              if m["name"] == model)
                fresh = 0
                busy = Power()
                busy.start()
                try:
                    for config in suites["0.4.0"].cli.pilot_configurations([model]):
                        for index, item in enumerate(items):
                            # Who goes first alternates, so a warm cache favours neither arm.
                            for arm in ARMS if index % 2 == 0 else ARMS[::-1]:
                                row = {"suite": arm, "model": model,
                                       "prompt_variant": config["prompt_variant"],
                                       "retriever": config["retriever"], "item": item.id}
                                if key_of(row) in done:
                                    continue
                                row.update(attempt_one(
                                    suites[arm], config, item, args.host, args.timeout))
                                if row["error"]:
                                    raise RuntimeError(f"attempt broke: {row['error']}")
                                with journal.open("a", encoding="utf-8") as file:
                                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                                rows.append(row)
                                fresh += 1
                        say(f"  finished {config['prompt_variant']} {config['retriever']}")
                finally:
                    busy = busy.finish()
                context = loaded.get("context_length")
                mine = [r for r in rows if r["model"] == model]
                if context and max(r["longest_call_tokens"] for r in mine) >= 0.95 * context:
                    problems.append(f"{model}: a call came close to the context limit")
                per_attempt = None
                if fresh and busy["watts_mean"]:
                    per_attempt = round(busy["watts_mean"] * busy["seconds"] / fresh, 1)
                models.append({"model": model, "digest": loaded.get("digest"),
                               "gpu_share": round(loaded["size_vram"] / loaded["size"], 3),
                               "context_length": context, "attempts_this_run": fresh,
                               "idle": idle, "busy": busy, "gpu_joules_per_attempt": per_attempt})
                say(f"  idle {idle['watts_mean']} W, busy {busy['watts_mean']} W, "
                    f"{per_attempt} J per attempt")
            except Exception:
                problems.append(f"{model}: {traceback.format_exc()}")
                say(f"  FAILED\n{traceback.format_exc()}")

        report["by_model"] = {}
        for model in args.models:
            result = compare([r for r in rows if r["model"] == model])
            report["by_model"][model] = result
            if result:
                say(f"\n{model}: F1 {result['f1']}  contains {result['contains']}  "
                    f"words {result['words']}  failed {result['failed']}")
        report["pooled"] = compare(rows)
        if report["pooled"]:
            say(f"\nall models: {json.dumps(report['pooled'])}")
            if not problems:
                report["rule"] = verdict(report["pooled"])
                say(f"rule of ADR 0029: {report['rule']}")
    except Exception:
        problems.append(traceback.format_exc())
        say(f"FAILED\n{traceback.format_exc()}")

    report.update(models=models, problems=problems, attempts=rows,
                  finished=datetime.datetime.now().isoformat(timespec="seconds"))
    say(f"\n{'FAILED' if problems else 'OK'}: {len(rows)} attempts, {len(problems)} problem(s)")
    for problem in problems:
        say(f"- {problem}")
    name = "T02_PARCIAL.json" if problems else "T02_resultado.json"
    deliver(args.results, name, json.dumps(report, indent=1, ensure_ascii=False))
    deliver(args.results, "T02_log.txt", "\n".join(LINES) + "\n")
    if problems:
        deliver(args.results, "T02_FALHOU.txt", "\n\n".join(problems) + "\n")
    else:
        (args.results / "T02_FALHOU.txt").unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
