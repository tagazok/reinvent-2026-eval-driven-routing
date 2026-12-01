# Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

AWS re:Invent 2026 · Chalk talk · 60 min · 2 speakers · Level 300–400
v2 — revised after an independent review by gpt-5.6-sol (review of v1 at `outline-v1.md`).

> All numbers are ILLUSTRATIVE. Replace them with your real workload data before the talk.
> Every place you must plug in real data is marked **[YOUR DATA]**.

---

## 0. The promise, stated precisely (say this in minute 1)

"Without losing accuracy" means: **every traffic class stays above an accuracy floor that a human agreed on in advance, and we prove it statistically.** It does NOT mean "identical to sending everything to the frontier model". In our example, average accuracy goes down about 3 points and every class still clears its floor. If those 3 points scare you, your floor is wrong. Raise it.

The talk is built on three questions:

1. **What does "acceptable" mean?** (KPI, judge, floor)
2. **What evidence proves a cheaper path is acceptable?** (benchmark, confidence bound, end-to-end policy eval)
3. **How does production stay inside that boundary?** (runtime, monitoring, rollback)

Tagline (repeat it 3 times): **"A router is an if-statement. Knowing which branch is safe is an eval problem."**

---

## 1. Roles

| | Speaker A, "the decision-maker" | Speaker B, "the builder" |
|---|---|---|
| Owns | Business framing, the promise, the floor, policy trade-offs, governance, close | Data, judge, statistics, benchmark, runtime architecture, AWS services |
| Board | Blue marker (human decisions) | Black / green / red markers |

**Room runner** = whoever is not at the board. Repeats every audience question into the mic (the session is recorded and the room is loud), writes deferred questions on the parking lot, keeps time (5 fingers = 5 min left in the segment; touching an ear = wrap up), and asks the planned audience questions.

Handoff lines (script them so you never talk over each other):
- A → B: "…so how do we actually get that evidence?"
- B → A: "…and here the machine stops and a human decides."
- B → A (architecture → operations): "…so it works on day one. What about day 90?"

---

## 2. Timeline (60 min)

Interaction happens INSIDE each segment, not only at the end. Each segment has one planned question to the room.

| Time | Segment | Lead | Room interaction | If running late |
|---|---|---|---|---|
| 0:00–0:04 | Hook, polls, the precise promise | A | 3 show-of-hands polls | Never cut |
| 0:04–0:08 | Problem: one model for all traffic | A | "What makes a request *hard*?" + guess the % that needs the big model | Cut to 3 min |
| 0:08–0:14 | Step 1: Harvest governed eval slices | B | "Name a slice we're missing" | Cut to 4 min |
| 0:14–0:22 | Step 2: KPI + LLM-as-judge + judge validation | B | "Would you use the same model as candidate and judge?" | Cut to 6 min |
| 0:22–0:31 | Step 3: The floor + uncertainty (THE core) | A, then B | Room picks a floor; "Does 93% on 200 samples clear 90%?" | **Never cut** |
| 0:31–0:39 | Step 4–5: Benchmark matrix, policy, cost math, end-to-end eval | B + A | Room calls out which model wins each row | Cut to 6 min |
| 0:39–0:46 | Runtime choice: classify-first vs cascade, router options | B | "Your p95 budget is 1 s — which one?" | Cut to 5 min |
| 0:46–0:52 | AWS reference architecture + managed-router comparison | B | "Where would this break in your account?" | Cut to 4 min |
| 0:52–0:57 | Day 90: monitoring, drift, governance, canary, rollback | A | "Name a production failure mode" | Cut to 3 min |
| 0:57–1:00 | Recap, QR to the reference repo, last questions | A | — | Never cut |

Scripted content ≈ 40 min; the remaining ≈ 20 min is distributed audience time. If questions eat time, cut in this order: Problem → Harvest → Day 90 → Architecture. Never cut the floor segment or the close.

---

## 3. Segment scripts

### 0:00–0:04 Hook (A)

- No slides. One sentence of introduction each.
- Polls (show of hands):
  1. "Who runs LLMs in production?"
  2. "Who sends all traffic to one model?"
  3. "Who knows the accuracy of their *cheapest viable* model on *their own* traffic?" → almost no hands. That's the hook.
