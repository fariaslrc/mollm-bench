"""Free-tier pilot: starts each run with a model that still has daily quota, waits for the reset."""
import datetime, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request
M = pathlib.Path("C:/Users/fariaslrc/Desktop/mollm-bench"); W = pathlib.Path(__file__).parent / "wt-piloto"
REL = M / "releases/piloto"; URL = "https://generativelanguage.googleapis.com/v1beta/openai"
PRICE = {"gemini-3.1-flash-lite": "0.00025,0.0015", "gemini-3.5-flash-lite": "0.0003,0.0025"}
CEILING, DEADLINE, PAUSE = 1.20, time.time() + 9 * 86400, 300
spent = 0.0911  # list-price value so far, with USD 0.05 allowed for the repetition the reboot cut
def say(*a): print(datetime.datetime.now().strftime("%d/%m %H:%M"), *a, flush=True)
def key(): return (M / ".secrets/gemini.key").read_text().strip()
def lines(name):
    f = REL / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []
def records(model): return sum(r["config"]["model"] == model for r in lines("records.jsonl"))
def probe(model):
    """(state, seconds until reset): ok, day (daily quota gone), key (credential), paid?, wait."""
    q = urllib.request.Request(URL + "/chat/completions", json.dumps({"model": model, "messages": [{"role": "user", "content": "Say ok"}]}).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer " + key()})
    try: urllib.request.urlopen(q, timeout=60).read(); return "ok", 0
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code in (401, 403): return "key", 0
        if e.code == 429 and "PerDay" in body:
            d = re.search(r'"retryDelay": *"(\d+)', body); return "day", int(d[1]) if d else 3600
        return "wait", 0
    except Exception: return "wait", 0
def nap(seconds):
    end = time.time() + seconds  # wall clock: a suspended computer resumes on time or as soon as it wakes
    while time.time() < end: time.sleep(min(30, max(0.1, end - time.time())))
def run(order, left):
    p = subprocess.Popen([sys.executable, "-m", "mollm_bench.cli", "--yes", "--dataset", str(M / "data/raw/hotpot_dev_distractor_v1.json"), "--release", str(REL),
        "--models", *order, *[x for m in order for x in ("--price", f"{m}={PRICE[m]}")],
        "--items", "30", "--seeds", "1", "2", "3", "--repetitions", "3", "--budget", f"{left:.4f}", "--metric", "f1", "--price-basis", "list", "--per-minute", "15", "--timeout", "600",
        "--base-url", URL, "--api-key-env", "GEMINI_API_KEY", "--no-seed", "--notes", "piloto, suite 0.3.0, commit f8f77c6"],
        cwd=W, env={**os.environ, "GEMINI_API_KEY": key(), "PYTHONPATH": str(W / "src"), "PYTHONUNBUFFERED": "1"},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    out = ""
    for line in p.stdout: out += line; say(line.rstrip())
    p.wait(); return out, p.returncode
def main():
    global spent
    while time.time() < DEADLINE:
        todo = [m for m in PRICE if records(m) < 4]
        if not todo: return say("TERMINOU")
        state = {m: probe(m) for m in todo}; say("cota:", {m: s for m, (s, _) in state.items()})
        if any(s == "key" for s, _ in state.values()): return say("PAROU: credencial")
        ready = [m for m in todo if state[m][0] == "ok"]
        if not ready:
            waits = [d + 300 if s == "day" else PAUSE for s, d in state.values()]
            say(f"sem cota agora, volto em {min(waits) / 3600:.1f} h"); nap(min(waits)); continue
        left = CEILING - spent
        if left <= 0.02: return say("PAROU: teto de tabela")
        out, code = run(ready + [m for m in PRICE if m not in ready], left)
        m = re.search(r"spent USD ([\d.]+)(.*)", out.split("planned ")[-1])
        if not m: return say("PAROU: sem resumo, codigo", code)
        spent += float(m[1]); say(f"valor de tabela acumulado USD {spent:.4f}")
        if "stopped by the budget" in m[2]: return say("PAROU: teto de tabela")
        nap(PAUSE)
    say("PAROU: prazo de 9 dias")
if __name__ == "__main__": main()
