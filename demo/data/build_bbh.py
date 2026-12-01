"""BIG-Bench Hard (suzgunmirac/BIG-Bench-Hard, MIT): 27 reasoning tasks, local exact match on the official target
(scorers_ds.score_bbh), no judge.

    uv run --group data python data/build_bbh.py [--check]

No model is called; $0. Written before any BBH answer exists.

Split rule (seed SEED, fixed before any result):
  * BBH ships one split per task (6,511 items). Per task: drop items whose target is not in the task's answer
    format (3 known label errors: movie_recommendation 'Monsters, Inc', ruin_names 'dearth, wind, & fire' and
    'rita, sue and bob poo') and repeated inputs (keep the first), seeded shuffle, first a_dev -> dev, next a_heldout -> held-out (disjoint).
  * a_dev / a_heldout: proportional to task sizes (largest remainder), 40 / 300 in total.
  * Prompt: zero-shot, the official task input verbatim + a task-specific answer-format line ending with
    "Final answer: ...". No chain-of-thought exemplars (the cells decide how much to reason).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402
from build_ifeval import allocate  # noqa: E402

HERE = u.HERE
CACHE = HERE / ".cache" / "bbh"
OUT_DEV, OUT_HELDOUT, OUT_MANIFEST = HERE / "dev_bbh.jsonl", HERE / "heldout_bbh.jsonl", HERE / "bbh.manifest.json"
SEED = 20261116
DATASET = "suzgunmirac/BIG-Bench-Hard"
REV = "9ee07bd481feebf959a6b59d61ea57bdcf30964d"
RAW = f"https://raw.githubusercontent.com/{DATASET}/{REV}/bbh"
SHA = {
    "boolean_expressions": "ea6c754ec005e2d3f2d085d349a740f593b5764f32ea4638ffed4cfc0061b12a",
    "causal_judgement": "6e8bca44dd402008ed41c07a3d0a1d5e7b03db7001a7e002fcdf4c60985ea081",
    "date_understanding": "0148d4ac5fca05b2f82373e5fef7208e15363b9c6079493034d77b3dab496bf5",
    "disambiguation_qa": "cf06df9ebf911b883671cb1b35d3fbd1a1c306b19b9e9a012407e596c85fe8c6",
    "dyck_languages": "3f9badedf15c2be1ce53d94fdf016299bb30ba231ef087ab9f51a7ed6d0bdc25",
    "formal_fallacies": "4c1adb664821157faade1d4153685403afcc02648f3c180a608a18f17f589629",
    "geometric_shapes": "07be68a124420caa2ebc0b2c858ad79fc55c5c8806170e496e1e17ebfb11f31c",
    "hyperbaton": "b6d7f55c75f5d02f2987a4f3123802dfa093872089a56a334144aae8a7264fdc",
    "logical_deduction_five_objects": "d2df31394b903b7f0e085d42a69572a092987856eac076799017d70ef266fa8f",
    "logical_deduction_seven_objects": "2896c7e3482eea318dd37bcc370d24ec3cc91e8374c1784287b5dbd38a529e33",
    "logical_deduction_three_objects": "e590fae72e3a6041fbd23bd8ff6b74baf44ca563f6ba40a041c55e7b867c1681",
    "movie_recommendation": "a8b53a87ee21a865b7248e694f388a9b8f7cf6b839b11d44796a2dd3fc088983",
    "multistep_arithmetic_two": "c9d5a6433c9b78256422a15c78463949c8bec8d85607aa28b52d7234ad4a8595",
    "navigate": "b7944dfd3c81da5c4815bd75b00d6fa3c64140823498e78ed496f4c3d36f7f0d",
    "object_counting": "8acef14dbbdd40d2326ef7755750b6b5fe919fef06276af1bab3f1c297f022ff",
    "penguins_in_a_table": "bb87ee449698eee51215e025a453b1bcb2f5e6589c2063b2c79e68b8f0655228",
    "reasoning_about_colored_objects": "0a8850cf95166020fce7a78244026ceedd7ea839302471512b4f8744e85a6a49",
    "ruin_names": "b6f723aef2bafdd4c7bfc3c7e0329c7e8a8279391a609969c8ed76c9319f5f7f",
    "salient_translation_error_detection": "becf3eb8dd53c821a555ecd5c1334ecd93eb25f980e63be963c518e7138de5da",
    "snarks": "54a0661fe2de06167645a4965e6bcf963c4ba307e76262a7c750998b0e3d0d0e",
    "sports_understanding": "63ca262858f6176864515cd8cf53cdaa40839ebecc155b726d77930855d167bf",
    "temporal_sequences": "92a1189faaa84aacc4c405aaa13f13f48c2992eb884772eedb622505252baef5",
    "tracking_shuffled_objects_five_objects": "2063a46a4fb484236ed4310523606543a3e1dd4a4dc34eda65d407910ece25a5",
    "tracking_shuffled_objects_seven_objects": "b59fd05b850c37cf57cb514ae1e6975c00b1638ade2291722056b2af3c54084d",
    "tracking_shuffled_objects_three_objects": "546cc7bf10c6a01a6a4c17ae28a4966485f21f29fd5d111f37858ec78e354f6b",
    "web_of_lies": "3e60323f8514a107fdb4edf35f8832a9171c5a09c0eaa47823559de905e8ab8b",
    "word_sorting": "2a6132d2c99f00d0d2eb1113ac6b4a918bd969d863c48749210d969713db8d43",
}
N_DEV, N_HELDOUT = 40, 300
METRIC = "bbh_exact_match"

YESNO = {"causal_judgement", "navigate", "web_of_lies"}
FORMAT = {  # task -> (answer-format line, regex the target must match)
    "boolean_expressions": ("End with one line: 'Final answer: True' or 'Final answer: False'.", r"True|False"),
    "formal_fallacies": ("End with one line: 'Final answer: valid' or 'Final answer: invalid'.", r"valid|invalid"),
    "sports_understanding": ("End with one line: 'Final answer: yes' or 'Final answer: no'.", r"yes|no"),
    "multistep_arithmetic_two": ("End with one line: 'Final answer: <integer>'.", r"-?\d+"),
    "object_counting": ("End with one line: 'Final answer: <integer>'.", r"\d+"),
    "dyck_languages": ("End with one line: 'Final answer: <only the closing brackets that complete the sequence, "
                       "separated by single spaces>'.", r"[\]\)\}> ]+"),
    "word_sorting": ("End with one line: 'Final answer: <the words in alphabetical order, separated by single "
                     "spaces>'.", r".+"),
}
for t in YESNO:
    FORMAT[t] = ("End with one line: 'Final answer: Yes' or 'Final answer: No'.", r"Yes|No")
MC = ("End with one line: 'Final answer: (<letter>)', e.g. 'Final answer: (B)'.", r"\([A-R]\)")


def wsnorm(text: str) -> str:
    """Whitespace-collapsed, case-folded, punctuation KEPT: dyck_languages / boolean_expressions inputs differ only
    in symbols, so ds_build_util.norm (alphanumerics only) would call distinct items duplicates."""
    return " ".join(text.lower().split())


def overlap(dev, held):
    ov = u.overlap_report(dev, held)
    del ov["prompt_norm"]
    ov["prompt_ws_norm"] = len({wsnorm(r["prompt"]) for r in dev} & {wsnorm(r["prompt"]) for r in held})
    return ov


def fmt(task: str):
    return FORMAT.get(task, MC)


def load() -> dict[str, list[dict]]:
    return {t: json.loads(u.fetch(CACHE, f"{t}.json", f"{RAW}/{t}.json", s).read_text())["examples"]
            for t, s in SHA.items()}


def make_row(set_name: str, n: int, task: str, idx: int, ex: dict) -> dict:
    prefix = {"dev": "dbbh", "heldout": "hobbh"}[set_name]
    return {"id": f"{prefix}-{n:04d}", "slice": "bbh", "set": set_name,
            "split": "train" if set_name == "dev" else "test", "subset": task,
            "prompt": f"{ex['input'].strip()}\n\n{fmt(task)[0]}", "expected": ex["target"], "label": ex["target"],
            "answer_type": "mc" if fmt(task) is MC else task, "source": "bbh", "source_split": "bbh",
            "source_id": f"{task}:{idx}", "origin": task, "cluster": f"bbh:{task}:{idx}", "rubric": None,
            "metric": METRIC, "domain": task, "difficulty": "bbh", "license": "MIT"}


def build_both():
    data = load()
    pools, dropped = {}, []
    for t, exs in data.items():
        seen, pools[t] = set(), []
        for i, e in enumerate(exs):
            if not re.fullmatch(fmt(t)[1], e["target"]):
                dropped.append(f"{t}:{i} label_format")
            elif wsnorm(e["input"]) in seen:
                dropped.append(f"{t}:{i} duplicate_input")
            else:
                seen.add(wsnorm(e["input"]))
                pools[t].append((i, e))
    sizes = {t: len(p) for t, p in pools.items()}
    a_dev, a_held = allocate(sizes, N_DEV), allocate(sizes, N_HELDOUT)
    dev_src, held_src = [], []
    for t in sorted(pools):
        sh = u.seeded_sample(pools[t], a_dev[t] + a_held[t], SEED, f"bbh:{t}", key=lambda p: p[0])
        dev_src += [(t, *p) for p in sh[:a_dev[t]]]
        held_src += [(t, *p) for p in sh[a_dev[t]:]]
    dev = [make_row("dev", n, *x) for n, x in enumerate(sorted(dev_src, key=lambda x: (x[0], x[1])), 1)]
    held = [make_row("heldout", n, *x) for n, x in enumerate(sorted(held_src, key=lambda x: (x[0], x[1])), 1)]
    ov = overlap(dev, held)
    if any(v != 0 for v in ov.values()):
        raise SystemExit(f"overlap/dupe check failed: {ov}")
    return dev, held, sorted(dropped)


def counts(rows):
    by = {}
    for r in rows:
        by[r["subset"]] = by.get(r["subset"], 0) + 1
    return {"n": len(rows), "by_subset": dict(sorted(by.items()))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    dev, held, dropped = build_both()
    if a.check:
        u.check_against_disk(dev, held, OUT_DEV, OUT_HELDOUT, OUT_MANIFEST, "bbh")
        return
    u.write_jsonl(OUT_DEV, dev)
    u.write_jsonl(OUT_HELDOUT, held)
    man = {"dataset": DATASET, "license": "MIT", "revision": REV, "seed": SEED, "metric": METRIC, "judge": False,
           "sizes": {"dev": N_DEV, "heldout": N_HELDOUT}, "dev_source_splits": ["bbh"],
           "heldout_source_splits": ["bbh"], "stratified_by": "task, proportional to task sizes",
           "dropped_label_errors": dropped,
           "sources": {f"{t}.json": {"url": f"{RAW}/{t}.json", "sha256": s} for t, s in SHA.items()},
           "dev": {**counts(dev), "sha256": u.sha_file(OUT_DEV), "ids_sha256": u.ids_sha(dev)},
           "heldout": {**counts(held), "sha256": u.sha_file(OUT_HELDOUT), "ids_sha256": u.ids_sha(held)},
           "overlap": overlap(dev, held)}
    OUT_MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"dev": man["dev"]["n"], "heldout": man["heldout"]["by_subset"], "dropped": dropped,
                      "overlap": man["overlap"]}))


if __name__ == "__main__":
    main()
