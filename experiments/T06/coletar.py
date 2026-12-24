"""T06: does the collection of suite 0.8.0 keep every reply, with real models and a real crash?

Runs the published command against the local Ollama, kills it in the middle of a repetition, runs it
again, and checks what is on disk. A second, tiny collection allows 20 tokens per reply, so that
replies are cut. The rule is in ADR 0036 and was written before any of this ran. Standard library
only. Running it again resumes.
"""

import argparse
import datetime
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "ce270e40967784b1102fe5ed1c56a2acbc63e28b"
MODELS = ("qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b")
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
SEEDS, REPETITIONS = (1, 2), 2
CUT_AT = 20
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
    suite = work / "suite-0.8.0"
    with zipfile.ZipFile(HERE / "suite-0.8.0.zip") as archive:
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


class Command:
    """The published command, as a person would type it."""

    def __init__(self, suite, dataset, work, host):
        self.suite, self.dataset, self.work, self.host = suite, dataset, work, host

    def start(self, release, log, models, items, seeds, repetitions, limit):
        command = [
            sys.executable, "-u", "-m", "mollm_bench.cli",
            "--dataset", str(self.dataset), "--release", str(release), "--models", *models,
            "--items", str(items), "--seeds", *map(str, seeds), "--repetitions", str(repetitions),
            "--budget", "1", "--metric", "f1", "--base-url", f"{self.host}/v1",
            "--api-key-env", "MOLLM_LOCAL_KEY", "--timeout", "300",
            "--max-output-tokens", str(limit),
            "--notes", "T06, local models, nothing charged; the cost is not measured", "--yes",
        ]  # fmt: skip
        for model in models:
            command += ["--price", f"{model}=0,0"]
        environment = dict(
            os.environ,
            PYTHONPATH=str(self.suite / "src"),
            PYTHONUTF8="1",
            MOLLM_LOCAL_KEY="local",  # Ollama ignores it; the suite insists on one
        )
        with log.open("a", encoding="utf-8") as handle:
            return subprocess.Popen(
                command, cwd=self.work, env=environment, stdout=handle, stderr=subprocess.STDOUT
            )


def count_lines(path):
    return path.read_bytes().count(b"\n") if path.exists() else 0


def interrupt(process, release, per_repetition, pause):
    """Kill the collection inside its fourth repetition: one record, one repetition kept."""
    attempts = release / "attempts.jsonl"
    while process.poll() is None and count_lines(attempts) < 3 * per_repetition:
        time.sleep(0.05)
    time.sleep(pause)
    if process.poll() is not None:
        raise RuntimeError("the collection ended before it could be interrupted")
    process.kill()
    process.wait()
    return {
        "attempts": count_lines(attempts),
        "records": count_lines(release / "records.jsonl"),
        "kept_repetitions": count_lines(release / "partial.jsonl"),
        "bytes": attempts.stat().st_size,
        "sha256": digest(attempts),
    }


def follow(process, release, total):
    said = time.monotonic()
    while process.poll() is None:
        time.sleep(0.2)
        if time.monotonic() - said >= 60:
            said = time.monotonic()
            say(f"  {count_lines(release / 'attempts.jsonl')} of {total} attempts")
    return process.returncode


