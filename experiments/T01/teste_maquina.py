"""T01: how fast, and how well, this machine runs small local models on the MOLLM-Bench pipeline.

It uses the suite's own code against a local Ollama. It writes no release: ten questions find
defects and measure speed, they do not compare models. Standard library only.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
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

HERE = Path(__file__).resolve().parent
MODELS = ("qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b")
DATASET = "hotpot_dev_distractor_v1.json"
DATASET_SHA256 = "58bda41b62a200a411b8694571b187c7ac895b7a43a551428624efa20fe4aef7"
CODE_COMMIT = "b00cd6d"
PILOT_ATTEMPTS = 30 * 3 * 3  # items x seeds x repetitions, for one configuration
KEY_ENV = "MOLLM_LOCAL_KEY"
LINES = []


def say(text=""):
    line = str(text)
    LINES.append(line)
    print(line.encode("ascii", "replace").decode("ascii"), flush=True)


def run(command, timeout=60):
    """Output of a command, or the reason there is none. Never raises."""
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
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


class GpuSampler(threading.Thread):
    """Samples power, load and memory of the card, to price local inference later."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples = []
        self._stop_now = threading.Event()

    def run(self):
        while not self._stop_now.is_set():
            code, out, _ = run([
                "nvidia-smi", "--query-gpu=power.draw,utilization.gpu,memory.used",
                "--format=csv,noheader,nounits",
            ], timeout=15)
            if code == 0 and out:
                try:
                    self.samples.append([float(x) for x in out.splitlines()[0].split(",")])
                except ValueError:
                    pass
            self._stop_now.wait(2)

    def finish(self):
        self._stop_now.set()
        self.join(timeout=20)
        if not self.samples:
            return None
        power, load, memory = zip(*self.samples)
        return {
            "samples": len(power),
            "power_w_mean": round(statistics.mean(power), 1),
            "power_w_max": max(power),
            "load_pct_mean": round(statistics.mean(load), 1),
            "memory_mib_max": max(memory),
        }


