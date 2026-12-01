"""Build one mixed benchmark JSONL from the datasets already committed in this repo.

Reads the canonical dev and held-out JSONL files only. No downloads, no model calls, no spend.
Rebuild and compare with the files on disk:

    python data/build_mixed_unified.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "mixed_unified"
OUT_JSONL = OUT_DIR / "mixed_unified.jsonl"
OUT_DROPPED = OUT_DIR / "dropped.jsonl"
OUT_README = OUT_DIR / "README.md"
OUT_MANIFEST = OUT_DIR / "manifest.json"

SCHEMA = (
    "id",
    "source_dataset",
    "task_type",
    "split",
    "prompt",
    "reference",
    "scoring_method",
    "metadata",
)

# Canonical committed splits. dev150_* files are later supersets of these dev files and are not merged.
SOURCES = (
    {"source_dataset": "mixed_v1", "kind": "mixed", "dev": "dev_calib_v1.jsonl", "heldout": "heldout_v1.jsonl",
     "label": "Original mixed set (FAQ, extraction, reasoning, out of scope)"},
    {"source_dataset": "arc", "kind": "standard", "dev": "dev_arc.jsonl", "heldout": "heldout_arc.jsonl",
     "label": "AI2 ARC (Easy + Challenge)"},
    {"source_dataset": "squad", "kind": "standard", "dev": "dev_squad.jsonl", "heldout": "heldout_squad.jsonl",
     "label": "SQuAD 2.0"},
    {"source_dataset": "ifeval", "kind": "standard", "dev": "dev_ifeval.jsonl", "heldout": "heldout_ifeval.jsonl",
     "label": "IFEval"},
    {"source_dataset": "bigcodebench", "kind": "standard", "dev": "dev_bcb.jsonl", "heldout": "heldout_bcb.jsonl",
     "label": "BigCodeBench (instruct, v0.1.4)"},
    {"source_dataset": "mmlu_pro", "kind": "standard", "dev": "dev_mmlupro.jsonl", "heldout": "heldout_mmlupro.jsonl",
     "label": "MMLU-Pro"},
    {"source_dataset": "bbh", "kind": "standard", "dev": "dev_bbh.jsonl", "heldout": "heldout_bbh.jsonl",
     "label": "BIG-Bench Hard"},
    {"source_dataset": "drop", "kind": "standard", "dev": "dev_drop.jsonl", "heldout": "heldout_drop.jsonl",
     "label": "DROP"},
    {"source_dataset": "clinc150", "kind": "standard", "dev": "dev_clinc.jsonl", "heldout": "heldout_clinc.jsonl",
     "label": "CLINC150 (plus)"},
    {"source_dataset": "banking77", "kind": "standard", "dev": "dev_banking77.jsonl", "heldout": "heldout_banking77.jsonl",
     "label": "Banking77"},
    {"source_dataset": "hotpotqa", "kind": "standard", "dev": "dev_hotpotqa.jsonl", "heldout": "heldout_hotpotqa.jsonl",
     "label": "HotpotQA (distractor, hard)"},
)

MIXED_LICENCE = {
    "banking77": "CC BY 4.0",
    "clinc150": "CC BY 3.0",
    "gsm8k": "MIT",
    "cuad": "CC BY 4.0",
}

# Same underlying example can be named clinc in the dedicated file and clinc150 in the mixed file.
FAMILY = {
    "clinc": "clinc150",
    "clinc150": "clinc150",
    "ai2_arc": "arc",
    "squad_v2": "squad",
    "bigcodebench": "bigcodebench",
    "mmlu_pro": "mmlu_pro",
    "ifeval": "ifeval",
    "bbh": "bbh",
    "drop": "drop",
    "hotpotqa": "hotpotqa",
    "banking77": "banking77",
    "gsm8k": "gsm8k",
    "cuad": "cuad",
}

GOLD_CHECKS = (
    "bcb/gold_check.dev_bcb.json",
    "bcb/gold_check.heldout_bcb.json",
)

META_KEYS = (
    "title", "n_choices", "official_answer_key", "official_labels", "answer_type",
    "origin", "n_instructions", "libs", "rubric",
)


def read_jsonl(path: pathlib.Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def dumps(row: dict) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def leak_key(record: dict) -> tuple[str, str]:
    raw = record["metadata"]["upstream_source"]
    return (FAMILY.get(raw, raw), str(record["metadata"]["source_id"]))


def reference_for(row: dict, kind: str):
    if kind == "mixed":
        if row["expected"] in (None, ""):
            raise ValueError(f"{row['id']} has no gold answer")
        return row["expected"]
    metric = row["metric"]
    if metric == "ifeval_prompt_strict":
        if not row["instruction_id_list"]:
            raise ValueError(f"{row['id']} has no IFEval instructions")
        return {"instruction_id_list": row["instruction_id_list"], "kwargs": row["kwargs"]}
    if metric == "bcb_unit_tests_pass@1":
        if not row["test"] or not row["canonical_solution"]:
            raise ValueError(f"{row['id']} is missing BigCodeBench gold code or tests")
        return {
            "code_prompt": row["code_prompt"],
            "canonical_solution": row["canonical_solution"],
            "test": row["test"],
            "entry_point": row["entry_point"],
        }
    if metric == "squad_v2_f1>=0.8":
        # Official gold is the answer list. Unanswerable items have an empty list;
        # the prompt already tells the model to write "unanswerable".
        return {"gold_answers": row["gold_answers"]}
    if row["expected"] in (None, "", [], {}):
        raise ValueError(f"{row['id']} has no gold answer")
    return row["expected"]


def scoring_method(row: dict, kind: str) -> str:
    method = row["rubric"] if kind == "mixed" else row["metric"]
    if not method:
        raise ValueError(f"{row['id']} has no scoring method")
    return method


def metadata_for(row: dict, source_file: str, kind: str) -> dict:
    licence = row.get("license") or (MIXED_LICENCE[row["source"]] if kind == "mixed" else None)
    if not licence:
        raise ValueError(f"{row['id']} has no licence")
    meta = {
        "source_file": source_file,
        "original_id": row["id"],
        "upstream_source": row["source"],
        "source_id": row["source_id"],
        "source_split": row.get("source_split"),
        "upstream_split": row.get("split"),
        "subset": row.get("subset") or row.get("slice"),
        "label": row.get("label"),
        "license": licence,
        "domain": row.get("domain"),
        "difficulty": row.get("difficulty"),
        "cluster": row.get("cluster"),
    }
    for key in META_KEYS:
        if key in row and row[key] not in (None, ""):
            meta[key] = row[key]
    return meta


def to_record(row: dict, spec: dict, source_file: str) -> dict:
    if row["set"] not in ("dev", "heldout"):
        raise ValueError(f"{row['id']} set is {row['set']!r}, expected dev or heldout")
    prompt = row.get("prompt") or ""
    if not str(prompt).strip():
        raise ValueError(f"{row['id']} has an empty prompt")
    record = {
        "id": row["id"],
        "source_dataset": spec["source_dataset"],
        "task_type": row["slice"],
        "split": row["set"],
        "prompt": prompt,
        "reference": reference_for(row, spec["kind"]),
        "scoring_method": scoring_method(row, spec["kind"]),
        "metadata": metadata_for(row, source_file, spec["kind"]),
    }
    if list(record) != list(SCHEMA):
        raise ValueError(f"schema drift on {row['id']}")
    return record


def network_reason(detail: list[str]) -> str | None:
    text = " ".join(detail).lower()
    if "drive.google.com" in text or "download and extraction" in text:
        return ("Gold tests download from Google Drive. The committed sandbox gold check "
                "fails with no network, so the item is not usable offline.")
    if "name resolution" in text or "urlopen" in text:
        return ("Gold tests fetch a URL. The committed sandbox gold check fails with no "
                "network, so the item is not usable offline.")
    if "connection reset" in text or "connectionreset" in text:
        return ("Gold tests open a network connection (connection reset). The committed "
                "sandbox gold check fails with no network, so the item is not usable offline.")
    return None


def gold_failures() -> dict[str, dict]:
    """Id -> {reason, status, source_file} for BigCodeBench gold checks that need a network."""
    found: dict[str, dict] = {}
    for rel in GOLD_CHECKS:
        payload = json.loads((HERE / rel).read_text(encoding="utf-8"))
        for item_id, info in (payload.get("failed") or {}).items():
            reason = network_reason(list(info.get("detail") or []))
            if reason is None:
                raise ValueError(
                    f"{rel} failure {item_id} is not a known network failure; "
                    "decide drop vs flag before rebuilding"
                )
            found[item_id] = {"reason": reason, "status": info.get("status"), "gold_check": rel}
    return found


def build_records() -> tuple[list[dict], list[dict]]:
    failures = gold_failures()
    kept: list[dict] = []
    dropped: list[dict] = []
    seen: set[str] = set()
    for spec in SOURCES:
        for split_name, filename in (("dev", spec["dev"]), ("heldout", spec["heldout"])):
            path = HERE / filename
            if not path.is_file():
                raise FileNotFoundError(path)
            for row in read_jsonl(path):
                if row["set"] != split_name:
                    raise ValueError(f"{filename} row {row['id']} has set {row['set']!r}")
                record = to_record(row, spec, filename)
                if record["id"] in seen:
                    raise ValueError(f"duplicate id {record['id']}")
                seen.add(record["id"])
                failure = failures.get(record["id"])
                if failure is None:
                    kept.append(record)
                    continue
                record["metadata"] = {
                    **record["metadata"],
                    "drop_reason": failure["reason"],
                    "gold_check": failure["gold_check"],
                    "gold_status": failure["status"],
                }
                dropped.append(record)
    unused = set(failures) - {row["id"] for row in dropped}
    if unused:
        raise ValueError(f"network gold failures not in the canonical sets: {sorted(unused)}")
    return kept, dropped


def count_table(records: list[dict]) -> dict[str, dict[str, int]]:
    counts = {spec["source_dataset"]: {"dev": 0, "heldout": 0} for spec in SOURCES}
    for row in records:
        counts[row["source_dataset"]][row["split"]] += 1
    return counts


def shared_heldout(records: list[dict]) -> dict[str, int]:
    groups: dict[tuple[str, str], set[str]] = {}
    for row in records:
        if row["split"] != "heldout":
            continue
        groups.setdefault(leak_key(row), set()).add(row["source_dataset"])
    tally: dict[str, int] = {}
    for (family, _source_id), datasets in groups.items():
        if len(datasets) > 1:
            tally[family] = tally.get(family, 0) + 1
    return dict(sorted(tally.items()))


def input_hashes() -> dict[str, str]:
    rels = [name for spec in SOURCES for name in (spec["dev"], spec["heldout"])]
    rels.extend(GOLD_CHECKS)
    return {rel: sha256_file(HERE / rel) for rel in rels}


def render_manifest(kept: list[dict], dropped: list[dict]) -> dict:
    counts = count_table(kept)
    return {
        "schema": list(SCHEMA),
        "counts": {
            "dev": sum(row["split"] == "dev" for row in kept),
            "heldout": sum(row["split"] == "heldout" for row in kept),
            "dropped": len(dropped),
            "by_source": counts,
        },
        "task_types": sorted({row["task_type"] for row in kept}),
        "scoring_methods": sorted({row["scoring_method"] for row in kept}),
        "shared_heldout_source_ids": shared_heldout(kept),
        "dropped": [
            {
                "id": row["id"],
                "source_dataset": row["source_dataset"],
                "split": row["split"],
                "source_id": row["metadata"]["source_id"],
                "reason": row["metadata"]["drop_reason"],
            }
            for row in dropped
        ],
        "not_merged": [
            {
                "path": "demo/data/dev150_*.jsonl",
                "reason": "Later dev draws. Each file is a superset of the canonical dev_*.jsonl "
                          "(same ids plus extra train or validation rows) and shares no id with held-out. "
                          "Merging them would duplicate the original dev membership. HotpotQA has no dev150 file.",
            },
            {
                "path": "demo/data/heldout_v2.jsonl",
                "reason": "A second disjoint draw of the same four mixed sources. The original mixed set "
                          "is dev_calib_v1.jsonl and heldout_v1.jsonl.",
            },
            {
                "path": "demo/data/dev_v2.jsonl",
                "reason": "Datasets v2 (MATH, MBPP, QuALITY, MT-Bench-101, BillSum, JRC-Acquis) were not "
                          "in the requested source list. The matching held-out file is sealed and is not committed.",
            },
            {
                "path": "demo/data/demo_live_50.jsonl",
                "reason": "Hand-written stage prompts, not one of the public benchmark sources.",
            },
        ],
        "inputs_sha256": input_hashes(),
    }


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    line = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([line, rule, *body])


def render_readme(kept: list[dict], dropped: list[dict]) -> str:
    counts = count_table(kept)
    dev_total = sum(item["dev"] for item in counts.values())
    held_total = sum(item["heldout"] for item in counts.values())
    count_rows = []
    for spec in SOURCES:
        name = spec["source_dataset"]
        dev_n = counts[name]["dev"]
        held_n = counts[name]["heldout"]
        count_rows.append([name, spec["label"], str(dev_n), str(held_n), str(dev_n + held_n)])
    count_rows.append(["**total**", "", f"**{dev_total}**", f"**{held_total}**", f"**{dev_total + held_total}**"])
    dropped_rows = [
        [row["id"], row["split"], row["metadata"]["source_id"], row["metadata"]["drop_reason"]]
        for row in dropped
    ]
    task_counts: dict[str, int] = {}
    for row in kept:
        task_counts[row["task_type"]] = task_counts.get(row["task_type"], 0) + 1
    task_line = ", ".join(f"`{name}` {task_counts[name]}" for name in sorted(task_counts))
    shared = shared_heldout(kept)
    shared_bits = ", ".join(f"{name} {n}" for name, n in shared.items()) or "none"
    return f"""# Unified mixed benchmark

