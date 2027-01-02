"""T10: the full collections of FinQA and MBPP, 432 configurations measured five times each.

Say which one: ``coletar.py finqa`` or ``coletar.py mbpp``. Each takes days, and running the same
command again resumes. It opens an Ollama server of its own, on another port and with 8,192 tokens
of context, as the pilot T09 did, and closes it at the end. The care with outages and half written
lines is the one of T08. Nothing a model writes is executed here: the answers of MBPP leave without
a grade. The design is in ADRs 0042 and 0054 and in docs/protocolo.md, all written before this ran.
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
COMMIT = "7afd6d05eb90a1278a6d069160e1a6ffc4a569fe"  # the very suite of the pilot
SUITE = "suite-0.15.0"
MODELS = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
# The very files the first task was measured with. A name can be published again with other weights.
DIGESTS = {
    "qwen2.5:3b": "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b",
    "qwen2.5:7b": "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e",
    "llama3.1:8b": "46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e",
}
TEMPERATURES = (0.3, 0.7, 1.0)  # the ones T07 let in; zero is always in the catalogue
CONFIGURATIONS, SEEDS, REPETITIONS, ITEMS = 432, (1, 2), 5, 50
CONTEXT = 8192
# One call the server could not answer is a failure of that attempt (ADR 0034). More than one in
# twenty of a repetition is a sick server, not a model: that repetition is measured again.
FAULTS = 0.05
MBPP_FILES = {
    "mbpp.jsonl": "ccf64ceae9c5403bf50a044cb6d505bfd2a2963ee58338ba268fd65beab92a9f",
    "sanitized-mbpp.json": "ca95deaa9a01ef0a6f439f88bcf0dd3db3563d22f22aad6cae04ebb9a8d8c8e9",
}
# Release, files, what the command needs to know, and the days projected from the pilot.
TASKS = {
    "finqa": (
        "finqa-01",
        {"test.json": "831dbfb2e785dbc227f895ce3f24046433467aec67b09db2bd6ac7692a8a30dc"},
        ("--task", "finqa", "--dataset", "test.json"),
        4,
    ),
    "mbpp": (
        "mbpp-01-sem-nota",
        MBPP_FILES,
        ("--task", "mbpp", "--dataset", "sanitized-mbpp.json", "--examples", "mbpp.jsonl",
         "--part", "test"),
        7,
    ),
}  # fmt: skip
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


def api(host, path, payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(host + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stay_awake():
    """Ask Windows not to suspend while this program lives."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def prepare(work, files):
    work.mkdir(parents=True, exist_ok=True)
    suite = work / SUITE
    with zipfile.ZipFile(HERE / f"{SUITE}.zip") as archive:
        if archive.comment.decode() != COMMIT:
            raise RuntimeError(f"the suite is not the one of {COMMIT}")
        archive.extractall(suite)
    for name, expected in files.items():
        if not (work / name).exists() or digest(work / name) != expected:
            shutil.copyfile(HERE / name, work / name)
        if digest(work / name) != expected:
            raise RuntimeError(f"{name} is damaged or still syncing")
    return suite


def matlab_is_open():
    """The other queue of this computer runs MATLAB, and the time of an answer is measured."""
    if os.name != "nt":
        return False
    try:
        listed = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq MATLAB.exe", "/NH"],
            capture_output=True, timeout=60,
        ).stdout  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return False
    return b"matlab.exe" in listed.lower()


def find_ollama(given):
    installed = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    found = given or shutil.which("ollama") or (str(installed) if installed.exists() else None)
    if not found:
        raise RuntimeError("the ollama program was not found; say where it is with --ollama")
    return [sys.executable, found] if found.endswith(".py") else [found]


class Server:
    """An Ollama of our own. It only answers this computer, and ends with this program."""

    def __init__(self, args):
        self.command, self.work = find_ollama(args.ollama), args.work
        self.host = f"http://127.0.0.1:{args.port}"
        self.usual, self.process = args.usual, None

    def refuse_a_busy_card(self):
        """The time of an answer is measured: nobody else may be using the card."""
        try:
            loaded = [model["name"] for model in api(self.usual, "/api/ps", timeout=5)["models"]]
        except OSError:
            return  # the usual server is closed, and that is fine
        if loaded:
            raise RuntimeError(
                f"the usual Ollama is holding {', '.join(loaded)} on the card: wait for it to "
                "unload, or find out who is using it"
            )

    def start(self):
        try:
            api(self.host, "/api/version", timeout=3)
        except OSError:
            pass
        else:
            raise RuntimeError(f"something already answers at {self.host}: is this running twice?")
        self.refuse_a_busy_card()
        environment = dict(
            os.environ,
            OLLAMA_HOST=self.host.removeprefix("http://"),
            OLLAMA_CONTEXT_LENGTH=str(CONTEXT),
            OLLAMA_NUM_PARALLEL="1",
        )
        with (self.work / "ollama.txt").open("a", encoding="utf-8") as log:
            self.process = subprocess.Popen(
                [*self.command, "serve"], env=environment, stdout=log, stderr=subprocess.STDOUT
            )
        for _ in range(60):
            if self.process.poll() is not None:
                break
            try:
                return api(self.host, "/api/version", timeout=3)["version"]
            except OSError:
                time.sleep(1)
        self.stop()
        raise RuntimeError("our Ollama did not start; its log is in ollama.txt")

    def ensure(self):
        """Open it again if it went away."""
        if self.process is None or self.process.poll() is not None:
            self.process = None
            self.start()

    def unload(self):
        for model in api(self.host, "/api/ps")["models"]:
            api(self.host, "/api/generate", {"model": model["name"], "keep_alive": 0})

    def stop(self):
        """Empty the card first, so that no helper process is left holding it."""
        if self.process is None:
            return
        try:
            self.unload()
            time.sleep(2)
        except (OSError, ValueError, KeyError):
            pass
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.process = None


