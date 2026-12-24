"""T04: what happens inside the calls of llama3.1:8b that took longer than 300 s in T03?

Sends the same calls in the same order, but streamed, so each silent call shows itself: either the
server keeps writing without end ("runaway") or it stops sending anything ("stalled"). The prompts,
the suites and the order are T03's own code. Standard library only; it resumes if run again.
"""

import argparse
import ctypes
import datetime
import http.client
import json
import os
import threading
import time
import traceback
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import comparar_prompts as t03

MODEL = "llama3.1:8b"
LINES = []


def say(text=""):
    LINES.append(str(text))
    print(str(text).encode("ascii", "replace").decode("ascii"), flush=True)


class Load(threading.Thread):
    """Samples card and processor every second, with the time, for the whole run."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self._last = [], None

    def _cpu(self):
        if os.name != "nt":
            return None
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user)))
        now = (idle.value, kernel.value + user.value)
        last, self._last = self._last, now
        if last is None or now[1] == last[1]:
            return None
        return round(100 * (1 - (now[0] - last[0]) / (now[1] - last[1])), 1)

    def run(self):
        query = "--query-gpu=power.draw,utilization.gpu,clocks.sm"
        while True:
            code, out, _ = t03.run(["nvidia-smi", query, "--format=csv,noheader,nounits"], 15)
            try:
                card = [float(x) for x in out.splitlines()[0].split(",")] if code == 0 else None
            except (ValueError, IndexError):
                card = None
            self.samples.append((time.perf_counter(), card, self._cpu()))
            time.sleep(1)

    def between(self, start, end):
        inside = [s for s in list(self.samples) if start <= s[0] <= end]
        cards = [s[1] for s in inside if s[1]]
        cpus = [s[2] for s in inside if s[2] is not None]
        mean = lambda xs: round(sum(xs) / len(xs), 1) if xs else None  # noqa: E731
        return {
            "samples": len(inside),
            "watts": mean([c[0] for c in cards]),
            "gpu_percent": mean([c[1] for c in cards]),
            "clock_mhz": mean([c[2] for c in cards]),
            "cpu_percent": mean(cpus),
        }


def streamed(calls, load, limits):
    """A transport like the suite's, that watches the reply being written."""

    def transport(timedout, url, payload, headers):
        body = {**payload, "stream": True, "stream_options": {"include_usage": True}}
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
        )
        start = last = time.perf_counter()
        parts, usage, first, gap, kind, detail = [], {}, None, 0.0, "answered", None
        try:
            # The limit is on silence, not on the whole reply.
            with urllib.request.urlopen(request, timeout=limits.silence) as response:
                for raw in response:
                    line = raw.decode("utf-8").strip()
                    if not line.startswith("data:") or line == "data: [DONE]":
                        continue
                    chunk = json.loads(line[5:])
                    usage = chunk.get("usage") or usage
                    text = "".join(
                        (c.get("delta") or {}).get("content") or "" for c in chunk["choices"]
                    )
                    if not text:
                        continue
                    now = time.perf_counter()
                    if first is None:
                        first = now - start
                    else:
                        gap = max(gap, now - last)
                    last = now
                    parts.append(text)
                    if len(parts) >= limits.tokens:
                        kind = "runaway"
                        break
        except (OSError, http.client.HTTPException) as error:
            # URLError is an OSError. A server that drops the call is a finding too.
            reason = getattr(error, "reason", error)
            kind = "stalled" if isinstance(reason, TimeoutError) else "broke"
            detail = None if kind == "stalled" else repr(error)
        end = time.perf_counter()
        text = "".join(parts)
        calls.append(
            {
                "kind": kind,
                "error": detail,
                "seconds": round(end - start, 2),
                "chunks": len(parts),
                "first_token_s": None if first is None else round(first, 2),
                "longest_gap_s": round(gap, 2),
                "prompt_tokens": usage.get("prompt_tokens"),
                "load": load.between(start, end),
                "silence_load": load.between(last, end) if kind == "stalled" else None,
                "text": text if kind != "answered" else text[-200:],
            }
        )
        if kind != "answered":
            raise timedout(f"{kind} after {len(parts)} pieces")
        return {"choices": [{"message": {"content": text}}], "usage": usage}

    return transport


