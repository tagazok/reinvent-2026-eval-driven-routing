"""DROP (Dua et al. 2019, CC BY-SA 4.0): discrete reasoning over paragraphs (counting, arithmetic, dates, multi-span),
scored locally with the official DROP evaluator (vendor/drop_eval, verbatim), no judge.

    uv run --group data python data/build_drop.py [--check]

No model is called; $0. Written before any DROP answer exists.

Source: the official release zip (allennlp S3), not the Hub mirror: the Hub copy merges `answer` and
`validated_answers` into one span list, which the official metric cannot use.

Split rule (seed SEED, fixed before any result; brief: "train for dev, part of validation for held-out"):
  * One question per passage: per passage, a seeded pick among its questions.
  * Dev 40 from TRAIN passages, held-out 300 from DEV (validation) passages (582 passages).
  * Both stratified by official answer type (number / span / spans / date) proportional to the validation
    question-level type counts (largest remainder).
  * Prompt: passage + question + "End with one line: 'Final answer: <answer>'" with the format rule below.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402
from build_ifeval import allocate  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "drop"
OUT_DEV, OUT_HELDOUT, OUT_MANIFEST = HERE / "dev_drop.jsonl", HERE / "heldout_drop.jsonl", HERE / "drop.manifest.json"
SEED = 20261116
DATASET = "allenai/drop (official release drop_dataset.zip)"
URL = "https://s3-us-west-2.amazonaws.com/allennlp/datasets/drop/drop_dataset.zip"
ZIP_SHA = "39d2278a29fd729de301b111a45f434c24834f40df8f4ff116d864589e3249d6"
REV = ZIP_SHA  # the release has no version tag; the zip sha256 is the revision
N_DEV, N_HELDOUT = 40, 300
METRIC = "drop_f1>=0.8"
TYPES = ("number", "span", "spans", "date")


def answer_type(a: dict) -> str:  # mirrors drop_eval.answer_json_to_strings
    if a.get("number"):
        return "number"
    if a.get("spans"):
        return "span" if len(a["spans"]) == 1 else "spans"
    return "date"


def golds(qa: dict) -> list[dict]:
    """answer + validated_answers, as the official evaluate_json uses them (empty ones skipped)."""
    out = []
    for a in [qa["answer"]] + list(qa.get("validated_answers") or []):
        if a.get("number") or a.get("spans") or any((a.get("date") or {}).values()):
            out.append(a)
    return out


def load(split: str) -> dict:
    z = zipfile.ZipFile(u.fetch(CACHE, "drop_dataset.zip", URL, ZIP_SHA))
    return json.loads(z.read(f"drop_dataset/drop_dataset_{split}.json"))


def format_prompt(passage: str, question: str) -> str:
    return (f"Read the passage and answer the question.\n\nPassage:\n{passage.strip()}\n\nQuestion: {question.strip()}"
            "\n\nThe answer is a number, a date, or text copied from the passage. If the answer has several parts "
            "(e.g. several names), separate them with ' | '. End with one line: 'Final answer: <answer>'.")


def pick(data: dict, salt: str) -> list[tuple]:
    out = []
    for sid in sorted(data):
        qas = sorted(data[sid]["qa_pairs"], key=lambda q: q["query_id"])
        qas = [q for q in qas if golds(q)]
        if qas:
            q = random.Random(f"{SEED}:{salt}:{sid}").choice(qas)
            out.append((sid, data[sid]["passage"], q))
    return out


def make_row(set_name: str, n: int, split: str, sid: str, passage: str, qa: dict) -> dict:
    prefix = {"dev": "ddrop", "heldout": "hodrop"}[set_name]
    t = answer_type(qa["answer"])
    return {"id": f"{prefix}-{n:04d}", "slice": "drop", "set": set_name,
            "split": "train" if set_name == "dev" else "test", "subset": t,
            "prompt": format_prompt(passage, qa["question"]), "expected": golds(qa), "label": t,
            "source": "drop", "source_split": split, "source_id": qa["query_id"], "origin": sid.split("_")[0],
            "cluster": f"drop:{sid}", "rubric": None, "metric": METRIC, "domain": sid.split("_")[0],
            "difficulty": "drop", "license": "CC-BY-SA-4.0"}


def build_both():
    train, dev = load("train"), load("dev")
    sizes = {t: 0 for t in TYPES}
    for p in dev.values():
        for q in p["qa_pairs"]:
            if golds(q):
                sizes[answer_type(q["answer"])] += 1
    a_dev, a_held = allocate(sizes, N_DEV), allocate(sizes, N_HELDOUT)
    cand_tr, cand_dv = pick(train, "dev"), pick(dev, "heldout")
    dev_src, held_src = [], []
    for t in TYPES:
        dev_src += u.seeded_sample([c for c in cand_tr if answer_type(c[2]["answer"]) == t], a_dev[t], SEED,
                                   f"dev:{t}", key=lambda c: c[2]["query_id"])
        held_src += u.seeded_sample([c for c in cand_dv if answer_type(c[2]["answer"]) == t], a_held[t], SEED,
                                    f"heldout:{t}", key=lambda c: c[2]["query_id"])
    dev_src.sort(key=lambda c: c[2]["query_id"])
    held_src.sort(key=lambda c: c[2]["query_id"])
    rows_dev = [make_row("dev", i, "train", *c) for i, c in enumerate(dev_src, 1)]
    rows_held = [make_row("heldout", i, "dev", *c) for i, c in enumerate(held_src, 1)]
    ov = u.overlap_report(rows_dev, rows_held, {
        "passage_overlap": len({c[0] for c in dev_src} & {c[0] for c in held_src}),
        "passage_text_overlap": len({u.norm(c[1]) for c in dev_src} & {u.norm(c[1]) for c in held_src})})
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return rows_dev, rows_held, ov, sizes


def counts(rows):
    by = {}
    for r in rows:
        by[r["subset"]] = by.get(r["subset"], 0) + 1
    return {"n": len(rows), "by_subset": dict(sorted(by.items())),
            "by_domain": {d: sum(r["domain"] == d for r in rows) for d in ("history", "nfl")}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held, ov, sizes = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "drop")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = {"dataset": DATASET, "license": "CC-BY-SA-4.0", "revision": REV, "seed": SEED, "metric": METRIC,
           "judge": False, "sizes": {"dev": N_DEV, "heldout": N_HELDOUT}, "dev_source_splits": ["train"],
           "heldout_source_splits": ["dev"], "stratified_by": "official answer type, proportional to dev-split counts",
           "validation_type_counts": sizes,
           "sources": {"drop_dataset.zip": {"url": URL, "sha256": ZIP_SHA}},
           "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
           "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
           "overlap": ov}
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": ov, "types": sizes}, indent=1))


if __name__ == "__main__":
    main()
