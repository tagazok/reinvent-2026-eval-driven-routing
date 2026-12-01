# Datasets: live demo, dev/calibration, held-out

Three request sets, defined in one place (`evalsets.py`) so no script can mix them up (storyboard C-1).

| Set | File | Items | Built from | Used for | Never used for |
|---|---|---|---|---|---|
| **live50** | `data/demo_live_50.jsonl` (was `final_test_50.jsonl`) | 50 | hand-written synthetic retail requests | the stage demo (Act 1/2) and its cached pass rates (`data/benchmark.json`) | any held-out claim; calibrating the held-out pipeline |
| **dev** | `data/dev_calib_v1.jsonl` | 360 | **TRAIN** splits of the four public datasets | choosing the router threshold T (`calibrate.py --set dev`), judge validation (`judge_agreement.py`), any prompt/rubric/policy tuning | — |
| **heldout** | `data/heldout_v1.jsonl` | 1,350 | official **TEST** splits only | one final evaluation, with T, prompts, rubric and policy frozen beforehand | choosing anything (`calibrate.py` refuses it) |

**heldout_v2** (`data/heldout_v2.jsonl`, 1,350, seed 20261102, `build_heldout.py --fresh`): a FRESH held-out from TEST rows unused by heldout_v1 and dev (zero overlap by id, normalized text and CUAD excerpt span), because heldout_v1 was already used on 31 Oct 2026. PREPARED, NOT RUN; see `docs/fresh-heldout-plan.md`.

The live50 set picked the stage policy and T = 0.45 and is replayed on stage, so it is **not** held out. Say "the same 50 synthetic requests" on stage.

## Composition (default build)

