"""AI2 ARC (allenai/ai2_arc, CC BY-SA 4.0): Easy + Challenge, multiple-choice exact match, no judge.

    uv run --group data python data/build_arc.py           # download (pinned) + write the sets
    uv run --group data python data/build_arc.py --check   # rebuild in memory, compare with disk

No model is called; $0. Every source is downloaded at a PINNED revision and checked against a pinned sha256 into
data/.cache/arc/ (gitignored). Written before any ARC answer exists.

Outputs
  data/dev_arc.jsonl           DEV items (committed). For observing the frozen router only, not for retuning it.
  data/heldout_arc.jsonl       HELD-OUT items (committed). Conclusions only; the runner refuses paid held-out
                               collection without --heldout-authorised and Luca's confirm string.
  data/arc.manifest.json       sources, sha256s, counts, overlap checks (all must be 0).

Split rule (fixed before any result exists, seed SEED below):
  * Dev is drawn from the official TRAIN and VALIDATION splits (union), 20 Easy + 20 Challenge (40 total).
  * Held-out is drawn only from the official TEST splits, 150 Easy + 150 Challenge (300 total).
  * Zero overlap is enforced by source id and by normalized prompt text.

Row format = the harness's existing request format: id, slice, prompt, expected, label, set, split, source,
source_split, source_id, cluster, rubric, domain, difficulty, metric, plus subset (ARC-Easy / ARC-Challenge)
and official_answer_key (the dataset's raw key, before A-E canonicalization).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / ".cache" / "arc"
OUT_DEV = HERE / "dev_arc.jsonl"
OUT_HELDOUT = HERE / "heldout_arc.jsonl"
OUT_MANIFEST = HERE / "arc.manifest.json"

SEED = 20261116  # date the ARC sets were prepared; fixed before any ARC result exists
REV = "210d026faf9955653af8916fad021475a3f00453"
HF = f"https://huggingface.co/datasets/allenai/ai2_arc/resolve/{REV}"

# local cache name -> (url, sha256). Revision is pinned in the URL.
SOURCES = {
    "ARC-Challenge_test-00000-of-00001.parquet": (
        f"{HF}/ARC-Challenge/test-00000-of-00001.parquet",
        "62f03257e737aed263f55c6abf87c7bb0028a44a6bdd2a26eb1279eb42c1d1e9",
    ),
    "ARC-Challenge_train-00000-of-00001.parquet": (
        f"{HF}/ARC-Challenge/train-00000-of-00001.parquet",
        "e488c1587ffdcfc8443f916c53488a95cd471c5790e0746c6bfe4cecf20962cb",
    ),
    "ARC-Challenge_validation-00000-of-00001.parquet": (
        f"{HF}/ARC-Challenge/validation-00000-of-00001.parquet",
        "395a5c88d1580d69855fbaee9450270578df1ad5af6259771cd0a42c20e99f05",
    ),
    "ARC-Easy_test-00000-of-00001.parquet": (
        f"{HF}/ARC-Easy/test-00000-of-00001.parquet",
        "4160597d618ae851c7eb04e281574f3f654776216ac6b6641588d64527b47177",
    ),
    "ARC-Easy_train-00000-of-00001.parquet": (
        f"{HF}/ARC-Easy/train-00000-of-00001.parquet",
        "b315db8a4be597dc7daa50a4e70d48dd7c990c32085629e6ccd8c926beaa80b5",
    ),
    "ARC-Easy_validation-00000-of-00001.parquet": (
        f"{HF}/ARC-Easy/validation-00000-of-00001.parquet",
        "ed890ff1e4cef7a7140d3a30dcea3ed2c9d467c6458f447ad9ef0176d8dcbb74",
    ),
}

SUBSETS = ("ARC-Easy", "ARC-Challenge")
DEV_SPLITS = ("train", "validation")
HELDOUT_SPLITS = ("test",)
SIZES = {  # subset: (dev, heldout)
    "ARC-Easy": (20, 150),
    "ARC-Challenge": (20, 150),
}
# Official labels may be A-E or 1-5; the prompt always uses A-E in official order, expected is the
# corresponding letter. official_answer_key keeps the raw dataset key.
LETTERS = "ABCDE"


def fetch(name: str) -> pathlib.Path:
    url, sha = SOURCES[name]
    p = CACHE / name
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"download {name}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=120) as r:
            p.write_bytes(r.read())
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256 mismatch for {name}: {got} != {sha}")
    return p


def read_parquet(name: str) -> list[dict]:
    import pyarrow.parquet as pq
    return pq.read_table(fetch(name)).to_pylist()


def cache_name(subset: str, split: str) -> str:
    return f"{subset}_{split}-00000-of-00001.parquet"


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def official_to_letter(labels: list[str], answer_key: str) -> str:
    try:
        return LETTERS[list(labels).index(str(answer_key))]
    except ValueError as e:
        raise SystemExit(f"answerKey {answer_key!r} not in labels {labels}") from e


def format_prompt(question: str, labels: list[str], texts: list[str]) -> str:
    # Always A-E in official choice order (some ARC items use 1-4 / 1-5). Same wrapper as the
    # existing multiple-choice type (QuALITY): generic "Final answer: <letter>", no per-dataset wording.
    opts = "\n".join(f"{LETTERS[i]}. {t}" for i, t in enumerate(texts))
    return (f"Answer the multiple-choice question.\n\nQuestion: {question.strip()}\n{opts}\n\n"
            "End with one line: 'Final answer: <letter>'.")


def row(set_name: str, subset: str, n: int, **kw) -> dict:
    prefix = {"dev": "darc", "heldout": "hoarc"}[set_name]
    short = {"ARC-Easy": "easy", "ARC-Challenge": "chal"}[subset]
    r = {"id": f"{prefix}-{short}-{n:04d}", "slice": "arc", "set": set_name,
         "split": "train" if set_name == "dev" else "test", "subset": subset}
    r.update(kw)
    return r


def load_pool(subset: str, splits: tuple[str, ...]) -> list[tuple[str, dict]]:
    out = []
    for split in splits:
        for rec in read_parquet(cache_name(subset, split)):
            out.append((split, rec))
    out.sort(key=lambda x: x[1]["id"])
    return out


def sample(subset: str, splits: tuple[str, ...], n: int, salt: str) -> list[tuple[str, dict]]:
    pool = load_pool(subset, splits)
    if n > len(pool):
        raise SystemExit(f"{subset} {splits}: asked for {n}, only {len(pool)} available")
    rng = random.Random(f"{SEED}:{salt}:{subset}")
    rng.shuffle(pool)
    return pool[:n]


def make_row(set_name: str, subset: str, n: int, split: str, rec: dict) -> dict:
    labels = list(rec["choices"]["label"])
    texts = list(rec["choices"]["text"])
    if len(labels) != len(texts) or not 3 <= len(labels) <= 5:
        raise SystemExit(f"bad choices on {rec['id']}: {labels}")
    expected = official_to_letter(labels, rec["answerKey"])
    prompt = format_prompt(rec["question"], labels, texts)
    difficulty = "easy" if subset == "ARC-Easy" else "challenge"
    return row(
        set_name, subset, n,
        prompt=prompt,
        expected=expected,
        label=expected,
        official_answer_key=str(rec["answerKey"]),
        official_labels=labels,
        source="ai2_arc",
        source_split=split,
        source_id=rec["id"],
        cluster=f"ai2_arc:{rec['id']}",
        rubric=None,
        metric="exact_match_letter",
        domain="science_qa",
        difficulty=difficulty,
        n_choices=len(labels),
        license="CC BY-SA 4.0",
    )


def build_set(set_name: str) -> list[dict]:
    splits = DEV_SPLITS if set_name == "dev" else HELDOUT_SPLITS
    salt = f"{set_name}"
    out = []
    for subset in SUBSETS:
        n = SIZES[subset][0 if set_name == "dev" else 1]
        picked = sample(subset, splits, n, salt)
        for i, (split, rec) in enumerate(picked, start=1):
            out.append(make_row(set_name, subset, i, split, rec))
    out.sort(key=lambda r: r["id"])
    # re-number? keep ids assigned in sample order (stable under the seed), do not sort-renumber.
    return out


def overlap_report(dev: list[dict], held: list[dict]) -> dict:
    def ids(rows):
        return {r["source_id"] for r in rows}

    def texts(rows):
        return {norm(r["prompt"]) for r in rows}

    return {
        "source_id": len(ids(dev) & ids(held)),
        "prompt_norm": len(texts(dev) & texts(held)),
        "dev_internal_id_dupes": len(dev) - len({r["id"] for r in dev}),
        "heldout_internal_id_dupes": len(held) - len({r["id"] for r in held}),
        "dev_source_id_dupes": len(dev) - len(ids(dev)),
        "heldout_source_id_dupes": len(held) - len(ids(held)),
    }


def counts(rows: list[dict]) -> dict:
    by_subset = {s: sum(r["subset"] == s for r in rows) for s in SUBSETS}
    by_source_split = {}
    for r in rows:
        by_source_split[r["source_split"]] = by_source_split.get(r["source_split"], 0) + 1
    return {"n": len(rows), "by_subset": by_subset, "by_source_split": by_source_split}


def sha_text(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def manifest(dev: list[dict], held: list[dict]) -> dict:
    sources = {name: {"url": url, "sha256": sha} for name, (url, sha) in SOURCES.items()}
    return {
        "dataset": "allenai/ai2_arc",
        "license": "CC BY-SA 4.0",
        "revision": REV,
        "seed": SEED,
        "sizes": {s: {"dev": SIZES[s][0], "heldout": SIZES[s][1]} for s in SUBSETS},
        "dev_source_splits": list(DEV_SPLITS),
        "heldout_source_splits": list(HELDOUT_SPLITS),
        "metric": "exact_match_letter",
        "judge": False,
        "sources": sources,
        "dev": {**counts(dev), "sha256": sha_text(OUT_DEV), "ids_sha256": hashlib.sha256(
            ",".join(r["id"] for r in dev).encode()).hexdigest()},
        "heldout": {**counts(held), "sha256": sha_text(OUT_HELDOUT), "ids_sha256": hashlib.sha256(
            ",".join(r["id"] for r in held).encode()).hexdigest()},
        "overlap": overlap_report(dev, held),
    }


def build() -> tuple[list[dict], list[dict]]:
    dev, held = build_set("dev"), build_set("heldout")
    ov = overlap_report(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    write_jsonl(OUT_DEV, dev)
    write_jsonl(OUT_HELDOUT, held)
    man = manifest(dev, held)
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"], "heldout": man["heldout"], "overlap": man["overlap"]}, indent=1))
    return dev, held


def load_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def check() -> None:
    dev, held = build_set("dev"), build_set("heldout")
    ov = overlap_report(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    on_dev = load_jsonl(OUT_DEV)
    on_held = load_jsonl(OUT_HELDOUT)
    if [r["id"] for r in dev] != [r["id"] for r in on_dev] or dev != on_dev:
        raise SystemExit("dev_arc.jsonl does not match a rebuild from the pinned sources")
    if [r["id"] for r in held] != [r["id"] for r in on_held] or held != on_held:
        raise SystemExit("heldout_arc.jsonl does not match a rebuild from the pinned sources")
    man = json.loads(OUT_MANIFEST.read_text())
    if man["dev"]["sha256"] != sha_text(OUT_DEV) or man["heldout"]["sha256"] != sha_text(OUT_HELDOUT):
        raise SystemExit("manifest sha256 does not match the committed jsonl files")
    print("OK: rebuild matches disk")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        check()
    else:
        build()


if __name__ == "__main__":
    main()
