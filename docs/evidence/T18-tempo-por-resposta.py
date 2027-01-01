"""How long an answer may be before it leaves `realtime`, read from the first collection.

Fits seconds = a + b * prompt tokens + c * output tokens for each model, over every provider call of
`releases/hotpotqa-01`, and turns two seconds into a number of output tokens. Standard library only.

    python -B docs/evidence/T18-tempo-por-resposta.py
"""

import json
import lzma
from collections import defaultdict

LIMIT_S = 2.0
PROMPTS = (200, 500, 1000, 2000)


def solve(rows, right):
    """Gauss elimination on the 3 by 3 normal equations."""
    table = [[*row, value] for row, value in zip(rows, right, strict=True)]
    for i in range(3):
        pivot = max(range(i, 3), key=lambda r: abs(table[r][i]))
        table[i], table[pivot] = table[pivot], table[i]
        for r in range(3):
            if r != i:
                factor = table[r][i] / table[i][i]
                table[r] = [x - factor * y for x, y in zip(table[r], table[i], strict=True)]
    return [table[i][3] / table[i][i] for i in range(3)]


sums = defaultdict(lambda: [[0.0] * 3 for _ in range(3)])
rights = defaultdict(lambda: [0.0] * 3)
calls = defaultdict(list)
with lzma.open("releases/hotpotqa-01/attempts.jsonl.xz", "rt", encoding="utf-8") as lines:
    for line in lines:
        one = json.loads(line)
        for call in one["calls"]:
            if call["error"] or not call["output_tokens"] or not call["prompt_tokens"]:
                continue
            x = (1.0, call["prompt_tokens"], call["output_tokens"])
            model, y = one["config"]["model"], call["latency_s"]
            for i in range(3):
                rights[model][i] += x[i] * y
                for j in range(3):
                    sums[model][i][j] += x[i] * x[j]
            calls[model].append((x[1], x[2], y))

for model, seen in calls.items():
    a, b, c = solve(sums[model], rights[model])
    errors = sorted(abs(y - (a + b * p + c * o)) for p, o, y in seen)
    print(f"{model}: {len(seen)} calls; {1 / c:.0f} output tokens/s; fixed {a:.3f} s")
    print(f"  error of the fit: median {errors[len(errors) // 2]:.3f} s, "
          f"95% below {errors[int(0.95 * len(errors))]:.3f} s")
    print(f"  longest output seen: {max(o for _, o, _ in seen)} tokens")
    for prompt in PROMPTS:
        room = (LIMIT_S - a - b * prompt) / c
        print(f"  {LIMIT_S:.0f} s with a prompt of {prompt}: up to {room:.0f} output tokens")

records = [json.loads(x) for x in open("releases/hotpotqa-01/records.jsonl", encoding="utf-8")]
groups = defaultdict(lambda: [0, 0])
for record in records:
    config = record["config"]
    p95 = sum(m["latency_p95"] for m in record["measurements"]) / len(record["measurements"])
    key = ("cot" if config["prompt_variant"] == "cot" else "direct", config["samples"])
    groups[key][0] += p95 <= LIMIT_S
    groups[key][1] += 1
print("first task, rows with mean p95 within 2 s:")
for key, (inside, total) in sorted(groups.items()):
    print(f"  {key[0]}, samples {key[1]}: {inside} of {total}")
