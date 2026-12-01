# Datasets v2: six new request types (pre-registration, 3 Nov 2026)

Why: on the v1 dev set (360 requests, 4 single-turn types) always-Sonnet 5.5 medium is statistically indistinguishable
from always-Opus 5.5 medium under the Opus judge (−1.1 pp [−3.3, +1.1], −65% cost). Luca, 3 Nov 22:28 Rome:
"Recuperiamo e proviamo altri dataset vari e differenti". The question is whether "Sonnet is always fine" survives
tasks that v1 lacks: harder reasoning, code, long documents in context, multi-turn, summarization and EN→IT legal
translation.

**Written before any v2 answer exists.** Nothing below has been run on a model. Building the sets cost $0.

> **Dev vs held-out (Tech-e-lla, 3 Nov).** The dev run (`dev_v2`, 428 items) is used **only to choose the routing for
> the six new types** (which of Opus medium / Sonnet medium / GPT-6 Luna none each type goes to) and to check that
> the pipeline, caps and judge behave. No claim about "Sonnet is fine" / "Opus has a margin" / "the router saves X%"
> is drawn from dev. **Conclusions are drawn only on the sealed held-out v3**, run once after the routing choice,
> prompts, rubrics, caps and analysis are frozen in `demo/data/v2/routing_choice.json` (the runner refuses held-out
> before that file exists, and without `--heldout-authorised`).

## 1. What was built

