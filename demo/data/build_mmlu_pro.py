"""MMLU-Pro (TIGER-Lab/MMLU-Pro, MIT): 14-subject multiple choice with up to 10 options (A-J), local exact match
on the letter (scorers_ds.score_mc), no judge.

    uv run --group data python data/build_mmlu_pro.py [--check]

No model is called; $0. Written before any MMLU-Pro answer exists.

Split rule (seed SEED, fixed before any result):
  * Dev 40 from the official VALIDATION split (70 items, 5 per category: the few-shot pool), held-out 300 from TEST.
  * Both stratified by category, proportional to the TEST category sizes (largest remainder); zero overlap by
    question_id and normalized prompt.
  * Prompt = the ARC / QuALITY multiple-choice wrapper with letters A..J in official option order.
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
CACHE = HERE / ".cache" / "mmlu_pro"
OUT_DEV, OUT_HELDOUT, OUT_MANIFEST = HERE / "dev_mmlupro.jsonl", HERE / "heldout_mmlupro.jsonl", HERE / "mmlupro.manifest.json"
SEED = 20261116
DATASET = "TIGER-Lab/MMLU-Pro"
REV = "b189ec765aa7ed75c8acfea42df31fdae71f97be"
HF = f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/data"
SOURCES = {
    "test-00000-of-00001.parquet": (f"{HF}/test-00000-of-00001.parquet",
                                    "0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8"),
    "validation-00000-of-00001.parquet": (f"{HF}/validation-00000-of-00001.parquet",
                                          "139423c23722e480c807ac4a191409a710cfce4eba744c1d641cf88e730e2078"),
}
N_DEV, N_HELDOUT = 40, 300
LETTERS = "ABCDEFGHIJ"
METRIC = "exact_match_letter_aj"


def load(split: str) -> list[dict]:
    name = f"{split}-00000-of-00001.parquet"
    url, sha = SOURCES[name]
    return u.read_parquet(u.fetch(CACHE, name, url, sha))


def format_prompt(question: str, options: list[str]) -> str:
    opts = "\n".join(f"{LETTERS[i]}. {t}" for i, t in enumerate(options))
    return (f"Answer the multiple-choice question.\n\nQuestion: {question.strip()}\n{opts}\n\n"
            "End with one line: 'Final answer: <letter>'.")


def make_row(set_name: str, n: int, split: str, rec: dict) -> dict:
    prefix = {"dev": "dmmp", "heldout": "hommp"}[set_name]
    exp = LETTERS[int(rec["answer_index"])]
    if exp != rec["answer"]:
        raise SystemExit(f"answer/answer_index mismatch on {rec['question_id']}")
    return {"id": f"{prefix}-{n:04d}", "slice": "mmlu_pro", "set": set_name,
            "split": "train" if set_name == "dev" else "test", "subset": rec["category"],
            "prompt": format_prompt(rec["question"], list(rec["options"])), "expected": exp, "label": exp,
            "n_choices": len(rec["options"]), "source": "mmlu_pro", "source_split": split,
            "source_id": str(rec["question_id"]), "origin": rec["src"], "cluster": f"mmlu_pro:{rec['question_id']}",
            "rubric": None, "metric": METRIC, "domain": rec["category"], "difficulty": "mmlu_pro", "license": "MIT"}


def build_both():
    test, val = load("test"), load("validation")
    cats = sorted({r["category"] for r in test})
    sizes = {c: sum(r["category"] == c for r in test) for c in cats}
    a_dev, a_held = allocate(sizes, N_DEV), allocate(sizes, N_HELDOUT)
    dev_src, held_src = [], []
    for c in cats:
        dev_src += u.seeded_sample([r for r in val if r["category"] == c], a_dev[c], SEED, f"dev:{c}",
                                   key=lambda r: r["question_id"])
        held_src += u.seeded_sample([r for r in test if r["category"] == c], a_held[c], SEED, f"heldout:{c}",
                                    key=lambda r: r["question_id"])
    dev_src.sort(key=lambda r: r["question_id"])
    held_src.sort(key=lambda r: r["question_id"])
    dev = [make_row("dev", i, "validation", r) for i, r in enumerate(dev_src, 1)]
    held = [make_row("heldout", i, "test", r) for i, r in enumerate(held_src, 1)]
    ov = u.overlap_report(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held


def counts(rows):
    by = {}
    for r in rows:
        by[r["subset"]] = by.get(r["subset"], 0) + 1
    return {"n": len(rows), "by_subset": dict(sorted(by.items()))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "mmlu_pro")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = {"dataset": DATASET, "license": "MIT", "revision": REV, "seed": SEED, "metric": METRIC, "judge": False,
           "sizes": {"dev": N_DEV, "heldout": N_HELDOUT}, "dev_source_splits": ["validation"],
           "heldout_source_splits": ["test"], "stratified_by": "category, proportional to test sizes",
           "sources": {k: {"url": v[0], "sha256": v[1]} for k, v in SOURCES.items()},
           "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
           "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
           "overlap": u.overlap_report(dev, held)}
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": man["overlap"]}, indent=1))


if __name__ == "__main__":
    main()