One benchmark file built only from JSONL already committed in this repo. The builder is
`demo/data/build_mixed_unified.py`. It does not download data and it does not call a model.

Usable items are in `mixed_unified.jsonl`. Items that cannot be scored offline are in `dropped.jsonl`
and are absent from the usable file. `manifest.json` repeats the counts, the input sha256s, and the
list of committed files that were left out.

## Schema

Each line is one JSON object. `reference` is the gold answer.

| Field | Meaning |
| --- | --- |
| `id` | Id from the source file. Unique across the usable file and the dropped file. |
| `source_dataset` | Which committed set the row came from. |
| `task_type` | The source `slice` (the question type). Finer subtype is `metadata.subset`. |
| `split` | `dev` or `heldout`, copied from the source file's `set`. |
| `prompt` | The source prompt, unchanged. |
| `reference` | Gold answer used by `scoring_method`. |
| `scoring_method` | Scorer or judge-rubric name from the source row. |
| `metadata` | Provenance, licence, subtype, and scorer fields that are not the gold itself. |

`split` is this repo's dev / held-out membership. The upstream train, validation, or test label stays in
`metadata.upstream_split` and `metadata.source_split`. A held-out row is never written as `dev`.

`reference` by scoring method:

| Scoring method | `reference` |
| --- | --- |
| `faq_banking`, `out_of_scope`, `reasoning_numeric`, `extraction_cuad` | The source `expected` string (intent, number, or CUAD clause JSON). |
| `intent_exact_match` | Intent name. |
| `exact_match_letter`, `exact_match_letter_aj`, `bbh_exact_match` | Gold letter or short answer. |
| `squad_v2_f1>=0.8` | `{{"gold_answers": [...]}}`. Unanswerable rows have an empty list. |
| `drop_f1>=0.8` | Official DROP answer objects (`answer` plus validated answers). |
| `hotpot_f1>=0.8` | Gold answer string. |
| `ifeval_prompt_strict` | `{{"instruction_id_list", "kwargs"}}`. IFEval has no string gold; the checker uses these constraints. |
| `bcb_unit_tests_pass@1` | `code_prompt`, `canonical_solution`, `test`, and `entry_point`. |