| Type (`slice`) | Dataset | Licence (checked 3 Nov 2026) | Dev | Held-out (sealed) | Pass/fail metric |
|---|---|---|---|---|---|
| `math_hard` | [MATH](https://huggingface.co/datasets/EleutherAI/hendrycks_math) (Hendrycks), **Level 5 only**, equal per subject (7) | MIT | 90 (train) | 150 (test) | local exact match on the normalized `\boxed{}` / "Final answer"; a mismatch can go to the judge (`math_equiv` rubric), reported separately |
| `code` | [MBPP](https://huggingface.co/datasets/google-research-datasets/mbpp) (`full`) | CC BY 4.0 | 80 (train) | 150 (test) | local: the 3 MBPP asserts pass (subprocess, 10 s timeout) |
| `long_doc_qa` | [QuALITY v1.0.1](https://github.com/nyu-mll/quality) (whole article in context, ~5k words, 4 options), half from the `hard` subset | CC BY 4.0 (articles: Project Gutenberg, OANC, CC BY sources; licence kept per row) | 60 (train) | 115 (official dev; test labels are not public) | local exact match on the letter |
| `multi_turn` | [MT-Bench-101](https://github.com/mtbench101/mt-bench-101) (13 tasks; earlier turns given, answer the last one) | Apache-2.0 (repo) | 78 (6 per task) | 156 (12 per task) | Opus judge, `multi_turn` rubric, final turn in context; the dataset's last reply is "one acceptable reply" |
| `summarization` | [BillSum](https://huggingface.co/datasets/FiscalNote/billsum) (US bills, 3,000–12,000 characters) | CC0 1.0 | 60 (train) | 150 (test) | Opus judge, `summarization_bill` rubric; ROUGE-L reported next to it |
| `translation` | [JRC-Acquis v3.0](https://joint-research-centre.ec.europa.eu/language-technology-resources/jrc-acquis_en) EN→IT via [OPUS](https://opus.nlpl.eu/JRC-Acquis/corpus/version/JRC-Acquis), 3–6 aligned sentences per passage, documents from 2000 on | EU reuse (Decision 2011/833/EU), attribution required; see §4 | 60 | 150 | Opus judge, `translation_legal_it` rubric; chrF++ reported next to it |
| **Total** | | | **428** | **871** | |

Files: `demo/data/build_datasets_v2.py` (builder, pinned revisions + sha256), `demo/data/dev_v2.jsonl` (dev, committed),
`demo/data/datasets_v2.manifest.json` (sources, sha256s, counts, overlap checks), `demo/src/routing_demo/core/scorers_v2.py` (local $0
metrics: letter, math, unit tests, chrF++, ROUGE-L), `demo/src/routing_demo/harness/estimates/estimate_datasets_v2.py` (cost estimate),
`demo/tests/test_datasets_v2.py`. `evalsets.py` gains `dev_v2` and `heldout_v3`.

Rows use the v1 request format (`id, slice, prompt, expected, label, set, split, source, source_split, source_id,
cluster, rubric, domain, difficulty`) plus `metric`; `multi_turn` rows also carry `messages` (the conversation), and
`prompt` holds the same conversation flattened (used by the judge and by single-turn tools). The v2 runner sends the
earlier turns as real Converse turns (`config.json datasets_v2.multi_turn_mode = "messages"`). Code rows carry `tests`.

## 2. Split rule, seed, held-out seal

- Seed **20261103**, one RNG stream per source and split (`f"{seed}:{source}:{split}"`), as in v1.
- Official splits where they exist: dev from TRAIN; held-out from TEST (MATH, MBPP, BillSum) or the official DEV
  split (QuALITY). MT-Bench-101 and JRC-Acquis have no split: whole dialogues / whole documents go to one side by a
  seeded hash of their id. JRC passages are also refused if any of their sentences occurs in a document on the other
  side (EU boilerplate repeats).
- Overlap dev × held-out by source id, by cluster (article / dialogue / document / task) and by normalized text: all 0.
- **Held-out v3 is sealed**: written to `demo/data/.cache/v2/out/heldout_v3.jsonl` (gitignored), never printed, never
  opened for tuning. Only its sha256, counts and an ids-hash are committed (manifest). It is evaluated once, with
  prompts, rubrics, router and policy frozen on dev, and only with Luca's explicit go.
- Reproducible: `uv run --group data python data/build_datasets_v2.py --check` (byte-identical).

## 3. Pre-registered expectations (before any result)

One generic system prompt (the approved v1 one), the same for every model; no model-tuned prompts. Judge = Opus 5.5,
PASS/FAIL, one generic rubric per type (`RUBRICS_V2`, DRAFT pending Luca). The sealed held-out was not scored,
so these strings are not the pass rule of any committed result. Local metrics are in `demo/src/routing_demo/core/scorers_v2.py`.
The frozen v3 router does not read them. **All six types are kept and reported**,
including those where routing or Sonnet does not help; none is dropped after seeing results.

| Type | Why chosen | Expected Opus − Sonnet medium | Expected cheap model (GPT-6 Luna none) |
|---|---|---|---|
| `math_hard` | multi-step competition maths, far harder than GSM8K (official solutions are 3.0× longer) | **real margin: +5 to +15 pp** (CI excludes 0) | far below both |
| `long_doc_qa` | ~8.5k input tokens in context; the `hard` half defeats skimming | **margin on the hard half (+5 to +10 pp)**, small overall | well below on hard |
| `code` | executable pass/fail, no judge in the loop | parity (\|Δ\| < 5 pp); MBPP is near saturation and has some faulty asserts | close behind |
| `multi_turn` | context tracking across turns, which v1 lacks entirely | small margin (0 to +5 pp), judge-dependent | below (short answers) |
| `summarization` | long legal input, free-form output | parity under the judge; ROUGE-L no difference | slightly below |
| `translation` | EN→IT legal, an Italian-speaker use case | parity (chrF++ within 2 points) | slightly below |

Falsification rule (applied **on held-out v3 only**): "Sonnet medium is always fine" fails if, on any type, the
paired Opus − Sonnet difference has a 95% CI (cluster bootstrap, `bootstrap.py`) that excludes 0 in Opus's favour.
Dev numbers are reported as "routing-selection data", never as evidence. Per-type CI is roughly ±8–12 pp at 60–90
items, ±7–9 pp at the full held-out (115–156 per type) and ±10–11 pp with plan C's 70-per-type held-out subsample
(§7), so plan C can only detect large margins.

**Contamination.** MBPP (2021), MATH (2021) and GSM8K (2021, v1) have been public for years, with solutions, and are
very likely in every model's training data; QuALITY (2021) and BillSum (2019) are public too. A high score can be
recall rather than skill, and recall flatters every model similarly. So **parity on `code` (and on `math_hard`) is
weak evidence** that Sonnet matches Opus on unseen code or maths; a margin, if it shows, is more informative than
parity. MT-Bench-101 references were written by GPT-4 (§4). JRC-Acquis is public too, but the judge grades
translation quality rather than recall of the official Italian text. None of this is corrected for; it is reported
next to each result.

## 3b. Equal `max_tokens` per type, truncation reported

One cap per type, **identical for every model and reasoning level** (thinking tokens included), in
`config.json datasets_v2.max_tokens_by_type` and applied by `demo/src/routing_demo/harness/datasets_v2_run.py` (only `maxTokens` replaces the
v1 smoke request shape; the per-level v1 caps are not used for v2):

| math_hard | long_doc_qa | code | multi_turn | summarization | translation |
|---|---|---|---|---|---|
| 8,000 | 4,000 | 4,000 | 3,000 | 3,000 | 3,000 |

Each answer stores `stop`; `datasets_v2_run.py report` prints and saves (`data/v2/<set>/truncation.json`)
pass / truncated (`stop == "max_tokens"`) / n **per model × type**, and the note will report it next to every pass
rate. A truncated answer is scored as it is (no retry, no raise of the cap after seeing results). If any
model × type exceeds 5% truncation on dev, the cap for that type is raised **for all models** before held-out and
the change is logged here.

## 3c. Opus judging Opus: pre-registered cross-check

For the judge-scored types (`multi_turn`, `summarization`, `translation`) Opus 5.5 judges answers from Opus itself, so
self-preference is possible. Pre-registered checks, computed by `datasets_v2_run.py report` ($0, from cached
verdicts) and saved to `data/v2/<set>/judge_crosscheck.json`:

1. **Judge vs reference metric.** Every judged answer also gets ROUGE-L and chrF++ against the dataset reference
   (`scorers_v2.score_row`). Per model × type: AUC of the metric for judge-PASS vs judge-FAIL answers (primary
   metric: ROUGE-L for multi-turn and summarization, chrF++ for translation). Gate: AUC ≥ 0.65; and the Opus − Sonnet
   gap in mean metric must have the same sign as the gap in judge pass rate (or both within noise).
2. **Second judge on a fixed-seed sample.** GPT-5.6 Sol (`config.json judge`, the v1 reference judge, $4/$20 per 1M,
   promotional rate documented until at least 21 Nov 2026; re-check the price after that) re-judges, with the same
   prompt and rubric, 40 items per judged type, chosen by seeded id hash (`20261103:second-judge`), the same items for
   Opus medium and Sonnet medium (240 verdicts on held-out). Gates: Cohen's κ(Opus, Sol) ≥ 0.6 per type, and
   (Opus-judge − Sol) pass rate on Opus's answers not larger than on Sonnet's by more than 5 pp (self-preference).
3. If a gate fails, the Opus-judge result for that type is reported **with the failure flag and the Sol / metric
   numbers next to it**, and that type cannot support a "Sonnet is fine" or "Opus has a margin" conclusion on its own.

The judge instruction for v2 drops the "customer-support" wording (`models.judge(..., preamble="You are a strict
evaluator of answers.")`; v1 calls are unchanged).

## 4. Licences, gating, blockers

- No dataset here is gated. CC BY 4.0 / CC0 / MIT / Apache-2.0 allow redistribution and a public talk with attribution;
  the credits slide must add MATH (Hendrycks et al. 2021), MBPP (Austin et al. 2021), QuALITY (Pang et al. 2022),
  MT-Bench-101 (Bai et al. 2024), BillSum (Kornilova & Eidelman 2019), JRC-Acquis (Steinberger et al. 2006) and OPUS
  (Tiedemann 2012).
- **JRC-Acquis**: reuse under Commission Decision 2011/833/EU with attribution ("source: JRC-Acquis, European
  Commission, which retains ownership"; only the Official Journal text is authentic). The JRC page also says the
  Publications Office agreed to distribution "for non-commercial use"; a conference talk is fine, but flag it if the
  material is reused commercially. It is EU legislation, not private contracts.
- **QuALITY**: CC BY 4.0 for the annotations; each article keeps its own licence (`article_license` per row).
- **MT-Bench-101**: earlier "assistant" turns were written by GPT-4 and can contain errors on purpose (some tasks test
  self-correction); the reference reply is a guide for the judge, not ground truth.
- Not taken: **GPQA-diamond** (auto-gated behind an HF click-through; the authors ask that examples are not shown
  online in plain text, which clashes with a public talk); **ContractNLI** (the Hub mirror is CC BY-NC-SA); MultiWOZ
  (task-oriented, needs a dialogue-state metric).
- Code scoring runs model-written code: run `scorers_v2.score_code` in a throwaway container, not on the stage laptop.
- The Decider has no class for the new types; how it routes them is unknown until a $0 local Decider pass on dev_v2
  (needs the Mac / MPS box; not run here).

## 5. Cost estimate, dev (no calls)

`uv run --group data python -m routing_demo.harness.estimates.estimate_datasets_v2`; full table in `demo/data/estimate.datasets_v2.md`. Prices only
from `config.json` (none missing). Input tokens = per-model linear fit of measured Bedrock input tokens on prompt
characters (v1 dev); output = ASSUMED lengths scaled by each model's measured verbosity on the closest v1 slice;
judge output = measured Opus-judge means. Typical output is clipped at the equal type cap (§3b); worst = every answer
at that cap and every verdict at 1,200 tokens. **Least certain line: `math_hard`** (Opus/Sonnet medium thinking
on MATH Level 5 may run far longer than the GSM8K-scaled assumption; the 8,000 cap bounds it).

| Cell (428 dev items) | Answers $ | Opus judge $ | Total $ | Worst $ |
|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 7.35 | 2.81 | **10.16** | 59.60 |
| always Sonnet 5.5 medium (baseline) | 2.74 | 2.63 | **5.37** | 35.24 |
| always GPT-6 Luna none (cheap) | 0.08 | 2.43 | **2.50** | 15.93 |
| always Haiku 4.5 off | 1.00 | 2.50 | **3.50** | 24.85 |
| router, config a (ASSUMED class mapping) | 2.56 | 2.73 | **5.29** | 25.28 |

- Opus + Sonnet + Luna + Opus judge on all 428: **$18.04 typical** (worst $110.78). The router needs no extra
  answers if its per-type choice is made among these three cells (replay). A separate config-a router cell
  (Sonnet low/high) would add $5.29. Haiku would add $3.50.
- Minimal variant: Opus + Sonnet + Opus judge, 40 seeded items per type (240): **$9.32 typical** ($6.08 + $3.24),
  worst $51.52 (`--per-type 40 --cells Opus Sonnet`). With 30 per type: $6.99.
- The judge is about half of the Sonnet / router cost, because summarization and multi-turn verdicts re-read the
  whole input. Exact-match / unit-test types need no judge.

## 6. Cost estimate, held-out v3 (871 items, no calls, sealed file not opened)

Projected by scaling the dev per-type mean cost (answers + Opus judge, equal caps) to the held-out counts in the
committed manifest (150 / 150 / 115 / 156 / 150 / 150). Full table: `demo/data/estimate.datasets_v2.md`.

| Held-out step | Typical $ | Worst $ |
|---|---|---|
| Opus medium + Sonnet medium + GPT-6 Luna + Opus judge, all 871 | **39.30** | 221.00 |
| minimal: Opus medium + Sonnet medium + Opus judge, all 871 | **33.52** | 188.17 |
| router (per-type choice among the 3 cells, replayed) | 0.00 | 0.00 |
| Sol second judge, 40/type × 3 types × Opus+Sonnet (240 verdicts) | **1.64** | 8.53 |
| Sol second judge, 20/type (120 verdicts) | 0.82 | 4.26 |
| Opus + Sonnet + Luna, 70/type fixed-seed subsample (420) | 19.16 | 105.51 |

## 7. Plans vs the $43.95 left (ledger $156.05 of $200), including the original held-out run

Every plan now includes the queued **original-4-types held-out run** on `heldout_v2` (1,350): routed Sonnet 5.5
medium@0.98 vs always-Opus 5.5 medium vs always-Sonnet 5.5 medium, Opus judge. Its estimate and the full plan table
(typical, high = ×1.3, worst, cap needed) are in DISCUSSION.md, 2026-11-03, "Plans including the original held-out
run", and in `demo/data/estimate.datasets_v2.md`. Summary: the original run alone is $58.39 typical, so **no plan fits
$43.95**. Plan D (original + v2 dev 30–40/type, held-out v3 sealed) needs a cap of about $223–225 typical and
$246–249 with the collect guard.
