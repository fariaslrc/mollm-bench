"""How often a second search brings nothing new, with the real queries of T07.

When it brings nothing, the next prompt is the same one, with the same seed: at temperature zero
the model has to answer the same, and asks for the same search until the steps run out.

    python docs/evidence/T15c-buscas-repetidas.py data/raw/hotpot_dev_distractor_v1.json
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mollm_bench.catalogue import study_catalogue  # noqa: E402
from mollm_bench.hotpotqa import load_hotpot  # noqa: E402
from mollm_bench.pipeline import search_request  # noqa: E402
from mollm_bench.retrieval import retrieve  # noqa: E402

items = {item.id: item.payload for item in load_hotpot(sys.argv[1], limit=50, seed=1)}
text = (ROOT / "releases/local-02/attempts.jsonl").read_text(encoding="utf-8")
asked = Counter()
for line in text.splitlines():
    row = json.loads(line)
    query = search_request(row["calls"][0]["text"] or "")
    if query:
        asked[row["item"], query] += 1
print(f"{asked.total()} of 4800 attempts of T07 asked for a search")

configs = study_catalogue(("m",), (0.3, 0.7, 1.0))
settings = Counter(
    (c["top_k"], c["chunk_size"], c["reranker"])
    for c in configs
    if c["retriever"] == "bm25" and c["max_steps"] > 2
)
print(f"{settings.total()} of {len(configs)} pipelines search and have more than two steps\n")
empty = defaultdict(float)
for top_k, chunk, reranker in sorted(settings):
    for (item, query), times in asked.items():
        one = items[item]
        found = [
            {(c.title, c.text) for c in retrieve(one["paragraphs"], q, "bm25", top_k, chunk, reranker)}
            for q in (one["question"], query)
        ]
        empty[top_k, chunk, reranker] += times * (found[1] <= found[0])
for top_k in (1, 3, 5, 10, 20):
    mine = {key: count for key, count in settings.items() if key[0] == top_k}
    share = sum(empty[key] / asked.total() * count for key, count in mine.items())
    print(f"top_k {top_k:2}: {sum(mine.values()):2} pipelines, nothing new in {share / sum(mine.values()):.0%}")
share = sum(empty[key] / asked.total() * count for key, count in settings.items())
print(f"all: nothing new in {share / settings.total():.0%}")