def machine(server):
    """What must not change from the first attempt to the last."""
    host, models = server.host, {}
    for model in MODELS:
        server.unload()
        api(host, "/api/generate", {"model": model, "prompt": "Say ok.", "stream": False})
        loaded = next(m for m in api(host, "/api/ps")["models"] if m["name"] == model)
        if loaded["context_length"] != CONTEXT:
            raise Changed(f"{model} loaded with a window of {loaded['context_length']} tokens")
        if loaded["digest"] != DIGESTS[model]:
            raise Changed(f"{model} is not the file of the first task: {loaded['digest']}")
        share = round(loaded["size_vram"] / loaded["size"], 2)
        if share < 1:  # it may be somebody else on the card, so this is waited out
            raise RuntimeError(f"{model} does not fit: only {share:.0%} of it is on the card")
        models[model] = {
            "digest": loaded["digest"],
            "gpu_share": share,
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


def look(args):
    """Say whether this computer can run the collection. Collects nothing."""
    ready, server = False, None
    try:
        prepare(args.work, args.files)
        if matlab_is_open():
            raise RuntimeError("MATLAB is open: wait for it to finish")
        server = Server(args)
        server.start()
        say(json.dumps(machine(server), indent=1))
        free = shutil.disk_usage(args.work).free / 1e9
        say(f"free disk: {free:.0f} GB (it needs 3)")
        if free < 3:
            raise RuntimeError("the disk is almost full")
        say(f"READY: {args.task} should take about {args.days} days here, from what the pilot took")
        ready = True
    except Exception as error:
        say(f"NOT READY: {type(error).__name__}: {error}")
    finally:
        if server is not None:
            server.stop()
    args.results.mkdir(parents=True, exist_ok=True)
    text = "\n".join(LINES) + "\n"
    (args.results / f"{args.tag}_conferencia.txt").write_text(text, encoding="utf-8")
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


def commands(args, suite, release, points, host):
    """The two published commands, as a person would type them."""
    catalogue = [
        sys.executable, "-m", "mollm_bench.catalogue", "--models", *MODELS,
        "--temperatures", *map(str, TEMPERATURES), "--out", str(points),
    ]  # fmt: skip
    collection = [
        sys.executable, "-u", "-m", "mollm_bench.cli",
        *args.options, "--release", str(release), "--models", *MODELS,
        "--configurations", str(points), "--items", str(args.items),
        "--seeds", *map(str, SEEDS), "--repetitions", str(REPETITIONS),
        # Nothing is charged. The ceiling is over the price for the size, and must never be met.
        "--budget", "100000", "--context-length", str(CONTEXT), "--base-url", f"{host}/v1",
        "--api-key-env", "MOLLM_LOCAL_KEY", "--timeout", "300", "--max-output-tokens", "1024",
        "--notes", f"{args.tag}, local models: nothing charged, the cost is the price for the size",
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


def progress(args, release, total, started):
    """A line on the screen, and a file the author can read from the other computer."""
    done, points = (count_lines(release / f) for f in ("attempts.jsonl", "records.jsonl"))
    line = f"{now()}  {done} of {total} attempts, {points} of {CONFIGURATIONS} configurations"
    say(f"  {line}")
    if matlab_is_open():
        say(f"  {now()}  note: MATLAB is open, and the times measured now may be longer")
    text = f"{line}\nthis run of the program began at {started}\n"
    try:
        args.results.mkdir(parents=True, exist_ok=True)
        (args.results / f"{args.tag}_andamento.txt").write_text(text, encoding="utf-8")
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

    def __init__(self, args, server, release):
        self.path, self.host = release / "attempts.jsonl", server.host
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


def back_up(args, release):
    try:
        shutil.copytree(release, args.results / "T10_releases" / release.name, dirs_exist_ok=True)
    except (OSError, shutil.Error) as error:
        say(f"  could not back up: {type(error).__name__}")


def collect(args, server, command, environment, release, total, started):
    """Run the command until every record is there. An outage is waited out, up to a limit."""
    records, log = release / "records.jsonl", args.work / "coleta.txt"
    whole = args.items * len(SEEDS)
    stuck = runs = 0
    copied = time.monotonic()
    while True:
        if release.exists():
            mend(release, whole)
        try:
            server.ensure()
            same_machine(args.work, machine(server))  # also after the last attempt
        except Changed:
            raise
        except Exception as error:
            stuck += 1
            say(f"  {now()}  our Ollama is not ready: {type(error).__name__}: {error}")
            if stuck > args.patience:
                raise RuntimeError("Ollama is not answering; run this again") from error
            time.sleep(args.wait)
            continue
        if count_lines(records) >= CONFIGURATIONS:
            break
        before, runs, sick = measured(release), runs + 1, False
        watch = Watch(args, server, release)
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
                        progress(args, release, total, started)
                        sick = watch.server_is_sick()
                        if said - copied >= 86400:
                            copied = said
                            back_up(args, release)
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
    parser.add_argument("task", choices=TASKS, help="which of the two collections")
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T10")
    parser.add_argument("--ollama", help="the ollama program, if it is not found by itself")
    parser.add_argument("--port", type=int, default=11500, help="where our own server answers")
    parser.add_argument("--usual", default="http://127.0.0.1:11434", help="the usual server")
    parser.add_argument("--items", type=int, default=ITEMS, help="fewer only to rehearse")
    parser.add_argument("--every", type=float, default=900, help="seconds between progress lines")
    parser.add_argument("--wait", type=float, default=60, help="seconds to wait after an outage")
    parser.add_argument("--patience", type=int, default=30, help="waits before giving up")
    parser.add_argument("--check", action="store_true", help="look at this computer and stop")
    args = parser.parse_args()
    args.work, args.results = args.work.resolve() / args.task, args.results.resolve()
    args.tag = f"T10_{args.task}"
    name, args.files, args.options, args.days = TASKS[args.task]
    if args.check:
        return look(args)
    problems, checks, started = [], {}, now()
    report = {"task": args.tag, "suite": COMMIT, "started": started}
    release, server = args.work / name, None
    stay_awake()
    try:
        suite = prepare(args.work, args.files)
        if matlab_is_open():
            raise RuntimeError("MATLAB is open: wait for it to finish")
        server = Server(args)
        server.start()
        points = args.work / "configuracoes.json"
        catalogue, command, environment = commands(args, suite, release, points, server.host)
        subprocess.run(catalogue, cwd=args.work, env=environment, check=True)
        listed = json.loads(points.read_text(encoding="utf-8"))
        if len(listed) != CONFIGURATIONS:
            raise RuntimeError(f"the catalogue has {len(listed)} configurations")
        total = CONFIGURATIONS * args.items * len(SEEDS) * REPETITIONS
        say(f"== collecting {total} attempts")
        collect(args, server, command, environment, release, total, started)

        whole, report["attempts"] = described(release, args.items)
        checks[f"{total} attempts, none missing"] = whole
        sys.path.insert(0, str(suite / "src"))
        from mollm_bench.release import check_attempts, read_manifest, space_of

        found = check_attempts(release, space_of(read_manifest(release)))
        say(f"{name}: {found or 'no problem found by the suite'}")
        checks["the suite finds its numbers in its attempts"] = found == ()
        report["machine"] = {
            **json.loads((args.work / "maquina.json").read_text(encoding="utf-8")),
            "os": platform.platform(),
            "python": platform.python_version(),
        }
        report["set_aside"] = count_lines(release / "descartado.jsonl")
        say(json.dumps(report["attempts"]))
        shutil.copytree(release, args.results / "T10_releases" / name, dirs_exist_ok=True)
        shutil.copy(points, args.results / f"{args.tag}_configuracoes.json")
    except Exception:
        problems.append(tidy(traceback.format_exc()))
        say(problems[-1])
    finally:
        if server is not None:
            server.stop()
    for name, right in checks.items():
        say(f"{'yes' if right else 'NO '} {name}")
        if not right:
            problems.append(name)
    report.update(rehearsal=args.items != ITEMS, checks=checks, problems=problems, finished=now())
    say(f"\n{'FAILED' if problems else 'OK'}: {len(checks)} checks, {len(problems)} problem(s)")
    args.results.mkdir(parents=True, exist_ok=True)
    name = f"{args.tag}_{'PARCIAL' if problems else 'resultado'}.json"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (args.results / name).write_text(text, encoding="utf-8")
    (args.results / f"{args.tag}_log.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    if problems:
        (args.results / f"{args.tag}_FALHOU.txt").write_text("\n\n".join(problems), encoding="utf-8")
    else:
        for old in ("FALHOU.txt", "PARCIAL.json", "andamento.txt"):
            (args.results / f"{args.tag}_{old}").unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
