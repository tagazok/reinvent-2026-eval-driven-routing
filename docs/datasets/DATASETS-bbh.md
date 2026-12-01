# BIG-Bench Hard (pre-registration, batch 2, 16 Nov 2026)

Batch 2, second in "high fit first" order after MMLU-Pro (GPQA skipped: gated). Written and committed **before any
BBH answer exists**.

## 1. What was built

| | |
|---|---|
| Source | [suzgunmirac/BIG-Bench-Hard](https://github.com/suzgunmirac/BIG-Bench-Hard) `bbh/*.json`, commit `9ee07bd481feebf959a6b59d61ea57bdcf30964d`, 27 files, each sha256 pinned in `demo/data/build_bbh.py` |
| Licence | MIT |
| Pool | 6,511 items in one split per task. Dropped before sampling: 3 label-format errors and 4 repeated inputs: causal_judgement:104 duplicate_input, causal_judgement:119 duplicate_input, movie_recommendation:163 label_format, ruin_names:144 label_format, ruin_names:99 label_format, sports_understanding:155 duplicate_input, sports_understanding:227 duplicate_input |
| Dev / held-out | 40 / 300, both from the same pool, disjoint per task (seeded shuffle; first a_dev to dev, next a_heldout to held-out), stratified by task proportional to task sizes (held-out 7–12 per task, 27 tasks) |
| Overlap | 0 by source id; 0 by whitespace-normalised prompt (punctuation kept: dyck / boolean inputs differ only in symbols) |
| Seed | `20261116` |

Prompt: zero-shot. The official `input` verbatim, then a task-specific format line ("End with one line: 'Final
answer: (<letter>)'", "True/False", "Yes/No", "valid/invalid", "<integer>", the closing brackets separated by spaces,
or the words in alphabetical order separated by spaces). No CoT exemplars. Generic system prompt unchanged.

Caveat: BBH has no official train/test split; dev and held-out come from the same task distributions (disjoint
items), as with the ARC v2 slices built from a single split.

## 2. Scorer and pass criterion

`scorers_ds.score_bbh`: exact match on the official target after extracting the last `Final answer:` line (else the
last non-empty line), stripping markdown, quotes, `\boxed{}` and a trailing period, then normalising to the
target's form: letter → `(X)`; integer → first integer (commas removed); brackets → bracket characters joined by
spaces; boolean / yes-no / valid-invalid → first word, case-insensitive; word_sorting → lower-cased tokens joined
by single spaces. No judge.

## 2b. Output caps (pre-registered, before any answer)

Opus 5.5 medium and Sonnet 5.5 medium `maxTokens` 4,000 (plan D 6,000); Luna 1,500. Same reasoning as
DATASETS-mmlupro.md 2b. Answers that hit a cap are reported as truncated and scored as given.

## 3. Cost estimate ($0)

Analogue: dev_v2 math_hard + long_doc_qa, same three cells. Projection, not measurement.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.01 | 0.02 | 0.05 | 0.28 |
| always-opus | 2.19 | 3.39 | 7.16 | 32.16 |
| always-sonnet | 0.78 | 1.11 | 2.09 | 14.62 |
| routed | 0.01 | 1.71 | 7.16 | 32.16 |
| **total** | **3.01** | **6.24** | **16.48** | **79.26** |

Held-out runs only if `ds_run.py project --dataset bbh` (measured dev cost, routed at its worst case) is at most $10.

## 4. Method

As DATASETS-squad.md section 4 and 5, with `bbh`.