def prepare(work):
    """Unpack the code and the data outside Google Drive, checking the data arrived whole."""
    work.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(HERE / f"mollm-bench-{CODE_COMMIT}.zip") as archive:
        archive.extractall(work / "code")
    target = work / DATASET
    if not target.exists() or target.stat().st_size != (HERE / DATASET).stat().st_size:
        shutil.copyfile(HERE / DATASET, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != DATASET_SHA256:
        raise RuntimeError(f"dataset is damaged or still syncing: sha256 {digest}")
    sys.path.insert(0, str(work / "code" / "src"))
    return target


def machine():
    code, gpu, error = run([
        "nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
        "--format=csv,noheader",
    ])
    return {
        "gpu": gpu if code == 0 else f"nvidia-smi failed: {error}",
        "cpu": platform.processor(),
        "cores": os.cpu_count(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "ollama": run(["ollama", "--version"])[1],
    }


def measure_model(model, host, items, args):
    from mollm_bench.cli import pilot_configurations
    from mollm_bench.hotpotqa import HotpotQA
    from mollm_bench.pipeline import PipelineRunner
    from mollm_bench.providers import HTTPGenerator, Pricing, _urllib_transport

    installed = {entry["name"] for entry in api(host, "/api/tags")["models"]}
    if model not in installed:
        say(f"  downloading {model} ...")
        code, _, error = run(["ollama", "pull", model], timeout=3 * 3600)
        if code != 0:
            raise RuntimeError(f"ollama pull failed: {error[-500:]}")

    started = time.perf_counter()
    warm = api(host, "/api/generate", {
        "model": model, "prompt": "Count from 1 to 60, separated by spaces.", "stream": False,
        "options": {"temperature": 0, "num_predict": 200},
    })
    load_s = time.perf_counter() - started
    speed = warm["eval_count"] / (warm["eval_duration"] / 1e9)
    loaded = next((m for m in api(host, "/api/ps")["models"] if m["name"] == model), {})
    size = loaded.get("size") or 0
    context = loaded.get("context_length")
    result = {
        "model": model,
        "digest": loaded.get("digest"),
        "quantization": (loaded.get("details") or {}).get("quantization_level"),
        "first_call_s": round(load_s, 1),
        "tokens_per_s": round(speed, 1),
        "size_gb": round(size / 1e9, 2),
        "gpu_share": round(loaded.get("size_vram", 0) / size, 3) if size else None,
        "context_length": context,
        "configurations": [],
    }
    say(f"  {result['tokens_per_s']} tokens/s, {result['size_gb']} GB, "
        f"share on the GPU {result['gpu_share']}, context {context}")

    usages = []

    def transport(url, payload, headers, timeout):
        reply = _urllib_transport(url, payload, headers, timeout)
        usages.append(reply.get("usage") or {})
        return reply

    generator = HTTPGenerator(
        base_url=host + "/v1", model=model, api_key_env=KEY_ENV,
        pricing=Pricing(0.0, 0.0), transport=transport, timeout=args.timeout,
    )
    runner = PipelineRunner(generator)
    task = HotpotQA(items, metric="f1")

    for config in pilot_configurations([model]):
        attempts, repeated = [], 0
        first_call = len(usages)
        for item in items:
            outputs = []
            for _ in range(args.repetitions):
                try:
                    attempt = runner.run(config, item, seed=1)
                    output, latency, failed, error = (
                        attempt.output, attempt.latency_s, attempt.failed, None)
                except Exception as problem:  # recorded, never hidden
                    output, latency, failed, error = None, None, True, repr(problem)
                outputs.append(output)
                attempts.append({
                    "item": item.id, "output": output, "reference": item.reference,
                    "f1": 0.0 if output is None else task.score(item, output),
                    "latency_s": latency, "failed": failed, "error": error,
                })
            repeated += len(set(outputs)) == 1
        calls = usages[first_call:]
        timed = [a["latency_s"] for a in attempts if a["latency_s"] is not None]
        longest = max((u.get("total_tokens", 0) for u in calls), default=0)
        row = {
            "prompt_variant": config["prompt_variant"],
            "retriever": config["retriever"],
            "attempts": len(attempts),
            "calls": len(calls),
            "failures": sum(a["failed"] for a in attempts),
            "error_1_minus_f1": round(1 - statistics.mean(a["f1"] for a in attempts), 3),
            "latency_mean_s": round(statistics.mean(timed), 2) if timed else None,
            "latency_max_s": round(max(timed), 2) if timed else None,
            "items_with_identical_answers": f"{repeated}/{len(items)}",
            "prompt_tokens_mean": round(
                statistics.mean(u.get("prompt_tokens", 0) for u in calls), 1) if calls else None,
            "completion_tokens_mean": round(
                statistics.mean(u.get("completion_tokens", 0) for u in calls), 1)
            if calls else None,
            "longest_call_tokens": longest,
            "near_context_limit": bool(context and longest >= 0.95 * context),
            "raw": attempts,
        }
        result["configurations"].append(row)
        say(f"  {row['prompt_variant']:9} {row['retriever']:5} error {row['error_1_minus_f1']:.3f}  "
            f"failures {row['failures']}/{row['attempts']}  mean {row['latency_mean_s']} s  "
            f"max {row['latency_max_s']} s  identical {row['items_with_identical_answers']}")
    means = [row["latency_mean_s"] for row in result["configurations"]]
    if all(value is not None for value in means):
        result["pilot_hours"] = round(sum(means) * PILOT_ATTEMPTS / 3600, 2)
        say(f"  the pilot design (30 items, 3 seeds, 3 repetitions) would take about "
            f"{result['pilot_hours']} h")
    return result


def deliver(folder, name, text):
    """Write under a temporary name first, so nobody reads half a file."""
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / (name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, folder / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T01")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--items", type=int, default=10)
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    os.environ[KEY_ENV] = "local"  # Ollama ignores it; the suite insists on one
    report = {"task": "T01", "code_commit": CODE_COMMIT,
              "started": datetime.datetime.now().isoformat(timespec="seconds"), "models": []}
    problems = []
    try:
        dataset = prepare(args.work)
        from mollm_bench.hotpotqa import load_hotpot

        items = load_hotpot(dataset, limit=args.items, seed=1)
        report["machine"] = machine()
        for key, value in report["machine"].items():
            say(f"{key}: {value}")
        for model in args.models:
            say(f"\n== {model}")
            sampler = GpuSampler()
            sampler.start()
            try:
                result = measure_model(model, args.host, items, args)
                result["gpu_during"] = sampler.finish()
                say(f"  gpu: {result['gpu_during']}")
                report["models"].append(result)
                if any(row["failures"] == row["attempts"] for row in result["configurations"]):
                    problems.append(f"{model}: a configuration failed on every attempt")
                if any(row["near_context_limit"] for row in result["configurations"]):
                    problems.append(f"{model}: a call came close to the context limit")
            except Exception:
                sampler.finish()
                problems.append(f"{model}: {traceback.format_exc()}")
                say(f"  FAILED\n{traceback.format_exc()}")
            finally:
                try:  # free the card for the next model
                    api(args.host, "/api/generate", {"model": model, "keep_alive": 0}, 60)
                except Exception:
                    pass
    except Exception:
        problems.append(traceback.format_exc())
        say(f"FAILED\n{traceback.format_exc()}")

    report["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    report["problems"] = problems
    say(f"\n{'FAILED' if problems else 'OK'}: {len(report['models'])} of {len(args.models)} "
        f"models measured, {len(problems)} problem(s)")
    for problem in problems:
        say(f"- {problem}")
    text = json.dumps(report, indent=2, ensure_ascii=False)
    deliver(args.work, "T01_resultado.json", text)
    deliver(args.results, "T01_resultado.json", text)
    deliver(args.results, "T01_log.txt", "\n".join(LINES) + "\n")
    if problems:
        deliver(args.results, "T01_FALHOU.txt", "\n\n".join(problems) + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
