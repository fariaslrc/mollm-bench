"""T09: the pilot of the second and third tasks, FinQA and MBPP, thirty configurations each.

Opens an Ollama server of its own, on another port and with 8,192 tokens of context, over the same
model files, and closes it at the end: the settings of the computer do not change. Running this
again resumes. Nothing a model writes is executed here. The rule that reads the result is in ADR
0054 and in scripts/pilot.py, both written before this ran. Standard library only.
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
COMMIT = "7afd6d05eb90a1278a6d069160e1a6ffc4a569fe"
SUITE = "suite-0.15.0"
MODELS = {"qwen2.5:3b": 3.09, "qwen2.5:7b": 7.61, "llama3.1:8b": 8.03}
# The very files the first task was measured with.
DIGESTS = {
    "qwen2.5:3b": "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b",
    "qwen2.5:7b": "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e",
    "llama3.1:8b": "46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e",
}
FILES = {
    "dev.json": "a847fb7e0d61a3125a1e2909852df6b89f1ee64d2c5ff1bf689e332214deee51",
    "mbpp.jsonl": "ccf64ceae9c5403bf50a044cb6d505bfd2a2963ee58338ba268fd65beab92a9f",
    "sanitized-mbpp.json": "ca95deaa9a01ef0a6f439f88bcf0dd3db3563d22f22aad6cae04ebb9a8d8c8e9",
}
CONTEXT, REPLY = 8192, 1024
SEEDS, REPETITIONS = (1, 2), 2
# Release, questions, and what the command needs to know about each task.
TASKS = (
    ("finqa-piloto", 50, ("--task", "finqa", "--dataset", "dev.json")),
    (
        "mbpp-piloto-sem-nota",
        43,
        ("--task", "mbpp", "--dataset", "sanitized-mbpp.json", "--examples", "mbpp.jsonl",
         "--part", "validation"),
    ),
)  # fmt: skip
HOME = str(Path.home())
LINES = []


def configurations():
    """Retrieval at every temperature, and none at zero, for two prompts and three models."""
    return [
        {
            "model": model,
            "prompt_variant": prompt,
            "temperature": temperature,
            "samples": 1,
            "retriever": retriever,
            "top_k": 5,
            "chunk_size": 512,
            "reranker": 0,
            "max_steps": 1,
        }
        for model in MODELS
        for prompt in ("zero_shot", "cot")
        for retriever, temperature in (
            ("bm25", 0.0), ("bm25", 0.3), ("bm25", 0.7), ("bm25", 1.0), ("none", 0.0),
        )
    ]  # fmt: skip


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


def prepare(work):
    work.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(HERE / f"{SUITE}.zip") as archive:
        if archive.comment.decode() != COMMIT:
            raise RuntimeError(f"the suite is not the one of {COMMIT}")
        archive.extractall(work / SUITE)
    for name, expected in FILES.items():
        if not (work / name).exists() or digest(work / name) != expected:
            shutil.copyfile(HERE / name, work / name)
        if digest(work / name) != expected:
            raise RuntimeError(f"{name} is damaged or still syncing")
    (work / "configuracoes.json").write_text(json.dumps(configurations()), encoding="utf-8")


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


def machine(server, version):
    """What ADR 0054 asks before the pilot: the same models, whole on the card, with the context."""
    models = {}
    for model in MODELS:
        server.unload()
        api(server.host, "/api/generate", {"model": model, "prompt": "Say ok.", "stream": False})
        loaded = next(m for m in api(server.host, "/api/ps")["models"] if m["name"] == model)
        share = round(loaded["size_vram"] / loaded["size"], 2)
        if loaded["digest"] != DIGESTS[model]:
            raise RuntimeError(f"{model} is not the file of the first task: {loaded['digest']}")
        if loaded["context_length"] != CONTEXT:
            raise RuntimeError(f"{model} loaded with {loaded['context_length']} tokens")
        if share < 1:
            raise RuntimeError(f"{model} does not fit: only {share:.0%} of it is on the card")
        models[model] = {
            "digest": loaded["digest"],
            "gpu_share": share,
            "context_length": loaded["context_length"],
            "gigabytes": round(loaded["size"] / 1e9, 2),
        }
    try:
        gpu = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=60,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as error:
        gpu = type(error).__name__
    return {
        "ollama": version,
        "models": models,
        "gpu": gpu,
        "os": platform.platform(),
        "python": platform.python_version(),
    }


def command_of(args, server, release, items, task):
    """The published command, as a person would type it."""
    command = [
        sys.executable, "-u", "-m", "mollm_bench.cli", *task,
        "--release", release, "--models", *MODELS, "--configurations", "configuracoes.json",
        "--items", str(items), "--seeds", *map(str, SEEDS), "--repetitions", str(REPETITIONS),
        "--context-length", str(CONTEXT), "--max-output-tokens", str(REPLY),
        # Nothing is charged. The ceiling is over the price for the size, and must never be met.
        "--budget", "100000", "--base-url", f"{server.host}/v1",
        "--api-key-env", "MOLLM_LOCAL_KEY", "--timeout", "300",
        "--notes", "T09, pilot, local models: nothing charged, the cost is the price for the size",
        "--yes",
    ]  # fmt: skip
    for model, billions in MODELS.items():
        command += ["--model-size", f"{model}={billions}"]
    environment = dict(
        os.environ,
        PYTHONPATH=str(args.work / SUITE / "src"),
        PYTHONUTF8="1",
        MOLLM_LOCAL_KEY="local",  # Ollama ignores it; the suite insists on one
    )
    return command, environment


def count_lines(path):
    return path.read_bytes().count(b"\n") if path.exists() else 0


def progress(args, release, total):
    done = count_lines(args.work / release / "attempts.jsonl")
    say(f"  {now()}  {release}: {done} of {total} attempts")
    try:
        args.results.mkdir(parents=True, exist_ok=True)
        (args.results / "T09_andamento.txt").write_text(LINES[-1].strip() + "\n", encoding="utf-8")
    except OSError as error:  # the synced folder may be away; the pilot does not need it
        say(f"  could not write the progress file: {type(error).__name__}")


def collect(args, server, release, items, task):
    """Run the command until every record is there, a few times if the server goes away."""
    points, total = len(configurations()), len(configurations()) * items * len(SEEDS) * REPETITIONS
    command, environment = command_of(args, server, release, items, task)
    records, log = args.work / release / "records.jsonl", args.work / "coleta.txt"
    stuck = 0
    while count_lines(records) < points:
        before = count_lines(args.work / release / "attempts.jsonl")
        if server.process is None or server.process.poll() is not None:
            server.process = None
            server.start()
        with log.open("a", encoding="utf-8") as handle:
            process = subprocess.Popen(
                command, cwd=args.work, env=environment, stdout=handle, stderr=subprocess.STDOUT
            )
            try:
                said = time.monotonic()
                while process.poll() is None:
                    time.sleep(0.5)
                    if time.monotonic() - said >= args.every:
                        said = time.monotonic()
                        progress(args, release, total)
            finally:
                # Two collections writing to one release would ruin it.
                if process.poll() is None:
                    process.kill()
                    process.wait()
        if count_lines(records) >= points:
            break
        end = log.read_text(encoding="utf-8", errors="replace")[-1500:]
        say(f"  {now()}  the command stopped with code {process.returncode}: {end[-300:]}")
        stuck = 0 if count_lines(args.work / release / "attempts.jsonl") > before else stuck + 1
        if process.returncode or stuck > args.patience:
            raise RuntimeError(f"{release} does not advance\n{end}")
        time.sleep(args.wait)
    progress(args, release, total)


def described(path):
    """How many attempts each model made, and why some failed."""
    found = {}
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            mine = found.setdefault(row["config"]["model"], Counter())
            mine["attempts"] += 1
            mine["failures"] += row["failed"]
            mine["server errors"] += any(call["error"] for call in row["calls"])
            longest = max(
                ((c["prompt_tokens"] or 0) + (c["output_tokens"] or 0) for c in row["calls"]),
                default=0,
            )
            mine["longest call"] = max(mine["longest call"], longest)
    return {model: dict(counted) for model, counted in found.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T09")
    parser.add_argument("--ollama", help="the ollama program, if it is not found by itself")
    parser.add_argument("--port", type=int, default=11500, help="where our own server answers")
    parser.add_argument("--usual", default="http://127.0.0.1:11434", help="the usual server")
    parser.add_argument("--every", type=float, default=300, help="seconds between progress lines")
    parser.add_argument("--wait", type=float, default=30, help="seconds to wait after an outage")
    parser.add_argument("--patience", type=int, default=5, help="outages in a row before giving up")
    parser.add_argument("--check", action="store_true", help="look at this computer and stop")
    args = parser.parse_args()
    args.work, args.results = args.work.resolve(), args.results.resolve()
    problems, checks = [], {}
    report = {"task": "T09", "suite": COMMIT, "started": now()}
    stay_awake()
    try:
        prepare(args.work)
        server = Server(args)
        try:
            report["machine"] = machine(server, server.start())
            say(json.dumps(report["machine"], indent=1))
            if args.check:
                say("READY: the three models fit whole on the card with 8,192 tokens")
            else:
                for release, items, task in TASKS:
                    collect(args, server, release, items, task)
        finally:
            server.stop()
        if not args.check:
            sys.path.insert(0, str(args.work / SUITE / "src"))
            from mollm_bench.release import check_attempts, read_manifest, space_of

            report["releases"] = {}
            for release, _, _ in TASKS:
                folder = args.work / release
                found = check_attempts(folder, space_of(read_manifest(folder)))
                checks[f"{release}: the suite finds its numbers in its attempts"] = found == ()
                report["releases"][release] = described(folder / "attempts.jsonl")
                say(f"{release}: {json.dumps(report['releases'][release])}")
                shutil.copytree(folder, args.results / "T09_releases" / release, dirs_exist_ok=True)
    except Exception:
        problems.append(tidy(traceback.format_exc()))
        say(problems[-1])
    args.results.mkdir(parents=True, exist_ok=True)
    if args.check:
        if problems:
            say("NOT READY")
        text = "\n".join(LINES) + "\n"
        (args.results / "T09_conferencia.txt").write_text(text, encoding="utf-8")
        return 1 if problems else 0
    for name, right in checks.items():
        say(f"{'yes' if right else 'NO '} {name}")
        if not right:
            problems.append(name)
    report.update(checks=checks, problems=problems, finished=now())
    say(f"\n{'FAILED' if problems else 'OK'}: {len(checks)} checks, {len(problems)} problem(s)")
    name = "T09_PARCIAL.json" if problems else "T09_resultado.json"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (args.results / name).write_text(text, encoding="utf-8")
    (args.results / "T09_log.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    if problems:
        (args.results / "T09_FALHOU.txt").write_text("\n\n".join(problems), encoding="utf-8")
    else:
        for old in ("T09_FALHOU.txt", "T09_PARCIAL.json", "T09_andamento.txt"):
            (args.results / old).unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