- State the promise precisely (section 0). Then: "By the end, this board will be a system you can build next week. In our illustrative workload it cuts model cost by about 79%." **[YOUR DATA: replace with your real, sourced result — workload, baseline model, period — or keep it explicitly illustrative]**
- Rules: "This is a chalk talk. Interrupt us. Long questions go to the parking lot."

### 0:04–0:08 Problem (A)

- B draws a tall red bar: "Frontier model → 100% of traffic. $$$."
- Teams pick the biggest model "to be safe". That safety is never measured, so it's neither safe nor cheap — it's unknown.
- Question: "What makes a request hard?" (expected: reasoning depth, ambiguity, long context, regulated content). Then "What % of your traffic really needs the biggest model?" Write the room's guess next to the bar. You'll come back to it.

### 0:08–0:14 Step 1 — Harvest governed eval slices (B)

- Real production traffic, not synthetic prompts. Sample, deduplicate, stratify by **slice** (task type / intent / risk level). The policy is decided per slice, so every slice needs enough examples (sizing comes in Step 3).
- Split now: a **policy-selection set** and an **untouched final test set**. You'll pick models on the first and prove the result on the second (otherwise you overfit by picking the best of many combinations).
- **Governance is part of the design, not an afterthought:** consent/terms for using production prompts in evals, retention, access control, scrubbing PII *before* long-term storage, and verifying the scrubbing worked.
- AWS: Bedrock **model invocation logging** to S3 and/or CloudWatch Logs (off by default, configured per account and Region; it logs all supported runtime calls, so you still curate). Athena/Glue to sample and stratify. Amazon Comprehend *detects* PII and Bedrock Guardrails can *mask* configured sensitive info — neither is a turnkey anonymization pipeline, so verify.
- How to get slices if you have none: product intents, clustering of embeddings, or an LLM labeling pass reviewed by humans.
- Cold start (no traffic yet) — one sentence only: "Bootstrap with synthetic data, replace it with harvested data as soon as you have traffic." Details in the repo.
- Question: "Name a slice we're missing." (good answers: adversarial / prompt-injection attempts, long-context, non-English)

### 0:14–0:22 Step 2 — KPI and LLM-as-judge (B)

- Define a KPI per slice that the business recognizes: pass/fail against a rubric, match to a reference answer, extraction field accuracy. Prefer **binary pass/fail** — it's easier to validate and to put a confidence bound on than an averaged 1–10 score.
- Judge = a strong model + a written rubric. AWS: **Bedrock Evaluations, model-as-a-judge** (built-in and custom metrics, with explanations). The service runs the judge; it does not prove the judge is right for *your* workload.
- **Validate the judge against humans** (draw the inset):
  - Blind, rubric-trained human labels with adjudication on disagreements, per slice, on a held-out judge-validation set not used to tune the rubric.
  - The metric that matters most: the judge's **false-pass rate near the floor** (judge says pass, humans say fail). That's the error that silently lets a cheap model through.
  - Report agreement with Cohen's κ (or similar), not raw % agreement.
- Known judge biases: verbosity, position, self-preference. Mitigations: randomize answer order, use a judge from a different model family than the candidates, strict rubric.
- **Version everything** — dataset, rubric, judge model + prompt + temperature, reference answers. Re-validate the judge when any of them changes.
- Question: "Would you use the same model as candidate and judge?" (no — self-preference)

### 0:22–0:31 Step 3 — The floor and the uncertainty (A, then B) — THE CORE

**A (blue marker):**
- "Everything else on this board is automation. This box is a person." The floor is a **product and risk decision**, not a hyperparameter. Owned by the product owner / risk owner, signed off like an SLA.
- Floors can differ per slice: FAQ ≥ 90%, regulated answers ≥ 98% — or **pinned** to the strongest model with human review, no routing at all.
- Non-negotiable: the optimizer never trades accuracy below the floor for cost.
- Interaction: "You run a customer-support bot. What floor do you set for FAQ?" Take 2–3 answers. Write **≥ 90%** in blue.

**B (handoff: "here the machine stops and a human decides… but how do we know a model is above it?"):**
- "Our Small model scored 93% on 200 FAQ examples. Floor is 90. Does it pass?" Let the room vote. Most say yes.
- "No. With 200 examples, 93% has a margin of error of about ±3.5 points. The 95% one-sided lower bound is **89.4%** — below the floor. We can't prove it's safe yet."
- **The rule: route to the cheapest model whose *lower confidence bound* clears the floor, measured on held-out data.** Not the raw score.
- Sizing intuition (write on board):