def server_log(minutes_from):
    """What Ollama itself wrote during the run: warnings, errors and slow requests."""
    path = Path(os.environ.get("LOCALAPPDATA", "")) / "Ollama" / "server.log"
    if not path.is_file() or path.stat().st_mtime < minutes_from:
        return []
    words = ("WARN", "ERROR", "context", "shift", "offload", "| 5", "| 499", "truncat", "panic")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    home = str(Path.home())
    return [x.replace(home, "~").replace(home.replace("\\", "\\\\"), "~")[:400]
            for x in lines if any(w in x for w in words)][-400:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=t03.HERE.parent.parent / "2_resultados")
    parser.add_argument("--work", type=Path, default=Path.home() / "mollm-exec" / "T04")
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--items", type=int, default=60)
    parser.add_argument("--silence", type=float, default=90.0)
    parser.add_argument("--tokens", type=int, default=2000)
    args = parser.parse_args()
    os.environ[t03.KEY_ENV] = "local"
    began, problems, rows = time.time(), [], []
    report = {
        "task": "T04",
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
        "limits": {"silence_s": args.silence, "tokens": args.tokens},
    }
    try:
        suites, dataset = t03.prepare(args.work)
        used = set(json.loads((t03.HERE / "perguntas_ja_usadas.json").read_text("utf-8")))
        drawn = suites["cot-0.5.0"].hotpotqa.load_hotpot(
            dataset, limit=args.items + len(used), seed=3
        )
        items = [item for item in drawn if item.id not in used][: args.items]
        journal = args.work / "tentativas.jsonl"
        if journal.exists():
            rows = [json.loads(x) for x in journal.read_text("utf-8").splitlines() if x]
            say(f"resuming: {len(rows)} attempts already saved")
        done = {(r["arm"], r["retriever"], r["item"]) for r in rows}
        report["ollama"] = t03.run(["ollama", "--version"])[1]
        for other in t03.api(args.host, "/api/ps")["models"]:
            t03.api(args.host, "/api/generate", {"model": other["name"], "keep_alive": 0})
        t03.api(
            args.host,
            "/api/generate",
            {"model": MODEL, "prompt": "Say ok.", "stream": False, "keep_alive": "30m"},
        )
        loaded = next(m for m in t03.api(args.host, "/api/ps")["models"] if m["name"] == MODEL)
        report["model"] = {k: loaded.get(k) for k in ("digest", "size", "size_vram",
                                                       "context_length")}
        load, calls = Load(), []
        load.start()
        watch = streamed(calls, load, args)
        for suite in suites.values():
            timedout = suite.providers.Timedout
            suite.providers._urllib_transport = (
                lambda url, payload, headers, limit, error=timedout: watch(
                    error, url, payload, headers
                )
            )
        points = suites["cot-0.5.0"].cli.pilot_configurations([MODEL])
        for base in (p for p in points if p["prompt_variant"] == "cot"):
            for index, item in enumerate(items):
                turn = index % len(t03.ARMS)
                for arm in list(t03.ARMS)[turn:] + list(t03.ARMS)[:turn]:
                    row = {"arm": arm, "retriever": base["retriever"], "item": item.id}
                    if tuple(row.values()) in done:
                        continue
                    config = {**base, "prompt_variant": t03.ARMS[arm][1]}
                    row["tries"] = []
                    for _ in (1, 2):
                        calls.clear()
                        result = t03.attempt_one(suites[arm], config, item, args.host, 300.0)
                        row["tries"].append(list(calls))
                        if not result["error"]:
                            break
                        say(f"  {arm} {base['retriever']} item {index}: {result['error']}")
                        if not calls or calls[-1]["kind"] == "answered":
                            raise RuntimeError(result["error"])
                    if calls[-1]["kind"] == "broke":
                        raise RuntimeError(f"the server broke twice: {calls[-1]['error']}")
                    row["failed"] = result["failed"]
                    with journal.open("a", encoding="utf-8") as file:
                        file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    rows.append(row)
            say(f"  finished {base['retriever']}")
    except Exception:
        problems.append(traceback.format_exc())
        say(problems[-1])
    every = [c for r in rows for t in r["tries"] for c in t]
    report["kinds"] = dict(Counter(c["kind"] for c in every))
    report["kinds_by_arm"] = {
        arm: dict(Counter(c["kind"] for r in rows if r["arm"] == arm for t in r["tries"]
                          for c in t))
        for arm in t03.ARMS
    }
    normal = [c for c in every if c["kind"] == "answered"]
    report["longest_answer_chunks"] = max((c["chunks"] for c in normal), default=None)
    say(f"calls: {report['kinds']}; by arm: {json.dumps(report['kinds_by_arm'])}")
    say(f"longest normal answer: {report['longest_answer_chunks']} pieces")
    for call in every:
        if call["kind"] != "answered":
            brief = {k: v for k, v in call.items() if k != "text"}
            say(f"{json.dumps(brief)} ... {call['text'][-160:]!r}")
    report.update(
        problems=problems,
        server_log=server_log(began),
        attempts=rows,
        finished=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    say(f"\n{'FAILED' if problems else 'OK'}: {len(rows)} attempts, {len(problems)} problem(s)")
    name = "T04_PARCIAL.json" if problems else "T04_resultado.json"
    t03.deliver(args.results, name, json.dumps(report, indent=1, ensure_ascii=False))
    t03.deliver(args.results, "T04_log.txt", "\n".join(LINES) + "\n")
    if problems:
        t03.deliver(args.results, "T04_FALHOU.txt", "\n\n".join(problems) + "\n")
    else:
        (args.results / "T04_FALHOU.txt").unlink(missing_ok=True)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
