# IFEval (pre-registration, 16 Nov 2026)

## 1. What was built

| | |
|---|---|
| Source | [google/IFEval](https://huggingface.co/datasets/google/IFEval), revision `966cd89545d6b6acfd7638bc708b98261ca58e84`, `ifeval_input_data.jsonl` sha256 pinned |
| Licence | Apache-2.0 |
| Pool | one split of 541 prompts (Luca's Notion note: "invent a frozen dev/held-out cut before any run") |
| Dev / held-out | 40 / 300, disjoint draws; 201 unused. Stratified by the group of the first instruction id (9 groups), proportional, largest remainder. Held-out: 172 one-instruction, 98 two, 30 three |
| Seed | `20261116` |

Files: `demo/data/build_ifeval.py`, `dev_ifeval.jsonl`, `heldout_ifeval.jsonl`, `ifeval.manifest.json`.
Prompt: sent **verbatim** (the response itself is the natural format).

Known interaction, not changed: the generic system prompt asks for concise answers; some IFEval prompts ask for
long texts. It applies equally to every arm and is part of the frozen setup.

## 2. Scorer and pass criterion

The official Google checker, vendored **verbatim** from `google-research/google-research` commit
`e6890f85757dd84e27ca6df2dd30651dafad28e0` (`demo/vendor/instruction_following_eval/`, Apache-2.0, file sha256s in
`VENDOR.json`, checked on every load). Dependencies in the uv group `ifeval` (nltk 3.8.1: the official code loads the
punkt pickle; punkt pinned by sha256). **PASS = prompt-level strict** (every instruction of the prompt followed,
strict) — primary. Secondary: prompt-level loose, instruction-level strict and loose.

## 3. Cost estimate ($0, no calls)

`uv run python -m routing_demo.routers.v1.ds_run estimate --all` → `demo/data/estimate.more_datasets.{json,md}`. Input tokens: linear fit
of Bedrock `inputTokens` on prompt characters from the v1 dev matrix of the same cell, applied to every prompt.
Output tokens: **measured** dev_v2 distributions of the same three cells on the closest analogue slice(s)
(`summarization, multi_turn, translation`).
Low = p25, expected = mean, high = max(p95, mean × 1.3); worst = every output at the cell cap (Luna 1,500,
Opus/Sonnet 6,000), reported only. Routed: low = all Luna, expected = 50% Opus (ASSUMPTION until the dev tier map),
high = all Opus. 20 discarded warmup calls per arm. These are projections, not measurements.

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.03 | 0.06 | 0.28 |
| always-opus | 3.89 | 5.20 | 9.39 | 47.88 |
| always-sonnet | 1.12 | 1.43 | 2.08 | 21.76 |
| routed | 0.03 | 2.62 | 9.39 | 47.88 |
| phase A (one Sonnet call) | | 0.009 | | 0.038 |
| **total, four arms + phase A** | **5.07** | **9.28** | **20.93** | **117.84** |

Ledger on this branch when written: $228.34 of $500. Expected (four arms) is under the $10
per-dataset limit; high is above it, so each step runs with `--cap-usd 20` and the run stops and reports if the
measured dev cost projects the dataset above $10.

## 4. Method (shared; same as ARC v2: DATASETS-arc.md section 6 + amendment 2026-11-16b)

Luca, 16 Nov 2026: "Evaluate Luna instead of sonnet", then "Apply this methodology also to the other datasets",
then (14:48) "Then go through the other datasets". This file is **written and committed before any IFEval
answer exists**. Building the sets, the scorer checks and the cost estimate cost $0.

- **Tiers.** cheap = GPT-6 Luna, effort none (`global.openai.gpt-6-luna`, generic-matrix cell `gpt-6-luna:none`,
  smoke-tested shape `maxTokens 1500, reasoning.effort none`); strong = Opus 5.5 medium (plan D frozen cell,
  unchanged). Sonnet 5.5 medium is an extra always-Sonnet baseline and the phase A cell.
- **Prompt.** The generic system prompt (`config.json generic_matrix.system_prompt`) is not edited. The user prompt
  is the dataset's natural format (below); no per-dataset tuning.
- **Arms.** always-Luna, always-Opus, always-Sonnet, routed; each arm has its own answers (no reuse).
- **Decider criteria** (`demo/src/routing_demo/routers/v1/ds_criteria.py`): phase A = one Sonnet call over the 40 DEV prompts only (no gold,
  no held-out), same system prompt and instructions as ARC (`derive_criteria.DERIVE_*`), 3–5 categories, saved
  with raw response and sha256s in `demo/data/criteria.ifeval.json`. The local Decider labels dev + held-out on
  Luca's Mac only (`python -m routing_demo.routers.v1.ds_criteria bundle`, `decider_bundle/run_decider_datasets.py`), `$0`.
- **Tier rule** (fixed now, before any decision): a category goes to Opus only if always-Opus passed **more than
  one** more of its dev items than always-Luna (`opus_pass − luna_pass > 1`); otherwise Luna. No confidence
  fallback. A label outside the policy goes to Opus. Frozen with its own hash in
  `demo/data/frozen_router.ifeval.json` (records plan D hash, criteria hash, dev decisions + dev records hashes,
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
uv run python -m routing_demo.routers.v1.ds_run dry-run --dataset ifeval           # $0, zero Bedrock calls
uv run python -m routing_demo.routers.v1.ds_criteria derive --dataset ifeval --confirm-paid          # phase A, cents
uv run python -m routing_demo.routers.v1.ds_criteria bundle --dataset ifeval   # <repo>/bundles/ifeval_decider
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_ifeval --arm luna   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_ifeval --arm opus   --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_ifeval --arm sonnet --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.ds_criteria split  --dataset ifeval --decisions <decisions.json from the Mac>
uv run python -m routing_demo.routers.v1.ds_criteria freeze --dataset ifeval       # commit + push before any routed answer
uv run python -m routing_demo.routers.v1.ds_run collect --set dev_ifeval --arm routed --confirm-paid --cap-usd 20
for a in luna opus sonnet routed; do
  uv run python -m routing_demo.routers.v1.ds_run collect --set heldout_ifeval --arm $a --confirm-paid --heldout-authorised \
     --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
done
uv run python -m routing_demo.routers.v1.ds_run analyse --set heldout_ifeval
```

Scoring needs `uv run --group ifeval` (the runner refuses paid collect if the checker cannot load).

