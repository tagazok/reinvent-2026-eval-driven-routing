# DROP (pre-registration, batch 2, 16 Nov 2026)

Batch 2 brief: "DROP (train for dev, part of validation for held-out)". Written and committed **before any DROP
answer exists**.

## 1. What was built

| | |
|---|---|
| Source | Official release `drop_dataset.zip` (https://s3-us-west-2.amazonaws.com/allennlp/datasets/drop/drop_dataset.zip), sha256 `39d2278a29fd729de301b111a45f434c24834f40df8f4ff116d864589e3249d6` (no version tag; the sha is the revision). Not the Hub mirror: `ucinlp/drop` merges `answer` and `validated_answers` into one span list, which the official metric cannot use |
| Licence | CC BY-SA 4.0 |
| Dev | 40 from **train**, one question per passage |
| Held-out | 300 from the official **dev** split (the public validation set; 582 passages), one question per passage |
| Strata | official answer type, proportional to dev-split counts: held-out number 184, span 93, spans 18, date 5 (history 214, NFL 86) |
| Overlap | 0 by query id, normalised prompt, passage id and passage text |
| Seed | `20261116` |

Prompt: passage + question + "The answer is a number, a date, or text copied from the passage. If the answer has
several parts, separate them with ' | '. End with one line: 'Final answer: <answer>'."

## 2. Scorer and pass criterion

`scorers_ds.score_drop` calls the **official DROP evaluator**
(`allenai/allennlp-reading-comprehension@14fc0a42`, `allennlp_rc/eval/drop_eval.py`, vendored verbatim with sha256
check in `demo/vendor/drop_eval/`, Apache): `get_metrics(prediction, gold)` maximised over `answer` +
`validated_answers`, exactly as its `evaluate_json` does. The prediction is the last `Final answer:` line (markdown
and a trailing period stripped), split on `|` into a span list when it has several parts.
**PASS = DROP F1 ≥ 0.8** (same threshold as SQuAD 2.0 here). EM and F1 are recorded per item. Needs
`uv run --group drop` (numpy, scipy).

## 2b. Output caps (pre-registered, before any answer)

Opus 5.5 medium and Sonnet 5.5 medium `maxTokens` 4,000; Luna 1,500 (DATASETS-mmlupro.md 2b).

## 3. Cost estimate ($0)

Analogue: dev_v2 long_doc_qa + math_hard. Projection, not measurement.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.06 | 0.29 |
| always-opus | 2.74 | 3.93 | 7.71 | 32.70 |
| always-sonnet | 1.02 | 1.36 | 2.33 | 14.86 |
| routed | 0.02 | 1.98 | 7.71 | 32.70 |
| **total** | **3.85** | **7.35** | **17.85** | **80.64** |

Held-out runs only if `ds_run.py project --dataset drop` (measured dev cost, routed at its worst case) is ≤ $10.

## 4. Method

As DATASETS-squad.md sections 4 and 5, with `drop` (collect with `uv run --group drop`).
