"""The ensaio command, with a stand-in provider instead of a real one.

Run it with ``python examples/ensaio_offline.py``. It is the same path the real run takes, over
the same items, writing the same release, and it calls nobody: the point is to prove the setup
before a key is ever used. The runbook is in ``docs/ensaio.md``.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# So the example runs from a fresh clone, before `pip install -e .`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from mollm_bench.cli import Plan, run_collection
from mollm_bench.task import Attempt

ROOT = Path(__file__).resolve().parent.parent


class StandIn:
    """Answers every prompt the same way, free and fast. It is a wire, not a model."""

    def generate(self, prompt: str, temperature: float, seed: int) -> Attempt:
        return Attempt(output="Answer: Arthur's Magazine", cost_usd=0.0, latency_s=0.2)


def main() -> int:
    release = Path(tempfile.mkdtemp()) / "ensaio"
    plan = Plan(
        dataset=ROOT / "data" / "ensaio" / "itens-de-ensaio.json",
        release=release,
        models=("gemini-x-flash",),
        prices={"gemini-x-flash": (0.0, 0.0)},
        items=1,
        seeds=(1,),
        repetitions=1,
        budget_usd=0.05,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        api_key_env="GEMINI_API_KEY",
        price_basis="list",
        daily_quota=50,
    )

    run_collection(plan, generator_for=lambda model: StandIn(), confirmed=True)

    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    records = (release / "records.jsonl").read_text(encoding="utf-8").splitlines()
    print()
    print(f"modelos no manifesto: {manifest['models']}")
    print(f"base do preco: {manifest['price_basis']}")
    print(f"linhas no release: {len(records)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