| Observed pass rate | Lower bound @ n=200 | @ n=300 | @ n=500 |
|---|---|---|---|
| 93% | 89.4 | 90.2 | 90.9 |
| 94% | 90.6 | 91.3 | 92.0 |
| 96% | 93.0 | 93.7 | 94.3 |

  (One-sided 95% Wilson lower bound.) The closer a model sits to the floor, the more examples you need to prove it's above it.
- **Punchline: more eval data literally buys you savings** — you'll see it on the cost math in a minute.
- For correlated data (same user / same conversation / same document), use a clustered bootstrap. Detail in the repo.

### 0:31–0:39 Steps 4–5 — Benchmark, policy, cost (B + A)

- A candidate is not a model. It's **model + prompt + decoding settings**. A prompt tuned for the Large model often underperforms on Small; give each model its own tuned prompt or the benchmark is unfair.
- Benchmark each candidate on the policy-selection set, scored by the validated judge. Record pass rate, latency (p95), and tokens in/out. Run it several times and report variance.
- AWS: Step Functions orchestration; Bedrock **batch inference** for cheap bulk runs (asynchronous via S3; no tool calling, structured output or multi-turn, and no prompt caching in batch) — use on-demand calls for candidates that need those.

B fills the matrix (pass rate %, illustrative):

| Slice (share of traffic) | Large | Medium | Small |
|---|---|---|---|
| FAQ (60%) | 97 | 96 | 93 |
| Extraction (25%) | 96 | 94 | 85 |
| Reasoning (15%) | 95 | 86 | 70 |
| Relative cost / request | 1.0 | 0.2 | 0.02 |

**Round 1 — n = 200 per slice (A circles, the room calls out):**
- FAQ: Small 93 → lower bound 89.4 ✗ · Medium 96 → 93.0 ✓ → **Medium**
- Extraction: Medium 94 → 90.6 ✓ → **Medium**
- Reasoning: Medium 86 ✗ · Large 95 → 91.8 ✓ → **Large**
- Cost: `0.6×0.2 + 0.25×0.2 + 0.15×1.0 = 0.32` → **−68%**

**Round 2 — harvest more FAQ data, n = 500:**
- FAQ Small 93 → lower bound 90.9 ✓ → **Small**
- Cost: `0.6×0.02 + 0.25×0.2 + 0.15×1.0 = 0.212` → **−79%**
- "300 more labeled FAQ examples were worth 11 points of cost reduction." Point back at the room's guess from the Problem segment.

**Honest moment (A):** Blended pass rate goes from 96.5% (all Large) to 93.6% (routed). Every slice is above its floor; the average is not identical. "That is the contract you signed with the floor."

**Two corrections the room must hear (B):**
1. **The table assumes we know each request's slice.** In production a router guesses it and makes mistakes. So the policy is approved only after running the **complete runtime path** (router + confidence threshold + fallback + prompts + retries + models) end-to-end on the **untouched final test set**.
2. **"Relative cost per request" is a simplification.** The real metric is **$ per acceptable response**: real token counts in/out, retries, router cost, fallbacks, and cascade double-spend. Also report **coverage** (% of traffic actually routed cheaper) — a router that sends everything to Large is "safe" and useless.
- Savings depend on the traffic mix. Show the sensitivity: if FAQ is 30% instead of 60%, savings drop. **[YOUR DATA: show your real mix]**

### 0:39–0:46 Runtime choice — classify-first vs cascade (B)

Draw both as alternative branches:

| | Classify-first (route) | Cascade (try cheap, escalate) |
|---|---|---|
| How | Router predicts slice → policy picks model | Small answers; a verifier/judge/confidence check; escalate on fail |
| Latency | One model call + small router overhead | Escalated requests pay 2+ calls (p95 suffers) |
| Cost | Router cost on every request | Double spend on escalated requests |
| Needs | A router you've evaluated | A verifier you trust, in real time |
| Fits | Clear slices, tight latency | Fuzzy slices, cheap verification (e.g. schema / extraction checks) |

