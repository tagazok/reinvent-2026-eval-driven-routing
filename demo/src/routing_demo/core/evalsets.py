"""The three request sets and where their artifacts live. One place, so no script can mix them up (C-1).

  live50   data/demo_live_50.jsonl   50 hand-written synthetic requests. ONLY for the live demo on stage
                                     (Act 1/Act 2) and its cached pass rates. NOT a held-out set, NOT used
                                     for calibration of the held-out pipeline.
  dev      data/dev_calib_v1.jsonl   built by data/build_heldout.py from the TRAIN splits of the public
                                     datasets. The only set allowed for choosing the router threshold T and
                                     for any tuning (prompts, rubric, policy).
  heldout  data/heldout_v1.jsonl     built from the official TEST splits. Evaluated once, with T and the
                                     policy frozen beforehand. Never used to choose anything.
                                     NOTE: already used once (31 Oct 2026) and configs were chosen afterwards.
  heldout_v2 data/heldout_v2.jsonl   FRESH held-out (build_heldout.py --fresh, seed 20261102): TEST rows not in
                                     heldout_v1 nor dev (id + text + CUAD excerpt span). PREPARED, NOT RUN.
  dev_arc    data/dev_arc.jsonl      AI2 ARC dev (train+validation, 20 Easy + 20 Challenge, seed 20261116).
  heldout_arc data/heldout_arc.jsonl AI2 ARC held-out (official test, 150 Easy + 150 Challenge). Exact-match, no judge.
  dev_squad / heldout_squad   SQuAD 2.0 (train 20+20 / validation 150+150 answerable+unanswerable), official EM/F1.
  dev_ifeval / heldout_ifeval IFEval (40 / 300 of the 541 prompts, by instruction group), official checker.
  dev_bcb / heldout_bcb       BigCodeBench v0.1.4 instruct (20+20 / 100+200 hard+other), sandboxed unit tests.
                              (DATASETS-squad.md, DATASETS-ifeval.md, DATASETS-bigcodebench.md; ds_run.py)
"""
from __future__ import annotations

import json

from routing_demo import paths

ROOT = paths.DEMO_ROOT
DATA_DIR = ROOT / "data"

SETS = {
    "live50": DATA_DIR / "demo_live_50.jsonl",
    "dev": DATA_DIR / "dev_calib_v1.jsonl",
    "heldout": DATA_DIR / "heldout_v1.jsonl",
    "heldout_v2": DATA_DIR / "heldout_v2.jsonl",
    # datasets v2 (DATASETS-v2.md): six new request types. heldout_v3 is SEALED: gitignored, rebuilt by
    # data/build_datasets_v2.py, never opened for tuning.
    "dev_v2": DATA_DIR / "dev_v2.jsonl",
    "heldout_v3": DATA_DIR / ".cache" / "v2" / "out" / "heldout_v3.jsonl",
    # AI2 ARC (DATASETS-arc.md): Easy + Challenge, exact-match letter, no judge.
    "dev_arc": DATA_DIR / "dev_arc.jsonl",
    "heldout_arc": DATA_DIR / "heldout_arc.jsonl",
    # SQuAD 2.0 / IFEval / BigCodeBench (ds_run.py): Luna vs Opus, derived Decider criteria, no judge.
    "dev_squad": DATA_DIR / "dev_squad.jsonl",
    "heldout_squad": DATA_DIR / "heldout_squad.jsonl",
    "dev_ifeval": DATA_DIR / "dev_ifeval.jsonl",
    "heldout_ifeval": DATA_DIR / "heldout_ifeval.jsonl",
    "dev_bcb": DATA_DIR / "dev_bcb.jsonl",
    "heldout_bcb": DATA_DIR / "heldout_bcb.jsonl",
    # batch 2 (ds_run.py; DATASETS-<name>.md)
    "dev_mmlupro": DATA_DIR / "dev_mmlupro.jsonl",
    "heldout_mmlupro": DATA_DIR / "heldout_mmlupro.jsonl",
    "dev_bbh": DATA_DIR / "dev_bbh.jsonl",
    "heldout_bbh": DATA_DIR / "heldout_bbh.jsonl",
    "dev_drop": DATA_DIR / "dev_drop.jsonl",
    "heldout_drop": DATA_DIR / "heldout_drop.jsonl",
    "dev_hotpotqa": DATA_DIR / "dev_hotpotqa.jsonl",
    "heldout_hotpotqa": DATA_DIR / "heldout_hotpotqa.jsonl",
    "dev_clinc": DATA_DIR / "dev_clinc.jsonl",
    "heldout_clinc": DATA_DIR / "heldout_clinc.jsonl",
    "dev_banking77": DATA_DIR / "dev_banking77.jsonl",
    "heldout_banking77": DATA_DIR / "heldout_banking77.jsonl",
}
# live50 keeps its historical artifact names, so the cached numbers behind the slides stay where they were.
BENCHMARK_OUT = {
    "live50": DATA_DIR / "benchmark.json",
    "dev": DATA_DIR / "benchmark.dev_calib_v1.json",
    "heldout": DATA_DIR / "benchmark.heldout_v1.json",
    "heldout_v2": DATA_DIR / "benchmark.heldout_v2.json",
}
ROUTER_OUT = {
    "live50": DATA_DIR / "router_decisions.json",
    "dev": DATA_DIR / "router_decisions.dev_calib_v1.json",
    "heldout": DATA_DIR / "router_decisions.heldout_v1.json",
    "heldout_v2": DATA_DIR / "router_decisions.heldout_v2.json",
}
THRESHOLD_FILE = DATA_DIR / "threshold.dev_calib_v1.json"  # written by calibrate.py --set dev, read for held-out

# Slices whose correct routing is "fall back to Large" (the router has no class for them).
FALLBACK_SLICES = {"ambiguous", "out_of_scope"}
ALL_SLICES = ["faq", "extraction", "reasoning", "ambiguous", "out_of_scope"]
V2_SLICES = ["math_hard", "code", "long_doc_qa", "multi_turn", "summarization", "translation"]


def load(name: str) -> list[dict]:
    path = SETS[name]
    if not path.exists():
        raise SystemExit(f"{path} not found. Build it with: uv run --group data python data/build_heldout.py")
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    for r in rows:
        r.setdefault("set", name)
        r.setdefault("cluster", f"{name}:{r['slice']}:{r['id']}")
    return rows


def is_test_split(rows: list[dict]) -> bool:
    return any(r.get("split") == "test" or str(r.get("set", "")).startswith("heldout") for r in rows)
