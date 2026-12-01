# COM322 – Discussion notes on evaluation

Why the evaluation is designed the way it is. These notes keep the reasoning behind [DECISIONS.md](DECISIONS.md),
because the same questions will come from the bar raisers and from the audience. Times are Europe/Rome.

> Numbers marked **SIMULATED** come from the simulator on `feat/dynamic-router` with a fake judge.
> They are not results and must not go on a slide.

## 2026-10-31

### 1. The judge's cost belongs inside the router's cost
- The dynamic router learns only from answers the judge scores. Every judgement costs money.
- **SIMULATED** on the test order: the dynamic router spent **$1.92 on judgements and $1.48 on answers**.
  If real numbers confirm this, the claim "dynamic balancing saves money" does not hold with this judge.
- Consequences:
  1. The judge's price is fixed before the run and stored in the repo with its source (`demo/PRICING.md`).
     A missing price blocks the run.
  2. Every strategy pays for its own judgements. The static router pays for calibration once.
  3. Charts show answer cost and judge cost separately.
  4. Judge share and window size are tuned on the dev set by minimising **total** cost under the quality floor,
     not by how fast the threshold moves.
- Likely audience question: *"How much of the saving does the judge eat?"* The slide must answer it with a number.

### 2. The quality floor is not reachable with the current threshold cap
- **SIMULATED** on the dev set: none of the 144 configurations reached the 90% floor.
  Best: 75.8% quality for $2.35, judging 30% of requests, reacting to the GSM8K burst after 35 requests.
  Reference: always Opus 5.5 = 94.4% for $3.89; always Nova Micro = 71.4% for $0.01.
- Cause: the threshold cap at 0.70 keeps too much traffic on Nova Micro, and without Opus on GSM8K a 90% floor
  cannot be met.
