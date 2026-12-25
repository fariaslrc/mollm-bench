"""T08: the full collection of the first task, 432 configurations measured five times.

Runs the published command of the suite against the local Ollama for about 8 to 11 days. Running
this again resumes. Before every run of the command it checks that the Ollama and the models are
still the ones the collection began with, and mends what a power cut may have left half written.
While it runs, it watches for a server that changed or that fails too often.
The design is in ADR 0042 and in section 3 of docs/protocolo.md, both written before this ran.
Standard library only.
"""

import argparse
import ctypes
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "cf57a7c35cb6b481a41207bb6b25adaf7a03f521"
SUITE = "suite-0.13.0"
MODELS = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
# The very files T07 measured. A name can be published again with other weights.
DIGESTS = {
    "qwen2.5:3b": "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b",
    "qwen2.5:7b": "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e",
    "llama3.1:8b": "46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e",
}
# Seconds of a call with 800 prompt and 100 reply tokens on the RTX 2060, from the line fitted on
# T07, and the days the whole collection was estimated to take there.
RTX_2060 = {"qwen2.5:3b": 1.07, "qwen2.5:7b": 4.06, "llama3.1:8b": 5.78}
DAYS_THERE = (8.3, 10.7)
TEMPERATURES = (0.3, 0.7, 1.0)  # the ones T07 let in; zero is always in the catalogue
CONFIGURATIONS, SEEDS, REPETITIONS, ITEMS = 432, (1, 2), 5, 50
CONTEXT = 4096
# One call the server could not answer is a failure of that attempt (ADR 0034). More than one in
# twenty of a repetition is a sick server, not a model: that repetition is measured again.
FAULTS = 0.05
NAME = "hotpotqa-01"
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
HOME = str(Path.home())
LINES = []


class Changed(RuntimeError):
    """The machine is no longer the one the collection began with. Only the author decides."""


def tidy(text):
    """The folder of whoever ran this is nobody's business: these files may be published."""
    return str(text).replace(HOME, "~").replace(HOME.replace("\\", "\\\\"), "~")


