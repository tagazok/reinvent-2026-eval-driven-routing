# Unified mixed benchmark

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
| `squad_v2_f1>=0.8` | `{"gold_answers": [...]}`. Unanswerable rows have an empty list. |
| `drop_f1>=0.8` | Official DROP answer objects (`answer` plus validated answers). |
| `hotpot_f1>=0.8` | Gold answer string. |
| `ifeval_prompt_strict` | `{"instruction_id_list", "kwargs"}`. IFEval has no string gold; the checker uses these constraints. |
| `bcb_unit_tests_pass@1` | `code_prompt`, `canonical_solution`, `test`, and `entry_point`. |

## Counts

| source_dataset | what it is | dev | heldout | total |
| --- | --- | --- | --- | --- |
| mixed_v1 | Original mixed set (FAQ, extraction, reasoning, out of scope) | 360 | 1350 | 1710 |
| arc | AI2 ARC (Easy + Challenge) | 40 | 300 | 340 |
| squad | SQuAD 2.0 | 40 | 300 | 340 |
| ifeval | IFEval | 40 | 300 | 340 |
| bigcodebench | BigCodeBench (instruct, v0.1.4) | 39 | 297 | 336 |
| mmlu_pro | MMLU-Pro | 40 | 300 | 340 |
| bbh | BIG-Bench Hard | 40 | 300 | 340 |
| drop | DROP | 40 | 300 | 340 |
| clinc150 | CLINC150 (plus) | 40 | 300 | 340 |
| banking77 | Banking77 | 40 | 300 | 340 |
| hotpotqa | HotpotQA (distractor, hard) | 40 | 300 | 340 |
| **total** |  | **759** | **4347** | **5106** |

Task types kept, with item counts: `arc` 340, `banking77` 340, `bbh` 340, `bigcodebench` 336, `clinc` 340, `drop` 340, `extraction` 380, `faq` 570, `hotpotqa` 340, `ifeval` 340, `mmlu_pro` 340, `out_of_scope` 380, `reasoning` 380, `squad` 340.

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

| id | split | source id | why |
| --- | --- | --- | --- |
| dbcb-hard-0018 | dev | BigCodeBench/1012 | Gold tests download from Google Drive. The committed sandbox gold check fails with no network, so the item is not usable offline. |
| hobcb-hard-0010 | heldout | BigCodeBench/101 | Gold tests fetch a URL. The committed sandbox gold check fails with no network, so the item is not usable offline. |
| hobcb-hard-0052 | heldout | BigCodeBench/590 | Gold tests fetch a URL. The committed sandbox gold check fails with no network, so the item is not usable offline. |
| hobcb-hard-0094 | heldout | BigCodeBench/1040 | Gold tests open a network connection (connection reset). The committed sandbox gold check fails with no network, so the item is not usable offline. |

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
different prompts. Both copies stay on the held-out side. Shared held-out source ids: banking77 43, clinc150 13.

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
