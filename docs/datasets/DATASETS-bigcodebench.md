# BigCodeBench (pre-registration, 16 Nov 2026)

## 1. What was built

| | |
|---|---|
| Source | [bigcode/bigcodebench](https://huggingface.co/datasets/bigcode/bigcodebench) split **v0.1.4**, revision `b74c0d0bf70d2c0bc459be537895cca163007f1a`; hard ids from [bigcode/bigcodebench-hard](https://huggingface.co/datasets/bigcode/bigcodebench-hard) v0.1.4, revision `298d2cc7b96612e15e47313c3603ee124cee0c1f`; sha256 pinned |
| Licence | Apache-2.0 |
| Variant | **Instruct** (Luca's Notion note: closer to the demo's generic prompts) |
| Dev / held-out | 40 (20 hard + 20 other) / 300 (100 hard + 200 other), disjoint draws from the 1,140 tasks. Hard is over-sampled (13% of the pool); per-stratum results are reported and the overall figure is "this mix", not BigCodeBench-full |
| Seed | `20261116` |

Prompt: the official BigCodeBench chat prefix for the instruct split ("Please provide a self-contained Python script
that solves the following problem in a markdown code block:" + `instruct_prompt`, `provider/utility.py`
`make_raw_chat_prompt`, commit `09dd993f`), no prefill.

## 2. Scorer and pass criterion

`scorers_ds.score_bcb`: the largest ```python block (else the whole reply) + the task's official `test` code; the
`TestCases` run with `unittest`; **PASS = every test passes** (pass@1, one sample) within 120 s per task. Official
memory limits (30 GB AS/data, 10 MB stack). Model code runs only inside **bubblewrap**: no network, no `$HOME`
(no credentials), read-only system and eval env, private `/tmp`, `TZ=UTC`.

## 2a. Execution environment (feasibility on the box)

Docker is not available on the box, so the official image is not used. `demo/setup_bcb_env.sh` builds a Python 3.10
env from `demo/bcb_eval_requirements.txt` = the official `requirements-eval.txt` with only the pins that have no
Python 3.10 wheel moved to the nearest release (numpy 1.21.6, scipy 1.7.3, scikit-image 0.19.3, numba 0.56.4,
python-Levenshtein 0.25.0) plus setuptools<81; nltk punkt + stopwords are mounted read-only (pinned sha256).

**Gold check (before any model answer):** the canonical solutions run through the same sandbox
(`scorers_ds.py bcb-gold`, `demo/data/bcb/gold_check.{dev_bcb,heldout_bcb}.json`). Items whose gold fails here
(tests that need the network, or env drift) are **excluded from the primary metric for every arm**; unmasked
numbers are reported next to it. This mask is fixed now from gold only.
Result: dev 39/40 (dbcb-hard-0018 downloads from Google Drive) and held-out 297/300 (hobcb-hard-0010, hobcb-hard-0052,
hobcb-hard-0094 fail only because the sandbox has no network). Primary metric n = 39 dev / 297 held-out.

## 3. Cost estimate ($0, no calls)

`uv run python -m routing_demo.routers.v1.ds_run estimate --all` → `demo/data/estimate.more_datasets.{json,md}`. Input tokens: linear fit
of Bedrock `inputTokens` on prompt characters from the v1 dev matrix of the same cell, applied to every prompt.
Output tokens: **measured** dev_v2 distributions of the same three cells on the closest analogue slice(s)
(`code`); output tokens x 3.59 = mean BigCodeBench reference code chars (661, code_prompt + canonical_solution) / mean MBPP reference chars (184); ASSUMPTION, conservative.
Low = p25, expected = mean, high = max(p95, mean × 1.3); worst = every output at the cell cap (Luna 1,500,
Opus/Sonnet 6,000), reported only. Routed: low = all Luna, expected = 50% Opus (ASSUMPTION until the dev tier map),
high = all Opus. 20 discarded warmup calls per arm. These are projections, not measurements.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.05 | 0.08 | 0.28 |
| always-opus | 2.17 | 4.27 | 11.87 | 48.19 |
| always-sonnet | 0.90 | 1.70 | 3.80 | 21.91 |
| routed | 0.03 | 2.16 | 11.87 | 48.19 |
| phase A (one Sonnet call) | | 0.025 | | 0.062 |
| **total, four arms + phase A** | **3.16** | **8.20** | **27.65** | **118.64** |

Ledger on this branch when written: $228.34 of $500. Expected (four arms) is under the $10
per-dataset limit; high is above it, so each step runs with `--cap-usd 20` and the run stops and reports if the
measured dev cost projects the dataset above $10.

## 4. Method (shared; same as ARC v2: DATASETS-arc.md section 6 + amendment 2026-11-16b)

Luca, 16 Nov 2026: "Evaluate Luna instead of sonnet", then "Apply this methodology also to the other datasets",
then (14:48) "Then go through the other datasets". This file is **written and committed before any BigCodeBench
answer exists**. Building the sets, the scorer checks and the cost estimate cost $0.

- **Tiers.** cheap = GPT-6 Luna, effort none (`global.openai.gpt-6-luna`, generic-matrix cell `gpt-6-luna:none`,
  smoke-tested shape `maxTokens 1500, reasoning.effort none`); strong = Opus 5.5 medium (plan D frozen cell,
  unchanged). Sonnet 5.5 medium is an extra always-Sonnet baseline and the phase A cell.
- **Prompt.** The generic system prompt (`config.json generic_matrix.system_prompt`) is not edited. The user prompt
  is the dataset's natural format (below); no per-dataset tuning.
- **Arms.** always-Luna, always-Opus, always-Sonnet, routed; each arm has its own answers (no reuse).
- **Decider criteria** (`demo/src/routing_demo/routers/v1/ds_criteria.py`): phase A = one Sonnet call over the 40 DEV prompts only (no gold,
  no held-out), same system prompt and instructions as ARC (`derive_criteria.DERIVE_*`), 3–5 categories, saved
  with raw response and sha256s in `demo/data/criteria.bcb.json`. The local Decider labels dev + held-out on
  Luca's Mac only (`python -m routing_demo.routers.v1.ds_criteria bundle`, `decider_bundle/run_decider_datasets.py`), `$0`.
- **Tier rule** (fixed now, before any decision): a category goes to Opus only if always-Opus passed **more than
  one** more of its dev items than always-Luna (`opus_pass − luna_pass > 1`); otherwise Luna. No confidence
  fallback. A label outside the policy goes to Opus. Frozen with its own hash in
  `demo/data/frozen_router.bcb.json` (records plan D hash, criteria hash, dev decisions + dev records hashes,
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
uv run python -m routing_demo.routers.v1.ds_run dry-run --dataset bcb           # $0, zero Bedrock calls
uv run python -m routing_demo.routers.v1.ds_criteria derive --dataset bcb --confirm-paid          # phase A, cents
uv run python -m routing_demo.routers.v1.ds_criteria bundle --dataset bcb   # <repo>/bundles/bcb_decider
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_bcb --arm luna   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_bcb --arm opus   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_bcb --arm sonnet --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_criteria split  --dataset bcb --decisions <decisions.json from the Mac>
uv run python -m routing_demo.routers.v1.ds_criteria freeze --dataset bcb       # commit + push before any routed answer
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_bcb --arm routed --confirm-paid --cap-usd 20
for a in luna opus sonnet routed; do
  uv run python -m routing_demo.routers.v1.ds_run collect --set heldout_bcb --arm $a --confirm-paid --heldout-authorised \
     --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
done
uv run python -m routing_demo.routers.v1.ds_run analyse --set heldout_bcb
```

Scoring needs `export BCB_PYTHON=$PWD/data/.cache/bcb-env/bin/python` (`./setup_bcb_env.sh` first); collect
refuses without it, so no answer is paid for that cannot be scored.