def say(text=""):
    text = tidy(text)
    LINES.append(text)
    print(text.encode("ascii", "replace").decode("ascii"), flush=True)


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def api(host, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(host + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read().decode("utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stay_awake():
    """Ask Windows not to suspend while this program lives."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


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


def machine(host):
    """What must not change from the first attempt to the last."""
    models = {}
    for model in MODELS:
        for other in api(host, "/api/ps")["models"]:
            api(host, "/api/generate", {"model": other["name"], "keep_alive": 0})
        api(host, "/api/generate", {"model": model, "prompt": "Say ok.", "stream": False})
        loaded = next(m for m in api(host, "/api/ps")["models"] if m["name"] == model)
        if loaded["context_length"] < CONTEXT:
            raise Changed(f"{model} loaded with a window of {loaded['context_length']} tokens")
        if loaded["digest"] != DIGESTS[model]:
            raise Changed(f"{model} is not the file that T07 measured: {loaded['digest']}")
        models[model] = {
            "digest": loaded["digest"],
            "gpu_share": round(loaded["size_vram"] / loaded["size"], 2),
            "context_length": loaded["context_length"],
        }
    try:
        gpu = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=60,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as error:
        gpu = type(error).__name__
    return {"ollama": api(host, "/api/version")["version"], "models": models, "gpu": gpu}


def same_machine(work, found):
    """Keep the first machine; refuse to go on if what changes the answers has changed."""
    path = work / "maquina.json"
    if not path.exists():
        path.write_text(json.dumps({"since": now(), **found}, indent=1), encoding="utf-8")
        return
    first = json.loads(path.read_text(encoding="utf-8"))
    changed = [] if first["ollama"] == found["ollama"] else ["ollama"]
    changed += [
        model
        for model in MODELS
        for field in ("digest", "context_length")
        if first["models"][model][field] != found["models"][model][field]
    ]
    if changed:
        raise Changed(
            f"{', '.join(dict.fromkeys(changed))} changed since the collection began: "
            f"it had Ollama {first['ollama']} and now it is {found['ollama']}. Do not go on."
        )
    for field in ("gpu",):
        if first[field] != found[field]:
            say(f"note: {field} was {first[field]} and is {found[field]}")


def speed(host):
    """Seconds of a call of 800 prompt and 100 reply tokens, per model, and the days they imply."""
    text = " ".join(f"The house number {n} is on the left side of the road." for n in range(70))
    seconds = {}
    for model in MODELS:
        ask = {"model": model, "stream": False, "options": {"num_predict": 200, "temperature": 0}}
        rates = []
        for turn in range(4):  # another beginning each time, or the prompt would come from memory
            prompt = f"List {turn}. {text} Write a long story about this road, with many details."
            got = api(host, "/api/generate", {**ask, "prompt": prompt})
            rates.append(
                800 * got["prompt_eval_duration"] / got["prompt_eval_count"] / 1e9
                + 100 * got["eval_duration"] / got["eval_count"] / 1e9
            )
        seconds[model] = round(sum(rates[1:]) / 3, 2)  # the first one includes the loading
    ratio = sum(seconds.values()) / sum(RTX_2060.values())
    return seconds, tuple(round(days * ratio, 1) for days in DAYS_THERE)


def look(args):
    """Say whether this computer can run the collection, and for how long. Collects nothing."""
    try:
        prepare(args.work)
        found = machine(args.host)
        say(json.dumps(found, indent=1))
        seconds, (low, high) = speed(args.host)
    except Exception as error:
        say(f"NOT READY: {type(error).__name__}: {error}")
        ready = False
    else:
        ready = True
        for model, taken in seconds.items():
            say(f"{model:12} {taken:.2f} s a call here, {RTX_2060[model]:.2f} s on the RTX 2060")
        say(f"free disk: {shutil.disk_usage(args.work).free / 1e9:.0f} GB (it needs 2)")
        say(f"READY: the whole collection should take about {low} to {high} days here")
    args.results.mkdir(parents=True, exist_ok=True)
    (args.results / "T08_conferencia.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    return 0 if ready else 1


def readable(path):
    """The lines that are whole JSON; a power cut can leave half a line, or zeros, at the end."""
    if not path.exists():
        return
    with path.open("rb") as handle:
        for raw in handle:
            try:
                row = json.loads(raw)
            except ValueError:
                row = None
            yield raw, row if raw.endswith(b"\n") and isinstance(row, dict) else None


def faulty(row):
    """Whether the server broke during this attempt. A cut reply is the model, and is not this."""
    return any(call["error"] for call in row["calls"])


def mend(release, whole):
    """Leave only whole lines, and no measurement whose attempts did not reach the disk.

    A repetition over ``FAULTS`` goes too. What is dropped is measured again, and nothing is
    deleted: it goes to ``descartado.jsonl``. ``whole`` is how many attempts one repetition has.
    """
    dropped, draws = [], {}

    def rewrite(name, keep):
        path, fresh = release / name, release / f"{name}.novo"
        if not path.exists():
            return
        bad = []
        with fresh.open("wb") as handle:
            for raw, row in readable(path):
                if row is not None and keep(row):
                    handle.write(raw)
                else:
                    bad.append((name, raw.decode("utf-8", "replace")))
        if bad:
            dropped.extend(bad)
            os.replace(fresh, path)
        else:
            fresh.unlink()

    def point(config):
        return json.dumps(config, sort_keys=True)

    def attempt(row):
        drawn = draws.setdefault((point(row["config"]), row["repetition"]), {})
        drawn[row["seed"], row["item"]] = faulty(row)  # run again, the last one wins
        return True

    def sound(key, repetition):
        drawn = draws.get((key, repetition), {})
        return len(drawn) == whole and sum(drawn.values()) <= FAULTS * whole

    rewrite("attempts.jsonl", attempt)
    seen = Counter()

    def backed(row):
        """Its repetitions, counted in the order they were written, are all sound."""
        key = point(row["config"])
        first = seen[key] + 1
        right = all(sound(key, first + index) for index in range(len(row["measurements"])))
        if right:
            seen[key] += len(row["measurements"])
        return right

    rewrite("records.jsonl", backed)
    seen.clear()
    broken = set()

    def kept_partial(row):
        """After one bad repetition the later ones would be counted wrong: drop them too."""
        key = point(row["config"])
        if key in broken or not backed(row):
            broken.add(key)
            return False
        return True

    rewrite("partial.jsonl", kept_partial)
    if dropped:
        with (release / "descartado.jsonl").open("a", encoding="utf-8") as handle:
            for name, text in dropped:
                handle.write(json.dumps({"when": now(), "file": name, "line": text}) + "\n")
        say(f"mended: {len(dropped)} line(s) set aside, to be measured again")
    return len(dropped)


def commands(suite, dataset, release, points, items, host):
    """The two published commands, as a person would type them."""
    catalogue = [
        sys.executable, "-m", "mollm_bench.catalogue", "--models", *MODELS,
        "--temperatures", *map(str, TEMPERATURES), "--out", str(points),
    ]  # fmt: skip
    collection = [
        sys.executable, "-u", "-m", "mollm_bench.cli",
        "--dataset", str(dataset), "--release", str(release), "--models", *MODELS,
        "--configurations", str(points), "--items", str(items),
        "--seeds", *map(str, SEEDS), "--repetitions", str(REPETITIONS),
        # Nothing is charged. The ceiling is over the price for the size, and must never be met.
        "--budget", "100000", "--metric", "f1", "--base-url", f"{host}/v1",
        "--api-key-env", "MOLLM_LOCAL_KEY", "--timeout", "300", "--max-output-tokens", "1024",
        "--notes", "T08, local models: nothing charged, the cost is the price for their size",
        "--yes",
    ]  # fmt: skip
    for model, billions in MODELS.items():
        collection += ["--model-size", f"{model}={billions}"]
    environment = dict(
        os.environ,
        PYTHONPATH=str(suite / "src"),
        PYTHONUTF8="1",
        MOLLM_LOCAL_KEY="local",  # Ollama ignores it; the suite insists on one
    )
    return catalogue, collection, environment


def count_lines(path):
    if not path.exists():
        return 0
    with path.open("rb") as handle:
        return sum(block.count(b"\n") for block in iter(lambda: handle.read(1 << 20), b""))


def progress(results, release, total, started, last=None):
    """A line on the screen, and a file the author can read from the other computer."""
    done, points = (count_lines(release / f) for f in ("attempts.jsonl", "records.jsonl"))
    line = f"{now()}  {done} of {total} attempts, {points} of {CONFIGURATIONS} configurations"
    say(f"  {line}")
    text = f"{line}\nthis run of the program began at {started}\n{last or ''}\n"
    try:
        results.mkdir(parents=True, exist_ok=True)
        (results / "T08_andamento.txt").write_text(text, encoding="utf-8")
    except OSError as error:  # the synced folder may be away; the collection does not need it
        say(f"  could not write the progress file: {type(error).__name__}")


def measured(release):
    """How many repetitions are stored, whole configurations and unfinished ones together."""
    points = Counter()
    for _, row in readable(release / "partial.jsonl"):
        points[json.dumps(row["config"], sort_keys=True)] += len(row["measurements"])
    for _, row in readable(release / "records.jsonl"):
        points[json.dumps(row["config"], sort_keys=True)] = len(row["measurements"])
    return sum(points.values())


class Watch:
    """Reads what the running command appends, to stop it when the server is sick or changed."""

    def __init__(self, args, release):
        self.path, self.host = release / "attempts.jsonl", args.host
        self.first = json.loads((args.work / "maquina.json").read_text(encoding="utf-8"))
        self.limit = FAULTS * args.items * len(SEEDS)
        self.at = self.path.stat().st_size if self.path.exists() else 0
        self.faults = Counter()

    def server_is_sick(self):
        try:
            version = api(self.host, "/api/version")["version"]
        except OSError:
            version = self.first["ollama"]  # an outage is the business of the command
        if version != self.first["ollama"]:
            raise Changed(f"Ollama went from {self.first['ollama']} to {version} while collecting")
        if self.path.exists():
            with self.path.open("rb") as handle:
                handle.seek(self.at)
                for raw in handle:
                    if not raw.endswith(b"\n"):
                        break
                    self.at += len(raw)
                    row = json.loads(raw)
                    key = json.dumps(row["config"], sort_keys=True), row["repetition"]
                    self.faults[key] += faulty(row)
        return max(self.faults.values(), default=0) > self.limit


def back_up(release, results):
    try:
        shutil.copytree(release, results / "T08_releases" / NAME, dirs_exist_ok=True)
    except (OSError, shutil.Error) as error:
        say(f"  could not back up: {type(error).__name__}")


def collect(args, command, environment, release, total, started):
    """Run the command until every record is there. An outage is waited out, up to a limit."""
    records, log = release / "records.jsonl", args.work / "coleta.txt"
    whole = args.items * len(SEEDS)
    stuck = runs = 0
    copied = time.monotonic()
    while True:
        if release.exists():
            mend(release, whole)
        try:
            same_machine(args.work, machine(args.host))  # also after the last attempt
        except Changed:
            raise
        except Exception as error:
            stuck += 1
            say(f"  {now()}  Ollama did not answer: {type(error).__name__}")
            if stuck > args.patience:
                raise RuntimeError("Ollama is not answering; run this again") from error
            time.sleep(args.wait)
            continue
        if count_lines(records) >= CONFIGURATIONS:
            break
        before, runs, sick = measured(release), runs + 1, False
        watch = Watch(args, release)
        with log.open("a", encoding="utf-8") as handle:
            process = subprocess.Popen(
                command, cwd=args.work, env=environment, stdout=handle, stderr=subprocess.STDOUT
            )
            try:
                said = time.monotonic()
                while process.poll() is None and not sick:
                    time.sleep(0.5)
                    if time.monotonic() - said >= args.every:
                        said = time.monotonic()
                        progress(args.results, release, total, started)
                        sick = watch.server_is_sick()
                        if said - copied >= 86400:
                            copied = said
                            back_up(release, args.results)
            finally:
                # Two collections writing to one release would ruin it.
                if process.poll() is None:
                    process.kill()
                    process.wait()
        end = log.read_text(encoding="utf-8", errors="replace")[-1500:]
        if process.returncode == 2:
            raise RuntimeError(f"the suite refused to go on:\n{end}")
        mend(release, whole)
        if count_lines(records) >= CONFIGURATIONS:
            continue
        if sick:
            say(f"  {now()}  the server fails too often: stopped, to measure that part again")
        else:
            say(f"  {now()}  the command stopped with code {process.returncode}: {end[-300:]}")
        stuck = 0 if measured(release) > before else stuck + 1
        if stuck > args.patience:
            raise RuntimeError(f"the collection does not advance; run this again\n{end}")
        time.sleep(args.wait)
    say(f"collected in {runs} run(s) of the command, this time")


def described(release, items):
    """Whether everything is there, and what failed. Read line by line: the file is large."""
    draws, failures, attempts = {}, Counter(), Counter()
    for _, row in readable(release / "attempts.jsonl"):
        config = row["config"]
        key = json.dumps(config, sort_keys=True), row["repetition"], row["seed"], row["item"]
        draws[key] = config["model"], row["failed"]  # a repetition run again: the last one wins
    for model, failed in draws.values():
        attempts[model] += 1
        failures[model] += failed
    total = CONFIGURATIONS * items * len(SEEDS) * REPETITIONS
    return len(draws) == total, {
        model: {"attempts": attempts[model], "failures": failures[model]} for model in MODELS
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T08")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--items", type=int, default=ITEMS, help="fewer only to rehearse")
    parser.add_argument("--every", type=float, default=900, help="seconds between progress lines")
    parser.add_argument("--wait", type=float, default=60, help="seconds to wait after an outage")
    parser.add_argument("--patience", type=int, default=30, help="waits before giving up")
    parser.add_argument("--check", action="store_true", help="look at this computer and stop")
    args = parser.parse_args()
    args.work, args.results = args.work.resolve(), args.results.resolve()
    if args.check:
        return look(args)
    problems, checks, started = [], {}, now()
    report = {"task": "T08", "suite": COMMIT, "started": started}
    release = args.work / NAME
    stay_awake()
    try:
        suite, dataset = prepare(args.work)
        points = args.work / "configuracoes.json"
        catalogue, command, environment = commands(
            suite, dataset, release, points, args.items, args.host
        )
        subprocess.run(catalogue, cwd=args.work, env=environment, check=True)
        listed = json.loads(points.read_text(encoding="utf-8"))
        if len(listed) != CONFIGURATIONS:
            raise RuntimeError(f"the catalogue has {len(listed)} configurations")
        total = CONFIGURATIONS * args.items * len(SEEDS) * REPETITIONS
        say(f"== collecting {total} attempts")
        collect(args, command, environment, release, total, started)

        whole, report["attempts"] = described(release, args.items)
        checks[f"{total} attempts, none missing"] = whole
        sys.path.insert(0, str(suite / "src"))
        from mollm_bench.release import check_attempts, read_manifest, space_of

        found = check_attempts(release, space_of(read_manifest(release)))
        say(f"{NAME}: {found or 'no problem found by the suite'}")
        checks["the suite finds its numbers in its attempts"] = found == ()
        report["machine"] = {
            **json.loads((args.work / "maquina.json").read_text(encoding="utf-8")),
            "os": platform.platform(),
            "python": platform.python_version(),
        }
        report["set_aside"] = count_lines(release / "descartado.jsonl")
        say(json.dumps(report["attempts"]))
        shutil.copytree(release, args.results / "T08_releases" / NAME, dirs_exist_ok=True)
        shutil.copy(points, args.results / "T08_configuracoes.json")
    except Exception:
        problems.append(tidy(traceback.format_exc()))
        say(problems[-1])
    for name, right in checks.items():
        say(f"{'yes' if right else 'NO '} {name}")
        if not right:
            problems.append(name)
    report.update(rehearsal=args.items != ITEMS, checks=checks, problems=problems, finished=now())
    say(f"\n{'FAILED' if problems else 'OK'}: {len(checks)} checks, {len(problems)} problem(s)")
    args.results.mkdir(parents=True, exist_ok=True)
    name = "T08_PARCIAL.json" if problems else "T08_resultado.json"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (args.results / name).write_text(text, encoding="utf-8")
    (args.results / "T08_log.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    if problems:
        (args.results / "T08_FALHOU.txt").write_text("\n\n".join(problems), encoding="utf-8")
    else:
        for old in ("T08_FALHOU.txt", "T08_PARCIAL.json", "T08_andamento.txt"):
            (args.results / old).unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
