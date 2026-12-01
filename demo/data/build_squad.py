"""SQuAD 2.0 (rajpurkar/squad_v2, CC BY-SA 4.0): extractive QA with unanswerable questions, scored by the
official SQuAD v2 EM/F1 (scorers_ds.squad_*), no judge.

    uv run --group data python data/build_squad.py           # download (pinned) + write the sets
    uv run --group data python data/build_squad.py --check   # rebuild in memory, compare with disk

No model is called; $0. Sources are downloaded at a PINNED Hub revision and sha256-checked into
data/.cache/squad/ (gitignored). Written before any SQuAD answer exists.

Split rule (fixed before any result exists, seed SEED):
  * The Hub config has train + validation only (no public test labels; Luca's Notion note: "sample and freeze a
    validation held-out cut"). Dev comes from TRAIN, held-out from VALIDATION. SQuAD train and validation use
    disjoint Wikipedia articles (checked: 0 shared titles), so passages cannot leak.
  * Stratified answerable / unanswerable: dev 20 + 20, held-out 150 + 150 (validation is ~50% unanswerable).
  * At most one question per passage inside each set (less clustering, more passages).
  * Zero overlap enforced by source id, normalized prompt text and article title.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "squad"
OUT_DEV = HERE / "dev_squad.jsonl"
OUT_HELDOUT = HERE / "heldout_squad.jsonl"
OUT_MANIFEST = HERE / "squad.manifest.json"

SEED = 20261116
DATASET = "rajpurkar/squad_v2"
REV = "3ffb306f725f7d2ce8394bc1873b24868140c412"
HF = f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}"
SOURCES = {
    "train-00000-of-00001.parquet": (f"{HF}/squad_v2/train-00000-of-00001.parquet",
                                     "f6da32ffb482ff463ad056477740d1bb284b96a45db3a08bee6a225ca6abf291"),
    "validation-00000-of-00001.parquet": (f"{HF}/squad_v2/validation-00000-of-00001.parquet",
                                          "0560174ab095c5ac0a8c8dc8da05f1625453c45a77e4ce9cabc6947ddfdd24cb"),
}
SPLIT_FILE = {"train": "train-00000-of-00001.parquet", "validation": "validation-00000-of-00001.parquet"}
STRATA = ("answerable", "unanswerable")
SIZES = {"answerable": (20, 150), "unanswerable": (20, 150)}   # stratum: (dev, heldout)
DEV_SPLIT, HELDOUT_SPLIT = "train", "validation"
NO_ANSWER = "unanswerable"
METRIC = "squad_v2_f1>=0.8"


def format_prompt(context: str, question: str) -> str:
    # Natural answer format of the dataset (a span, or no answer); generic closer, no per-item wording.
    return ("Answer the question using only the passage below.\n\n"
            f"Passage: {context.strip()}\n\nQuestion: {question.strip()}\n\n"
            f"If the passage does not contain the answer, the final line is 'Final answer: {NO_ANSWER}'. "
            "Otherwise give the shortest span from the passage that answers the question.\n"
            "End with one line: 'Final answer: <answer>'.")


def load(split: str) -> list[dict]:
    name = SPLIT_FILE[split]
    url, sha = SOURCES[name]
    return u.read_parquet(u.fetch(CACHE, name, url, sha))


def stratum(rec: dict) -> str:
    return "answerable" if rec["answers"]["text"] else "unanswerable"


def pick(recs: list[dict], n: int, salt: str) -> list[dict]:
    """Seeded shuffle, then first n with a passage not already used in this set."""
    shuffled = u.seeded_sample(recs, len(recs), SEED, salt, key=lambda r: r["id"])
    out, seen = [], set()
    for r in shuffled:
        if r["context"] in seen:
            continue
        seen.add(r["context"])
        out.append(r)
        if len(out) == n:
            return out
    raise SystemExit(f"{salt}: only {len(out)} distinct passages, need {n}")


def make_row(set_name: str, st: str, n: int, split: str, rec: dict) -> dict:
    prefix = {"dev": "dsq", "heldout": "hosq"}[set_name]
    short = {"answerable": "ans", "unanswerable": "noans"}[st]
    golds = list(rec["answers"]["text"])
    return {
        "id": f"{prefix}-{short}-{n:04d}", "slice": "squad", "set": set_name,
        "split": "train" if set_name == "dev" else "test", "subset": st,
        "prompt": format_prompt(rec["context"], rec["question"]),
        "expected": golds[0] if golds else NO_ANSWER,
        "gold_answers": golds,
        "label": st,
        "source": "squad_v2", "source_split": split, "source_id": rec["id"],
        "title": rec["title"], "cluster": f"squad_v2:{rec['title']}",
        "rubric": None, "metric": METRIC, "domain": "reading_comprehension",
        "difficulty": st, "license": "CC BY-SA 4.0",
    }


def build_set(set_name: str, by_split: dict) -> list[dict]:
    split = DEV_SPLIT if set_name == "dev" else HELDOUT_SPLIT
    recs = by_split[split]
    out = []
    for st in STRATA:
        n = SIZES[st][0 if set_name == "dev" else 1]
        pool = [r for r in recs if stratum(r) == st]
        for i, rec in enumerate(pick(pool, n, f"{set_name}:{st}"), start=1):
            out.append(make_row(set_name, st, i, split, rec))
    out.sort(key=lambda r: r["id"])
    return out


def counts(rows: list[dict]) -> dict:
    return {"n": len(rows), "by_subset": {s: sum(r["subset"] == s for r in rows) for s in STRATA},
            "by_source_split": {s: sum(r["source_split"] == s for r in rows) for s in {r["source_split"] for r in rows}},
            "distinct_titles": len({r["title"] for r in rows})}


def overlap(dev, held) -> dict:
    return u.overlap_report(dev, held, {"title": len({r["title"] for r in dev} & {r["title"] for r in held})})


def build_both() -> tuple[list[dict], list[dict]]:
    by_split = {s: load(s) for s in (DEV_SPLIT, HELDOUT_SPLIT)}
    dev, held = build_set("dev", by_split), build_set("heldout", by_split)
    ov = overlap(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held


def manifest(dev, held) -> dict:
    return {
        "dataset": DATASET, "license": "CC BY-SA 4.0", "revision": REV, "seed": SEED,
        "sizes": {s: {"dev": SIZES[s][0], "heldout": SIZES[s][1]} for s in STRATA},
        "dev_source_splits": [DEV_SPLIT], "heldout_source_splits": [HELDOUT_SPLIT],
        "metric": METRIC, "judge": False,
        "sources": {k: {"url": v[0], "sha256": v[1]} for k, v in SOURCES.items()},
        "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
        "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
        "overlap": overlap(dev, held),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "squad")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = manifest(dev, held)
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": man["overlap"]}, indent=1))


if __name__ == "__main__":
    main()
