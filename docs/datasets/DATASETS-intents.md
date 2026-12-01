# CLINC150 and Banking77 (pre-registration, batch 2, 16 Nov 2026)

Batch 2 brief: "CLINC150 (clinc/clinc_oos 'plus'), Banking77". One builder (`demo/data/build_intents.py`), one
scorer. Written and committed **before any answer of either dataset exists**.

## 1. What was built

| | CLINC150 | Banking77 |
|---|---|---|
| Source | [clinc/clinc_oos](https://huggingface.co/datasets/clinc/clinc_oos) config `plus`, revision `155b9c710419136e17307b80d0a13e68cd46b4ec` | [PolyAI/banking77](https://huggingface.co/datasets/PolyAI/banking77), revision `1846984189f2bc0ac51c6fc3a600fa9e1714e0c6` |
| Licence | CC BY 3.0 | CC BY 4.0 |
| Intents | 150 + `oos` | 77 |
| Dev | 40 from validation, in-scope / oos 33 / 7 | 40 from train (seeded sample, 29 intents) |
| Held-out | 300 from test, in-scope / oos 245 / 55 (proportional to test 4,500 / 1,000) | 300 from test, stratified by intent (77 intents, 3–4 each) |
| Overlap | 0 by normalised text | 0 by normalised text |

Parquet sha256s are pinned in the builder; label names come from the parquet's own feature metadata. Seed
`20261116`. Prompt: the full intent list (alphabetical, names as in the source), the message, "Answer with the intent
name exactly as written in the list. End with one line: 'Final answer: <intent>'"; CLINC adds "If the message fits
none of the intents, answer oos."

## 2. Scorer and pass criterion

`scorers_ds.score_intent`: the last `Final answer:` line, markdown / quotes / trailing period stripped, lower-cased,
spaces and hyphens turned into underscores, **exact match** with the gold intent name. No judge.

## 2b. Output caps (pre-registered, before any answer)

Opus 5.5 medium and Sonnet 5.5 medium `maxTokens` 4,000; Luna 1,500 (DATASETS-mmlupro.md 2b).

## 3. Cost estimate ($0)

Analogue: dev_v2 long_doc_qa (overstates output for a one-label answer). Projection, not measurement.

CLINC150:

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.03 | 0.03 | 0.29 |
| always-opus | 3.18 | 3.74 | 5.44 | 33.18 |
| always-sonnet | 1.25 | 1.43 | 1.82 | 15.08 |
| routed | 0.03 | 1.88 | 5.44 | 33.18 |
| **total** | **4.55** | **7.15** | **12.80** | **81.86** |

Banking77:

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.03 | 0.29 |
| always-opus | 2.98 | 3.54 | 5.24 | 32.98 |
| always-sonnet | 1.16 | 1.34 | 1.73 | 14.99 |
| routed | 0.02 | 1.78 | 5.24 | 32.98 |
| **total** | **4.24** | **6.74** | **12.30** | **81.35** |

Held-out runs only if `ds_run.py project --dataset <name>` (measured dev cost, routed at its worst case) is ≤ $10.

## 4. Method

As DATASETS-squad.md sections 4 and 5, with `clinc` / `banking77`.