## Counts

{_md_table(["source_dataset", "what it is", "dev", "heldout", "total"], count_rows)}

Task types kept, with item counts: {task_line}.

Subtypes stay in `metadata.subset`. That includes ARC-Easy and ARC-Challenge, SQuAD answerable and
unanswerable, HotpotQA bridge and comparison, CLINC in-scope and `oos`, the 27 BBH tasks, DROP number /
span / spans / date, IFEval instruction groups, MMLU-Pro subjects, and Banking77 intents.

The original mixed set is four tasks from four upstream datasets: Banking77 FAQ (`faq_banking`),
CLINC150 out-of-scope only (`out_of_scope`), GSM8K (`reasoning_numeric`), and CUAD excerpts
(`extraction_cuad`). The dedicated CLINC150 and Banking77 files are a different task: classify the
message into one intent from the full label list. Both formulations are kept.

## Dropped

These BigCodeBench rows are in the committed dev or held-out files, and their committed gold check
fails because the official tests need a network. They are not in `mixed_unified.jsonl`.

{_md_table(["id", "split", "source id", "why"], dropped_rows)}

`demo/data/bcb/gold_check.dev150_bcb.json` also records `dbcb2-0058` (timeout) and `dbcb2-0141`
(a gold assertion that is not a network error). Those ids belong to the dev150 draw, which is not
part of this file.