- Many systems combine them: classify first, cascade only within low-confidence slices.
- **Router options**, all evaluated with the same method as everything else (the router gets its own accuracy target):
  - Embeddings + a lightweight classifier
  - A small LLM prompted to classify
  - A purpose-built **decision model**, e.g. **Strands Decider 2B** (open, ~1.9B params, released by Strands Labs on Oct 1, 2026; built for bounded choices among predefined options, returns a confidence score, can run locally). It's an option to benchmark, not a recommendation: its confidence must be re-calibrated on your slices, and self-hosting has real hardware/latency/ops cost. Not verified as a managed Bedrock model — present it as self-hosted (SageMaker / ECS / EKS). **[VERIFY before the talk]**
- **Abstain → fallback to Large** when the router's confidence is low. Report the fallback rate.
- **Adversarial routing:** users or prompt injection can try to trick the router into the cheap path (or into a high-risk answer on a weak model). Pin high-risk slices, put Guardrails on every path regardless of model, and include adversarial examples in the eval set.
- Agents / multi-turn (one minute): decide per request vs per conversation; tool-calling reliability differs by model and must be a slice; agent loops multiply calls, so routing saves more. Details in Q&A / repo.
- Question: "Your p95 budget is 1 second. Classify or cascade?"

### 0:46–0:52 AWS reference architecture (B)

Conceptual boxes first, small AWS labels underneath afterwards.

- **Runtime:** Request → API Gateway / app → **Router** (self-hosted decision model or classifier) → **Policy lookup** (AWS AppConfig, versioned; or DynamoDB) → **Amazon Bedrock** (Small / Medium / Large) → Guardrails → Response.
- **Abstain / throttle fallback** → Large (and cross-Region inference profiles for throughput — mind data-residency rules for geographic vs global profiles).
- **Offline evidence loop:** invocation logs → S3 → Athena/Glue sampling → human labels (e.g. SageMaker Ground Truth) → Bedrock Evaluations (judge) → benchmark (Step Functions + batch inference) → policy generator → reviewed AppConfig deployment.
- **Complementary cost levers**, evaluated in the same "$ per acceptable response" frame (one sentence each, not a tour): prompt caching (long repeated prefixes; support varies by model), batch inference (non-interactive work), Bedrock Model Distillation (a custom student for a slice — it becomes just another candidate in the matrix), prompt compression.
- **"Why not Bedrock Intelligent Prompt Routing?"** Use it when it fits: it routes within a model family, and you configure a response-quality-difference criterion and a fallback model. Build your own when you need a business KPI you define, a statistically proven per-slice floor, candidates across families (and distilled models), pinned risk slices, and an auditable policy. They can coexist: an Intelligent Prompt Router can be one candidate in your matrix.
- **Router overhead:** don't claim it's free. Measure it and include it in cost and p95 latency.
- Question: "Where would this break in your account?" (quotas, data residency, logging off, no labelers)

### 0:52–0:57 Day 90 — keeping production inside the boundary (A)

