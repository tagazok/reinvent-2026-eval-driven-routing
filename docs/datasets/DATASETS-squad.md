# SQuAD 2.0 (pre-registration, 16 Nov 2026)

## 1. What was built

| | |
|---|---|
| Source | [rajpurkar/squad_v2](https://huggingface.co/datasets/rajpurkar/squad_v2), Hub revision `3ffb306f725f7d2ce8394bc1873b24868140c412`, parquet sha256 pinned in `demo/data/build_squad.py` |
| Licence | CC BY-SA 4.0 (attribution: Rajpurkar, Jia & Liang 2018) |
| Dev | 40 from **train**: 20 answerable + 20 unanswerable, one question per passage |
| Held-out | 300 from **validation** (no public test labels; Luca's Notion note): 150 answerable + 150 unanswerable, one question per passage (35 articles) |
| Overlap | 0 by id, prompt text and article title (train/validation articles are disjoint) |
| Seed | `20261116`, `random.Random(f"{seed}:{set}:{stratum}")` after sorting by source id |

Files: `demo/data/build_squad.py`, `dev_squad.jsonl`, `heldout_squad.jsonl`, `squad.manifest.json`.

Prompt (natural format: a span or no answer): "Answer the question using only the passage below. Passage: … Question: …
If the passage does not contain the answer, the final line is 'Final answer: unanswerable'. Otherwise give the
shortest span from the passage that answers the question. End with one line: 'Final answer: <answer>'."

## 2. Scorer and pass criterion

`scorers_ds.score_squad`: the official SQuAD v2.0 `normalize_answer` / `compute_exact` / `compute_f1`, max over gold
answers, unanswerable gold = `[""]`. The prediction is the last `Final answer:` line (else the last line), with one
wrapping pair of quotes removed; `unanswerable` / `no answer` / `none` map to the empty (no-answer) prediction.
**PASS = per-item F1 ≥ 0.8** (primary, pre-registered). Secondary: official mean EM and mean F1 per arm, and
answerable / unanswerable strata. Selftest: all 340 gold answers score EM 1.

## 3. Cost estimate ($0, no calls)

`uv run python -m routing_demo.routers.v1.ds_run estimate --all` → `demo/data/estimate.more_datasets.{json,md}`. Input tokens: linear fit
of Bedrock `inputTokens` on prompt characters from the v1 dev matrix of the same cell, applied to every prompt.
Output tokens: **measured** dev_v2 distributions of the same three cells on the closest analogue slice(s)
(`long_doc_qa`).
Low = p25, expected = mean, high = max(p95, mean × 1.3); worst = every output at the cell cap (Luna 1,500,
Opus/Sonnet 6,000), reported only. Routed: low = all Luna, expected = 50% Opus (ASSUMPTION until the dev tier map),
high = all Opus. 20 discarded warmup calls per arm. These are projections, not measurements.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.02 | 0.02 | 0.28 |
| always-opus | 2.54 | 3.10 | 4.81 | 48.38 |
| always-sonnet | 0.97 | 1.14 | 1.54 | 21.99 |
| routed | 0.02 | 1.56 | 4.81 | 48.38 |
| phase A (one Sonnet call) | | 0.035 | | 0.078 |
| **total, four arms + phase A** | **3.58** | **5.86** | **11.21** | **119.12** |

Ledger on this branch when written: $228.34 of $500. Expected (four arms) is under the $10
per-dataset limit; high is above it, so each step runs with `--cap-usd 20` and the run stops and reports if the
measured dev cost projects the dataset above $10.

Caveat: on the long QuALITY prompts Bedrock reported `inputTokens` 2 for Luna (dev_v2), so Luna input usage may be under-reported by the API on long inputs; Luna is priced here from the v1 fit, not from that field.

## 4. Method (shared; same as ARC v2: DATASETS-arc.md section 6 + amendment 2026-11-16b)

Luca, 16 Nov 2026: "Evaluate Luna instead of sonnet", then "Apply this methodology also to the other datasets",
then (14:48) "Then go through the other datasets". This file is **written and committed before any SQuAD 2.0
answer exists**. Building the sets, the scorer checks and the cost estimate cost $0.

- **Tiers.** cheap = GPT-6 Luna, effort none (`global.openai.gpt-6-luna`, generic-matrix cell `gpt-6-luna:none`,
  smoke-tested shape `maxTokens 1500, reasoning.effort none`); strong = Opus 5.5 medium (plan D frozen cell,
  unchanged). Sonnet 5.5 medium is an extra always-Sonnet baseline and the phase A cell.
- **Prompt.** The generic system prompt (`config.json generic_matrix.system_prompt`) is not edited. The user prompt
  is the dataset's natural format (below); no per-dataset tuning.
- **Arms.** always-Luna, always-Opus, always-Sonnet, routed; each arm has its own answers (no reuse).
- **Decider criteria** (`demo/src/routing_demo/routers/v1/ds_criteria.py`): phase A = one Sonnet call over the 40 DEV prompts only (no gold,
  no held-out), same system prompt and instructions as ARC (`derive_criteria.DERIVE_*`), 3–5 categories, saved
  with raw response and sha256s in `demo/data/criteria.squad.json`. The local Decider labels dev + held-out on
  Luca's Mac only (`python -m routing_demo.routers.v1.ds_criteria bundle`, `decider_bundle/run_decider_datasets.py`), `$0`.
- **Tier rule** (fixed now, before any decision): a category goes to Opus only if always-Opus passed **more than
  one** more of its dev items than always-Luna (`opus_pass − luna_pass > 1`); otherwise Luna. No confidence
  fallback. A label outside the policy goes to Opus. Frozen with its own hash in
  `demo/data/frozen_router.squad.json` (records plan D hash, criteria hash, dev decisions + dev records hashes,
  `heldout_used: false`). Only dev evidence is read.
- **Order.** phase A → Mac Decider → dev always-Luna / always-Opus (/ always-Sonnet) → split + freeze → dev
  routed → held-out arms, each **once** (`--heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE`) →
  `analyse`.
- **Reporting.** Held-out pass rate with Wilson 95% CI per arm; paired bootstrap (2,000 resamples, items) of
  routed vs each always-arm and Luna vs Opus (Δ pass pp, Δ cost %, Δ p50/p95 %); answer cost; p50/p95 latency;
  truncations; routing split (Decider label and cell); per-stratum results; spend and ledger.
- **Limits.** Projected cost above $10 for a dataset: do not run, report. `--cap-usd 20` per step;
  `models.check_budget()` stops every call at the $700 ledger cap. AWS profile `hero-main`, `us-east-1`.

## 5. How to run

```
cd demo
uv run python -m routing_demo.routers.v1.ds_run dry-run --dataset squad           # $0, zero Bedrock calls
uv run python -m routing_demo.routers.v1.ds_criteria derive --dataset squad --confirm-paid          # phase A, cents
uv run python -m routing_demo.routers.v1.ds_criteria bundle --dataset squad   # <repo>/bundles/squad_decider
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_squad --arm luna   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_squad --arm opus   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_squad --arm sonnet --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_criteria split  --dataset squad --decisions <decisions.json from the Mac>
uv run python -m routing_demo.routers.v1.ds_criteria freeze --dataset squad       # commit + push before any routed answer
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_squad --arm routed --confirm-paid --cap-usd 20
for a in luna opus sonnet routed; do
  uv run python -m routing_demo.routers.v1.ds_run collect --set heldout_squad --arm $a --confirm-paid --heldout-authorised \
     --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
done
uv run python -m routing_demo.routers.v1.ds_run analyse --set heldout_squad
```

