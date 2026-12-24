"""T07: does sampling at a temperature above zero make the error differ between repetitions?

Runs the published command of suite 0.12.0 against the local Ollama, over 24 configurations, and
measures how much the score of one question changes from draw to draw. The rule that turns this
into the temperatures of the catalogue is in ADR 0042 and was written before any of this ran.
Standard library only. Running it again resumes.
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "76b8d5cf0aa129c52b17e476e29e568ec6dcbf4f"
SUITE = "suite-0.12.0"
MODELS = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
PROMPTS = ("zero_shot", "cot")
TEMPERATURES = (0.0, 0.3, 0.7, 1.0)
SEEDS, REPETITIONS, ITEMS = (1, 2), 2, 50
ENOUGH = 0.01  # the rule of ADR 0042: one whole answer in a hundred
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
LINES = []
HOME = str(Path.home())


def tidy(text):
    """The folder of whoever ran this is nobody's business: these files may be published."""
    return str(text).replace(HOME, "~").replace(HOME.replace("\\", "\\\\"), "~")


def say(text=""):
    text = tidy(text)
    LINES.append(text)
    print(text.encode("ascii", "replace").decode("ascii"), flush=True)


def output_of(command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=60)
        return done.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return repr(error)


def api(host, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(host + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read().decode("utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work.mkdir(parents=True, exist_ok=True)
    suite = work / SUITE
    with zipfile.ZipFile(HERE / f"{SUITE}.zip") as archive:
        if archive.comment.decode() != COMMIT:
            raise RuntimeError(f"the suite is not the one of {COMMIT}")
        archive.extractall(suite)
    dataset = work / DATASET
    if not dataset.exists() or digest(dataset) != DATASET_SHA256:
        shutil.copyfile(HERE / DATASET, dataset)
    if digest(dataset) != DATASET_SHA256:
        raise RuntimeError("the dataset is damaged or still syncing")
    return suite, dataset


def know(host, model):
    """Load the model alone and write down exactly which one it is."""
    for other in api(host, "/api/ps")["models"]:
        api(host, "/api/generate", {"model": other["name"], "keep_alive": 0})
    api(host, "/api/generate", {"model": model, "prompt": "Say ok.", "stream": False})
    loaded = next(m for m in api(host, "/api/ps")["models"] if m["name"] == model)
    return {
        "model": model,
        "digest": loaded.get("digest"),
        "gpu_share": round(loaded["size_vram"] / loaded["size"], 3),
        "context_length": loaded.get("context_length"),
    }


def configurations():
    return [
        {
            "model": model, "prompt_variant": prompt, "temperature": temperature, "samples": 1,
            "retriever": "bm25", "top_k": 5, "chunk_size": 512, "reranker": 0, "max_steps": 2,
        }
        for model in MODELS for temperature in TEMPERATURES for prompt in PROMPTS
    ]  # fmt: skip


def command_line(suite, dataset, release, points, items, host):
    """The published command, as a person would type it."""
    command = [
        sys.executable, "-u", "-m", "mollm_bench.cli",
        "--dataset", str(dataset), "--release", str(release), "--models", *MODELS,
        "--configurations", str(points), "--items", str(items),
        "--seeds", *map(str, SEEDS), "--repetitions", str(REPETITIONS),
        "--budget", "50", "--metric", "f1", "--base-url", f"{host}/v1",
        "--api-key-env", "MOLLM_LOCAL_KEY", "--timeout", "300", "--max-output-tokens", "1024",
        "--notes", "T07, local models: nothing charged, the cost is the price for their size",
        "--yes",
    ]  # fmt: skip
    for model, billions in MODELS.items():
        command += ["--model-size", f"{model}={billions}"]
    environment = dict(
        os.environ,
        PYTHONPATH=str(suite / "src"),
        PYTHONUTF8="1",
        MOLLM_LOCAL_KEY="local",  # Ollama ignores it; the suite insists on one
    )
    return command, environment


def count_lines(path):
    return path.read_bytes().count(b"\n") if path.exists() else 0


def collect(command, environment, work, release, total):
    """Run the command until every record is there, as long as each run gets further."""
    attempts, records = release / "attempts.jsonl", release / "records.jsonl"
    wanted = len(MODELS) * len(TEMPERATURES) * len(PROMPTS)
    log = work / "coleta.txt"
    runs = 0
    while count_lines(records) < wanted:
        before, runs = count_lines(attempts), runs + 1
        with log.open("a", encoding="utf-8") as handle:
            process = subprocess.Popen(
                command, cwd=work, env=environment, stdout=handle, stderr=subprocess.STDOUT
            )
            said = time.monotonic()
            while process.poll() is None:
                time.sleep(0.5)
                if time.monotonic() - said >= 300:
                    said = time.monotonic()
                    say(f"  {count_lines(attempts)} of {total} attempts")
        if count_lines(records) < wanted and count_lines(attempts) == before:
            say(log.read_text(encoding="utf-8")[-3000:])
            raise RuntimeError(
                f"the collection stopped (code {process.returncode}); run this again"
            )
    say(f"collected in {runs} run(s) of the command, this time")


def rows_of(release):
    """Every attempt that counts: a repetition cut by a crash runs again, and its last run wins."""
    rows = {}
    for line in (release / "attempts.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        config = row["config"]
        key = config["model"], config["temperature"], config["prompt_variant"]
        rows[key, row["repetition"], row["seed"], row["item"]] = row
    return rows


def spread_by_question(rows, model, temperature):
    """For each question, the variance of its score between draws, averaged over the prompts."""
    scores = {}
    for (config, _, _, item), row in rows.items():
        if config[:2] == (model, temperature):
            scores.setdefault((item, config[2]), []).append(row["score"])
    questions = {}
    for (item, _), drawn in scores.items():
        questions.setdefault(item, []).append(statistics.variance(drawn))
    return [statistics.fmean(both) for both in questions.values()]


def noise(spread, attempts):
    """How far apart the errors of two repetitions of a collection are expected to be."""
    return math.sqrt(statistics.fmean(spread) / attempts)


def interval(spread, attempts):
    """95% over which questions were asked, from 4000 resamples."""
    rng = random.Random(1)
    found = sorted(noise(rng.choices(spread, k=len(spread)), attempts) for _ in range(4000))
    return [round(found[100], 5), round(found[-101], 5)]


def described(rows, model, temperature, prompt):
    """Reported next to the decision, and no part of it."""
    config = model, temperature, prompt
    mine = {key[1:]: row for key, row in rows.items() if key[0] == config}
    errors = [
        1 - statistics.fmean(row["score"] for key, row in mine.items() if key[0] == repetition)
        for repetition in range(1, REPETITIONS + 1)
    ]
    answers = {}
    for (_, _, item), row in mine.items():
        answers.setdefault(item, set()).add(row["output"])
    calls = [call for row in mine.values() for call in row["calls"]]
    return {
        "model": model,
        "temperature": temperature,
        "prompt_variant": prompt,
        "error_by_repetition": [round(error, 4) for error in errors],
        "questions_with_more_than_one_answer": sum(len(found) > 1 for found in answers.values()),
        "failures": sum(row["failed"] for row in mine.values()),
        "calls_per_attempt": round(len(calls) / len(mine), 3),
        "output_tokens": round(statistics.fmean(call["output_tokens"] or 0 for call in calls), 1),
        "seconds_per_attempt": round(statistics.fmean(r["latency_s"] for r in mine.values()), 3),
        "largest_call_tokens": max(
            (call["prompt_tokens"] or 0) + (call["output_tokens"] or 0) for call in calls
        ),
    }


def judge(rows, items):
    """The rule of ADR 0042, and nothing else."""
    attempts = items * len(SEEDS)
    table = []
    for temperature in TEMPERATURES:
        for model in MODELS:
            spread = spread_by_question(rows, model, temperature)
            table.append(
                {
                    "temperature": temperature,
                    "model": model,
                    "noise": round(noise(spread, attempts), 5),
                    "interval_95": interval(spread, attempts),
                    "enough": noise(spread, attempts) >= ENOUGH,
                }
            )
    enter = [
        temperature
        for temperature in TEMPERATURES
        if temperature > 0
        and all(line["enough"] for line in table if line["temperature"] == temperature)
    ]
    return table, enter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T07")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--items", type=int, default=ITEMS, help="fewer only to rehearse")
    args = parser.parse_args()
    problems, checks = [], {}
    report = {
        "task": "T07",
        "suite": COMMIT,
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    release = args.work / "local-02"
    try:
        suite, dataset = prepare(args.work)
        report["machine"] = {
            "gpu": output_of(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                              "--format=csv,noheader"]),
            "os": platform.platform(),
            "python": platform.python_version(),
            "ollama": output_of(["ollama", "--version"]),
        }  # fmt: skip
        say(report["machine"])
        report["models"] = [know(args.host, model) for model in MODELS]
        say(json.dumps(report["models"]))

        points = args.work / "configuracoes.json"
        points.write_text(json.dumps(configurations(), indent=1), encoding="utf-8")
        total = len(configurations()) * args.items * len(SEEDS) * REPETITIONS
        say(f"\n== collecting {total} attempts")
        command, environment = command_line(
            suite, dataset, release, points, args.items, args.host
        )  # fmt: skip
        collect(command, environment, args.work, release, total)

        rows = rows_of(release)
        draws = {}
        for config, _, seed, item in rows:
            draws.setdefault((config, item), set()).add(seed)
        checks[f"{total} attempts, none missing"] = len(rows) == total
        checks["every draw of a question has a seed of its own"] = all(
            len(seeds) == len(SEEDS) * REPETITIONS for seeds in draws.values()
        )
        sys.path.insert(0, str(suite / "src"))
        from mollm_bench.release import check_attempts, read_manifest, space_of

        found = check_attempts(release, space_of(read_manifest(release)))
        say(f"local-02: {found or 'no problem found by the suite'}")
        checks["the suite finds its numbers in its attempts"] = found == ()

        report["noise"], report["temperatures"] = judge(rows, args.items)
        report["described"] = [
            described(rows, model, temperature, prompt)
            for model in MODELS for temperature in TEMPERATURES for prompt in PROMPTS
        ]  # fmt: skip
        say(f"\nnoise between repetitions of {args.items} questions x {len(SEEDS)} seeds")
        for line in report["noise"]:
            low, high = line["interval_95"]
            say(
                f"  {line['temperature']:.1f}  {line['model']:<12} {line['noise']:.4f} "
                f"({low:.4f} to {high:.4f})  {'enough' if line['enough'] else 'not enough'}"
            )
        say("\ndescribed, not judged")
        for line in report["described"]:
            say(f"  {json.dumps(line)}")
        shutil.copytree(release, args.results / "T07_releases" / "local-02", dirs_exist_ok=True)
    except Exception:
        problems.append(tidy(traceback.format_exc()))
        say(problems[-1])
    for name, right in checks.items():
        say(f"{'yes' if right else 'NO '} {name}")
    if problems or not all(checks.values()):
        decision = "none: the data cannot be judged"
    elif args.items != ITEMS:
        decision = "none: this was a rehearsal"
    elif report["temperatures"]:
        kept = ", ".join(map(str, report["temperatures"]))
        decision = f"the catalogue uses temperature 0 and {kept}"
    else:
        decision = "no temperature is noisy enough: no full collection, back to the author"
    report.update(
        checks=checks,
        decision=decision,
        problems=problems,
        finished=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    say(f"decision: {decision}")
    say(f"\n{'FAILED' if problems else 'OK'}: {len(checks)} checks, {len(problems)} problem(s)")
    args.results.mkdir(parents=True, exist_ok=True)
    name = "T07_PARCIAL.json" if problems else "T07_resultado.json"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (args.results / name).write_text(text, encoding="utf-8")
    (args.results / "T07_log.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    if problems:
        (args.results / "T07_FALHOU.txt").write_text("\n\n".join(problems), encoding="utf-8")
    else:
        for old in ("T07_FALHOU.txt", "T07_PARCIAL.json"):
            (args.results / old).unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
