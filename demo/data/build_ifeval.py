"""IFEval (google/IFEval, Apache-2.0): verifiable instruction following, scored by the OFFICIAL Google checker
(vendored at a pinned commit in demo/vendor/ifeval/), strict and loose; no judge.

    uv run --group data python data/build_ifeval.py           # download (pinned) + write the sets
    uv run --group data python data/build_ifeval.py --check   # rebuild in memory, compare with disk

No model is called; $0. Written before any IFEval answer exists.

Split rule (fixed before any result exists, seed SEED):
  * The dataset is a single split of 541 prompts (Luca's Notion note: "invent a frozen dev/held-out cut before any
    run"). Dev 40 and held-out 300 are drawn WITHOUT replacement from the same 541; 201 prompts stay unused.
  * Stratified by instruction group (the group of the prompt's FIRST instruction id, e.g. detectable_format,
    length_constraints; 9 groups), proportional allocation with largest remainders. Dev is drawn first, then
    held-out from what is left, so the two cannot overlap.
  * The prompt is sent VERBATIM: IFEval's natural format is the free-form response itself.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "ifeval"
OUT_DEV = HERE / "dev_ifeval.jsonl"
OUT_HELDOUT = HERE / "heldout_ifeval.jsonl"
OUT_MANIFEST = HERE / "ifeval.manifest.json"

SEED = 20261116
DATASET = "google/IFEval"
REV = "966cd89545d6b6acfd7638bc708b98261ca58e84"
SOURCES = {
    "ifeval_input_data.jsonl": (f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/ifeval_input_data.jsonl",
                                "6a85310ca8ce15eff755aa08a3a4ff931c7e273e7515ebb3c492ea85fd8288f2"),
}
N_DEV, N_HELDOUT = 40, 300
METRIC = "ifeval_prompt_strict"


def load() -> list[dict]:
    url, sha = SOURCES["ifeval_input_data.jsonl"]
    return u.read_jsonl(u.fetch(CACHE, "ifeval_input_data.jsonl", url, sha))


def group(rec: dict) -> str:
    return rec["instruction_id_list"][0].split(":")[0]


def allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation, largest remainder, ties by group name (deterministic)."""
    tot = sum(sizes.values())
    raw = {g: n * s / tot for g, s in sizes.items()}
    out = {g: math.floor(v) for g, v in raw.items()}
    rest = n - sum(out.values())
    for g in sorted(raw, key=lambda g: (-(raw[g] - out[g]), g))[:rest]:
        out[g] += 1
    return out


def clean_kwargs(kw: list[dict]) -> list[dict]:
    # the official checker passes only the non-None kwargs to build_description
    return [{k: v for k, v in d.items() if v is not None} for d in kw]


def make_row(set_name: str, n: int, rec: dict) -> dict:
    prefix = {"dev": "dife", "heldout": "hoife"}[set_name]
    return {
        "id": f"{prefix}-{n:04d}", "slice": "ifeval", "set": set_name,
        "split": "train" if set_name == "dev" else "test", "subset": group(rec),
        "prompt": rec["prompt"],
        "expected": None,
        "instruction_id_list": list(rec["instruction_id_list"]),
        "kwargs": clean_kwargs(rec["kwargs"]),
        "n_instructions": len(rec["instruction_id_list"]),
        "label": group(rec),
        "source": "ifeval", "source_split": "train", "source_id": str(rec["key"]),
        "cluster": f"ifeval:{rec['key']}", "rubric": None, "metric": METRIC,
        "domain": "instruction_following", "difficulty": f"{len(rec['instruction_id_list'])}_instr",
        "license": "Apache-2.0",
    }


def build_both() -> tuple[list[dict], list[dict]]:
    recs = load()
    groups = sorted({group(r) for r in recs})
    pool = {g: [r for r in recs if group(r) == g] for g in groups}
    a_dev = allocate({g: len(v) for g, v in pool.items()}, N_DEV)
    dev_src, held_src = [], []
    for g in groups:
        shuffled = u.seeded_sample(pool[g], len(pool[g]), SEED, f"split:{g}", key=lambda r: r["key"])
        dev_src += shuffled[:a_dev[g]]
        pool[g] = shuffled[a_dev[g]:]
    a_held = allocate({g: len(v) for g, v in pool.items()}, N_HELDOUT)
    for g in groups:
        held_src += pool[g][:a_held[g]]
    dev_src.sort(key=lambda r: r["key"])
    held_src.sort(key=lambda r: r["key"])
    dev = [make_row("dev", i, r) for i, r in enumerate(dev_src, 1)]
    held = [make_row("heldout", i, r) for i, r in enumerate(held_src, 1)]
    ov = u.overlap_report(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held


def counts(rows: list[dict]) -> dict:
    by_g, by_n, by_instr = {}, {}, {}
    for r in rows:
        by_g[r["subset"]] = by_g.get(r["subset"], 0) + 1
        by_n[str(r["n_instructions"])] = by_n.get(str(r["n_instructions"]), 0) + 1
        for i in r["instruction_id_list"]:
            by_instr[i] = by_instr.get(i, 0) + 1
    return {"n": len(rows), "by_subset": dict(sorted(by_g.items())), "by_n_instructions": dict(sorted(by_n.items())),
            "n_instructions_total": sum(r["n_instructions"] for r in rows),
            "distinct_instruction_ids": len(by_instr)}


def manifest(dev, held, n_source: int) -> dict:
    return {
        "dataset": DATASET, "license": "Apache-2.0", "revision": REV, "seed": SEED, "n_source": n_source,
        "sizes": {"dev": N_DEV, "heldout": N_HELDOUT, "unused": n_source - N_DEV - N_HELDOUT},
        "stratified_by": "group of the first instruction id (proportional, largest remainder)",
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
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "ifeval")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = manifest(dev, held, len(load()))
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": man["overlap"]}, indent=1))


if __name__ == "__main__":
    main()