## Licences

Every source below allows redistribution with attribution. CC BY-SA 4.0 also requires share-alike on
those portions. This directory stores the prompt and the gold. No source in this set required an
ids-only loader.

| source_dataset | licence recorded in the repo | attribution |
| --- | --- | --- |
| mixed_v1 / Banking77 | CC BY 4.0 | Casanueva et al., Efficient Intent Detection with Dual Sentence Encoders, NLP4ConvAI 2020 |
| mixed_v1 / CLINC150 | CC BY 3.0 | Larson et al., An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction, EMNLP 2019 |
| mixed_v1 / GSM8K | MIT | Cobbe et al., Training Verifiers to Solve Math Word Problems, 2021 |
| mixed_v1 / CUAD | CC BY 4.0 | Hendrycks et al., CUAD, NeurIPS 2021 |
| arc | CC BY-SA 4.0 | AI2 ARC, `allenai/ai2_arc` |
| squad | CC BY-SA 4.0 | Rajpurkar, Jia and Liang 2018, `rajpurkar/squad_v2` |
| ifeval | Apache-2.0 | `google/IFEval` |
| bigcodebench | Apache-2.0 | `bigcode/bigcodebench` v0.1.4 |
| mmlu_pro | MIT | `TIGER-Lab/MMLU-Pro` |
| bbh | MIT | Suzgun et al., BIG-Bench Hard |
| drop | CC BY-SA 4.0 | Dua et al., DROP; official `drop_dataset.zip` |
| clinc150 | CC BY 3.0 | `clinc/clinc_oos` config `plus` |
| banking77 | CC BY 4.0 | `PolyAI/banking77` |
| hotpotqa | CC BY-SA 4.0 | Yang et al., HotpotQA, distractor setting |

