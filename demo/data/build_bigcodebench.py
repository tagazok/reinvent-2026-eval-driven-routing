"""BigCodeBench (bigcode/bigcodebench, Apache-2.0), INSTRUCT variant, split v0.1.4: library-heavy Python tasks scored
by executing the official unit tests (pass@1) in a no-network sandbox (scorers_ds.bcb_*); no judge.

    uv run --group data python data/build_bigcodebench.py           # download (pinned) + write the sets
    uv run --group data python data/build_bigcodebench.py --check   # rebuild in memory, compare with disk

No model is called; $0. Written before any BigCodeBench answer exists.

Split rule (fixed before any result exists, seed SEED):
  * One versioned split (v0.1.4, 1140 tasks; Luca's Notion note: "pin one versioned split ... and one variant
    (Instruct is closer to the demo's generic prompts)"). There is no train/test split: dev and held-out are
    disjoint draws from the same 1140 tasks.
  * Stratified by BigCodeBench-Hard membership (bigcode/bigcodebench-hard v0.1.4, 148 tasks, same task ids):
    dev 20 hard + 20 other, held-out 100 hard + 200 other. Hard is over-sampled (13% of the pool) because that is
    where a strong tier could matter; per-stratum results are reported, and the overall figure is labelled as
    this mix, not as BigCodeBench-full.
  * The prompt is the official BigCodeBench chat instruction prefix + instruct_prompt (bigcodebench
    provider/utility.py make_raw_chat_prompt, split=instruct, commit COMMIT), no prefill.
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "bigcodebench"
OUT_DEV = HERE / "dev_bcb.jsonl"
OUT_HELDOUT = HERE / "heldout_bcb.jsonl"
OUT_MANIFEST = HERE / "bcb.manifest.json"

SEED = 20261116
DATASET, DATASET_HARD = "bigcode/bigcodebench", "bigcode/bigcodebench-hard"
REV = "b74c0d0bf70d2c0bc459be537895cca163007f1a"
REV_HARD = "298d2cc7b96612e15e47313c3603ee124cee0c1f"
VERSION = "v0.1.4"
COMMIT = "09dd993f46c3fbf3a799465bb96d524edcb0b199"   # bigcode-project/bigcodebench main, prompt prefix source
SOURCES = {
    "full_v0.1.4.parquet": (f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/data/{VERSION}-00000-of-00001.parquet",
                            "d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267"),
    "hard_v0.1.4.parquet": (f"https://huggingface.co/datasets/{DATASET_HARD}/resolve/{REV_HARD}/data/{VERSION}-00000-of-00001.parquet",
                            "73a4270b43feb81abefad7bb1b592937c768ea45c3263bedc1cabd30a9a6ce79"),
}
INSTRUCTION_PREFIX = ("Please provide a self-contained Python script that solves the following problem in a "
                      "markdown code block:")
STRATA = ("hard", "other")
SIZES = {"hard": (20, 100), "other": (20, 200)}
METRIC = "bcb_unit_tests_pass@1"


def format_prompt(instruct_prompt: str) -> str:
    return f"{INSTRUCTION_PREFIX}\n{instruct_prompt.strip()}\n"


def load(name: str) -> list[dict]:
    url, sha = SOURCES[name]
    return u.read_parquet(u.fetch(CACHE, name, url, sha))


def make_row(set_name: str, st: str, n: int, rec: dict) -> dict:
    prefix = {"dev": "dbcb", "heldout": "hobcb"}[set_name]
    libs = sorted(set(ast.literal_eval(rec["libs"]))) if isinstance(rec["libs"], str) else sorted(set(rec["libs"]))
    return {
        "id": f"{prefix}-{st}-{n:04d}", "slice": "bigcodebench", "set": set_name,
        "split": "train" if set_name == "dev" else "test", "subset": st,
        "prompt": format_prompt(rec["instruct_prompt"]),
        "expected": rec["canonical_solution"],
        "code_prompt": rec["code_prompt"], "canonical_solution": rec["canonical_solution"],
        "test": rec["test"], "entry_point": rec["entry_point"], "libs": libs,
        "label": st, "source": "bigcodebench", "source_split": VERSION, "source_id": rec["task_id"],
        "cluster": f"bigcodebench:{rec['task_id']}", "rubric": None, "metric": METRIC,
        "domain": "code", "difficulty": st, "license": "Apache-2.0",
    }


def build_both() -> tuple[list[dict], list[dict]]:
    full = load("full_v0.1.4.parquet")
    hard_ids = {r["task_id"] for r in load("hard_v0.1.4.parquet")}
    missing = hard_ids - {r["task_id"] for r in full}
    if missing:
        raise SystemExit(f"hard task ids not in full: {sorted(missing)[:3]}")
    pool = {"hard": [r for r in full if r["task_id"] in hard_ids],
            "other": [r for r in full if r["task_id"] not in hard_ids]}
    dev, held = [], []
    for st in STRATA:
        shuffled = u.seeded_sample(pool[st], len(pool[st]), SEED, f"split:{st}", key=lambda r: r["task_id"])
        nd, nh = SIZES[st]
        d_src = sorted(shuffled[:nd], key=lambda r: int(r["task_id"].split("/")[-1]))
        h_src = sorted(shuffled[nd:nd + nh], key=lambda r: int(r["task_id"].split("/")[-1]))
        dev += [make_row("dev", st, i, r) for i, r in enumerate(d_src, 1)]
        held += [make_row("heldout", st, i, r) for i, r in enumerate(h_src, 1)]
    dev.sort(key=lambda r: r["id"])
    held.sort(key=lambda r: r["id"])
    ov = u.overlap_report(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held


def counts(rows: list[dict]) -> dict:
    libs = {}
    for r in rows:
        for l in r["libs"]:
            libs[l] = libs.get(l, 0) + 1
    return {"n": len(rows), "by_subset": {s: sum(r["subset"] == s for r in rows) for s in STRATA},
            "distinct_libs": len(libs), "top_libs": dict(sorted(libs.items(), key=lambda x: (-x[1], x[0]))[:15])}


def manifest(dev, held) -> dict:
    return {
        "dataset": DATASET, "dataset_hard": DATASET_HARD, "license": "Apache-2.0", "revision": REV,
        "revision_hard": REV_HARD, "version_split": VERSION, "variant": "instruct", "seed": SEED,
        "prompt_source_commit": COMMIT, "instruction_prefix": INSTRUCTION_PREFIX,
        "sizes": {s: {"dev": SIZES[s][0], "heldout": SIZES[s][1]} for s in STRATA},
        "metric": METRIC, "judge": False,
        "sources": {k: {"url": v[0], "sha256": v[1]} for k, v in SOURCES.items()},
        "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
        "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
        "overlap": u.overlap_report(dev, held),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "bigcodebench")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = manifest(dev, held)
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": man["overlap"]}, indent=1))


if __name__ == "__main__":
    main()
