"""Intent classification: CLINC150 (clinc/clinc_oos 'plus', CC BY 3.0) and Banking77 (PolyAI/banking77, CC BY 4.0).
Exact match on the intent name (scorers_ds.score_intent), no judge.

    uv run --group data python data/build_intents.py --dataset {clinc,banking77} [--check]

No model is called; $0. Written before any answer of either dataset exists.

Split rule (seed SEED, fixed before any result):
  * CLINC150 'plus': dev 40 from VALIDATION, held-out 300 from TEST, both stratified in-scope vs out-of-scope
    ('oos') proportional to test (4,500 / 1,000); within each stratum a seeded sample.
  * Banking77: dev 40 from TRAIN (seeded sample), held-out 300 from TEST stratified by intent (largest
    remainder over the 77 intents, 3-4 each).
  * Zero overlap by normalised text (the source has no ids; source_id = split:row index).
  * Prompt: the full intent list (alphabetical, underscores kept), the message, and "Final answer: <intent>".
    CLINC adds: "If the message fits none of the intents, answer oos".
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
SEED = 20261116
N_DEV, N_HELDOUT = 40, 300
METRIC = "intent_exact_match"
CFG = {
    "clinc": {
        "dataset": "clinc/clinc_oos", "config": "plus", "license": "CC-BY-3.0",
        "rev": "155b9c710419136e17307b80d0a13e68cd46b4ec", "label_col": "intent",
        "files": {"validation": ("plus/validation-00000-of-00001.parquet",
                                 "fbd545b46c611c4a7ba4b48cae6c7f09bb5b59f33ff56206ad1cd366c85cdfaa"),
                  "test": ("plus/test-00000-of-00001.parquet",
                           "3e60e45b25bf86543aa5df8ba4fcc674114164e6184f0197690648c2908d0102")},
        "dev_split": "validation", "prefix": ("dclinc", "hoclinc"),
    },
    "banking77": {
        "dataset": "PolyAI/banking77", "config": "default", "license": "CC-BY-4.0",
        "rev": "1846984189f2bc0ac51c6fc3a600fa9e1714e0c6", "label_col": "label",
        "files": {"train": ("data/train-00000-of-00001.parquet",
                            "8dc89b87a188509c42cce5a086e8f7c1ff4a225bdd9ae3f23e6cdfa5806e363a"),
                  "test": ("data/test-00000-of-00001.parquet",
                           "1f40f777c33f0edfa6c530ff84fe2878db6490838c12d22d036f626948905341")},
        "dev_split": "train", "prefix": ("dbank", "hobank"),
    },
}


def url(c, path):
    return f"https://huggingface.co/datasets/{c['dataset']}/resolve/{c['rev']}/{path}"


def load(name: str, split: str) -> tuple[list[dict], list[str]]:
    import pyarrow.parquet as pq  # noqa: PLC0415
    c = CFG[name]
    path, sha = c["files"][split]
    p = u.fetch(HERE / ".cache" / name / "hub", path.replace("/", "__"), url(c, path), sha)
    t = pq.read_table(p)
    names = json.loads(t.schema.metadata[b"huggingface"])["info"]["features"][c["label_col"]]["names"]
    return [{"text": r["text"], "label": names[r[c["label_col"]]], "idx": i}
            for i, r in enumerate(t.to_pylist())], names


def format_prompt(name: str, text: str, names: list[str]) -> str:
    labels = sorted(n for n in names if n != "oos")
    head = ("Classify the customer message into exactly one intent from this list:\n" + ", ".join(labels) + "\n\n")
    oos = "If the message fits none of the intents, answer oos.\n" if name == "clinc" else ""
    return (f"{head}{oos}Message: {text.strip()}\n\n"
            "Answer with the intent name exactly as written in the list. End with one line: 'Final answer: <intent>'.")


def stratum(name, label):
    return ("oos" if label == "oos" else "in_scope") if name == "clinc" else label


def build_both(name: str):
    c = CFG[name]
    dev_pool, names = load(name, c["dev_split"])
    test, _ = load(name, "test")
    groups = sorted({stratum(name, r["label"]) for r in test})
    sizes = {g: sum(stratum(name, r["label"]) == g for r in test) for g in groups}
    a_held = allocate(sizes, N_HELDOUT)
    held = []
    for g in groups:
        held += u.seeded_sample([r for r in test if stratum(name, r["label"]) == g], a_held[g], SEED,
                                f"heldout:{g}", key=lambda r: r["idx"])
    held_txt = {u.norm(r["text"]) for r in held}
    pool = [r for r in dev_pool if u.norm(r["text"]) not in held_txt]
    if name == "clinc":
        a_dev, dev = allocate(sizes, N_DEV), []
        for g in groups:
            dev += u.seeded_sample([r for r in pool if stratum(name, r["label"]) == g], a_dev[g], SEED,
                                   f"dev:{g}", key=lambda r: r["idx"])
    else:
        dev = u.seeded_sample(pool, N_DEV, SEED, "dev", key=lambda r: r["idx"])
    p_dev, p_held = c["prefix"]

    def row(set_name, n, split, r):
        return {"id": f"{p_dev if set_name == 'dev' else p_held}-{n:04d}", "slice": name, "set": set_name,
                "split": "train" if set_name == "dev" else "test", "subset": stratum(name, r["label"]),
                "prompt": format_prompt(name, r["text"], names), "expected": r["label"], "label": r["label"],
                "source": name, "source_split": split, "source_id": f"{split}:{r['idx']}", "origin": c["dataset"],
                "cluster": f"{name}:{split}:{r['idx']}", "rubric": None, "metric": METRIC, "domain": r["label"],
                "difficulty": name, "license": c["license"]}

    dev_rows = [row("dev", i, c["dev_split"], r) for i, r in enumerate(sorted(dev, key=lambda r: r["idx"]), 1)]
    held_rows = [row("heldout", i, "test", r) for i, r in enumerate(sorted(held, key=lambda r: r["idx"]), 1)]
    ov = u.overlap_report(dev_rows, held_rows, {
        "text_norm_overlap": len({u.norm(r["text"]) for r in dev} & held_txt)})
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev_rows, held_rows, ov, names


def counts(rows):
    by = {}
    for r in rows:
        by[r["subset"]] = by.get(r["subset"], 0) + 1
    return {"n": len(rows), "n_subsets": len(by), "by_subset": dict(sorted(by.items()))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", choices=sorted(CFG), required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    name, c = a.dataset, CFG[a.dataset]
    out_dev, out_held, out_man = HERE / f"dev_{name}.jsonl", HERE / f"heldout_{name}.jsonl", HERE / f"{name}.manifest.json"
    dev, held, ov, names = build_both(name)
    if a.check:
        u.check_against_disk(dev, held, out_dev, out_held, out_man, name)
        return
    u.write_jsonl(out_dev, dev)
    u.write_jsonl(out_held, held)
    man = {"dataset": c["dataset"], "config": c["config"], "license": c["license"], "revision": c["rev"],
           "seed": SEED, "metric": METRIC, "judge": False, "sizes": {"dev": N_DEV, "heldout": N_HELDOUT},
           "dev_source_splits": [c["dev_split"]], "heldout_source_splits": ["test"], "n_intents": len(names),
           "stratified_by": "in_scope/oos proportional to test" if name == "clinc" else "intent (held-out)",
           "sources": {p: {"url": url(c, p), "sha256": s} for p, s in c["files"].values()},
           "dev": {**counts(dev), "sha256": u.sha_file(out_dev), "ids_sha256": u.ids_sha(dev)},
           "heldout": {**counts(held), "sha256": u.sha_file(out_held), "ids_sha256": u.ids_sha(held)},
           "overlap": ov}
    out_man.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": {k: man["dev"][k] for k in ("n", "n_subsets")},
                      "heldout": {k: man["heldout"][k] for k in ("n", "n_subsets")}, "overlap": ov}))


if __name__ == "__main__":
    main()
