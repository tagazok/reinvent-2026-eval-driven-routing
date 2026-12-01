# HotpotQA, distractor setting (pre-registration, batch 2, 16 Nov 2026)

Batch 2 brief: "HotpotQA (distractor setting)". Written and committed **before any HotpotQA answer exists**.

## 1. What was built

| | |
|---|---|
| Source | [hotpotqa/hotpot_qa](https://huggingface.co/datasets/hotpotqa/hotpot_qa) config `distractor`, revision `1908d6afbbead072334abe2965f91bd2709910ab`, parquet sha256 pinned in `demo/data/build_hotpotqa.py` |
| Licence | CC BY-SA 4.0 |
| Dev | 40 from **train**, level `hard` only (validation is all `hard`) |
| Held-out | 300 from **validation** (7,405) |
| Strata | type, proportional to validation counts: held-out bridge 240, comparison 60; dev 32 / 8 |
| Overlap | 0 by id, normalised prompt, normalised question and gold-paragraph title pair |
| Seed | `20261116` |

Prompt: the 10 paragraphs (2 gold + 8 distractors) in official order as "Title: …" + sentences, the question, then
"Give the shortest answer: a name, a phrase or a number copied from the paragraphs, or yes / no. End with one line:
'Final answer: <answer>'". Answer only; supporting-fact prediction is not asked or scored.

## 2. Scorer and pass criterion

`scorers_ds.score_hotpot`: the **official** `f1_score` / `exact_match_score` from `hotpotqa/hotpot@3635853`
`hotpot_evaluate_v1.py` (vendored verbatim with sha256 check in `demo/vendor/hotpot_eval/`, Apache-2.0; stdlib json
stands in for its top-level `import ujson`, used only by its file-reading main). Prediction = the last
`Final answer:` line with markdown stripped. Official yes/no rule: a yes/no gold or prediction scores 0 unless both
normalise to the same word. **PASS = answer F1 ≥ 0.8** (as SQuAD / DROP here). EM and F1 recorded per item.

## 2b. Output caps (pre-registered, before any answer)

Opus 5.5 medium and Sonnet 5.5 medium `maxTokens` 4,000; Luna 1,500 (DATASETS-mmlupro.md 2b).

## 3. Cost estimate ($0)

Analogue: dev_v2 long_doc_qa. Prompts are long (~1.4k tokens), so input dominates. Projection, not measurement.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.05 | 0.06 | 0.06 | 0.32 |
| always-opus | 5.16 | 5.73 | 7.43 | 35.17 |
| always-sonnet | 2.16 | 2.34 | 2.73 | 15.99 |
| routed | 0.05 | 2.89 | 7.43 | 35.17 |
| **total** | **7.61** | **11.19** | **17.82** | **86.93** |

Held-out runs only if `ds_run.py project --dataset hotpotqa` (measured dev cost, routed at its worst case) is ≤ $10.

## 4. Method

As DATASETS-squad.md sections 4 and 5, with `hotpotqa`.