def rows_of(release):
    text = (release / "attempts.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def recompute(rows):
    """The five numbers of one repetition, written again here on purpose."""
    seeds = {}
    for row in rows:
        seeds.setdefault(row["seed"], []).append(row["score"])
    quality = [math.fsum(scores) / len(scores) for scores in seeds.values()]
    mean = math.fsum(quality) / len(quality)
    latency = sorted(row["latency_s"] for row in rows)
    return {
        "error": 1 - mean,
        "instability": math.sqrt(math.fsum((q - mean) ** 2 for q in quality) / len(quality)),
        "cost_per_1k": 1000 * math.fsum(row["cost_usd"] for row in rows) / len(rows),
        "latency_p95": latency[math.ceil(0.95 * len(latency)) - 1],
        "failure_rate": sum(row["failed"] for row in rows) / len(rows),
    }


def follows(release, rows):
    """Every published number, against the arithmetic above."""
    groups = {}
    for row in rows:
        key = json.dumps(row["config"], sort_keys=True), row["repetition"]
        groups.setdefault(key, []).append(row)
    seen = 0
    for line in (release / "records.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        for repetition, stored in enumerate(record["measurements"], start=1):
            again = recompute(groups[json.dumps(record["config"], sort_keys=True), repetition])
            if any(abs(again[name] - stored[name]) > 1e-9 for name in again):
                return False
            seen += 1
    return seen == len(groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T06")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--items", type=int, default=10)
    parser.add_argument("--pause", type=float, default=1.0, help="seconds before the kill")
    args = parser.parse_args()
    problems, checks = [], {}
    report = {
        "task": "T06",
        "suite": COMMIT,
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    main_release, cut_release = args.work / "local-01", args.work / "local-01-corte"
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
        command = Command(suite, dataset, args.work, args.host)
        plan = dict(models=MODELS, items=args.items, seeds=SEEDS, repetitions=REPETITIONS)
        per_repetition = args.items * len(SEEDS)
        total = len(MODELS) * 4 * REPETITIONS * per_repetition

        state = args.work / "interrupcao.json"
        if not state.exists():
            if main_release.exists():  # an earlier run died before its interruption
                stamp = datetime.datetime.now().strftime("%H%M%S")
                main_release.rename(args.work / f"local-01-descartado-{stamp}")
            say(f"\n== collecting {total} attempts, to be interrupted")
            process = command.start(main_release, args.work / "coleta-1.txt", limit=1024, **plan)
            stopped = interrupt(process, main_release, per_repetition, args.pause)
            state.write_text(json.dumps(stopped), encoding="utf-8")
        stopped = json.loads(state.read_text(encoding="utf-8"))
        report["interruption"] = stopped
        say(f"killed on purpose: {json.dumps(stopped)}")
        checks["killed inside a repetition, with one record and work kept"] = (
            stopped["attempts"] == 3 * per_repetition
            and stopped["records"] == 1
            and stopped["kept_repetitions"] == 3
        )

        log = args.work / "coleta-2.txt"
        if not (args.work / "coleta-2.ok").exists():
            say("\n== the same command again")
            process = command.start(main_release, log, limit=1024, **plan)
            code = follow(process, main_release, total)
            say(log.read_text(encoding="utf-8"))
            if code != 0 or count_lines(main_release / "records.jsonl") != len(MODELS) * 4:
                raise RuntimeError(f"the collection did not finish (code {code}); run this again")
            shutil.copyfile(log, args.work / "coleta-2.ok")
        said = (args.work / "coleta-2.ok").read_text(encoding="utf-8")
        checks["the second run reused what was kept"] = (
            f"1 of {REPETITIONS} repetitions already measured" in said and "skipped 1" in said
        )
        with (main_release / "attempts.jsonl").open("rb") as handle:
            start = hashlib.sha256(handle.read(stopped["bytes"])).hexdigest()
        checks["what was kept did not change"] = start == stopped["sha256"]

        rows = rows_of(main_release)
        keys = {
            (json.dumps(r["config"], sort_keys=True), r["repetition"], r["seed"], r["item"])
            for r in rows
        }
        checks[f"{total} attempts, none missing or repeated"] = len(rows) == len(keys) == total

        say(f"\n== a tiny collection cut at {CUT_AT} tokens")
        tiny = dict(models=MODELS[:1], items=2, seeds=(1,), repetitions=1)
        process = command.start(cut_release, args.work / "corte.txt", limit=CUT_AT, **tiny)
        if process.wait() != 0:
            raise RuntimeError((args.work / "corte.txt").read_text(encoding="utf-8"))
        cut_rows = rows_of(cut_release)
        cut = [
            row for row in cut_rows if row["calls"] and row["calls"][-1]["finish_reason"] == "length"
        ]
        checks["a cut reply is a failure, and its text is kept"] = bool(cut) and all(
            row["failed"]
            and row["output"] is None
            and row["calls"][-1]["text"]
            and row["calls"][-1]["output_tokens"] <= CUT_AT
            for row in cut
        )

        before = {p.name: digest(p) for p in cut_release.iterdir()}
        (args.work / "recusa.txt").unlink(missing_ok=True)
        process = command.start(cut_release, args.work / "recusa.txt", limit=1024, **tiny)
        refusal = (process.wait(), (args.work / "recusa.txt").read_text(encoding="utf-8"))
        say(f"\nasked to go on under another limit: code {refusal[0]}, {refusal[1].strip()}")
        checks["another limit is refused, and nothing is touched"] = (
            refusal[0] == 2
            and "max_output_tokens" in refusal[1]
            and before == {p.name: digest(p) for p in cut_release.iterdir()}
        )

        sys.path.insert(0, str(suite / "src"))
        from mollm_bench.hotpotqa import load_hotpot, token_f1
        from mollm_bench.release import check_attempts, read_manifest, space_of

        reference = {item.id: item.reference for item in load_hotpot(dataset)}
        for name, release, mine in (
            ("local-01", main_release, rows), ("local-01-corte", cut_release, cut_rows)
        ):  # fmt: skip
            found = check_attempts(release, space_of(read_manifest(release)))
            say(f"{name}: {found or 'no problem found by the suite'}")
            checks[f"{name}: the suite finds its numbers in its attempts"] = found == ()
            checks[f"{name}: so does this program, on its own"] = follows(release, mine)
            checks[f"{name}: every reply says its text, its end and its tokens"] = all(
                row["calls"]
                and all(
                    call["error"]
                    or (call["text"] is not None and call["finish_reason"] and call["output_tokens"] is not None)
                    for call in row["calls"]
                )
                for row in mine
            )
            checks[f"{name}: the kept answers give the same score again"] = all(
                row["score"]
                == (0.0 if row["failed"] else token_f1(row["output"], reference[row["item"]]))
                for row in mine
            )
            checks[f"{name}: only the release is left"] = (
                {p.name for p in release.iterdir()}
                == {"manifest.json", "records.jsonl", "attempts.jsonl"}
            )  # fmt: skip
        errors = [c["error"] for r in rows for c in r["calls"] if c["error"]]
        size = (main_release / "attempts.jsonl").stat().st_size
        report["described"] = {
            "failures": {m: sum(r["failed"] for r in rows if r["config"]["model"] == m) for m in MODELS},
            "cut": sum(c["finish_reason"] == "length" for r in rows for c in r["calls"]),
            "calls": sum(len(r["calls"]) for r in rows),
            "errors": errors,
            "bytes_per_attempt": round(size / len(rows)),
        }  # fmt: skip
        say(f"\ndescribed, not judged: {json.dumps(report['described'])}")
        for name in ("local-01", "local-01-corte"):
            target = args.results / "T06_releases" / name
            shutil.copytree(args.work / name, target, dirs_exist_ok=True)
    except Exception:
        problems.append(tidy(traceback.format_exc()))
        say(problems[-1])
    for name, right in checks.items():
        say(f"{'yes' if right else 'NO '} {name}")
    met = not problems and all(checks.values())
    report.update(
        checks=checks,
        decision="rule met" if met else "rule not met",
        problems=problems,
        finished=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    say(f"decision: {report['decision']}")
    say(f"\n{'FAILED' if problems else 'OK'}: {len(checks)} checks, {len(problems)} problem(s)")
    args.results.mkdir(parents=True, exist_ok=True)
    name = "T06_PARCIAL.json" if problems else "T06_resultado.json"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (args.results / name).write_text(text, encoding="utf-8")
    (args.results / "T06_log.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    if problems:
        (args.results / "T06_FALHOU.txt").write_text("\n\n".join(problems), encoding="utf-8")
    else:
        for old in ("T06_FALHOU.txt", "T06_PARCIAL.json"):
            (args.results / old).unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
