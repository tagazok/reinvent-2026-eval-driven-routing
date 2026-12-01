"""HotpotQA, distractor setting (hotpotqa/hotpot_qa, CC BY-SA 4.0): multi-hop QA over 10 Wikipedia paragraphs
(2 gold + 8 distractors), scored with the official answer EM/F1 (vendor/hotpot_eval, verbatim), no judge.

    uv run --group data python data/build_hotpotqa.py [--check]

No model is called; $0. Written before any HotpotQA answer exists.

Split rule (seed SEED, fixed before any result):
  * Dev 40 from TRAIN, level 'hard' only (the validation split is all 'hard'); held-out 300 from VALIDATION.
  * Both stratified by question type (bridge / comparison) proportional to validation counts.
  * Zero overlap by id, normalised question, and gold-paragraph title pair.
  * Prompt: the 10 paragraphs in official order ("Title: ..." + sentences joined), question, answer instruction.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402
from build_ifeval import allocate  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "hotpotqa"
OUT_DEV, OUT_HELDOUT = HERE / "dev_hotpotqa.jsonl", HERE / "heldout_hotpotqa.jsonl"
OUT_MANIFEST = HERE / "hotpotqa.manifest.json"
SEED = 20261116
DATASET = "hotpotqa/hotpot_qa"
REV = "1908d6afbbead072334abe2965f91bd2709910ab"
HF = f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/distractor"
SOURCES = {
    "validation-00000-of-00001.parquet": "c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6",
    "train-00000-of-00002.parquet": "76d3bb3048a7cc73c1958107c0c5872a00d7e7d00c105b81e92f6769e7822e68",
    "train-00001-of-00002.parquet": "713661628434fbb19fff7392e2e321e4ed107e3c7c7784d0690946e5f722763f",
}
N_DEV, N_HELDOUT = 40, 300
METRIC = "hotpot_f1>=0.8"
TYPES = ("bridge", "comparison")


def load(prefix: str) -> list[dict]:
    rows = []
    for name, sha in SOURCES.items():
        if name.startswith(prefix):
            rows += u.read_parquet(u.fetch(CACHE, name, f"{HF}/{name}", sha))
    return rows


def format_prompt(rec: dict) -> str:
    paras = "\n\n".join(f"Title: {t}\n{''.join(s).strip()}"
                        for t, s in zip(rec["context"]["title"], rec["context"]["sentences"]))
    return ("Answer the question using the paragraphs below. Some paragraphs are irrelevant.\n\n"
            f"{paras}\n\nQuestion: {rec['question'].strip()}\n\n"
            "Give the shortest answer: a name, a phrase or a number copied from the paragraphs, or yes / no. "
            "End with one line: 'Final answer: <answer>'.")


def gold_titles(rec):
    return tuple(sorted(set(rec["supporting_facts"]["title"])))


def make_row(set_name: str, n: int, split: str, rec: dict) -> dict:
    prefix = {"dev": "dhpqa", "heldout": "hohpqa"}[set_name]
    return {"id": f"{prefix}-{n:04d}", "slice": "hotpotqa", "set": set_name,
            "split": "train" if set_name == "dev" else "test", "subset": rec["type"],
            "prompt": format_prompt(rec), "expected": rec["answer"], "label": rec["type"],
            "source": "hotpotqa", "source_split": split, "source_id": rec["id"], "origin": rec["level"],
            "cluster": "hotpotqa:" + "|".join(gold_titles(rec)), "rubric": None, "metric": METRIC,
            "domain": rec["type"], "difficulty": rec["level"], "license": "CC-BY-SA-4.0"}


def build_both():
    val, train = load("validation"), [r for r in load("train") if r["level"] == "hard"]
    sizes = {t: sum(r["type"] == t for r in val) for t in TYPES}
    a_dev, a_held = allocate(sizes, N_DEV), allocate(sizes, N_HELDOUT)
    held_src, dev_src = [], []
    for t in TYPES:
        held_src += u.seeded_sample([r for r in val if r["type"] == t], a_held[t], SEED, f"heldout:{t}",
                                    key=lambda r: r["id"])
    held_titles = {gold_titles(r) for r in held_src}
    held_q = {u.norm(r["question"]) for r in held_src}
    for t in TYPES:
        pool = [r for r in train if r["type"] == t and gold_titles(r) not in held_titles
                and u.norm(r["question"]) not in held_q]
        dev_src += u.seeded_sample(pool, a_dev[t], SEED, f"dev:{t}", key=lambda r: r["id"])
    dev_src.sort(key=lambda r: r["id"])
    held_src.sort(key=lambda r: r["id"])
    dev = [make_row("dev", i, "train", r) for i, r in enumerate(dev_src, 1)]
    held = [make_row("heldout", i, "validation", r) for i, r in enumerate(held_src, 1)]
    ov = u.overlap_report(dev, held, {
        "gold_title_pair_overlap": len({gold_titles(r) for r in dev_src} & held_titles),
        "question_norm_overlap": len({u.norm(r["question"]) for r in dev_src} & held_q)})
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held, ov, sizes


def counts(rows):
    by = {}
    for r in rows:
        by[r["subset"]] = by.get(r["subset"], 0) + 1
    return {"n": len(rows), "by_subset": dict(sorted(by.items()))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held, ov, sizes = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "hotpotqa")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = {"dataset": DATASET, "config": "distractor", "license": "CC-BY-SA-4.0", "revision": REV, "seed": SEED,
           "metric": METRIC, "judge": False, "sizes": {"dev": N_DEV, "heldout": N_HELDOUT},
           "dev_source_splits": ["train (level=hard)"], "heldout_source_splits": ["validation"],
           "stratified_by": "type, proportional to validation counts", "validation_type_counts": sizes,
           "sources": {k: {"url": f"{HF}/{k}", "sha256": v} for k, v in SOURCES.items()},
           "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
           "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
           "overlap": ov}
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": ov}, indent=1))


if __name__ == "__main__":
    main()
