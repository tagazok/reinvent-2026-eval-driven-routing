# MMLU-Pro (pre-registration, batch 2, 16 Nov 2026)

Batch 2: Luca 14:49 "Then go back to other datasets mentioned in the notion page", 14:52 "ok, let's go with high fit
first". Written and committed **before any MMLU-Pro answer exists**. GPQA (first in the queue) was skipped: the Hub
dataset is gated (HTTP 401 without an accepted gate), as the brief allowed.

## 1. What was built

| | |
|---|---|
| Source | [TIGER-Lab/MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro), revision `b189ec765aa7ed75c8acfea42df31fdae71f97be`, parquet sha256 pinned in `demo/data/build_mmlu_pro.py` |
| Licence | MIT |
| Dev | 40 from **validation** (the 70-item few-shot pool), stratified by category proportional to test sizes |
| Held-out | 300 from **test** (12,032), same stratification (math 34, physics 32, chemistry 28, law 28, …, history 10) |
| Overlap | 0 by question_id and normalized prompt |
| Seed | `20261116` |

Prompt: the ARC / QuALITY multiple-choice wrapper, options lettered A–J in official order, "End with one line:
'Final answer: <letter>'". Generic system prompt unchanged.

## 2. Scorer and pass criterion

`scorers_ds.score_mc`: first standalone letter A–J on the last `Final answer:` line (else the last standalone letter
in the reply) == the official answer. PASS = exact match. No judge.

## 2b. Output caps (pre-registered, before any answer)

Opus 5.5 medium and Sonnet 5.5 medium: `maxTokens` 4,000 (plan D: 6,000). Luna: 1,500 (unchanged). Reason: cost
(the parent's 15:10 brief) without truncating normal answers; the largest measured Opus 5.5 medium answer on
short-answer / multiple-choice work in this repo is 1,696 tokens. Answers that hit a cap are reported as truncated
and scored as given. Caps are not changed after any result. They are recorded in the frozen router file.

## 3. Cost estimate ($0)

Output tokens: measured dev_v2 analogue (math_hard + long_doc_qa, same three cells). Projection, not measurement.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.05 | 0.28 |
| always-opus | 2.34 | 3.54 | 7.31 | 32.30 |
| always-sonnet | 0.84 | 1.18 | 2.15 | 14.68 |
| routed | 0.02 | 1.78 | 7.31 | 32.30 |
| phase A | | 0.019 | | 0.053 |
| **total** | **3.23** | **6.54** | **16.85** | **79.62** |

Rule (parent 15:10): held-out always-arms run only if the whole-dataset projection from MEASURED dev cost, routed
arm included at its worst case (all Opus), is at most $10 (`ds_run.py project --dataset mmlupro`).

## 4. Method

Identical to DATASETS-squad.md section 4 (ARC v2 with Luna): phase A categories from dev prompts only, Mac Decider,
tier rule `opus_pass − luna_pass > 1` per category, no confidence fallback, frozen `frozen_router.mmlupro.json`,
held-out once. Commands: DATASETS-squad.md section 5 with `mmlupro`.
