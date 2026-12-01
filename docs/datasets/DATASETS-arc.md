# AI2 ARC: Easy + Challenge (pre-registration, 16 Nov 2026)

Why: Luca (16 Nov, via TalksBot) asked to run the frozen plan D router on four public datasets, starting
with ARC, then stop and report before the other three. This file is **written before any ARC answer
exists**. Building the sets and the cost estimate cost $0. No Bedrock call is made here.

The Bedrock config is unchanged: AWS profile `hero-main`, region `us-east-1`, frozen router
`routed:sonnet-5.5:medium@0.98` (commit `312db42`, `router_config_sha256`
`201743fe3dfe43685adf3836bdb5bbf81bc2abb421031736c803787f3f024c27`), the same two cells (Sonnet 5.5
medium, Opus 5.5 medium), and the same generic system prompt. There is no per-dataset prompt tuning
and no Opus judge: ARC is scored by multiple-choice exact match.

## 1. What was built

| Subset | Dataset | Licence (checked 16 Nov 2026) | Dev | Held-out | Pass/fail metric |
|---|---|---|---|---|---|
| ARC-Easy | [AI2 ARC](https://huggingface.co/datasets/allenai/ai2_arc) (`ARC-Easy`) | CC BY-SA 4.0 | 20 (train + validation) | 150 (test) | local exact match on the choice letter |
| ARC-Challenge | same dataset (`ARC-Challenge`) | CC BY-SA 4.0 | 20 (train + validation) | 150 (test) | local exact match on the choice letter |
| **Total** | | | **40** | **300** | no judge |

Dev sizing follows plan D's "about 40 dev items for routing" (here 40 total, mixed Easy / Challenge,
not 40 per subset). Held-out is 300 (150 + 150) so a reported slice meets the ≥300 convention of
decision 3, while staying a short exact-match run. The frozen router is **not** retuned on dev; dev is
only for observing Decider predictions and for a paid smoke if Luca authorises one later.

Files: `demo/data/build_arc.py` (builder, pinned revision `210d026faf9955653af8916fad021475a3f00453` +
sha256), `demo/data/dev_arc.jsonl`, `demo/data/heldout_arc.jsonl`, `demo/data/arc.manifest.json`,
`demo/src/routing_demo/routers/v1/arc_run.py`, `demo/tests/test_arc.py`. `evalsets.py` gains `dev_arc` and `heldout_arc`.

Prompt wrapper is the same multiple-choice closer already used for QuALITY: the question and options,
then `End with one line: 'Final answer: <letter>'`. Official 1–5 labels are mapped to A–E in option
order; `official_answer_key` keeps the raw dataset key. The generic system prompt is not edited.

## 2. Split rule, seed

- Seed `20261116`, fixed before any ARC result exists (`build_arc.py`).
- Dev: official **train ∪ validation**, 20 Easy + 20 Challenge, shuffled with
  `random.Random(f"{seed}:dev:{subset}")` after sorting by source id.
- Held-out: official **test** only, 150 Easy + 150 Challenge, same scheme with salt `heldout`.
- Zero overlap is enforced by source id and by normalized prompt text (see the committed manifest).
- Easy and Challenge official ids do not overlap with each other on this revision.

## 3. Arms and scoring

Three arms, each with its own answers (no reuse), same as plan D part 1:

- **routed** — frozen `routed:sonnet-5.5:medium@0.98`. The local Decider ($0) predicts faq /
  extraction / reasoning / out_of_scope; the frozen policy then picks Sonnet 5.5 medium or Opus 5.5
  medium. Under that policy, faq / reasoning / out_of_scope always go to Sonnet; only
  Decider-predicted extraction with confidence &lt; 0.90 goes to Opus.
- **always-Opus** — Opus 5.5 medium.
- **always-Sonnet** — Sonnet 5.5 medium.

Pass/fail is `scorers_v2.score_letter` (A–E, with 1–5 accepted as A–E). Held-out results report
accuracy with a Wilson 95% interval, paired bootstrap CIs vs the other arms, answer cost and p50/p95
latency, overall and by Easy / Challenge. No judge cost is incurred.

## 4. Cost estimate (no calls)

`uv run python -m routing_demo.routers.v1.arc_run estimate` (and `dry-run`) writes `demo/data/estimate.arc.{json,md}`.