Replace the "arrow back to Harvest" with a full loop: **Observe → detect drift → shadow benchmark → reviewed rollout / rollback.**
- **Online evaluation:** sample live traffic per route, judge it, emit custom CloudWatch metrics (judged pass rate per slice, fallback rate, coverage, p95, $ per acceptable response). Alarm *before* a slice nears its floor. (This is a pattern you build — Bedrock Evaluations doesn't alarm on production for you.)
- **Drift:** traffic mix changes, new kinds of requests, a new model version ships, the judge model changes. Re-benchmark on a schedule and on every such event.
- **Rollout:** a new policy goes out via AppConfig deployment strategies (canary / gradual) with automatic rollback on alarm. Shadow-run new candidates on live traffic before they enter the policy.
- **Audit trail:** dataset v · rubric v · judge v · candidate (model+prompt) v · policy v. Any routing decision can be traced to the evidence that approved it. Policy changes get human review — the floor owner signs.
- Question: "Name a production failure mode." (e.g. a new product launch adds unseen requests; a model deprecation)

### 0:57–1:00 Close (A)

- Recap the three questions, circle the **floor** and the **lower bound** on the board.
- "Measure first. Let a human set the floor. Prove each cheap route clears it — then let the data pick the model."
- Concrete first step: "Next week: turn on invocation logging, sample 500 requests from your biggest slice, label 200 with humans, validate one judge."
- QR code → reference repo / blog with the full pipeline, sizing calculator and runbook. **[YOUR DATA: required — the abstract promises an implementable reference architecture]**

---

## 4. Whiteboard build guide

### Layout — three big objects + a scorecard

```
┌───────────────────────┬────────────────────────┬──────────────────────────┐
│ LEFT: EVIDENCE LOOP   │ CENTER: DECISION TABLE │ RIGHT: RUNTIME           │
│ Traffic               │  [pre-drawn 3×3 grid]  │ Request                  │
│  → governed slices    │   L    M    S          │  → Router ──┬→ Small     │
│  → rubric + judge ⚖   │ FAQ                    │   (classify)├→ Medium    │
│     (judge vs human)  │ Extr                   │             └→ Large     │
│  → benchmark          │ Reas                   │  abstain/fallback → Large│
│  → policy             │ cost                   │  [cascade branch, dotted]│
│  [ FLOOR ] (blue)     │  LCB ≥ FLOOR           │  → Guardrails → Response │
│  versions: d·r·j·m·p  │  cost math, Round 1/2  │  Observe→drift→shadow→   │
│                       │                        │     reviewed rollout     │
├───────────────────────┴────────────────────────┴──────────────────────────┤
│ SCORECARD:  quality LCB │ coverage │ $/acceptable response │ p95 │ fallback │
└────────────────────────────────────────────────────────────────────────────┘
PARKING LOT → separate flip chart or the board's edge panel
```

**Pre-draw before the talk:** the three zone frames, the empty 3×3 grid with row/column labels, the empty runtime boxes, the scorecard headers, the title. Live drawing should reveal **decisions**, not burn minutes on rectangles.

### Colors

| Color | Meaning |
|---|---|
| Black | Structure |
| Green | Quality scores |
| Red | Cost |
| **Blue** | Human decisions: the floor, pinned slices, approved policy changes |

Bring two full sets plus spares; test them before going on stage.

### Stroke sequence

| # | Time | Who | Draw | Where | Say |
|---|---|---|---|---|---|
| 1 | 0:04 | B | Tall red bar "100% → Frontier $$$" | Left, top corner | "This is most of you today." |
| 2 | 0:07 | B | Room's guess "?% needs it" | Next to bar | Keep it — used at stroke 14 |
| 3 | 0:08 | B | Arrows: Traffic → slices → judge → benchmark → policy | Left | "Five steps. Only one is routing." |
| 4 | 0:10 | B | Under "slices": FAQ / Extract / Reason + "selection set │ final test set" | Left | "Split now, prove later." |
| 5 | 0:12 | B | Lock icon + "PII scrub, retention" on slices | Left | Governance is in the design |
| 6 | 0:15 | B | ⚖ judge + inset "judge vs human → false-pass rate" | Left | "Never trust an unvalidated judge." |
| 7 | 0:22 | A | **Blue** box "FLOOR ≥ 90%" + stick figure | Left, bottom | "The only box a human owns." |
| 8 | 0:24 | A | **Blue** "Reg. → pinned Large" | Next to floor | Not everything gets routed |
| 9 | 0:26 | B | "93% / n=200 → LCB 89.4 ✗" | Center, top | Let the room vote first |
| 10 | 0:28 | B | Big line "**LCB ≥ FLOOR**" | Center | The rule of the talk |
| 11 | 0:31 | B | Fill grid: green scores, red cost row | Center grid | Row by row; slowly |
| 12 | 0:34 | A | Circles, Round 1 (FAQ→M, Extr→M, Reas→L) + "0.32 → −68%" | Center | Room calls each row |
| 13 | 0:36 | B | "FAQ n=500 → LCB 90.9 ✓" move FAQ circle to S + "0.212 → −79%" | Center | "More eval data = more savings." |
| 14 | 0:37 | A | Arrow from the cost result back to the room's guess (stroke 2) | Left↔Center | "You guessed X%." |
| 15 | 0:38 | B | Under the grid: "oracle slice ≠ predicted slice → eval END-TO-END" | Center, bottom | The most important caveat |
| 16 | 0:40 | B | Runtime: Request → Router → S/M/L, "abstain → Large" | Right | — |
| 17 | 0:42 | B | Dotted cascade branch "Small → verify → escalate" | Right | Two options, not both |
| 18 | 0:47 | B | Small AWS labels under boxes (AppConfig, Bedrock, Guardrails, CW) | Right | Labels last |
| 19 | 0:52 | A | Loop: "Observe → drift → shadow → reviewed rollout / rollback" | Right, bottom | "Day 90." |
| 20 | 0:54 | A | Versions "d·r·j·m·p" under the evidence loop | Left, bottom | "Every decision is traceable." |
| 21 | 0:55 | A | Fill scorecard headers with ✓ as each is mentioned | Bottom | What you report |
| 22 | 0:58 | A | Circle FLOOR and LCB ≥ FLOOR twice in blue | Left + center | Close |

### Rehearsal checklist

- Rehearse at least twice on a full-size whiteboard, with timing. Write ~30% bigger than feels natural.
- Stand beside the board, never in front of it. The room runner tells you if you're blocking.
- Photograph the finished board at rehearsal: it's your reference and a backup if the room has no whiteboard.
- Confirm the room setup with the re:Invent session team (whiteboard size, digital board, flip chart for the parking lot, mics for 2 speakers + audience).
- Agree who answers which kind of question (A: business/governance; B: technical/AWS) so you don't both jump in.

---

## 5. Hard questions — prepared answers

1. **"How is this 'without losing accuracy' when your own example loses 3 points?"** — "It's not identical-accuracy routing. Every slice stays above a floor the product owner approved, proven with a lower confidence bound. The average dropped from 96.5% to 93.6%, and we show that on the board on purpose."
2. **"Your table assumes you know the slice. What if the router is wrong?"** — "We don't approve a policy from that table. We run the complete runtime path — router, threshold, fallback, models — end-to-end on an untouched test set and report quality, confusion, abstention, fallback and coverage."
3. **"Why trust an LLM judge whose errors may correlate with the candidate?"** — "We validate that exact judge and rubric against blind human labels per slice, focus on false passes near the floor, randomize order, use a different model family, version everything, and keep humans on high-risk slices. Bedrock Evaluations runs the judge; it doesn't prove it's valid for us."
4. **"How many examples do I need?"** — "Depends on how close a model sits to the floor. At 93% vs a 90% floor, 200 isn't enough; about 300 is the minimum, 500 is comfortable. Size each slice upfront; use clustered bootstrap if requests are correlated."
5. **"Why not just use Bedrock Intelligent Prompt Routing / caching / distillation?"** — "Use the managed router when its model family and quality criterion fit. Build this when you need your own KPI, a proven floor, cross-family or distilled candidates, pinned risk slices and an audit trail. Caching, batch and distillation are complementary — they enter the same matrix and the same $-per-acceptable-response metric."
6. **"Where does the 80% come from?"** — **[YOUR DATA]** name workload, baseline model, token mix, pricing date, fallback rate, observation period — or: "It's an illustrative mix; your number depends on your traffic mix. Here's the sensitivity."
7. **"What about latency?"** — "It's a constraint in the policy, not an afterthought: a candidate must clear the floor AND the p95 budget. Router overhead is measured and included."
8. **"How often do you re-benchmark?"** — "On a schedule, plus on every trigger: new model version, model deprecation, traffic-mix shift, judge or rubric change, or an online-eval alarm."
9. **"Does this work for agents?"** — "Yes, with care: tool-calling reliability is its own slice, decide per step vs per conversation, and agent loops multiply calls so routing saves more."
10. **"Can a user trick the router into the cheap model?"** — "Pin high-risk slices, Guardrails on every path, adversarial examples in the eval set, and the fallback goes up, never down."

---

## 6. Open items before the talk (owner: speakers)

| Item | Why it matters |
|---|---|
| Real 80% source (workload, baseline, period) or "illustrative" label | First hard question you'll get; credibility of the whole talk |
| Reference repo / blog + QR code | The abstract promises an implementable reference architecture |
| Can the title or abstract still change? Check with your re:Invent content lead | "Cut Cost Within a Measured Quality Budget" is more defensible; if locked, the minute-1 definition covers it |
| Strands Decider deployment path (Bedrock? self-host only?) + one test on your data | Don't present unverified launch claims on stage |
| Your real traffic mix + matrix | Replaces all illustrative numbers |
| Speaker names and A/B split | Placeholders throughout |
| Room / board format | Changes the pre-draw plan |
