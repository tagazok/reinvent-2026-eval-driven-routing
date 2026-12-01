# Router v2: bigger dev set + criteria v3 (pre-registration, 16 Nov 2026, written before any v2 answer)

Why: Luca (16 Nov 2026, 1:1): "Is this possible to consider a bigger set of items", "it should be fixed", then
(widget answer) "All datasets, cap to 250$ total more over the $500 budget". Router v1 (40 dev items per dataset,
criteria derived from prompts only) stays as published; v2 is reported **next to** v1, not instead of it.

## 1. Budget (hard)
- New spend for the whole v2 job is capped at **$250** on top of the ledger at the start ($285.13), i.e. the ledger
  may not pass **$535.13**. Enforced by `DEMO_BUDGET_USD=535.13` (models.check_budget before every paid call).
- **$20 per step** (one arm on one dataset); each dataset's dev arms run only after a projection from MEASURED v1
  per-item cost fits what is left.
- Held-out routed v2 answers are **not re-queried**: the router picks Luna or Opus, and both always-arm held-out
  answers already exist for every item, so routed v2 reuses them ($0). Latency and cost of the routed arm are the
  cached answers' own measured values.

## 2. Dev sets (`demo/data/build_dev150.py`, manifest `demo/data/dev150.manifest.json`)
150 dev items per dataset (ARC, SQuAD 2.0, IFEval, BigCodeBench, MMLU-Pro, BBH, DROP, CLINC150, Banking77):
the 40 v1 dev items (unchanged ids, their v1 always-arm answers reused) + 110 new items from the non-held-out
pool, stratified to the held-out stratum mix, seed 20261117. Zero overlap with held-out checked by source id,
normalized prompt, and passage / message text (SQuAD, DROP, CLINC150, Banking77); all counts are 0 (manifest).
- Pools: ARC train+validation; SQuAD train; DROP train; Banking77 train; CLINC150 validation; MMLU-Pro validation
  (only 70 items, all used) then **test minus held-out** (80 items); IFEval, BigCodeBench and BBH have one split, so
  the new items are **carved from the non-held-out remainder** of that split.
- BigCodeBench: only 28 unused "hard" tasks exist, so dev has 48 hard / 102 other (target 50 / 100). Dev items whose
  canonical solution fails in the sandbox are excluded from the tier map evidence (same mask rule as held-out).
- HotpotQA and GPQA: not in v2 (HotpotQA never had held-out arms; GPQA gated).

## 3. Answers on dev
Always-Luna (GPT-6 Luna, effort none), always-Opus (Opus 5.5 medium), always-Sonnet (Sonnet 5.5 medium) on the
110 new items, same cells, request shapes, output caps and generic system prompt as v1 (`ds_common.cells`).
Ledger step names `v2.<ds>.dev150.<arm>`.

## 4. Criteria v3 (derived from v2 dev ONLY)
One Converse call to Sonnet 5.5 (as v1) per dataset and round. Input: the 150 dev prompts (long prompts cut to the
first 500 + last 1,000 characters; CLINC150 / Banking77 intent list replaced by "[intent list omitted]" because it
is identical in every prompt) **plus each item's dev outcome tag** (CHEAP_FAIL_STRONG_PASS, BOTH_PASS, BOTH_FAIL,
CHEAP_PASS_STRONG_FAIL from the dev always-Luna / always-Opus answers). This is the v2 change: categories are asked
to separate the requests where the cheap model fails and the strong one succeeds, using only features visible in
the request text, with a tight definition, inclusion / exclusion rules and short paraphrased examples
(<= 400 characters each). 3-5 categories.
- CLINC150 only: each item also carries its dev gold scope (GOLD_OOS / GOLD_IN_SCOPE), and the instructions say an
  out-of-scope category may only cover messages that fit none of the listed intents; vague or oddly worded messages
  that still map to an intent are in scope.
- No held-out prompt, label or answer is read (ids checked).

**Revision round (fixed now).** After the Decider labels the 150 dev items with round-1 criteria, a round 2
derivation (same input + round-1 feedback: per-category counts by outcome tag, and for CLINC150 the out-of-scope
label count vs dev gold) runs for a dataset iff round 1 fails any dev check:
  (a) one category holds more than 70% of dev items;
  (b) CLINC150: predicted out-of-scope count outside 0.5x-2x the dev gold out-of-scope count (27);
  (c) dev Opus - Luna gap >= 5 points and fewer than half of the CHEAP_FAIL_STRONG_PASS dev items fall in
      categories the tier rule sends to Opus.
If round 2 runs, round 2 is final (no cherry-picking between rounds). At most 2 rounds.

## 5. Tier rule (margin scaled to the bigger dev set, fixed now)
Category -> Opus iff `opus_pass - luna_pass > m(n)` on its dev items, with `m(n) = max(1, floor(0.05 * n))`
(n = dev items in the category). Up to 39 items this is the v1 rule (margin 1); above, about 5 points of the
category. Otherwise Luna. Router picks Luna or Opus only; Decider label outside the policy -> Opus; no confidence
fallback. BigCodeBench: gold-failing dev items are left out of the counts.

## 6. Freeze, then held-out once
`data/frozen_router.<ds>.router_v2.json` (sha256 of the router config) is committed and pushed before the Decider labels
any held-out item. Then the Decider labels the 300 held-out items once, and routed v2 is assembled from the cached
held-out Luna / Opus answers. Stats as v1: Wilson 95% CI, paired bootstrap (2,000 resamples) of routed v2 vs Luna,
Sonnet and Opus; v1 numbers kept alongside. Reported as differences (accuracy points given up vs cost and latency
saved).