Input tokens are a linear fit of Bedrock `inputTokens` on prompt characters, from the v1 dev matrix
of the same cell (the `estimate_datasets_v2.py` method), applied to each actual ARC prompt. Output
tokens are the **measured** plan D heldout_v2 distributions on the `reasoning` slice (GSM8K: the
closest short-question / short-answer analogue under the same generic prompt and medium effort).
Low = p25, expected = mean, high = max(p95, mean × 1.3). Ten discarded warmup calls per arm are
included. Routed expected assumes the frozen `always_small` path (all Sonnet); high also prices a
sensitivity that mixes in the plan D overall Opus share (driven by extraction, not yet measured on
ARC). Worst case (every output at the frozen 6000-token cap) is reported separately.

The $700 cumulative cap and the current ledger are printed next to the projection. If expected
exceeds $50 the estimate sets `flag_expected_exceeds_50`.

## 5. How to run (after hero-main is logged in; not run in this change)

Dry-run, zero Bedrock calls:

```
cd demo
uv run python -m routing_demo.routers.v1.arc_run dry-run
```

Paid collect, once AWS SSO for `hero-main` is valid. The routed arm also needs the local Decider.
Do not run this until Luca has seen the ARC estimate and said go.

```
cd demo
uv run python -m routing_demo.routers.v1.arc_run verify
uv run python -m routing_demo.routers.v1.arc_run estimate
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm sonnet --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm opus --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm routed --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --set heldout_arc --arm sonnet --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --set heldout_arc --arm opus --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --set heldout_arc --arm routed --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run analyse --set heldout_arc
```

`models.check_budget()` still stops every call at the $700 ledger cap. `--cap-usd` is an additional
per-arm stop. Do not run the other three shortlisted datasets until Luca has seen the ARC result.

## 6. Amendment, 16 Nov 2026: Decider criteria v2 for ARC (derived from dev only)

**Why.** The routed arm first ran under the frozen plan D Decider criteria (`router.CRITERIA_DYNAMIC`,
frozen hash `201743fe3dfe…f024c27`). Those criteria describe a customer-support assistant
(faq / extraction / reasoning / out_of_scope). On ARC the Decider labelled 38 of 40 dev and 287 of 300
held-out items `out_of_scope`, so the router could not tell ARC requests apart. Luca stopped the routed run
and decided: "update decider categories with a prior automated evaluation of our evaluation set", then
"Ok, let's try". This **is** a per-dataset change to the router, so it is recorded here as a deviation from
section 3 ("same router, no per-dataset tuning"). The answer prompt, the model cells, the request shapes,
the scorer and the always-Sonnet / always-Opus arms are unchanged.

**What changed, and how (no held-out data).**

1. Criteria (`demo/src/routing_demo/routers/v1/derive_criteria.py derive`, phase A, run 16 Nov 2026 14:16 Europe/Rome): one call to the
   plan D cheap cell (Sonnet 5.5, `global.anthropic.claude-sonnet-5-5`) with the 40 `dev_arc` prompts only,
   asking for 3 to 5 request categories (name + one-line description of the kind of request, not the
   answer). Gold answers were not in the prompt. The model rejected `temperature`, so the model default was
   used; Bedrock Converse has no seed. The raw response, parsed criteria and sha256s are in
   `demo/data/criteria.arc.v2.json` (criteria sha256 `ab1a3ef0…dee6e04a`). Cost $0.0128 (ledger step
   `arc.derive_criteria.v2`). The Decider question becomes "Which kind of request is this?" (plan D:
   "Which kind of customer-support request is this?").