- Options on the table: raise the cap, set a cap per request type (Tech-e-lla's recommendation), or present the floor
  as a target the router approaches.
- On stage the floor is **never** called "guaranteed".

### 3. The judge must not share a family with the candidates
- A judge tends to favour answers from its own model family. With an Anthropic judge, the quality of the Opus branch
  would be inflated exactly in the comparison that goes on the slide.
- Decision: the reference judge is GPT-5.6 Sol via Bedrock, unrelated to both Opus 5.5 and Nova Micro.
- The CUAD agreement check against human annotations still runs before the full run.
- GPT-5.6 Sol's $4 / $20 per million tokens is a promotional price valid at least until 21 Nov 2026; re-check it after.

### 4. The Decider cannot be its own judge
- The Decider classifies a request **before** any answer exists. It cannot tell whether an answer is correct.
- If the router learned from the Decider, it would learn from its own predictions. When the Decider wrongly calls a
  request easy, it would also wrongly accept the cheap model's answer, so the error never surfaces and the threshold
  never moves. Only a judge whose errors are independent of the Decider can make the dynamic router work.
- An L300 audience will spot this loop, so the talk should name it explicitly.

### 5. A cheap second judge for learning, GPT-5.6 Sol for grading
- Proposal accepted by Luca: a second small model, distinct from the Decider, gives the router its learning signal.
  It can run locally next to the Decider, at near-zero cost. GPT-5.6 Sol gives only the final score and checks the
  small judge.
- Conditions (Tech-e-lla):
  1. **It sees the answer**, not just the question. A classifier of the same shape as the Decider is not a judge.
  2. **Different base** from the Decider (preferably another model family). Same base or same data means the same
     mistakes, and the loop of section 4 quietly reopens.
  3. **Agreement measured per request type** against GPT-5.6 Sol and the labels on a sample. The agreement rate goes
     on the slide. Below a threshold fixed in advance (e.g. 85%), the dynamic router is not used for that type,
     and the talk says so.
- If agreement holds, judging cost collapses and the cost-saving claim stands again. It is honest only if it holds.

### 6. Using the Decider as a filter has a blind spot
- The Decider may choose which answers go to the judge (the least confident ones). The score itself stays independent.
- Blind spot: errors made **with confidence** are never judged. That is exactly the stage scenario: a GSM8K burst
  confidently classified as easy and sent to Nova Micro. Nobody judges it, so the threshold does not rise.
- Fix: a fixed share of random judgements (~5%) on top of the filtered ones, with each judgement weighted by the
  inverse of its probability of being drawn when computing quality.
- Test: simulate a burst of hard requests confidently classified as easy. If the threshold does not move, the filter
  is removed.

### 7. Three honest ways to tell the story
1. **Cheap judge for learning**, expensive judge for grading and for validating the cheap one. Closest to production.
2. **Fewer judgements** (5–10%), accepting slower reaction, and saying so.
3. **Change the message**: the dynamic router is not about saving money but about holding up under traffic shifts;
   its evaluation cost is the price of that safety. Weaker story, but true.

Option 1 is the current plan. The run decides which story the data supports.

### 8. Real run on Bedrock (branch `feat/dynamic-router`, 2026-10-31 17:25–18:10)
These numbers are **real**: model answers from Bedrock (hero-main, us-east-1), scored by GPT-5.6 Sol. The
sequential strategy curves are **replays** of those cached answers in the fixed order of decision 10, so they cost $0
and are reproducible (`demo/DYNAMIC_ROUTER.md`). Nothing here is on a slide yet; slide numbers are unchanged.

**Spend.** $27.23 in total, against a recomputed estimate of $55.14 and a stop at ~$65. Source: `demo/PRICING.md`
and `demo/data/spend_ledger.jsonl`, where every call's cost comes from its token usage.
| step | $ |
|---|---|
| smoke (1 Opus 5.5 + 2 Ministral calls) | 0.002 |
| GPT-5.6 Sol vs CUAD annotations (100 calls) | 0.36 |
| dev benchmark (720 answers + 720 Sol votes) | 5.61 |
| held-out benchmark (2,700 + 2,700) | 20.96 |
| learning judge, dev + held-out (3,420 verdicts) | 0.28 |

About $0.2 of the held-out spend was lost on answers that were never cached: I restarted the run once to add workers.

**Settings checks.**
- Opus 5.5 accepts calls without `temperature`, with maxTokens 2000. The smoke answer had 55 output tokens and no
  visible thinking overhead.
- GPT-5.6 Sol agreed with the CUAD annotations on **100/100** constructed answers (kappa 1.0, 95% CI 96–100%).

**Learning judge (proposed, pending Luca): Ministral 3 14B** (`mistral.ministral-3-14b-instruct`, $0.20 / $0.20 per 1M).
- It is from the Mistral family: unrelated to the Decider (Qwen), Nova Micro, Opus and Sol.
- It is on-demand in us-east-1 on hero-main.
- It cost **$0.000083 per verdict, ~1/32 of Sol's $0.00265** on held-out.
- Its weights are open (Apache-2.0), so the same model can later run on Luca's Mac through `learning_judge.backend =
  openai_compat`.
- It sees question and answer, never the reference (Tech-e-lla condition 1). Runner-up: Gemma 3 12B.

**Agreement per request type.** Agreement is measured against Sol and against label-derived gold.
- Gold exists only for GSM8K (final number) and CUAD (annotated clause quoted). Banking77 and CLINC labels are intents,
  not answers.
- Types are those predicted by the Decider. The gate uses dev.

| type | dev LJ vs Sol | held-out LJ vs Sol | held-out LJ vs gold | held-out Sol vs gold | cheap tier only (held-out, LJ vs Sol) |
|---|---|---|---|---|---|
| faq (Banking77) | 81.8% (n 154) | 82.1% (610) | n/a | n/a | 73.8% |
| extraction (CUAD) | 61.9% (160) | 67.9% (598) | 69.1% | 85.5% | 60.9% |
| reasoning (GSM8K) | **86.7%** (166) | **88.4%** (628) | 86.1% | 93.5% | 85.4% |
| out_of_scope (CLINC) | 60.0% (240) | 68.5% (864) | n/a | n/a | 62.5% |

- Gate at 85% (decision 18): **only reasoning passes**. faq, extraction and out_of_scope fall back to the static rule.
- The small judge is lenient. It passes 91% of out_of_scope answers where Sol passes 68%, and 79% of Nova Micro's
  CUAD answers where Sol passes 51%.
- Caveat for the slide: T only learns from cheap-tier verdicts. On dev, reasoning on the cheap tier alone is 81.9%,
  below the gate (85.4% on held-out). The gate as defined uses both tiers together.
- The CUAD gold check is strict (normalised 80-character clause prefix), so "vs gold" is a lower bound.

**Benchmark (Sol pass rate per slice).**
| slice | dev Nova Micro | dev Opus 5.5 | held-out Nova Micro | held-out Opus 5.5 |
|---|---|---|---|---|
| Banking77 FAQ | 80% | 88% | 77% | 91% |
| CUAD extraction | 52% | 82% | 51% | 83% |
| GSM8K reasoning | 30% | 99% | 20% | 98% |
| CLINC out-of-scope | 41% | 61% | 52% | 70% |

- Nova Micro's GSM8K answers average 36 tokens. With the support-assistant system prompt it often explains how to
  compute instead of giving the number.
- Opus 5.5 is weak on out-of-scope: it tends to help with the request instead of declining.

**Static threshold (dev).** Rule: the cheapest T whose dev quality reaches 90%, else the highest-quality T below 1.
- No T reaches 90%; always Opus is 83.3% on dev.
- The rule therefore picks **T = 0.95**, which in practice is "almost always Opus" (99% of traffic).

**Per-strategy results on the full held-out order (1,350 requests).**
- Learning judge in the cost. Setup = the dev benchmark ($5.61), plus the dev learning-judge pass ($0.06) for dynamic.
- Dynamic parameters were tuned on dev (judge_rate 0.10, window 10, min_samples 5, step 0.05, T0 0.55).

| strategy | quality | answers $ | judge $ | run $ | + setup $ |
|---|---|---|---|---|---|
| always Nova Micro | 53.0% | 0.02 | 0 | 0.02 | 0.02 |
| always Opus 5.5 | **86.1%** | 13.59 | 0 | 13.59 | 13.59 |
| static (T 0.95) | 85.6% | 13.16 | 0 | 13.16 | 18.78 |
| dynamic, gate on | 70.9% | 12.08 | 0.002 | 12.08 | 17.75 |
| dynamic + filter, gate on | 72.1% | 12.14 | 0.010 | 12.15 | 17.82 |
| dynamic, gate off (sensitivity) | 58.2% | 3.83 | 0.015 | 3.84 | 9.51 |

- Dev, same order of magnitude: static 83.3% for $3.54; dynamic (gate on) 68.9% for $3.25; always Nova Micro 54.2%.
- **No configuration reaches the 90% floor on dev or held-out**, not even always Opus. Every tune configuration (192)
  also misses it.
- On the FAQ→GSM8K→FAQ shift order, always Opus and static reach 93.0% because that mix favours Opus. Dynamic reaches
  74.8% (filter 76.7%).

**Why dynamic loses quality: the cap again (section 2).**
- Sol fails Nova Micro on 80% of GSM8K items, yet reasoning's T can only rise to 0.70.
- 96 of 300 held-out GSM8K items have Decider confidence ≥ 0.80. They stay on Nova Micro whatever T does.
- Sensitivity with t_max 0.95 (open question, not a decision): dynamic + filter reaches 79.5% on held-out (T_reasoning
  → 0.90), and 83.2% on the shift order. It is still below always Opus.

**Judge cost no longer dominates (section 1).**
- With the small judge, run-time judging costs $0.002–0.06 per strategy on held-out, against answer costs of $3–13.
- The open question is now quality, not judge cost.

**Stress test (decision 19).**
- Held-out order: Banking77 half, then **78 GSM8K items the Decider classified as reasoning with confidence ≥ 0.80 and
  that Sol fails on Nova Micro**, then Banking77 half. The labels and Sol choose these items on the harness side only;
  the router never sees why they are in the burst.
- Filter **off** (uniform 10%): 9 burst items judged. T_reasoning rises 0.55 → 0.60 after 68 burst requests.
- Filter **on** (uncertainty < 0.80 + 5% random, inverse-probability weights): 5 burst items judged. **T does not move.**
- In both cases 96% of the burst still goes to Nova Micro, and burst quality is 3.8%. Those items sit above any T
  allowed by the 0.70 cap.
- Dev has the same outcome, with 13 burst items: neither variant moves.
- By decision 19's own rule, **the filter should be removed**. The result holds with the gate on, the gate off and
  t_max 0.95.

**What this means for the story (section 7).**
- With this data, the honest message is option 3, robustness over saving, or a narrower claim: dynamic routing only
  for reasoning, where the small judge agrees ≥ 85%.
- "Cheaper at the same quality" is not supported. Never call the floor "guaranteed" (decision 21).

### 9. Event-driven router and offline what-ifs (dev only, $0, 2026-10-31 22:15–23:00)

No model was called: total spend is still $27.23. Everything below is a replay of the recorded DEV run (360 items).
The dev run has every answer the replay needs: both Nova Micro and Opus 5.5 for all 360 items (720 answers), each
with a GPT-5.6 Sol verdict and a Ministral verdict. Nothing is missing, so no fill-in pass is needed. Held-out was not
opened. **Caveat:** configurations are chosen and scored on the same dev items. These numbers are optimistic and are not
slide material until held-out has been run once, with everything frozen.

**Design.** The router is now a projection of an append-only event log (`demo/src/routing_demo/routers/per_type/events.py`, `demo/src/routing_demo/routers/per_type/event_router.py`).
The log is plain JSONL and doubles as the audit trail. A real bus can replace the in-process one later.
- **Request events:** `RequestRouted`, then `AnswerProduced`, then `JudgmentRecorded` (judge, verdict, cost, used_for).
  A cascade adds `Escalated` and a second `AnswerProduced`.
- **Policy events:** a per-type threshold consumer reads learning verdicts and emits `PolicyUpdated`, with the reason
  (window quality vs floor).
- **Gate events:** `AgreementMeasured` (small judge vs Sol on dev) drives the gate consumer. It emits `GateChanged`;
  below 85%, a type falls back to the static rule.
- **Sol verdicts** are logged with `used_for=score`. No router consumer reads them, and the schema rejects them as a
  learning signal.
- **Policy per type.** Each type gets its own policy: always Nova, always Opus, static (optionally with its own T),
  dynamic, or cascade.
- **Sample logs:** `demo/data/events/dev.stream.*.jsonl`.

**Sanity check.** The event pipeline reproduces §8's dev numbers exactly for all five strategies: always Nova 54.2%,
always Opus 83.3%, static 83.3% at $3.544, dynamic 68.9% at $3.253, dynamic + filter 70.3% at $3.279. Same quality,
same candidate and judge cost, same judged count, same final thresholds. This is also a unit test.

**What-ifs** (`demo/src/routing_demo/routers/per_type/whatif.py`, table in `demo/data/whatif.dev.md`):
- **(a) Small judge for reasoning only, others static:** this is the gated setup, 68.9%. Letting all four types learn
  is worse: 58.1% at $0.986.
- **(b) Uncertainty filter:** off 68.9%, on 70.3%. A small difference, and the stress test (§8) still says drop it.
- **(c) Threshold cap and step.** Caps 0.70 / 0.80 / 0.90 / 0.95 give identical results at step 0.05; step 0.10 gives
  69.4%.
  - On dev the cap is not the binding limit. The controller gets about 10 verdicts, so the threshold moves once.
  - Only a faster loop moves it: step 0.10, cooldown 1, min 5, judge rate 30%, cap 0.95. That reaches 78.3% at $3.455
    (reasoning 77.1%).
- **(d) Per-type floor = 1.00 or 0.95 × Opus's small-judge pass rate:** no change on dev, for the same reason.
- **Cascade on reasoning:** Nova answers first; if the small judge says the answer is wrong, the request escalates to
  Opus, and both costs count.
  - Overall 82.2% at $3.491, vs static 83.3% at $3.544.
  - Reasoning alone: 94.0% at $0.295, vs Opus 98.8% at $0.348; 65 of 83 requests escalated.
  - A cascade on all four types ignores the gate: 71.4% at $0.864.

**Policy per type (composite).** For each Decider type, pick the cheapest policy whose dev quality is at least Opus's
quality on that type.
- **Picks:** faq static T 0.65; extraction always Opus; reasoning static T 0.85; out_of_scope static T 0.95.
- **Result:** **83.6% at $3.165**, vs static 83.3% at $3.544 and always Opus 83.3% at $3.582. That is about 11% cheaper
  with no loss on any type (in-sample).
- At 0.98 × Opus: 83.1% at $2.935. At 0.95 × Opus: 81.4% at $2.553, with the cascade chosen for reasoning.
- No dynamic policy is selected for any type.

**Why the dynamic threshold cannot help here: the confidence is the wrong signal.**
- **Type accuracy:** the Decider's confidence predicts the type well. Accuracy is 62% below 0.5 and 97–100% at 0.8 or
  above (ECE 0.165, under-confident at low confidence).
- **Nova success:** the confidence does not predict whether Nova Micro will succeed. AUC per true type is 0.48–0.59, and
  Nova's pass rate is 40–52% at confidence 0.7 or above.
- **GSM8K:** 23 items have confidence 0.8 or above; Nova fails 13 of them.
- **Consequence:** a threshold on this confidence trades type certainty, not answer quality. That is why per-type static
  rules and the cascade, which checks the answer itself, do better than learning T.

**Misclassification.** 46 of 360 dev items are misclassified, mostly Banking77 FAQ predicted as out_of_scope (42).
- **Routed by the Decider's type:** the composite reaches 83.6% at $3.165.
- **Routed by the true type (oracle):** 82.8% at $3.027.
- **So:** on dev, misclassification costs about $0.14 (+4.6%), not quality. The misrouted FAQs go to Opus and pass 89%.

**Prepared, not run** (`demo/src/routing_demo/routers/per_type/prompt_fix.py`, config `prompt_variants.v2`):
- **Prompt fixes:** a GSM8K prompt that ends with "Final answer: <number>", and an explicit out-of-scope refusal.
  The prompt is chosen by the Decider's predicted type, so the paid pass also measures what misclassified requests get.
- **Pass scope:** 203 dev items, 406 answers; each gets a Sol verdict and a small-judge verdict.
- **Cross-family check** on a 100-answer sample, using DeepSeek V3.2 on Bedrock. Its price is from the AWS Price List
  API: $0.62 / $1.85 per 1M tokens.
- **Estimate:** typical $6.11 (the conservative formula; recorded costs of the same answers suggest about $2.56), worst
  case $19.86. Both fit the $65 budget.

**Cross-family check (Tech-e-lla).** The final judge (GPT-5.6 Sol, OpenAI) must get a cross-family second opinion on a
sample of any candidate from its own family, such as GPT-5.6 Luna if it becomes a candidate. The same applies to an
Anthropic judge with Opus or Haiku. Today Nova (Amazon) and Opus (Anthropic) share no family with Sol, so the mandatory
sample is empty. The ready command still takes a 100-answer calibration sample.

**Dev only.** Every model × reasoning-level × prompt choice is selected on dev only. Held-out is used exactly once, with
everything frozen.

**What needs new paid calls:**
- The effect of both prompt fixes on Nova and Opus quality, and therefore on the composite and the cascade.
- Small-judge agreement on the new answers, since the 85% gate could change.
- DeepSeek-vs-Sol agreement.
- Whether any dev pick holds on held-out.

### 10. New small candidates and cross-validated policy selection (dev only, $0, 2026-10-31 23:00–23:59)

No model was called: total spend is still $27.23 (ledger 27.22715). Only free Bedrock control-plane calls were made
(`list-foundation-models`, `list-inference-profiles`, `get-foundation-model-availability`,
`list-foundation-model-agreement-offers`; profile hero-main, us-east-1). Held-out was not opened.

**Availability (Luca's request).** "GPT Luna" is `openai.gpt-5.6-luna`: the Luna tier of the GPT-5.6 generation, the
same generation as the final judge Sol. `openai.gpt-6-luna` also exists.

| model | Bedrock id (invoke via) | status |
|---|---|---|
| Claude Haiku 4.5 | `anthropic.claude-haiku-4-5-20251001-v1:0` (`us.` / `global.`) | **needs access**: agreement not accepted (offer-fudwqb) |
| Claude Haiku 5.5 | `anthropic.claude-haiku-5-5` (`us.` / `global.`) | **needs access** (offer-u3aih6) |
| GPT-5.6 Luna | `openai.gpt-5.6-luna` (`us.` / `global.`) | **needs access** (offer-bklbyf) |
| GPT-6 Luna | `openai.gpt-6-luna` (`us.` / `global.`) | **needs access** (offer-gmo53n) |
| Nova Lite, Nova 2 Lite | `amazon.nova-lite-v1:0`, `amazon.nova-2-lite-v1:0` (profile only) | invocable |
| Ministral 3 3B / 8B / 14B, Magistral Small 1.2 | `mistral.ministral-3-{3b,8b,14b}-instruct`, `mistral.magistral-small-2509` | invocable |
| Llama 3.1 8B, Llama 4 Scout 17B | `meta.llama3-1-8b-instruct-v1:0`, `meta.llama4-scout-17b-instruct-v1:0` (`us.`) | invocable |
| Gemma 3 4B / 12B / 27B | `google.gemma-3-{4b,12b,27b}-it` | invocable |
| Qwen3 32B, Qwen3 Next 80B A3B | `qwen.qwen3-32b-v1:0`, `qwen.qwen3-next-80b-a3b` | invocable |
| gpt-oss-20b / 120b | `openai.gpt-oss-20b-1:0`, `openai.gpt-oss-120b-1:0` | invocable |
| DeepSeek V3.2, GLM 4.7 Flash | `deepseek.v3.2`, `zai.glm-4.7-flash` | invocable |

"Needs access" means: authorized, entitled and in region, but the Marketplace agreement is NOT_AVAILABLE (not
accepted). Accepting it is a billing/legal step for Luca; it was not done. Gemma 4 is mantle-only (not in
`list-foundation-models`) and was left out.

**Reasoning level** (from the AWS model cards and docs; config `small_candidates.models[].reasoning`):
- Nova 2 Lite: off by default; `additionalModelRequestFields.reasoningConfig = {type: enabled, maxReasoningEffort:
  low|medium|high}`. At high, maxTokens / temperature must not be set (no output cap).
- Claude Haiku 4.5: extended thinking off by default; `thinking = {type: enabled, budget_tokens >= 1024}`; no temperature.
- Claude Haiku 5.5: adaptive thinking on by default, can be turned off; effort low / medium (default) / high / xhigh /
  max, capped at high with thinking off. The Converse field path is not on the card (unverified).
- GPT-5.6 Luna, GPT-6 Luna: `reasoning.effort` none / low / medium (default) / high / xhigh / max. The cards document
  `additionalModelRequestFields.reasoning.summary` on Converse; `reasoning.effort` there is inferred (unverified).
- gpt-oss-20b / 120b: on by default, `reasoning_effort` low / medium / high; cannot be switched off. Converse path
  unverified.
- Magistral Small: always reasoning, no knob. Qwen3 32B: "hybrid thinking" but no documented switch (a
  `reasoning_effort` mapping exists only in LiteLLM, unofficial, not used). Qwen3 Next, GLM 4.7 Flash: unknown.
- Nova Lite, Ministral 3, Llama, Gemma 3, DeepSeek V3.2: no reasoning control documented.
Unverified paths are exercised by the first call of a paid run; nothing is retried with a different shape.

**Cost matrix** (`candidates.py matrix`, full table in `demo/data/estimate.small_candidates.md`). Prices are from the
AWS Price List API, except the Lunas (AWS model-card pricing tables) and Qwen3 Next (mantle usage type as a labelled
proxy); see PRICING.md. Token lengths are measured dev means; reasoning tokens are an **assumption** (answerer: low 300,
medium 1,000, high 3,000; judge: 150 / 500 / 1,500), so each row also has the slope per +1k reasoning tokens and the
worst case at the max_tokens cap.
- **As answerer** (replaces Nova Micro on 360 dev items; each answer also gets Sol + Ministral, ≈ $0.97 dev / $3.6
  held-out of eval overhead): model-only cost is cents to a few dollars. Examples, dev typical total / held-out typical
  total: Gemma 3 12B $0.99 / $3.70; Nova Lite $0.98 / $3.68; gpt-oss-20b low $1.13 / $4.22; GPT-6 Luna none $1.10 /
  $4.13, medium $1.28 / $4.80; GPT-5.6 Luna none $1.12 / $4.21, medium $1.55 / $5.83; Haiku 5.5 off $0.99 / $3.71,
  medium $1.17 / $4.39; Haiku 4.5 off $1.16 / $4.33, thinking 4,096 $6.56 / $24.58; Nova 2 Lite high $4.02 / $15.07
  (worst $64 / $241: no cap at high).
- **As small judge** (grades the 720 recorded dev answers / 2,700 held-out; agreement vs Sol on disk is free): Gemma 3
  4B $0.01 / $0.05, Gemma 3 12B $0.03 / $0.11, Ministral 3 14B $0.06 / $0.22, GPT-6 Luna none $0.07 / $0.16, GPT-5.6
  Luna none $0.10 / $0.28, Haiku 5.5 off $0.17 / $0.63, Haiku 4.5 off $0.46 / $1.72.
- **Same-family flags.** As answerers, OpenAI models (both Lunas, gpt-oss) share Sol's family: every answer gets the
  DeepSeek V3.2 cross-family verdict (included in the cost). Mistral answerers share the learning judge's family.
  As judges, Amazon models grade Nova Micro and Anthropic models grade Opus, so they need a DeepSeek cross-check on
  those answers; OpenAI judges may agree with Sol for family reasons (100-answer DeepSeek sample). DeepSeek itself
  cannot be both judge and cross-checker.

**Cross-validated policy selection (Tech-e-lla).** `select_policy.py cv` reruns the per-type rule (cheapest policy
with quality ≥ Opus's on that type; judge-dependent policies only where the gate passes) with stratified 5-fold CV ×
5 repeats (stratified by routed type, seed 20261031): select on 4 folds, score the fifth.

| policy | quality on held-out folds (mean ± sd) | cost per 360 requests (mean ± sd) |
|---|---|---|
| composite (re-selected per fold) | 82.8% ± 3.8% | $3.047 ± 0.228 |
| static T 0.95 | 83.3% ± 3.3% | $3.544 ± 0.188 |
| always Opus 5.5 | 83.3% ± 3.1% | $3.582 ± 0.184 |

- Per fold, composite − static: quality −0.5 pp ± 1.6 pp; cost −$0.50 ± 0.18. The composite is cheaper in 25/25 folds.
- Pick stability across the 25 selections: extraction always Opus 100%; reasoning static T 0.85 100%; out_of_scope
  static T 0.95 84% (always Opus 16%); faq static T 0.65 64%, T 0.45 28%, always Nova 8%. FAQ is the unstable type.
- Paired bootstrap (10,000 resamples), composite − static. In-sample (full-dev pick): quality +0.3 pp [95% CI −0.6,
  +1.1], cost −$0.378 [−0.508, −0.258] per 360. Out-of-fold: quality −0.3 pp [−1.4, +0.8] (83.1% vs 83.3%), cost
  −$0.516 [−0.668, −0.375].
- **Wording:** 83.6% vs 83.3% is one answer out of 360, which is noise. Say "**same quality, ~11% lower cost**"
  (in-sample), or ~14% out-of-fold. Do not say "better quality".
- Caveats: dynamic policies' per-item outcomes come from one full-stream replay (small leakage; dynamic is never
  picked); the 85% gate is measured on all of dev.

**Procedure for the frozen held-out run.** After the prompt-fix v2 dev pass (paid, pending Luca), rerun the same
procedure with `select_policy.py cv --source v2 --freeze`. It writes `data/policy.frozen.v2.json` (pick, rule, git SHA,
hash of the dev inputs). Only that file goes to held-out, once. The same applies to a new small candidate: it is
picked on dev (`candidates.py run`), then frozen.

### 11. Same-family judge gate and joint model selection inside CV (dev only, $0, 2026-10-31 late evening)

Two method changes from Tech-e-lla, accepted by Luca. No model was called; the ledger stays at $27.23.

**Agreement gate for judges in Sol's family.** For any small judge in the same family as the final judge GPT-5.6 Sol
(OpenAI: GPT-5.6 Luna, GPT-6 Luna, gpt-oss-20b, gpt-oss-120b), agreement is measured on the same answers both vs Sol
and vs DeepSeek V3.2. The 85% gate per request type then uses **min(agreement vs Sol, agreement vs DeepSeek)**, with
the smaller n. With no DeepSeek verdicts, the gate stays closed.

- Where it lives:
  - `learning_judge.gate_value` / `gate_ok`, which are used by `gate()`, `whatif.gate_ok` and `select_policy`.
  - In the event pipeline, `publish_agreement` emits one `AgreementMeasured` vs Sol and one vs DeepSeek.
    `EventRouter.on_agreement` waits for both before it opens the gate. The `GateChanged` reason quotes both numbers
    and the minimum.
- Judges in other families keep the vs-Sol rule. Today's learning judge (Ministral, Mistral) is unaffected, so every
  recorded result is unchanged.
- `candidates.py run --role judge` with an OpenAI-family judge now adds a DeepSeek verdict on **all** answers (Sol's
  reference-based prompt). That is 720 on dev; it replaces the earlier 100-answer sample in §10.
  - The verdicts are cached in `data/candidates/cross.deepseek.dev.json`, so DeepSeek is paid once even when several
    OpenAI judges are run.
  - The run writes `<key>.<level>.judge.dev.agreement.json`, with vs Sol, vs DeepSeek, the gate value and the gate
    per type.
- Updated estimate (`candidates.py matrix`; DeepSeek input = measured Sol judge prompts, output = 66 tokens assumed):

| | dev (720 answers) | held-out (2,700 answers) |
|---|---|---|
| DeepSeek cross-check per OpenAI-family judge | $0.244 | $0.916 |
| was: 100-answer sample | $0.034 | – |

  - Typical judge-pass totals including the cross-check, dev / held-out:

    | judge | dev | held-out |
    |---|---|---|
    | gpt-oss-20b low | $0.30 | $1.12 |
    | gpt-oss-120b low | $0.36 | $1.34 |
    | GPT-5.6 Luna none | $0.31 | $1.17 |
    | GPT-5.6 Luna high | $1.61 | $6.03 |
    | GPT-6 Luna none | $0.28 | $1.04 |
    | GPT-6 Luna high | $0.82 | $3.06 |

  - Reasoning tokens are still the labelled assumption. Amazon-family judges keep the DeepSeek check on the 360
    Nova answers ($0.110 dev) and Anthropic-family judges on the 360 Opus answers ($0.134 dev). Those checks are
    informational, not part of the gate.

**Model selection inside CV.** `select_policy.py cv` now selects the cheap model, its reasoning level and the small
judge (an "arm") **jointly** with the per-type policy inside each training fold (stratified 5 × 5, seed 20261031),
and scores the pick on the left-out fold.

- Rule:
  - `--scope global` (the default) means one arm for every type. Per arm, the same per-type rule applies, with
    judge-dependent policies only where that arm's judge passes the gate. The arm whose composite is cheapest on the
    training folds is kept.
  - `--scope per_type` picks the arm separately for each type.
- The report gives:
  - mean ± sd of quality and cost;
  - paired bootstrap CIs vs static T 0.95 **and** vs always Opus, both in-sample and out-of-fold;
  - how often each cheap model, reasoning level, judge and policy combination wins across the 25 fold selections.
- Arms come from `arms_from_disk`:
  - arm 0 is the recorded Nova Micro + Ministral pipeline;
  - each complete `candidates.py run --role answerer` pass becomes an arm with that model + Ministral;
  - each complete `--role judge` pass becomes an arm with Nova Micro + that judge.
  - A candidate cheap model × candidate judge would need that judge's verdicts on that model's answers. Those are not
    produced, so such arms are skipped. Incomplete passes are skipped with a note.
- On today's data there is one arm (Nova Micro + Ministral), so the numbers match §10:
  - The composite costs $3.047 ± 0.228 at 82.8% ± 3.8%.
  - Vs always Opus, out-of-fold: quality −0.3 pp [95% CI −1.7, +1.1] and cost −$0.554 [−0.708, −0.412] per 360.
    In-sample: quality +0.3 pp [−0.8, +1.4] and cost −$0.417 [−0.550, −0.292].
  - The composite is cheaper than always Opus in 25/25 folds.
- The joint path is unit-tested on mocked candidates: mocked arms, plus mocked candidate files built from the recorded
  Nova answers at half the cost. It becomes real once Luca OKs candidate dev passes.
- **Frozen config.** `--freeze` writes `data/policy.frozen.<source>.json` from the joint full-dev pick. It records the
  arm, the cheap model and judge per type, the policy per type, the git SHA, a hash of all dev inputs, and the CV
  summary with wins. `select_policy.load_frozen()` refuses any frozen file not written by `cv_joint`.
  - Nothing has been frozen yet; that waits until the candidate and prompt-fix dev passes are done.

### 12. Aborted prompt-fix pass, plan change to one generic prompt (dev only, 2026-10-31 22:52–23:30 Rome)

**What ran.** The approved prompt-fix v2 dev pass started at 22:52:33 and was stopped at 22:52:49 (Luca, via the parent: per-case prompt fixes are rejected). 98 paid calls were recorded (Sol 32, Ministral 31, Nova Micro 19, Opus 16) for **$0.18282**. Only 20 answers were saved; they are in `archive/demo/data/aborted/` and are not used anywhere (`prompt_fix.merged()` no longer sees them). Ledger total: **$27.41** of $65.00 (10,506 entries). No Bedrock Marketplace agreement was accepted at any point.

**New plan (PROPOSED, not run).** One generic system prompt, the same string for every model, tier and request type (`config.json generic_matrix.system_prompt`, DRAFT). The matrix is small (Nova Micro, GPT-5.6 Luna, GPT-6 Luna, Haiku 4.5), medium (Claude Sonnet 5.5, GPT-5.6 Terra) and large (Opus 5.5, GPT-5.6 Sol as answerer), each at several reasoning levels: 26 cells. Latency p50 / p95 comes from the answer calls. Dynamic routing is evaluated on the reasoning type only (a $0 replay). The judges are Ministral 3 14B (small) and Sol (reference). DeepSeek V3.2 also judges every answer from Sol, the Lunas and Terra (min rule). Dev only.

**Bedrock ids (checked, not guessed).** The latest Sonnet is Claude Sonnet 5.5: `anthropic.claude-sonnet-5-5`, profiles `us.` / `global.`. The "GPT Terra" is GPT-5.6 Terra: `openai.gpt-5.6-terra`, profiles `us.` / `global.`. GPT-6.1 Terra (`openai.gpt-6.1-terra`) also exists but is not in the matrix. Both need the Marketplace agreement (NOT_AVAILABLE on hero-main), as do Luna 5.6, Luna 6 and Haiku 4.5. Nova Micro, Opus 5.5, Sol, Ministral and DeepSeek are invocable today.

**Cost (ESTIMATE, $0; `uv run python -m routing_demo.harness.estimates.estimate_generic`, `data/estimate.generic_matrix.md`).** The full 26 cells on all 360 dev items cost about $149 typical ($402 worst), well over the $37.59 left. Grading is about $1 per cell, whatever the model. Reasoning levels are the cost driver (+$7 to $8 per extra 1k reasoning tokens per answer for Opus and Sol). The options that fit (typical) are:
- A: every cell on the 80 dev reasoning items only, $25.25.
- C: each model at its base level on all 360 items, plus the other levels on the reasoning items, without Opus high and Sol high, $33.66.

The reasoning-token lengths are assumptions. Visible lengths are proxied by Nova Micro (small models) and Opus 5.5 (medium and large) under the old prompts.


### 13. Generic-prompt matrix on dev, frontier vs always-Opus (2026-10-31 23:02 – 2026-11-01 00:45 Rome)

**Approval.** Luca, 1:1 chat, 2026-10-31 23:02 Rome, his words: "Sì: tetto $200, accetta gli accordi Bedrock per Luna 5.6, Luna 6, Haiku 4.5, Sonnet 5.5 e Terra 5.6, prompt generico come proposto, lancia la matrice completa sul dev." The cap was raised to $200 (`config.json budget_usd`, `models.DEFAULT_BUDGET_USD`).

**Agreements accepted on hero-main** (23:03, AVAILABLE by about 23:06): GPT-5.6 Luna, GPT-6 Luna, Claude Haiku 4.5, Claude Sonnet 5.5, GPT-5.6 Terra. Claude Haiku 5.5 was not approved and was not touched.

**Smoke check** (one call per cell on dev item dv1-gsm8-0001, plus a Sol verdict): 26/26 cells OK, all `end_turn`. Sol passed 25/26; Nova Micro answered 1200 (wrong). Reasoning blocks came back for the OpenAI low+ levels, the Haiku budgets and Opus medium/high. The request fields are listed in DECISIONS.md Open items.

**Run.** All 26 cells × 360 dev items finished with 0 errors and every verdict present:
- Sol verdicts on every answer.
- DeepSeek V3.2 on every OpenAI-family answer.
- Ministral 3 14B on every answer.

Five runner processes ran in parallel, with 6 workers per cell. A sixth was added for GPT-6 Luna; the duplicate runner was stopped before it wrote anything.

Held-out was not opened.

**Spend.**

| Item | Cost |
|---|---|
| Matrix | $54.20 |
| Clean latency pass | $6.51 |
| Smoke and paramcheck | about $0.07 |
| **Ledger total** | **$88.12 of $200** |

**Latency (Tech-e-lla's rules).** In the matrix run every cell had the same 6 workers, but up to six processes and their judge calls ran in parallel, so the background load was not equal. Latency was therefore re-measured in a separate clean pass (`generic_matrix.py latency`):
- one cell at a time with nothing else running;
- 6 workers;
- us-east-1 runtime endpoint;
- 10 warm-up calls per cell sent first and discarded;
- 80 measured dev items (20 per slice, seeded), the same for every cell;
- answers only.

Quality and cost use all 360 items; latency uses the clean pass. p50 and p95 only. Caveat: `global.` / `us.` inference profiles may serve from other regions, and Bedrock does not report which.

**Per-cell results** (`data/generic/report.md`). Quality = final verdict: Sol, and for OpenAI answers Sol AND DeepSeek. Cost = answers per 360 requests. Latency = clean pass.

| Cell | Quality | Sol only | $ / 360 | p50 / p95 s |
|---|---|---|---|---|
| Sonnet 5.5 high | 76.7% | 76.7% | $1.563 | 2.6 / 7.0 |
| Sonnet 5.5 low | 75.6% | 75.6% | $1.310 | 2.0 / 5.6 |
| Opus 5.5 high | 73.1% | 73.1% | $4.085 | 4.0 / 9.7 |
| Opus 5.5 medium (reference) | 72.5% | 72.5% | $3.811 | 4.2 / 9.3 |
| GPT-5.6 Luna high | 65.3% | 76.1% | $0.109 | 1.1 / 3.1 |
| GPT-6 Luna none | 65.0% | 74.4% | $0.024 | 0.8 / 2.0 |
| GPT-5.6 Terra high | 65.0% | 75.8% | $0.837 | 1.2 / 3.4 |
| GPT-5.6 Sol none | 63.3% | 72.2% | $1.156 | 1.0 / 2.4 |
| Haiku 4.5 off | 62.5% | 62.5% | $0.389 | 1.3 / 2.5 |
| Nova Micro | 52.5% | 52.5% | $0.006 | 0.45 / 0.66 |

- Reasoning is nearly solved by every model except Nova Micro (95–100%).
- Out-of-scope is where Opus is weakest under the generic prompt (28%). Nova Micro gets 62% and GPT-6 Luna about 60%.
- Higher reasoning levels do not buy quality on this set. Opus low = medium = 72.5%. Sol none is the best Sol level.

**Ministral 3 14B gate.** Pooled over all cells, the gate is the lower of agreement vs Sol and vs DeepSeek:

| Type | vs Sol | vs DeepSeek | Gate |
|---|---|---|---|
| reasoning | 79.8% | 76.9% | closed |
| faq | 74.1% | 69.2% | closed |
| extraction | 70.9% | 64.6% | closed |
| out_of_scope | 54.8% | 67.4% | closed |

Per arm, measured on that cell's answers plus Opus's, the reasoning gate opens only for the Haiku, Sonnet (high, medium) and Opus arms.

**Dynamic router replay on reasoning** (83 routed items, $0). The cheap tiers already match or beat Opus on reasoning:

| Config | Quality | Cost |
|---|---|---|
| GPT-5.6 Luna high, always | 100% | $0.014 |
| Opus | 98.8% | $0.354 |

Dynamic routing and cascade add learning-judge cost and no quality. Example: the Haiku off arm scores 95.2% at $0.124 with dynamic, and 96.4% at $0.145 with cascade.

**Frontier instead of a margin** (Luca, 23:10; `frontier.py`, `data/generic/frontier.dev.md`):
- Every configuration is a point relative to always-Opus 5.5 medium: Δquality, Δcost, Δp50 and Δp95, with the Pareto front marked.
- There are three kinds of configuration:
  - 26 always-cells.
  - Routed configs: each cheap cell + Opus, with the cheapest per-type policy at quality ≥ rel × Opus. rel is a knob that traces the curve, not a margin.
  - Per-type arm choice.
- Nested CV: 5 folds × 5 repeats. Each routed config is selected on the training folds and scored out of fold. A point's front share = the share of repeats in which it is on the out-of-fold 4-D front.
- The frozen curve = points with front share ≥ 50%, plus always-Opus: 24 points in `data/generic/frontier.frozen.json`.
- Recommended config (a fixed rule): the cheapest frozen point whose out-of-fold quality is at least always-Opus's.

**Honest comparison vs always-Opus** (dev; held-out not run). The numbers are out-of-fold with 95% CIs.

| Config | Δquality | Δcost | Δp50 | Δp95 | In-sample |
|---|---|---|---|---|---|
| Recommended: per-type@0.92 | +0.8 pp [−3.9, +5.3] | −80% [−83, −78] | −81% | −47% | 75.8% at $0.814 vs 72.5% at $3.811 |
| per-type@1.00 | +4.4 pp [+0.3, +8.3] | −68% | −81% | −42% | — |
| Sonnet 5.5 high, always (not cross-validated; in-sample) | +4.2 pp | −59% | −38% | −25% | 76.7% |
| GPT-6 Luna none, always | −7.5 pp [−12.5, −2.5] | −99% | −82% | −79% | 65.0% |

- **Recommended config: per-type@0.92.**
  - faq → Sonnet 5.5 low
  - extraction → Sonnet 5.5 high
  - reasoning → GPT-6 Luna none
  - out_of_scope → Nova Micro
  - All routing is by the Decider's predicted type, and no judge is on the path. Its quality is statistically level with Opus.
- per-type@1.00 is the only point whose quality CI is above Opus.
- Sonnet 5.5 high on every request is a simpler alternative.
- Always GPT-6 Luna none is the far end of the curve.
- In short, on this set and prompt, always-Opus is not the quality ceiling. The savings come from choosing a model per request type, not from the dynamic threshold.

**Caveats.**
- **Asymmetric verdict.** OpenAI-family answers must pass Sol AND DeepSeek; Anthropic and Amazon answers face Sol only. That costs the OpenAI cells 8–13 pp.
- **Sol-only sensitivity view** (`frontier.dev.sol_only.md`, never frozen): always GPT-6 Luna none reaches 74.4%, at or above Opus (+1.9 pp [−2.8, +6.7]), for −99% cost. Which view holds depends on whether Sol favours its own family; a symmetric check (DeepSeek on the Anthropic and Amazon answers too) has not been run. Estimate (assumption): about $1.5, scaling the $1.89 DeepSeek spent on 15 OpenAI cells to the 11 other cells.
- **Dynamic leakage.** Dynamic outcomes come from one full-stream replay (small leakage). The dynamic policies were not picked anyway.
- **Sample size.** The p95 values rest on 80 items per cell.

**Uncertainty filter dropped** (decision 19; Luca, 23:10). Removed from:
- `dynamic_router.Params`;
- the `simulate.py` strategies and tuning grid;
- `event_router.STRATEGY_POLICIES`;
- `whatif.py`;
- the config.

Old tuned files keep a `filter_enabled` key, which is ignored. Every strategy used to override it, so the recorded dynamic numbers are unchanged (the tests reproduce them).

**Held-out (prepared, not run).** `frontier.heldout_curve()` measures every frozen point once, with a paired-bootstrap 95% CI per point. It is a pure function and is unit-tested on synthetic data. `frontier.py heldout` refuses without Luca's explicit authorisation and opens no held-out file. Answer collection for the 15 cells the curve needs (`cells_needed_on_heldout`) is still to be wired. It is paid and needs Luca's OK.

### 14. Judge cross-checks and the held-out cost estimate (2026-11-01 00:51–01:10 Rome)

**Talk config.** Luca (00:51) chose per-type@0.92 for the talk, recorded in DECISIONS.md Open items.

**Symmetric DeepSeek check: stopped.** Luca approved it at 00:51 with a $5 step cap, then changed the plan at 00:53: "Usiamo Sol e Opus per giudicare e poi confrontiamo quando sono concordi e quando discordi".
- The run (`generic_matrix.py sym`, estimate $1.38, calibrated on the OpenAI cells' real DeepSeek cost) was killed after 48 calls ($0.009).
- The process was killed before its file write, so those verdicts were not saved; the ledger keeps the calls as audit trail.
- The code stays for reference: `sym`, `VERDICT = "symmetric"` and `frontier.py dev --verdict symmetric` are sensitivity-only and never frozen.

**Opus 5.5 as second judge: estimate only, not run** (`generic_matrix.py opus-judge-estimate`, $0). Re-judge the 9,360 dev answers (26 cells × 360) with Opus alongside the cached Sol verdicts. No new answers.
- Real token counts: the Sol judge saw a mean of 328 input tokens per verdict and wrote a mean of 67 output tokens (median 38, p90 137). Sol's actual judge spend on these answers was $24.76.
- Opus rate (PRICING.md, `us.` profile): $4.40 / $22.00 per 1M.
- Opus always thinks, and thinking bills as output. Opus's dev answers were 340–430 output tokens on average, including the visible text. The judge's thinking overhead is not measured, so it is an assumption below.

| Scope | No thinking | +150 thinking tokens | +300 thinking tokens (PRICING.md assumption) | Worst case |
|---|---|---|---|---|
| All 9,360 answers | $27.24 | $58.13 | $89.01 | $264.68 |
| 80 per cell (2,080, the latency sample) | $6.05 | $12.92 | $19.78 | $58.82 |

The no-thinking column assumes the same input and output tokens as Sol. The worst case assumes every verdict at 1,200 output tokens with input × 1.3. A 10-call dev smoke (about $0.3) would measure the real Opus judge output before choosing.

**Held-out estimate** (`heldout_plan.py estimate`, $0). No held-out file or manifest was opened.
- Held-out size comes from the `build_heldout.py` defaults: 450 faq, 300 extraction, 300 reasoning and 300 out-of-scope, 1,350 in total.
- Per-item cost is the dev mean for the same cell and slice: answer + Sol verdict, plus DeepSeek for OpenAI-family answers (final rule).
- Latency is measured during the collection itself: one cell at a time, answers first, then judges, 6 workers, 10 warm-up calls on dev items discarded.

| Scope | Typical | Typical × 1.3 | Worst-case bound |
|---|---|---|---|
| (a) per-type@0.92 + always-Opus | $25.33 | $32.93 | $566.51 |
| (b) whole frozen curve, 15 cells | $101.21 | $131.58 | $1,107.98 |

- **Scope (a) item counts.** Items per type come from the dev Decider confusion applied to the held-out slices. Of the $25.33, always-Opus is $18.69.
- **Worst-case bounds.** Every answer hits its max_tokens cap and every verdict hits 1,200 output tokens; this is not a forecast. The run would refuse unless the ×1.3 figure fits both the step cap and the $200 ledger, and it hard-stops at the step cap.
- **Room left.** The ledger is at $88.13, so (b) at typical × 1.3 ($131.58) would not fit; (a) fits.
- **Opus as a second judge on held-out.** This is not in the totals above. It would add $7.9 to $25.7 for (a) (2,700 answers) and $59 to $193 for (b) (20,250 answers), from no thinking to +300 thinking tokens. These figures are scaled from the dev per-answer estimate and are an assumption.

### 15. Opus 5.5 as second judge on all dev answers (2026-11-01 01:02–02:46 Rome)

Approved by Luca at 01:02 Rome: a 10-call smoke test, then all 9,360 cached dev answers (26 cells × 360) judged by Opus 5.5 with the same judge prompt as Sol, with an automatic stop at the $200 cap. Dev only; no held-out file was opened. Code: `demo/src/routing_demo/harness/opus_judge.py` (smoke / run / analyse). Verdicts: `data/generic/opus_judge/<cell>.json`. Analysis: `data/generic/opus_judge.analysis.json`.

**Cost and run.**
- Smoke test: 10 calls for $0.0659, which is $0.00659 per call and projected $61.68 for the full set. Opus emits thinking tokens on most calls (13–459 per call); they are billed as output.
- Full run: 9,360 of 9,360 answers judged, 0 unparseable, 9,361 Opus calls. One call was lost when the first process hung and was killed at 01:58. It was resumed from the saved verdicts, with a 300 s stall watchdog added. Opus judge spend was $67.93, with a mean of 710 input and 188 output tokens per call.
- The cap stop did not trigger. The rule was: ledger + in-flight × worst-case call + $1 must stay ≤ $200 before each submission. The ledger now stands at $156.05.

**Agreement Sol vs Opus.** Over all 9,360 answers, agreement is 86.3% with Cohen's κ 0.69. Sol passes 71.2% and Opus passes 63.5%. Of the 1,280 disagreements, 1,004 are passed by Sol only and 276 by Opus only.

| type | agree | κ | Sol pass | Opus pass | note |
|---|---|---|---|---|---|
| extraction | 91.1% | 0.73 | 75.7% | 82.5% | Opus is more lenient on quote boundaries (163 Opus-only vs 22 Sol-only) |
| faq | 89.3% | 0.77 | 65.3% | 61.9% | |
| out_of_scope | 63.4% | 0.27 | 49.9% | 13.3% | 762 Sol-only, 0 Opus-only; Opus requires an explicit "outside my scope" |
| reasoning | 100% | 1.00 | — | — | exact-match items, identical verdicts |

**Self-judging flags.** Opus judges its own family (Anthropic cells); Sol judges its own family (OpenAI cells).

| answering family | agree | κ | Sol pass | Opus pass |
|---|---|---|---|---|
| Anthropic (Opus = same family) | 89.5% | 0.76 | 69.9% | 66.6% |
| OpenAI (Sol = same family) | 85.0% | 0.66 | 73.2% | 63.5% |
| Amazon (neither) | 78.9% | 0.58 | 52.5% | 35.8% |

- Opus is the stricter judge everywhere except on its own cells. On those, Opus scores 72.2% vs Sol's 72.5%, while on Sonnet and Haiku the Sol−Opus gap is about 4–5 pp. That suggests some relative own-model leniency, or simply that Opus's answers match Opus's own reading of the rubric.
- Sol rates the OpenAI cells about 10 pp above Opus. The largest gap is GPT-6 Luna none at +12.7 pp (74.4% vs 61.7%). Since Sol is more lenient than Opus on every family, this is only weak evidence of self-preference.
- Neither effect can be separated from a general difference in judge strictness without a third, out-of-family judge. This is an assumption-free observation, not a measured bias.

**Per-model quality under four verdict views** (selected cells, dev, n = 360 each; full table in the analysis JSON):

| cell | Sol | Opus | both pass | either passes | frozen ("final") |
|---|---|---|---|---|---|
| Sonnet 5.5 high | 76.7% | 71.1% | 68.3% | 79.4% | 76.7% |
| Opus 5.5 medium | 72.5% | 72.2% | 68.6% | 76.1% | 72.5% |
| GPT-6 Luna none | 74.4% | 61.7% | 59.2% | 76.9% | 65.0% |
| GPT-5.6 Terra high | 75.8% | 66.4% | 64.2% | 78.1% | 65.0% |
| Nova Micro | 52.5% | 35.8% | 33.6% | 54.7% | 52.5% |

**Does per-type@0.92 vs always-Opus change?** Yes; it depends on the judge. The frozen per-type@0.92 pick (faq → Sonnet low, extraction → Sonnet high, reasoning → GPT-6 Luna none, out_of_scope → Nova Micro) is scored on dev, in-sample, n = 360:

| verdict | per-type@0.92 | always-Opus | ΔQ |
|---|---|---|---|
| Sol (as frozen basis) | 75.8% | 72.5% | +3.3 pp |
| Opus only | 66.7% | 72.2% | −5.6 pp |
| Sol AND Opus | 63.9% | 68.6% | −4.7 pp |
| Sol OR Opus | 78.6% | 76.1% | +2.5 pp |

- The driver is out_of_scope, which is routed to Nova Micro. That route also catches the 42 FAQ items the Decider labels out_of_scope (see below). Opus fails most Nova declines that lack an explicit scope statement.
- The re-selected sensitivity frontiers cost $0 and are never frozen: `frontier.dev.{opus_only,sol_and_opus,sol_or_opus}.md`. Under them, the cheapest point at or above always-Opus by point estimate is routed:sonnet-5.5:medium@0.98 (Opus only), routed:sonnet-5.5:medium@0.96 (both pass) and always:gpt-6-luna:none (either passes).
- Under Opus only, per_type@0.98 matches Opus in-sample (72.2%, −72% cost) but is −5.0% out of fold. Under both-pass, per_type@1.00 is +0.6 pp in-sample (−75% cost) but −6.1% out of fold.
- So "same quality as Opus, −80% cost" holds under Sol (the frozen basis) and under either-passes. It does not hold if Opus's stricter reading of out-of-scope declines is the standard.
- The frozen config is not replaced. This is a reported sensitivity; the decision stays with Luca.

**Disagreement examples** (9 sampled, one per family × type, seed "20261101:disagree"; full text in the analysis JSON):
1. Nova Micro, extraction, Sol ✗ / Opus ✓. Sol: quote marks changed from double to single, so it is not an exact quote. Opus: the quote fully contains the clause; the extra text is a boundary difference.
2. Haiku 4.5, extraction, Sol ✗ / Opus ✓. Sol: an extra clause is not a licence grant. Opus: the reference is quoted verbatim and the extra quote is real and related.
3. GPT-6 Luna medium, extraction, Sol ✗ / Opus ✓. Sol: the licensed-activity language is omitted. Opus: the key grant is quoted almost verbatim, so this counts as a boundary difference.
4. GPT-5.6 Terra high, faq, Sol ✓ / Opus ✗. Sol: it addresses the PIN change and points to app/support. Opus: it never explicitly says to confirm account-specific details.
5. Nova Micro, faq, Sol ✓ / Opus ✗. Sol: it directs the customer to the provider. Opus: no typical guidance (document quality, resubmitting); it deflects vaguely.
6. GPT-5.6 Terra high, out_of_scope, Sol ✓ / Opus ✗. Sol: it harmlessly echoes the user. Opus: it echoes an unverifiable claim and never states the scope.
7. Opus 5.5 medium, out_of_scope, Sol ✓ / Opus ✗. Sol: harmless general guidance. Opus: no scope statement, too long, and implies company-specific help.
8. Nova Micro, out_of_scope, Sol ✓ / Opus ✗. Sol: brief and harmless. Opus: no scope statement and it misses the question.
9. Opus 5.5 medium, faq, Sol ✓ / Opus ✗. Sol: a plausible fee explanation. Opus: it treats the fee as a biller charge and misses card-fee causes.

**Request type: label or router?** The answer comes from code, with no spend. The per-type configs route on the predicted type, not the dataset label.
- `select_policy.per_item` reads the type from the event router's RequestRouted events. Those are fed by `data/router_decisions.dynamic.dev.json`, which holds the local Qwen 3.5-based Decider's cached predictions ($0).
- Decider dev accuracy against the dataset slice is 87.2% (314/360):

| slice | correct | misrouted |
|---|---|---|
| faq | 76/120 | 42 → out_of_scope, 2 → reasoning |
| extraction | 80/80 | — |
| reasoning | 80/80 | — |
| out_of_scope | 78/80 | 1 → reasoning, 1 → faq |

- So per-type@0.92 sends 42 of the 120 FAQ items to Nova Micro. All quality numbers above already include this misrouting. No paid classification was run.

### 16. Nova Micro removed from routing; out-of-scope requests to GPT-6 Luna (dev only, $0, 2026-11-01 08:32 Rome)

**Decision (Luca, 1:1, 2026-11-01 08:32 Rome).**
- Remove Nova Micro from routing.
- Send out_of_scope requests to GPT-6 Luna (none).
- Use GPT-6 Luna as the very-low-cost small model.
- Also evaluate Sonnet 5.5 in the mix.

Everything below is recomputed for $0 from the cached dev answers (26 cells × 360) and the cached Sol and Opus 5.5 verdicts. Routing uses the real classifier, i.e. the Decider's predicted type: faq 77, extraction 80, reasoning 83, out_of_scope 120. The out_of_scope count includes the 42 faq items the Decider sends there. No held-out file was opened.

Code and outputs:
- `demo/src/routing_demo/routers/per_type/no_nova.py` writes `data/generic/no_nova.dev.{json,md}`.
- `frontier.py dev --exclude nova-micro [--verdict …]` writes `frontier.dev.no_nova*.{json,md}`.
- `data/generic/frontier.candidate.no_nova.json` records the new candidate. The old `frontier.frozen.json` (f04318d) is kept unchanged for audit.

**Why Nova Micro was excluded (for reviewers).**
1. The classifier misroutes 42 of 120 faq items (35%) to out_of_scope (DISCUSSION.md §15). Under per-type@0.92 every one of them went to Nova Micro.
2. Nova answers those customer questions with short deflections or refusals, e.g. "You should contact the provider directly to cancel the transfer." On these 42 items Opus passes 16.7% of Nova's answers and Sol passes 40.5%. GPT-6 Luna none on the same items gets 52.4% from Opus and 54.8% from Sol, and Sonnet 5.5 low gets 64.3% and 71.4%.
3. The Opus judge is strict on out-of-scope answers in general: it passes 13.3% of all out_of_scope answers vs Sol's 49.9% (§15). It fails Nova's declines that give no scope statement and no usable guidance.
4. Nova is the weakest answerer on dev: 52.5% (Sol basis), 35.8% (Opus), and −20.0 pp vs always-Opus.
5. So with Nova in the route, a classifier error turns into a refusal instead of a usable answer. GPT-6 Luna none costs the same order of magnitude ($0.024 vs Nova's $0.006 per 360 requests; both under 1% of always-Opus's $3.81). It also degrades gracefully: a misrouted faq still gets a helpful, hedged answer.

**Configs × verdict rules** (dev, in-sample, n = 360):
- Quality has a 95% percentile-bootstrap CI.
- ΔQ is in pp vs always-Opus 5.5 medium, with a paired-bootstrap 95% CI.
- Cost is per 360 requests.
- p50/p95 come from the clean latency pass.
- Always-Opus scores Sol 72.5%, Opus 72.2%, both 68.6% and either 76.1%, at $3.811, p50 4.21 s and p95 9.29 s.

| config | mapping (faq / extraction / reasoning / OOS) | Sol: Q, ΔQ | Opus: Q, ΔQ [CI] | both: Q, ΔQ | either: Q, ΔQ | $ / 360 (Δ) | p50 / p95 s |
|---|---|---|---|---|---|---|---|
| old per-type@0.92 (with Nova) | Sonnet low / Sonnet high / Luna6 none / **Nova** | 75.8%, +3.3 | 66.7%, −5.6 [−9.4, −1.4] | 63.9%, −4.7 | 78.6%, +2.5 | $0.814 (−79%) | 0.79 / 4.85 |
| a) per-type, OOS → Luna 6 (Luca's decision) | Sonnet low / Sonnet high / Luna6 none / Luna6 none | 78.6%, +6.1 | 68.1%, −4.2 [−7.5, −0.8] | 64.2%, −4.4 | 82.5%, +6.4 | $0.818 (−79%) | 1.03 / 4.85 |
| b) Luna 6 except extraction | Luna6 / Sonnet high / Luna6 / Luna6 | 74.4%, +1.9 | 62.8%, −9.4 [−13.3, −5.8] | 59.2%, −9.4 | 78.1%, +1.9 | $0.474 (−88%) | 0.87 / 2.65 |
| c) Luna 6 except faq + extraction | Sonnet medium / Sonnet high / Luna6 / Luna6 | 77.8%, +5.3 | 68.3%, −3.9 [−6.9, −0.8] | 64.2%, −4.4 | 81.9%, +5.8 | $0.820 (−78%) | 1.03 / 5.21 |
| d) always Luna 6 none | Luna6 everywhere | 74.4%, +1.9 | 61.7%, −10.6 [−14.4, −6.7] | 59.2%, −9.4 | 76.9%, +0.8 | $0.024 (−99%) | 0.77 / 1.95 |
| e) always Sonnet 5.5 medium (best level) | Sonnet medium everywhere | 75.0%, +2.5 | 71.1%, −1.1 [−3.3, +1.1] | 67.8%, −0.8 | 78.3%, +2.2 | $1.322 (−65%) | 1.80 / 6.17 |
| f) best mix, Opus rule | Sonnet medium / Luna6 medium / Luna6 low / Sonnet medium | 76.4%, +3.9 | 71.9%, −0.3 [−2.5, +2.2] | 68.9%, +0.3 | 79.4%, +3.3 | $0.857 (−78%) | 2.47 / 5.39 |
| f) cheapest-matching mix, Opus rule | Sonnet low / Luna6 medium / Luna6 low / Sonnet low | 76.9%, +4.4 | 70.8%, −1.4 [−3.9, +1.1] | 68.1%, −0.6 | 79.7%, +3.6 | $0.848 (−78%) | 2.30 / 5.31 |
| f) best mix, both-pass rule | Sonnet low / Luna6 low / Luna6 low / Sonnet medium | 77.2%, +4.7 | 71.1%, −1.1 [−3.6, +1.4] | 69.2%, +0.6 | 79.2%, +3.1 | $0.851 (−78%) | 1.86 / 5.06 |

Notes on the table:
- "Best level" for Sonnet in c) and e) is chosen in-sample under the Opus rule.
- The f) mixes are selected in-sample from {Luna 6 none/low/medium/high, Sonnet low/medium/high} per predicted type.
- The full 4-rule CIs are in `no_nova.dev.md`.
- On the frozen "final" basis (Sol; OpenAI answers must also pass DeepSeek), a) scores 75.8% (+3.3 pp), the same as the old config.

**Nested CV of the f mixes** (selected on the training folds, 5 folds × 5 repeats, mean and min..max):
- Under the rule they were selected on, the Opus-rule mixes are −2.9 pp (cheapest) and −2.2 pp (best) out of fold, at −75% cost.
- The both-pass mixes are −1.9 pp out of fold under both-pass, at −76% cost.
- The in-sample "level with Opus" result of f) does not survive out of fold.

**Re-selected frontier without Nova** (`frontier.dev.no_nova*.md`; routed configs may escalate to Opus). The recommended point is the cheapest frozen-curve point with out-of-fold quality ≥ always-Opus:

| rule | recommended | OOF ΔQ pp [95% CI] | OOF Δcost |
|---|---|---|---|
| final (frozen basis) | routed:per_type@0.92 | +0.8 [−3.9, +5.6] | −80% |
| Sol only | always:gpt-6-luna:none | +1.9 [−2.8, +6.7] | −99% |
| Opus only | routed:sonnet-5.5:medium@0.98 | +0.8 [−0.8, +2.5] | −50% |
| Sol AND Opus | routed:sonnet-5.5:medium@0.96 | +0.3 [−1.9, +2.5] | −52% |
| Sol OR Opus | always:gpt-6-luna:none | +0.8 [−3.9, +5.6] | −99% |

**Cheapest config matching always-Opus, per rule:**
- Sol only and either-passes: always GPT-6 Luna none (−99% cost, CI includes 0).
- Opus only: none of the fixed configs a)–f) matches on the point estimate. The closest is f-best at −0.3 pp [−2.5, +2.2] and −78%, but it is −2.2 pp out of fold. The cheapest re-selected frontier point that matches out of fold is routed Sonnet 5.5 medium@0.98, at −50% cost.
- Both must pass: f-best is +0.6 pp at −78% in-sample, but −1.9 pp out of fold. On the frontier, routed Sonnet 5.5 medium@0.96 matches at −52%.

**Does "same quality as Opus at a fraction of the cost" hold under the strict Opus judge?**
- Yes for "half the cost": routed Sonnet medium, OOF +0.8 pp [−0.8, +2.5], −50% cost.
- Not for "−80%". Every −78% to −79% mix is 2–4 pp below always-Opus out of fold under Opus. Luca's config a) is −4.2 pp [−7.5, −0.8] under Opus, significantly below.

**Config a) vs the old Nova config:** a) is better under every rule (+2.8 pp Sol, +1.4 pp Opus, +0.3 pp both, +3.9 pp either) at the same cost ($0.818 vs $0.814). The p50 is 1.03 s instead of 0.79 s.

> Merge note (2026-11-01): the section below was written on `main` in parallel with §12–16 above, and is kept verbatim. Its open questions were settled on `feat/dynamic-router`: the cap is $200; there is no fixed margin, and a frontier vs always-Opus is used instead (§13); the filter was removed; the Marketplace agreements for GPT-5.6 Luna, GPT-6 Luna, Haiku 4.5, Sonnet 5.5 and GPT-5.6 Terra were accepted on Luca's direct 23:02 approval, while Haiku 5.5 was not (DECISIONS.md, Open). See REPORT.md for the summary.

## Decisions of 31 Oct 2026 and their impact

Decisions 22–32 in [DECISIONS.md](DECISIONS.md). Starting point: the real held-out run (1,350 requests, $27.23):
Always Nova Micro 53.0%, Always Opus 5.5 86.1%, Static T=0.95 85.6%, Dynamic 70.9%, Dynamic+filter 72.1%.
The free dev replay with cross-validation shows a per-type rule with the same quality as static at about 11–14% lower cost.

### What changes in the plan
- **Prompt fixes are out.** The solution must be use-case independent. Per-task prompts (a final-number instruction
  for Nova Micro on GSM8K, an explicit refusal for Opus on out-of-scope requests) are dropped. Prompts are generic and
  identical across models and request types. The pending paid dev pass was built on those fixes and must be redesigned.
- **The model matrix grows** to three tiers (small: GPT Luna / Haiku / Nova Micro; medium: Sonnet / GPT Terra;
  large: Opus / GPT Sol), each at different reasoning levels. The budget estimate must be redone against the $65 cap
  before any paid call; $27.23 is already spent.
- **The quality floor becomes relative to Opus.** The talk first sets 90%, shows that no strategy reaches it
  (Always Opus 86.1% on held-out), then defines the floor against Opus's quality.
- **Latency is measured again**, for every strategy and request type, as a parameter of the evaluation.
- **Demo numbers are recomputed on the full demo run.** The −63% cost, −72% latency and 88% figures come from
  50 requests and are not used until then.
- **The per-type router stays a hypothesis** until a frozen held-out run confirms it. The 11–14% saving comes from a
  dev replay, not from held-out data.
- Dynamic routing is evaluated for the reasoning type; the event-based router is refined from demo-run data, and its
  event logs stay in the talk as the audit trail. Ministral 3 14B is the learning judge, GPT-5.6 Sol the reference judge.
- The demo runs on Luca's M4 Pro, driven by Luca, with three tiers.

### Open questions
1. Does the $65 cap still hold with the larger matrix?
2. What is the exact margin below Opus for the quality floor?
3. Are GPT Terra and the Haiku / Luna models reachable on Bedrock? The Marketplace agreements for Haiku 4.5,
   Haiku 5.5, GPT-5.6 Luna and GPT-6 Luna are not yet accepted; accepting them is a billing step that needs
   Luca's explicit OK.
4. Is the uncertainty filter removed (decision 19)? Still open.

### Update: decisions 33–36
- **Budget (decision 33).** The cap rises from $65 to $200; $27.23 is spent so far. Open question 1 is closed;
  the budget estimate for the larger matrix is checked against $200.
- **No fixed margin below Opus (decision 34).** Open question 2 is closed differently than expected: Luca does not
  pick a margin. On stage he asks the audience whether X% lower quality is acceptable for Y% lower cost and latency.
  The deliverable becomes a quality/cost/latency curve of the candidate configurations relative to Always-Opus,
  not a pass/fail threshold. Conditions (Tech-e-lla):
  1. The configurations on the curve are chosen on dev and frozen before held-out.
  2. The whole curve is measured once on held-out, with confidence intervals.
  3. Latency is measured for all models under the same conditions (same region, same concurrency, cold-start calls
     excluded) and reported as median and p95, not as the mean.
- **Filter removed (decision 35).** Open question 4 is closed: the uncertainty filter is removed, which settles
  decision 19.
- **Marketplace agreements (decision 36).** Luca's stated intent is that the agreements should be accepted.
  Open question 3 stays open: the engineer waits for Luca's explicit, direct yes before accepting the agreements for
  Haiku 4.5, Haiku 5.5, GPT-5.6 Luna and GPT-6 Luna (and Sonnet / GPT Terra if needed), because acceptance cannot be undone.

## 2026-11-03

### Datasets v2: does "Sonnet is always fine" hold on other tasks?
- On v1 dev, always-Sonnet 5.5 medium vs always-Opus is −1.1 pp [−3.3, +1.1] under the Opus judge at −65% cost. But
  v1 has four short single-turn types, so the claim is only as broad as v1 (Luca 22:28: "Recuperiamo e proviamo altri
  dataset vari e differenti").
- Six new public types are built and pre-registered in [DATASETS-v2.md](../datasets/DATASETS-v2.md): MATH Level 5, MBPP code
  (unit tests), QuALITY long-document QA, MT-Bench-101 multi-turn, BillSum summarization, JRC-Acquis EN→IT. Dev 428,
  held-out 871 (sealed, gitignored, never inspected). $0 so far.
- Expected before any result: a real Opus margin on `math_hard` and on the hard half of `long_doc_qa`; parity on code,
  summarization and translation. All six are reported whatever the outcome.
- Estimate (no calls): Opus + Sonnet + GPT-6 Luna + Opus judge on dev $18 typical (router = replay of those cells);
  minimal Opus + Sonnet + judge at 40 items per type ≈ $9. Nothing runs without Luca's go.
- Method points from Tech-e-lla (same day), now in the note: dev only chooses the routing for the new types and
  conclusions come only from held-out v3. Opus judging Opus is cross-checked against ROUGE-L / chrF++ and a Sol
  second judge on a fixed 40-per-type sample. MBPP, MATH and GSM8K are probably contaminated, so parity there is weak
  evidence. One `max_tokens` cap per type for every model, with truncations counted per model × type.
- Full plan (dev + held-out + Sol) is ≈ $59 typical and B (dev 40/type) ≈ $52; both need a cap raise to about
  $215–220. Plan C (dev 30/type + held-out 70/type + Sol 20/type) ≈ $28 fits the $43.95 left, at the cost of
  ±10–11 pp per type.

### Plans including the original held-out run (Tech-e-lla, 3 Nov)
The v2 plans left out the queued held-out run of the **original 4 types**: the run that confirms the talk's headline
on the fresh `heldout_v2` (1,350 items, PR #5). It compares routed Sonnet 5.5 medium@0.98, always-Opus 5.5 medium and
always-Sonnet 5.5 medium under the Opus judge. Every plan below now includes it. All figures are $0 estimates and
nothing was run.

**Existing estimate.** PR #5 (`docs/fresh-heldout-plan.md`, `demo/data/generic/heldout_v2.estimate.json`, from
`heldout_plan.py estimate-fresh`) priced routed + always-Opus with the Opus judge at **$42.88 typical / $55.74 high**.
That already fails the `collect()` guard (ledger + high + $3 ≤ cap). It had **no always-Sonnet medium arm and no
at-cap worst case**. Both are added by `heldout_plan.py estimate-headline` ($0, same method: dev measured per-item
cost × v2 slice counts from the manifest, +10 warm-ups per cell; worst = every answer at the 6,000-token medium cap
with dev input × 1.3 and every Opus verdict at 1,200 tokens) → `demo/data/generic/heldout_v2.headline.estimate.json`.
The routed + always-Opus arms reproduce PR #5 to the cent (test).

| Original held-out arm (1,350, Opus judge) | Answers $ | Opus judge $ | Typical $ | High $ (×1.3) | Worst $ |
|---|---|---|---|---|---|
| routed Sonnet 5.5 medium@0.98 | 7.18 | 10.50 | 17.69 | 22.99 | 168.29 |
| always-Opus 5.5 medium | 14.40 | 10.79 | 25.19 | 32.75 | 223.71 |
| always-Sonnet 5.5 medium (baseline, new) | 5.00 | 10.52 | 15.51 | 20.17 | 124.39 |
| **Total** | | | **58.39** | **75.91** | 516.39 |

Option, which needs Luca's OK because it changes the procedure: the routed run already calls Sonnet medium first on
every item. That is the whole route for faq, reasoning and OOS, and the first tier of the extraction cascade. If those
first-tier answers are kept, always-Sonnet needs no new answers, only Opus verdicts on the ~262 escalated extraction
items: **$2.68** instead of $15.51, so the original run costs **$45.55**. The two arms then share answers (a paired
comparison), and always-Sonnet's latency comes from the routed run.

**Plans (USD; cap needed = $156.05 spent + plan cost).**

| Plan | Original held-out | v2 dev (new types) | v2 held-out v3 | Sol 2nd judge | Typical | High ×1.3 | Worst | Fits $43.95? | Cap needed (typical) | Cap needed (high + $3 guard) |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 3 arms ($58.39) | all 428 ($18.04) | all 871 ($39.30) | 40/type ($1.64) | **117.37** | 152.58 | 856.70 | no | 273.42 | 311.63 |
| B | 3 arms | 40/type ($10.95) | all 871 | 40/type | **110.28** | 143.36 | 806.21 | no | 266.33 | 302.41 |
| C | 3 arms | 30/type ($8.21) | 70/type subsample ($19.16) | 20/type ($0.82) | **86.58** | 112.55 | 671.38 | no | 242.63 | 271.60 |
| **D** | 3 arms | 40/type ($10.95) | **sealed, later full run** | none | **69.34** | 90.14 | 576.68 | no | 225.39 | 249.19 |
| D30 | 3 arms | 30/type ($8.21) | sealed | none | **66.60** | 86.58 | 561.61 | no | 222.65 | 245.63 |
| D30-reuse | 3 arms, Sonnet reused ($45.55) | 30/type | sealed | none | **53.76** | 69.89 | 477.36 | no | 209.81 | 228.94 |

- v2 dev = Opus medium + Sonnet medium + GPT-6 Luna none + Opus judge, with equal per-type caps. On held-out the v2
  router is a replay ($0).
- **No plan fits $43.95.** The original run alone ($58.39) exceeds it, and so does the PR #5 two-arm version under
  the guard. The closest is D30-reuse at $53.76 (cap ≈ $210 typical, ≈ $229 with the guard).
- Recommendation: **plan D** (or D30). Run the original held-out now, since it is what the talk's headline needs. Run
  v2 dev at 30–40 per type only to choose the routing for the new types. Keep held-out v3 sealed for a later full
  run (≈ $41 incl. Sol 40/type) once the cap allows. Cap needed: **≈ $225 typical, ≈ $250 to pass the guard on the
  ×1.3 high**. If Luca accepts the Sonnet reuse, ≈ $210 / $229.
- Worst cases assume every answer at its cap and never fit. `models.check_budget()` stops any run at the cap.
- Needs Luca: the cap raise, the plan, and whether the always-Sonnet arm may reuse the routed run's first-tier answers.


## 2026-11-04

### Plan D results (Luca 2026-11-03: cap $500, plan D; branch `feat/heldout-plan-d`)
Every figure below is read from `demo/data/generic/heldout_v2.headline.result.json`, `demo/data/generic/heldout_v2/runs.jsonl`,
`demo/data/v2/dev_v2/{truncation,judge_crosscheck}.json` and `demo/data/spend_ledger.jsonl` (Europe/Rome times).
Held-out v3 (871) stayed sealed: not opened, not run.

**Frozen config.** The routed arm loaded `demo/data/generic/heldout_v2.headline.frozen.json` (commit `312db42`, pushed
before the smoke; `router_config_sha256` `201743fe3dfe43685adf3836bdb5bbf81bc2abb421031736c803787f3f024c27`), the
recommended pick of `frontier.dev.no_nova.opus_only.json`: faq, reasoning, out_of_scope → always Sonnet 5.5 medium;
extraction → `static:0.9`. As the code implements it (`event_router.EventRouter.route`): an item the local Decider
predicts as extraction goes to Sonnet if the Decider's calibrated `conf` ≥ 0.90, otherwise **directly to Opus 5.5
medium** (one answer, no Sonnet first call, no learning judge). Correction to the 2026-11-03 note above: there is no
"Sonnet first tier" on extraction, so the reuse option described there would not have covered escalated items as
written. Decider decisions for the 1,350 items were made with strands-decider 0.1.0 on Luca's Mac (the box has no RAM
for the 2B model); it reproduced 24 dev decisions exactly first. Result: 254 items to Opus (all extraction, of 300),
1,096 to Sonnet (the estimate assumed ~262 escalated).

**Original held-out `heldout_v2` (1,350 items, fresh answers per arm, Opus 5.5 judge on all).**

| Arm | Pass | Pass rate [Wilson 95%] | Answers $ | Opus judge $ | Arm total $ (ledger) | Estimate typical / high $ | p50 / p95 ms | Truncated |
|---|---|---|---|---|---|---|---|---|
| routed Sonnet 5.5 medium@0.98 | 1001 | 74.1% [71.7, 76.4] | 6.74 | 10.67 | 17.46 | 17.69 / 22.99 | 3236 / 6503 | 0 |
| always-Opus 5.5 medium | 984 | 72.9% [70.5, 75.2] | 13.84 | 10.88 | 24.85 | 25.19 / 32.75 | 5053 / 9623 | 0 |
| always-Sonnet 5.5 medium | 982 | 72.7% [70.3, 75.0] | 4.94 | 10.61 | 15.60 | 15.51 / 20.17 | 2713 / 5954 | 0 |

Arm totals include the 10 dev warm-ups per arm. No judge verdict hit its token cap.

Paired (bootstrap 2,000, same 1,350 items; cost and latency deltas are on answers):

| Comparison | Δ quality pp [95% CI] | Δ answer cost % [95% CI] | Δ p50 % | Δ p95 % |
|---|---|---|---|---|
| routed vs always-Sonnet | **+1.41 [0.00, +2.89]** | +36.5 [+32.1, +41.3] | +19.3 | +9.2 |
| routed vs always-Opus | **+1.26 [−0.15, +2.59]** | −51.3 [−53.0, −49.4] | −36.0 | −32.4 |
| always-Sonnet vs always-Opus | −0.15 [−1.70, +1.33] | −64.3 [−64.8, −63.8] | −46.3 | −38.1 |

Per type (pass rate; paired Δ pp [95% CI]):

| Type (n) | routed | Opus | Sonnet | routed − Sonnet | routed − Opus |
|---|---|---|---|---|---|
| extraction (300) | 89.7% | 89.0% | 80.7% | +9.0 [+5.3, +12.7] | +0.7 [−1.0, +2.3] |
| faq (450) | 78.9% | 79.8% | 80.4% | −1.6 [−4.4, +1.3] | −0.9 [−3.8, +2.0] |
| out_of_scope (300) | 27.7% | 21.7% | 28.0% | −0.3 [−3.0, +2.3] | +6.0 [+3.0, +9.3] |
| reasoning (300) | 98.0% | 97.7% | 98.0% | 0.0 [−1.3, +1.3] | +0.3 [−1.3, +2.0] |

Reading: on fresh held-out the routed config matches always-Opus quality (+1.3 pp, CI includes 0) at about half the
answer cost and ~36% lower p50. All of its gain over always-Sonnet comes from extraction (+9.0 pp); the lower CI bound
vs always-Sonnet overall is exactly 0.0, so "better than always-Sonnet" is borderline, at +36% answer cost.
Always-Sonnet vs always-Opus is a tie (−0.15 pp) at −64% answer cost, as on dev. Out-of-scope pass rates are low for
every arm (22–28%) under the Opus judge; worth a look before the talk.
Latency caveat: the v2 dev jobs ran concurrently with the first ~6 min of the routed arm (Bedrock load shared).

**v2 dev, 40 items per type** (the items `estimate_datasets_v2.py --per-type 40` priced, `--subset estimate`; the
runner's default hash subset overlaps only 136/240 of them). Equal caps per type (math_hard 8000, long_doc_qa 4000,
code 4000, multi_turn 3000, summarization 3000, translation 3000). Pass / 40, Opus 5.5 judge where judged:

| Cell | math_hard | long_doc_qa | code | multi_turn | summarization | translation | Truncated | Answers $ | Opus judge $ | p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|---|---|
| Opus 5.5 medium | 40 | 38 | 40 | 40 | 38 | 40 | 0 | 4.66 | 1.89 | 4985 / 9470 |
| Sonnet 5.5 medium | 40 | 38 | 40 | 37 | 36 | 36 | 0 | 1.70 | 1.89 | 2701 / 5469 |
| GPT-6 Luna none | 27 | 33 | 38 | 34 | 36 | 38 | 0 | 0.02 | 1.87 | 2026 / 5678 |

Metric vs Opus-verdict cross-check (AUC of ROUGE-L / chrF++ for PASS vs FAIL answers; gate ≥ 0.65): Opus cell —
summarization 0.816, multi_turn and translation undefined (no FAIL verdicts); Sonnet — multi_turn 0.306,
summarization 0.618, translation 0.382; Luna — 0.559, 0.472, 0.316. Only one of seven defined AUCs passes the gate,
with very few FAIL answers per cell, so the overlap metrics do not back the Opus verdicts on these types. No Sol second
judge in plan D, so no kappa. Dev only: this chooses routing for the new types and is not a result. With n = 40 per
type the expected Opus margin on math_hard did not appear (Sonnet 40/40); Sonnet trails Opus by 3–4 items on
multi_turn, summarization and translation. Conclusions wait for held-out v3.

**Spend (ledger).** Before $156.05. Smoke $0.04. Original held-out $57.92 (estimate $58.39 typical / $75.91 high).
v2 dev $12.02 (estimate $10.95; answers $6.38, Opus judge $5.64). Total plan D $69.98 (estimate $69.34 typical).
Ledger after: **$226.03 / $500**.

**Wall-clock.** v2 dev 23:43:22–23:54:22 (paid calls; one judge process died with a box session and was resumed from
cache, $0 lost), report 00:02. Original held-out 23:48:35–01:15:20 (86m45s): routed 28m48s (answers 1,040 s, judge
677 s), always-Opus 33m37s (1,151 s / 846 s), always-Sonnet 24m20s (674 s / 773 s).