| Source | Slice → tier (config `policy`) | Difficulty | Held-out (test) | Dev (train) | Reference ("expected") | Cluster for the bootstrap |
|---|---|---|---|---|---|---|
| Banking77 | `faq` → small | easy | 450 (77 intents × 5–6, stratified equal per intent) | 120 (77 × 1–2) | intent label | intent (77 clusters) |
| CLINC150 `plus`, class `oos` only | `out_of_scope` → fallback (large) | fallback | 300 | 80 | `out_of_scope` | one per item (no sub-labels) |
| GSM8K `main` | `reasoning` → large | hard | 300 (stratified by # calculation steps: 1–2 / 3 / 4 / 5+ = 100 / 83 / 66 / 51) | 80 (29 / 23 / 15 / 13) | final number | one per item |
| CUAD (cuad-qa) | `extraction` → medium | medium | 300 (240 with a clause, 60 without; 41 categories; 97 contracts, ≤ 5 per contract) | 80 (64 / 16; 71 contracts) | annotated clause spans as `{"clauses": [...]}` | contract |
| **Total** | | | **1,350** (774 clusters) | **360** | | |

Dev is 360 items in the same source proportions as held-out (3 : 2 : 2 : 2).

Why this mix: the demo routes by slice, so each source maps onto one routing tier. Banking77 gives many short FAQ-style intents (the cheap tier). CLINC150's out-of-scope class exercises the fallback: there is no router class for it, so the right outcome is "low confidence → Large". GSM8K is the hard, pinned-to-Large slice with an exact answer. CUAD gives extraction with expert reference spans. The live50 slice `ambiguous` has no public equivalent. Out-of-scope plays its role in the dev calibration (the "must not be accepted" class).

CUAD prompts are excerpts, not whole contracts. Each excerpt is about 3,000 characters (≈ 850 input tokens), cut around the first annotated span (or at a random position for no-clause items) and snapped to word boundaries. The reference keeps only the spans that fit entirely inside the excerpt. The prompt names the CUAD category and quotes its official description.

## Sources, revisions, licences

All files come from the Hugging Face Hub at a **pinned commit**. Each file is checked against a pinned sha256 (see `SOURCES` in `data/build_heldout.py` and `data/heldout_v1.manifest.json`).

| Dataset | Hub repo @ revision | Splits used | Licence (checked 2026-10-31) | Citation |
|---|---|---|---|---|
| Banking77 | `PolyAI/banking77` @ `1846984189f2bc0ac51c6fc3a600fa9e1714e0c6` | test (3,080) / train (10,003) | **CC BY 4.0** (Hub card; LICENSE in PolyAI-LDN/task-specific-datasets is CC BY 4.0) | Casanueva et al., *Efficient Intent Detection with Dual Sentence Encoders*, NLP4ConvAI 2020 |
| CLINC150 | `clinc/clinc_oos` config `plus` @ `155b9c710419136e17307b80d0a13e68cd46b4ec` | test oos (1,000) / train oos (250) | **CC BY 3.0** (Hub card; LICENSE in clinc/oos-eval is CC BY 3.0 Unported) | Larson et al., *An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction*, EMNLP 2019 |
| GSM8K | `openai/gsm8k` config `main` @ `740312add88f781978c0658806c59bc2815b9866` | test (1,319) / train (7,473) | **MIT** (Hub card; LICENSE in openai/grade-school-math is MIT, © 2021 OpenAI) | Cobbe et al., *Training Verifiers to Solve Math Word Problems*, 2021 |
| CUAD v1 | `theatticusproject/cuad-qa`, Hub parquet conversion `refs/convert/parquet` @ `d9c4ee0250ae2eb97bdb5b50773ab14ea62d0631` (of main @ `6d9a118f…`) | test (4,182 QA rows, 102 contracts) / train (22,450 rows, 408 contracts) = the official CUAD `test.json` / `train_separate_questions.json` split | **CC BY 4.0** (Hub card, loader `_LICENSE`, Zenodo record 10.5281/zenodo.4595826) | Hendrycks et al., *CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review*, NeurIPS 2021 |

Attribution: the derived JSONL files contain text from these datasets, under their licences above. CC BY needs attribution, and this table is it. CC BY 3.0 (CLINC150) and CC BY 4.0 both allow redistribution with attribution. Changes we made: we sampled the items, put them in our own prompt template, and cut the CUAD contracts into excerpts. No LIDIA/MESA, Delta Kai or Radixia data is used. A separate local workshop copy of CUAD is not used: it has no official split, and its `gold/` fields are our own drafts.

## Seed, split rule, overlap checks

- Seed **20261202**, fixed before any held-out result existed. Each source and split gets its own RNG stream (`f"{seed}:{source}:{split}"`), so changing one source's count doesn't reshuffle the others.
- Held-out comes only from `test` and dev only from `train`. `tests/test_datasets.py` checks this on every row.
- Overlap checks run at build time and in the tests. All of these are 0: dev × held-out by source id, by normalized text, and by CUAD contract; live50 × held-out text; live50 × dev text; internal text duplicates in each set; held-out rows not from test; dev rows from test. Normalized text = lowercase, alphanumerics only, single spaces.
- Reproducible: `uv run --group data python data/build_heldout.py --check` rebuilds in memory and compares byte for byte. sha256 of the outputs: heldout `f23aa861…8454`, dev `a51e38be…fb28`.

## Contamination and validity caveats

- **GSM8K contamination risk (high).** The GSM8K test set has been public since 2021 and is widely used in training and evaluation. Modern models (Nova, Claude, the GPT judge) may have seen the problems or their solutions. Its pass rates are probably **optimistic**. Read GSM8K as "can the cheap model do multi-step arithmetic at all", not as a clean generalization number. Mitigations if it matters: perturbed variants (e.g. GSM-Symbolic-style number swaps) or a private reasoning slice. `--gsm8k 0` drops it.
- Banking77, CLINC150 and CUAD are public too and may be partly memorized. That matters less here because their labels are intents/spans, not answers.
- **Domain shift.** Banking77 is retail banking, not the demo's retail store. Mixed-set rows carry `domain`, and `models.ask` uses `config.json` → `system_prompt_by_domain.banking` for them (DRAFT, proposed, pending Luca). The nine-dataset Banking77 run does not read that prompt: `ds_run.py` sends `generic_matrix.system_prompt`, and pass/fail is `intent_exact_match`. The stage demo prompts are unchanged.
- **References are labels, not answers** for the mixed Banking77 and CLINC150 rows. Plan D's Opus judge uses `faq_banking`, `out_of_scope`, `reasoning_numeric`, and `extraction_cuad` in `models.py`. Those four stay DRAFT. `judge_agreement.py` only scores constructed CUAD candidates (`data/judge_agreement.dev_calib_v1.json`, agreement 1.0, n=100). That file is not a pass rule for the other three, and it is not the frozen v3 Decider rubric (`data/judge_rubric.v3.json`). Nine-dataset held-out pass/fail is `scorers_ds.score_row`.
- **CUAD output length.** Some reference clauses are long (up to ~2,800 characters). With `max_tokens: 400` a few extraction answers will be truncated and fail. (proposed, pending Luca) Raise `max_tokens` for the held-out run, or accept and report it.

## Configurable builder options

| Option | Default | Effect |
|---|---|---|
| `--banking77 N` | 450 | FAQ items from Banking77 test, ~equal per intent; `0` = off |
| `--clinc-oos N` | 300 | out-of-scope items from CLINC150 `plus` test (oos class only); `0` = off |
| `--gsm8k N` | 300 | reasoning items from GSM8K test, proportional by # steps; `0` = off |
| `--extraction-source {cuad,synthetic,none}` | `cuad` | extraction slice from CUAD test, or deterministic synthetic templates with expected JSON (dev/test use disjoint value pools), or none |
| `--extraction N` | 300 | extraction items |
| `--cuad-neg-frac F` | 0.2 | share of CUAD excerpts with no clause (expected `{"clauses": []}`) |
| `--cuad-window C` | 3000 | CUAD excerpt length (characters) |
| `--dev-size N` | 360 | dev items from train splits, same proportions as held-out; `0` = no dev |
| `--seed S` | 20261202 | sampling seed |
| `--out-dir D` | `data/` | write elsewhere (non-default configurations; `evalsets.py` reads `data/`) |
| `--check` | — | rebuild and compare with the files on disk |

## Commands (no paid calls unless marked)

```bash
cd demo
uv run --group data python data/build_heldout.py --check      # verify the committed sets (downloads ~14 MB once)
uv run --group dev pytest -q tests                            # dataset, sizing, bootstrap, judge-agreement tests
uv run python -m routing_demo.core.sizing --set heldout                         # 95% CI half-width per slice for this n
uv run python -m routing_demo.harness.benchmark --set heldout --estimate           # call count + cost estimate, no calls

# order of the real run (PAID / local model):
uv run python -m routing_demo.harness.judge_agreement                    # 1. judge vs CUAD on 50 dev items: 100 judge calls
./decider.sh start && uv run python -m routing_demo.harness.calibrate --set dev     # 2. T from dev: 360 local Decider calls, 0 Bedrock
uv run python -m routing_demo.harness.benchmark --set heldout            # 3. 1,350 x 2 eval tiers (Nova Micro, Opus 5.5) = 2,700 Bedrock + 2,700 judge calls
uv run python -m routing_demo.harness.calibrate --evaluate heldout       # 4. router on held-out with the FROZEN dev T: 1,350 local calls
uv run python -m routing_demo.core.bootstrap --set heldout --tier large          # clustered CIs (no calls)
uv run python -m routing_demo.core.bootstrap --set heldout --routed --vs large
```