2. Tier map (`derive_criteria.py split` + `freeze`, phase B, pending): the local Decider labels the dev items
   with the v2 criteria (on Luca's Mac, $0). Rule, fixed before any v2 decision existed:
   a category goes to the strong tier (always Opus) if Opus passed more dev items of that category than
   Sonnet did, or if no dev item falls in it; otherwise it goes to the cheap tier when the Decider
   confidence is at least the plan D threshold (0.9, unchanged) and falls back UP to Opus below it.
   Only dev decisions and the existing dev always-Sonnet / always-Opus records are read.
3. Freeze: `demo/data/frozen_router.arc.v2.json` with its own `router_config_sha256`. It copies the plan D
   router config and replaces only the Decider question, criteria and per-type policy; it records the plan
   D hash, the criteria file hash, the dev decisions hash and `heldout_used: false`. The plan D frozen file
   and its hash are not edited. `arc_run.py --criteria v2` uses this file and
   `router_decisions.arc_v2.{set}.json`; routed records go to `data/arc/{set}/routed.arc_v2.json`.

**Held-out.** The held-out routed arm had answered 25 of 300 items under the old criteria when it was
stopped. Those 25 answers are discarded and not analysed; they are kept, with the old decisions and the 40
old dev routed answers, in `demo/data/arc/superseded_criteria_v1/` (README there). The held-out routed arm
is run **once**, in full, under v2. The ARC routed arm under v1 is refused by the runner from now on. The
held-out comparison of record is routed (v2) vs the existing always-Sonnet and always-Opus held-out arms.

v2 run, after phase B is frozen and committed:

```
cd demo
uv run python -m routing_demo.routers.v1.arc_run verify --criteria v2
uv run python -m routing_demo.routers.v1.arc_run estimate --criteria v2
uv run python -m routing_demo.routers.v1.arc_run collect --criteria v2 --set dev_arc --arm routed --confirm-paid --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run collect --criteria v2 --set heldout_arc --arm routed --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd 20
uv run python -m routing_demo.routers.v1.arc_run analyse --criteria v2 --set heldout_arc
```

### 6b. Amendment, 16 Nov 2026 (afternoon): Luna as the cheap tier, tier rule without confidence cutoff

Recorded before freezing `frozen_router.arc.v2.json` and before any v2 routed answer.

- **Cheap tier.** Luca: "Evaluate Luna instead of sonnet". For ARC v2 the cheap tier is GPT-6 Luna, effort
  none (`global.openai.gpt-6-luna`, repo cell `gpt-6-luna:none`, smoke-tested request shape
  `maxTokens 1500, reasoning.effort none`, price $0.10 / $0.50 per 1M from `generic.json`). The strong
  tier stays plan D Opus 5.5 medium. Same generic answer prompt, no prompt change for Luna. A new arm,
  always-Luna, runs on dev (40) and held-out (300, once). The always-Sonnet records stay as an extra
  reported baseline.
- **Tier rule (replaces item 2 of section 6).** Each v2 category goes to Luna unless Opus passed MORE THAN
  ONE more dev item of that category than always-Luna (`opus_pass - luna_pass > 1` -> always Opus).
  A Decider label outside the policy goes to Opus. **No confidence fallback**: the plan D 0.9 cutoff is
  dropped for ARC v2 because the Decider's confidence on the v2 labels is uncalibrated (39 of 40 dev
  decisions are below 0.9, and 292 of 300 held-out). With the cutoff, nearly every item would go to Opus
  regardless of category, so the router would just be always-Opus. Luca did not pick a rule; this is the
  documented default chosen by the engineer, plan D style (always_small unless the dev evidence says
  otherwise), with a margin of one item so a single dev miss cannot flip a category.
- Inputs to the freeze, dev only: `router_decisions.arc_v2.dev_arc.json` (Decider v2 on Luca's Mac:
  factual_recall 19, concept_application 16, elimination_reasoning 4, calculation_inference 1) and the dev
  always-Luna / always-Opus records. Held-out decisions are only used to route, never to set the policy.
- Held-out analysis arms: routed v2 (Luna / Opus), always-Luna, always-Opus, always-Sonnet (extra
  baseline). Paired bootstrap routed vs Opus and routed vs Luna (and vs Sonnet).
- **Freeze outcome** (16 Nov 2026, `frozen_router.arc.v2.json`, `router_config_sha256`
  `7440637c548cc57adcc03950f20b14dabb82d13188140612def54b18fe977511`; plan D file untouched). Dev evidence
  (Opus vs Luna passes): factual_recall 19 vs 18 of 19, concept_application 16 vs 16, elimination_reasoning
  4 vs 4, calculation_inference 1 vs 1. No category clears the margin, so **every category routes to Luna**:
  the v2 routed arm is expected to behave like always-Luna (same model, same prompt; only Bedrock sampling
  differs). It is still run, dev then held-out once, as pre-registered.