The per-row string is `metadata.license`, copied from the source row. Mixed-set rows have no licence
field, so the builder fills it from `demo/DATASETS.md`.

## Held-out overlap inside the file

Dev and held-out share no `id`, no `prompt`, and no `(upstream family, source_id)`.

Some held-out source ids appear twice, once in `mixed_v1` and once in the dedicated intent set, with
different prompts. Both copies stay on the held-out side. Shared held-out source ids: {shared_bits}.

## Committed data that was not merged

- `dev150_*.jsonl` (no HotpotQA file): superset of the canonical 40-item dev file. Same dev ids, plus more train or validation rows, and no held-out ids. Left out so the original dev membership is not duplicated.
- `heldout_v2.jsonl`: a second disjoint sample of the same four mixed sources. The original set is v1.
- `dev_v2.jsonl`: MATH, MBPP, QuALITY, MT-Bench-101, BillSum, and JRC-Acquis. Not in the requested list. The paired held-out text is sealed and is not in the repo, so a full split cannot be built from committed files.
- `demo_live_50.jsonl`: 50 hand-written stage prompts.

All eleven requested sources are present and included: the original mixed set, ARC, SQuAD 2.0, IFEval,
BigCodeBench, MMLU-Pro, BBH, DROP, CLINC150, Banking77, and HotpotQA.

## How it was built

1. Read the dev and held-out JSONL named in `SOURCES` inside `build_mixed_unified.py`.
2. Map each row onto the schema above. Keep the source `set` as `split`.
3. Read `bcb/gold_check.dev_bcb.json` and `bcb/gold_check.heldout_bcb.json`. Drop a row only when that gold check failed because the tests need a network.
4. Write this directory.

From `demo/`:

```bash
python data/build_mixed_unified.py --check
uv run --group dev pytest -q tests/test_mixed_unified.py
```

`--check` rebuilds in memory and compares the four files byte for byte. It does not call a model.
"""


def render_outputs(kept: list[dict], dropped: list[dict]) -> dict[str, str]:
    manifest = render_manifest(kept, dropped)
    return {
        OUT_JSONL.name: "".join(dumps(row) + "\n" for row in kept),
        OUT_DROPPED.name: "".join(dumps(row) + "\n" for row in dropped),
        OUT_README.name: render_readme(kept, dropped),
        OUT_MANIFEST.name: json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
    }


def write_outputs(directory: pathlib.Path | None = None) -> dict[str, str]:
    kept, dropped = build_records()
    files = render_outputs(kept, dropped)
    target = directory or OUT_DIR
    target.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (target / name).write_text(text, encoding="utf-8")
    return files


def check() -> None:
    files = render_outputs(*build_records())
    mismatches = []
    for name, text in files.items():
        path = OUT_DIR / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            mismatches.append(name)
    if mismatches:
        raise SystemExit(f"mixed_unified out of date: {', '.join(mismatches)}. Re-run without --check.")
    print(f"ok {sum(1 for _ in files[OUT_JSONL.name].splitlines())} usable, "
          f"{sum(1 for _ in files[OUT_DROPPED.name].splitlines())} dropped")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build demo/data/mixed_unified from committed JSONL.")
    parser.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    args = parser.parse_args()
    if args.check:
        check()
        return
    write_outputs()
    print(f"wrote {OUT_DIR}")


if __name__ == "__main__":
    main()
