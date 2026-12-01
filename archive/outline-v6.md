# Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

AWS re:Invent 2026 · Chalk talk · 60 min · 2 speakers · Level 300–400
**v6** (2026-10-29) — v5.1 + the demo is built and rehearsed: Part 7 now uses the measured numbers from `demo/RUNBOOK.md` instead of placeholders; two real stories from our benchmark (Nova Micro prompt, judge rubric) back up Parts 3 and 5; new prepared answers for the questions the demo invites (routed 88% vs a 90 floor; "50 requests prove nothing"); prep checklist shows status.
**v6, 2026-10-31 addition** — Part 9 gets a discussion segment "Who judges the judge? What does judging cost?" with Drawing 7b (`../board/d7b-judge.png`) and prepared answers 15–20, from the evaluation reasoning in `../DISCUSSION.md` / `../DECISIONS.md` 15–21.
v5.1 — board drawings as images (`board/*.png`, source `make_drawings.py`) · v4 (reviewed 3 rounds by gpt-5.6-sol: READY) + speaker decisions of 2026-10-15: no unsourced "~80%" claim; accurate title on the intro slide.

Conventions
- **A** = Speaker A, "the decision-maker" (business, floor, trade-offs, operations, close). **B** = Speaker B, "the builder" (data, judge, stats, runtime, AWS, demo).
- Whoever is not at the board is the **room runner**: repeats audience questions into the mic, writes deferred ones on the parking-lot flip chart, keeps time (5 fingers = 5 min left; touching an ear = wrap up).
- 🎤 = say this. ✏️ = draw this. ❓ = ask the room.
- Numbers are ILLUSTRATIVE. **[YOUR DATA]** = replace before the talk. **[VERIFY]** = check before the talk.
- Markers: black = structure, green = quality, red = cost, **blue = human decisions only**.

---

## The talk on one page

**Problem we solve:** teams send all LLM traffic to their biggest model "to be safe". It's expensive, and the "safety" was never measured.

**Promise (precise):** cut model cost by routing each request to the cheapest model that is *proven* to clear an accuracy floor a human set. "Without losing accuracy" = every traffic slice stays above its floor. It is NOT "identical to the big model on average".

**Three questions the talk answers:**
1. What does "acceptable" mean? → KPI, judge, floor
2. What proves a cheaper model is acceptable? → benchmark + confidence bound + end-to-end test
3. How does production stay acceptable? → runtime, monitoring, rollback

**Tagline (say it 3 times):** "A router is an if-statement. Knowing which branch is safe is an eval problem."

**One takeaway:** "Measure first. A human sets the floor. Prove each cheap route clears it. Then let the data pick the model."

---

## Timeline

| # | Time | Part | Lead | Board | ❓ Room |
|---|---|---|---|---|---|
| 1 | 0:00–0:06 | Intro, hook, the problem | A | Drawing 1 | 3 polls + "what % needs the big model?" |
| 2 | 0:06–0:08 | The idea | B | Drawing 2 | — |
| 3 | 0:08–0:17 | Evidence: data + judge | B | Drawing 3 | "Same model as candidate and judge?" |
| 4 | 0:17–0:26 | The floor + proving it ⭐ | A → B | Drawing 4 | Pick a floor; "does 93% on 200 pass?" |
| 5 | 0:26–0:34 | Benchmark → policy → savings | B + A | Drawing 5 | Room calls out winners per row |
| 6 | 0:34–0:40 | Runtime: route or cascade | B | Drawing 6 | "p95 budget 1 s: route or cascade?" |
| 7 | 0:40–0:47 | **LIVE DEMO** | B drives, A narrates | Laptop | "Guess the saving" before the run |
| 8 | 0:47–0:50 | AWS reference architecture | B | Labels on Drawing 6 | "Where would this break in your account?" |
| 9 | 0:50–0:55 | Day 90: stay inside the floor + who judges the judge | A (B draws D7b) | Drawings 7, 7b | "Name a production failure mode" or "Answering or checking: which costs more?" |
| 10 | 0:55–1:00 | Close + questions | A | Circle the floor | Open questions |

~40 min scripted, ~20 min of audience time spread across all parts.
**If late, shorten in this order:** Part 1 (to 4 min) → Part 3 (to 7) → Part 9 (to 3) → Part 8 (to 2). **Never cut** Part 4, the demo, or the close.

### Board plan (where each drawing goes)

![Board plan](../board/board-plan.png)

Pre-draw before the session: the title, the five column dividers, the EMPTY 3×3 grid for D5 (row and column labels only). Everything else is drawn live. Max 5–6 boxes per drawing. Columns follow the talk: D1 + D2 · D3 + D4 · D5 (whole column) · D6 + D8 underneath · D7 + D7b.

---

## Part 1 — Intro, hook, the problem (0:00–0:06, A)

**What we're solving:** the default "biggest model for everything" — expensive and unmeasured.

🎤 Intro (30 s each): name, role, one sentence on why you care about this.

❓ Polls (show of hands):
1. "Who runs LLMs in production?"
2. "Who sends all traffic to one model?"
3. "Who knows the accuracy of their *cheapest viable* model on *their own* traffic?" → almost no hands. "That's what this hour is about."

🖥️ **Intro slide** (the only slide besides the demo screen). The agenda title can't change, so the slide carries the precise one:
> **Eval-Driven LLM Routing**
> *Cut costs within a measured quality budget*
> (speaker names · QR to the repo **[link later]**)

🎤 A, pointing at the slide: "The agenda says 'without losing accuracy'. Our slide says 'within a measured quality budget' — by the end you'll see why that's the honest version of the same promise."

🎤 The promise, precisely: "We'll show how to route each request to the cheapest model that is *proven* to be good enough. We won't quote you a magic percentage: the saving depends on *your* traffic. We'll work one example on the board, and then measure a real one live. 'Without losing accuracy' has a precise meaning: every slice of traffic stays above a floor a human agreed on. It does not mean identical to the big model — we'll show you exactly where the gap is."

🎤 Rules: "This is a chalk talk. Interrupt us. Long questions go on the parking lot."

**Drawing 1 — the problem** (B draws while A talks)

![Drawing 1](board/d1-problem.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ B: one tall **red** bar. Label "100% → Frontier". Write "to be safe?" next to it.
🎤 A while it's drawn: "Teams pick the biggest model because it feels safe. But nobody measured whether it was needed — so it's not *safe*, it's *unknown*. And you're paying the frontier price for 'what are your opening hours?'."
❓ "What makes a request hard?" (reasoning depth, ambiguity, long context, regulated content). Then: "What % of your traffic really needs the big model?" ✏️ B writes the room's guess under the bar: "room: ~X%". **Keep it — you'll come back to it in Part 5.**

---

## Part 2 — The idea (0:06–0:08, B)

**What we're solving:** routing looks like an engineering problem; it's actually a measurement problem.

**Drawing 2 — the if-statement**

![Drawing 2](board/d2-idea.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ B: one box "router", three arrows to small / medium / large (red $ signs). Big "?" under the router.
🎤 "A router is an if-statement. Anyone in this room can write it. The hard part is knowing which branch is *safe* for which request. That's not a routing problem. It's an eval problem. So the rest of this talk is about building the evidence."

---

## Part 3 — Evidence: data + judge (0:08–0:17, B)

**What we're solving:** you can't decide without a dataset that looks like your real traffic and a way to score answers at scale that you can trust.

**Drawing 3 — the evidence pipeline**

![Drawing 3](board/d3-evidence.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ Draw left → right, in this order, talking as you go:

1. "prod logs → sample" — 🎤 "Real production traffic, not synthetic prompts. Sample it, remove duplicates."
2. 🔒 "PII scrub" — 🎤 "Governance is part of the design: consent to use prompts for evals, retention, access control. Scrub *before* storing long-term, and check the scrubbing worked. On AWS: Bedrock model invocation logging to S3 — it's off by default, per account and Region. Comprehend can *detect* PII and Guardrails can *mask* it; neither is a turnkey anonymizer, so verify."
3. "slices: FAQ │ Extract │ Reason" — 🎤 "Group traffic into slices — by task, intent or risk. The routing decision is made per slice. No slices yet? Use product intents, or cluster embeddings and have humans name the clusters."
4. "split: [select] [final test]" — 🎤 "Split now. You'll pick models on one set and *prove* the result on a set you never touched. Otherwise you'll fool yourself by picking the best of many tries."
5. "rubric + judge ⚖ → pass / fail" — 🎤 "Define 'acceptable' per slice as a rubric a business person would sign. Prefer pass/fail over a 1–10 score: easier to validate, easier to prove things about. A strong model applies the rubric — LLM-as-judge. On AWS: Bedrock Evaluations supports model-as-a-judge with custom metrics."
6. "humans check judge" (arrow up) — 🎤 "Never trust an unvalidated judge. Humans label a few hundred examples blind, per slice. The number that matters is **false passes**: the judge says pass, humans say fail. That's the error that lets a cheap model through silently. Bedrock runs the judge; it doesn't prove the judge is right for *your* data."
   Real example (optional, 15 s): "Our own first rubric failed a correct answer because the IBAN had its spaces removed. We only caught it by spot-checking the judge's fails. That's what 'validate the judge' looks like in practice."

🎤 Judge biases (one breath): "Judges prefer longer answers, the first answer they see, and their own model family. So shuffle order, use a judge from a different family than the candidates, and version the rubric and judge — re-check them when either changes."

❓ "Would you use the same model as a candidate and as the judge?" (No — it favors itself.)

---

## Part 4 — The floor + proving it ⭐ (0:17–0:26, A then B)

**What we're solving:** "good enough" must be a human, accountable decision — and a number on 200 samples is not proof.

**Drawing 4 — floor and proof**

![Drawing 4](board/d4-floor.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

**A — the human decision (0:17–0:21):**
✏️ A, **blue marker**: stick figure "owner" → box "FLOOR ≥ __%" (leave the number empty).
🎤 "Everything on this board is automation — except this box. This is a person. The floor is a product and risk decision, signed like an SLA. It is not a hyperparameter an engineer tunes until the cost looks good."
❓ "You run a customer-support bot. What floor for FAQ answers?" Take 2–3 answers. ✏️ Write **≥ 90%** in blue.
✏️ A, blue: "regulated → pinned Large". 🎤 "Floors can differ per slice. And some slices don't get routed at all: they're pinned to the strongest model, maybe with human review."
🎤 Handoff: "Here the machine stops and a human decides. … But how do we know a model is *above* the floor?"

**B — the proof (0:21–0:26):**
❓ "Our Small model scored 93% on 200 FAQ examples. Floor is 90. Does it pass? Hands up for yes." (Most say yes.)
✏️ B: a dot at 93 labeled "measured", with a whisker going LEFT only, to 89.4. Label "95% lower bound = 89.4 < 90 ✗". (Draw only the lower side: it is the only side that matters, and it avoids a debate about symmetric intervals.)
🎤 "No. 93% on only 200 examples is a noisy measurement. The pessimistic reading — the 95% lower confidence bound — is 89.4. Below the floor. We can't prove Small is safe yet."
✏️ B, big: **RULE: LOWER BOUND ≥ FLOOR**.
🎤 "That's the rule of this talk: route to the cheapest model whose *lower bound* clears the floor, on held-out data. Not its raw score."
🎤 Sizing (say, don't draw): "The closer a model is to the floor, the more examples you need. At 93% against a 90 floor: 200 isn't enough, about 300 just passes, 500 is comfortable. If many requests come from the same user or conversation, they're correlated — use a clustered bootstrap. It's in the repo."
🎤 Bridge: "Remember this. In two minutes, more eval data is going to *buy* us money."

(Math check, one-sided 95% Wilson lower bound: 93%@200 → 89.4; @300 → 90.2; @500 → 90.9. 94%@200 → 90.6. 95%@200 → 91.8. 96%@200 → 93.0.)

---

## Part 5 — Benchmark → policy → savings (0:26–0:34, B + A)

**What we're solving:** turn evidence into a routing policy and a cost number — honestly.

**Drawing 5 — the decision table** (grid pre-drawn)

![Drawing 5](board/d5-table.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ B fills the grid row by row: scores in **green**, cost row in **red**.
🎤 While filling: "Each candidate is a model *plus its own prompt* — a prompt tuned for the big model often does worse on a small one, so tune per model or the comparison is unfair. In our demo benchmark, Nova Micro with the generic prompt passed 13 of 30 FAQs; with its own prompt, 28 of 30. Same selection set, same validated judge, several runs. Record latency and tokens too, not just pass rate. On AWS, Bedrock batch inference makes bulk runs cheap — but it's asynchronous and has no tool calling, structured output or prompt caching, so use on-demand calls when you need those."

**Round 1 (n=200):**
❓ "FAQ row: which is the cheapest model whose lower bound clears 90?" Room answers. ✏️ A circles: FAQ → **Medium** (Small 93 fails at n=200), Extract → **Medium** (94 → 90.6 ✓), Reason → **Large** (95 → 91.8 ✓).
✏️ B, red: `0.6×0.2 + 0.25×0.2 + 0.15×1.0 = 0.32 → −68%` (FAQ and Extract both go to Medium, so both terms are ×0.2)

**Round 2 (more FAQ data, n=500):**
✏️ B: move the FAQ circle to **Small** (93 → 90.9 ✓). Red: `0.6×0.02 + 0.25×0.2 + 0.15×1.0 = 0.212 → −79%` (say once: "78.8%, call it 79")
🎤 "Three hundred more labeled FAQ examples were worth 11 points of cost. Eval data isn't overhead — it's what unlocks the savings."
✏️ A: arrow from "−79%" back to the room's guess in Drawing 1. 🎤 "You guessed X%. In this workload only 15% of traffic needs the big model."

**The honest moment (A):**
🎤 "Average pass rate goes from 96.45% to 93.55% — about 3 points. Every slice is above its floor; the average is not identical. That's the contract the floor owner signed. If those 3 points scare you, your floor is wrong — raise it."

**Two corrections (B) — say both, they're what experts will check:**
1. 🎤 "This table assumes we *know* which slice a request belongs to. In production a router guesses, and sometimes it's wrong. So we only approve the policy after running the *whole* runtime path — router, fallback, prompts, models — on the untouched test set."
2. 🎤 "'Cost per request' is simplified. The real metric is **dollars per acceptable answer**: real tokens in and out, retries, the router's own cost, fallbacks. And report **coverage** — how much traffic actually goes cheaper. A router that sends everything to Large is perfectly safe and perfectly useless. Finally: savings depend on your traffic mix. If FAQ is 30% instead of 60%, the saving shrinks. **[YOUR DATA: your mix]**"

---

## Part 6 — Runtime: route or cascade (0:34–0:40, B)

**What we're solving:** how the policy runs per request, and how the router itself is chosen and trusted.

**Drawing 6 — runtime**

![Drawing 6](board/d6-runtime.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ B: top line first (route), then the "conf. low → L" fallback, then the dotted cascade line underneath.

🎤 Two patterns:
- "**Route first**: a router picks the slice, the policy picks the model. One model call plus a small router cost. Best when slices are clear and latency is tight."
- "**Cascade**: always try Small, check the answer, escalate if it fails. No router, but escalated requests pay twice — in money and in latency. Best when checking is cheap, like validating extracted JSON against a schema."
- "Many teams combine them: route first, cascade only inside fuzzy slices."

🎤 The router is a model too — **evaluate it with the same method**: give it its own accuracy target on the test set. Options:
- embeddings + a small classifier
- a small LLM prompted to classify
- a **decision model** such as **Strands Decider** (open weights from Strands Labs, Oct 2026, Apache-2.0, on Hugging Face; e.g. `StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`. It picks from predefined options or rates on a scale, and returns a calibrated confidence with every decision; runs locally or as a small server). "Its README says that on unseen short tasks, answers at confidence ≥ 0.9 were right about 95% of the time. That's *their* benchmark — re-measure it on *your* slices. And the confidence threshold for fallback is itself chosen from your eval data, like everything else." **[VERIFY the README claim before the talk.]** Our own measurement, for the demo set: 48 of 48 clear requests routed correctly; threshold 0.45 chosen so neither ambiguous request got through, with a margin.

🎤 Safety rules: "Low confidence → fall back *up*, never down. Pin high-risk slices. Guardrails on every path, whatever model answers. And put adversarial examples in your eval set — users and prompt injections will try to push requests onto the cheap path."
(Adversarial routing is spoken-only — no board stroke. Don't cut it when shortening: it's a common security question.)
🎤 Agents (one sentence): "For agents, tool-calling reliability is its own slice, and since agent loops multiply calls, routing saves even more."

❓ "Your p95 latency budget is 1 second. Route or cascade?" (Route — cascades double the latency of escalated calls.)

Handoff → A: "Enough drawing. Let's run it."

---

## Part 7 — LIVE DEMO (0:40–0:47, B drives, A narrates)

**What it shows:** the policy from the board, running for real, measured on **cost and speed** — and a router you can trust because it tells you when it's unsure.

**Why this demo:** it makes the board real in 5 minutes, and it proves the speed claim: smaller models answer faster, so routing cuts median latency as well as cost. Strands Decider runs on the laptop, so the routing step works without conference Wi-Fi.

**Setup (from `demo/config.json`):** Small = Nova Micro (with its own prompt) · Medium = Claude Haiku 4.5 · Large = Claude Sonnet 4.5 · Judge = GPT-5.6 sol (a different family from every candidate). Policy: FAQ → Micro, Extraction → Haiku, Reasoning → Sonnet (pinned), confidence < 0.45 → Sonnet. Full run guide, fallbacks and setup: `demo/RUNBOOK.md`.

**Handoff (end of Part 6):** while A says "Let's run it", B pre-warms the router: `uv run python router.py warm-up`. Don't skip it — the first Decider call after start takes ~6.5 s.

### Act 1 — the router decides (≈ 1.5 min)

```bash
uv run python demo.py act1
```

🎤 A, before Enter: "Three requests. Watch where each one goes, and how sure the router is."

| Request | Rehearsal result | 🎤 A says |
|---|---|---|
| "What are your opening hours on Sunday?" | faq, confidence **0.98** → Nova Micro | "Easy FAQ, confident, goes to the cheapest model." |
| 40-day-old laptop vs the EU guarantee | reasoning, **0.80** → Sonnet | "Policy interpretation: big model." |
| "hmm the thing from last week, can you redo it" | extraction, **0.30 < 0.45** → fallback to Sonnet | "It still picks a slice, but it isn't sure, so we fall back *up*. And 0.45 isn't a guess: we chose it from labelled data. That confidence score is what makes the fallback arrow on the board possible." |

If a live confidence differs from rehearsal, say what the screen shows — the point is which side of 0.45 it lands on, not the exact value.

### Act 2 — all-Large vs routed (≈ 3 min, run itself < 2 min)

❓ A first: "Same 50 held-out requests, twice. Left: everything to Sonnet. Right: the policy on the board. Guess: how much cheaper, and how much faster?"

```bash
uv run python demo.py act2
```

Rehearsal result (2026-10-15, Decider 2B on an M1 Pro, Bedrock us-east-1, 50 synthetic requests):

![Act 2 final table](../demo/data/act2-final.png)

| | All → Sonnet 4.5 | Routed (Decider) | Δ |
|---|---|---|---|
| Cost (50 requests) | $0.1084 | $0.0403 | **−63%** |
| p50 latency | 3.68 s | 1.04 s (incl. 291 ms router) | **−72%** |
| p95 latency | 8.25 s | 7.69 s | −7% |
| Pass rate (cached) | 90% | 88% | |
| Routing | — | Micro 29 · Haiku 12 · Sonnet 9 (3 fallbacks) | |

🎤 A narrates while it runs:
- "Cost first." (point at Δ) "Compare it with your guess."
- "Median latency, router included: most requests are easy, and Nova Micro answers in well under a second."
- "p95 barely moves. Hard requests still go to Sonnet, and the router adds its own time. That's by design: we only cut where it's safe."
- "29 to Micro, 12 to Haiku, 9 to Sonnet — 3 of those were fallbacks, one of them an FAQ the router wasn't sure about. Falling back cost a little money, not quality."
- "Why 63 and not the 79 on the board? Our reasoning requests produce long, expensive Sonnet answers. The mix and the token counts drive the number — which is exactly why we won't quote you one."

🎤 B, honesty (say all three):
1. "Cost and latency are live. The pass-rate line is *cached*: judged before the talk on these same requests — judging 100 answers live would take too long. The verdicts are in the repo."
2. "50 synthetic requests on public prices. Not a production claim."
3. "And by our own rule from Part 4, 50 requests prove nothing: 28 out of 30 FAQs is 93%, with a lower bound of 82%. In production you'd use a few hundred per slice, exactly as on the board."

🎤 A, close: "To get *your* number, run this on 500 requests from your own logs. The repo does exactly that."

### If something breaks (details in RUNBOOK §4)

| Problem | Do | Say |
|---|---|---|
| Wi-Fi / Bedrock down or slow | `demo.py act2 --offline` (replays the recorded run, same timing) | "This is a replay of our rehearsal run." |
| Decider down | Skip Act 1; `demo.py act2 --router labels` | "Routing on known labels — the table on the board." |
| Everything down | Show `../demo/data/act2-final.png` | "Here's the rehearsal result." |
| Throttling | `--workers 2` | — |

### Demo safety checklist

- Start the Decider server before going on stage (command in RUNBOOK §2); test one `ask` backstage; pre-warm again at the Part 6 → 7 handoff.
- **Never run two demo commands at once:** the local Decider server crashes on concurrent requests (`demo.py` already sends router calls one at a time).
- Dedicated AWS demo account with a budget alarm; check model access in us-east-1 that morning.
- Terminal font ≥ 24 pt, dark-on-light theme, Do Not Disturb, no secrets on screen.
- Rehearse 5+ times; keep it to 7 minutes including the guess (Act 1 ≈ 1.5, guess ≈ 0.5, Act 2 ≈ 3, buffer 2). If it overruns, Part 8 absorbs it (cuttable to 2 min).
- Router latency on this laptop: ~270 ms median warm, ~290 ms in the Act 2 run (README reference: ~153 ms on an M3 Pro). Use `--device mps`, not CPU.
- **Decision rule (met in rehearsal):** routed p50 must be clearly below all-Large p50, otherwise drop the speed claim and present the demo as cost-only. Re-check on the final rehearsal.
- Re-record `data/recorded_run.json` after any change to prices, prompts or models, so the offline replay matches what you say.

---

## Part 8 — AWS reference architecture (0:47–0:50, B)

**What we're solving:** "how do I build this in my account on Monday?"

✏️ B adds small AWS labels **under** the boxes of Drawing 6, and one line for the offline loop:

![Drawing 6 with AWS labels](board/d6-runtime.png)

![Offline loop](board/d8-aws-offline.png)

🎤 Talk track:
- "Router: a classifier, or Decider self-hosted on SageMaker, ECS or EKS. Decider is open weights on Hugging Face — it is not a managed Bedrock model as of October 2026." **[Re-check right before re:Invent — launches happen.]**
- "Policy: a versioned config in AWS AppConfig — slice → model, threshold, fallback. Changing the policy is a reviewed deployment, not a code change."
- "Models: Amazon Bedrock. For throughput, cross-Region inference profiles — mind data residency with global vs geographic profiles."
- "Guardrails on every path."
- "Other cost levers stack *with* routing and go through the same measurement: prompt caching for long repeated prefixes, batch inference for non-interactive work, and Bedrock Model Distillation — a distilled model is just one more column in the table."
- "**Why not Bedrock Intelligent Prompt Routing?** Use it when it fits: it routes within a model family, with a quality-difference setting and a fallback model you configure. Build this when you need *your* business KPI, a proven per-slice floor, candidates across model families or distilled models, pinned slices, and an audit trail. They coexist — a managed prompt router can be a column in your table."
- "Don't assume the router is free: measure its cost and latency, and include them."

❓ "Where would this break in your account?" (logging off, quotas, data residency, no one to label)

---

## Part 9 — Day 90: staying inside the floor (0:50–0:55, A)

**What we're solving:** the policy is right on day 1 and quietly wrong on day 90 — traffic changes, models change.

**Drawing 7 — the loop** (column 5, top half)

![Drawing 7](board/d7-day90.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn._

✏️ A draws the loop and writes the versions line underneath.
🎤 Talk track:
- "**Observe**: sample live traffic per route, judge it, publish metrics to CloudWatch — pass rate per slice, fallback rate, coverage, p95, dollars per acceptable answer. Alarm *before* a slice gets close to its floor. This is a pattern you build; Bedrock Evaluations doesn't alarm on production for you."
- "**Drift triggers**: traffic mix changes, a new kind of request after a product launch, a new model version or a deprecation, a judge or rubric change. Each one triggers a re-benchmark — plus a regular schedule."
- "**Rollout**: new candidates run in shadow on live traffic first. A new policy goes out gradually with AppConfig deployment strategies and rolls back automatically on alarm. Policy changes are reviewed — the floor owner signs."
- "**Versions**: every routing decision can be traced back to the data, rubric, judge, model+prompt and policy that approved it. That's your audit answer."

❓ "Name a production failure mode we haven't covered." (Write good ones on the parking lot.) If short on time, skip this question: the D7b discussion below replaces it.

### Discussion: Who judges the judge? What does judging cost? (inside Part 9, ≈ 3 min, B draws D7b, A asks)

**What we're solving:** Drawing 7 says "sample live traffic, judge it". The dynamic router (work in progress, DECISIONS.md 8–9 and 17–21) goes one step further: it learns a confidence threshold *per request type* from a judge that scores a sample of live answers. An L300 room will ask two questions right away: **what does all that judging cost**, and **who checks the judge**? We raise them ourselves. Reasoning: `DISCUSSION.md`.

**Drawing 7b — who judges the judge** (column 5, under Drawing 7)

![Drawing 7b](../board/d7b-judge.png)

_Grey numbered circles = stroke order. Grey text = notes for you, not drawn. No numbers on this drawing except the ~5% random share, which is a design choice, not a result._

✏️ B draws, A plays the skeptic in the room's place:

1. "Decider → Nova Micro $ / Opus 5.5 $$$ → answer" — 🎤 "Same router as Drawing 6. The difference: the threshold per request type isn't fixed after calibration. It moves with what a judge says about live answers."
2. "judge which?" — 🎤 "We can't judge everything, so we pick. The Decider can choose *which* answers to send to the judge, the least confident ones. But that has a blind spot: a request the Decider is confidently wrong about never gets judged. Picture a burst of hard math questions classified as easy and sent to Nova Micro: nobody looks, the threshold never moves. So on top of the filter, about 5% of answers are judged at random, and each judgement is weighted by the inverse of its chance of being drawn when we compute quality." If our burst test shows the threshold still doesn't move, the filter goes.
3. "cheap judge — other family — sees Q + A → learning signal → threshold per type" — 🎤 "The learning signal comes from a *second*, cheap model, not from the Decider. Why not the Decider? It decides *before* any answer exists. If it also judged, it would learn from its own predictions: when it wrongly calls a request easy, it would also wrongly accept the cheap answer, and the error never shows up. So the learning judge must see question *and* answer, and come from a different base, ideally a different model family, so its mistakes are independent of the Decider's."
4. "GPT-5.6 Sol — reference grader — dashed line: agreement per type, on a sample" + blue "below a bar fixed in advance → no dynamic routing for that type" — 🎤 "Who judges the cheap judge? GPT-5.6 Sol, from a different family than both Nova Micro and Opus 5.5, so it doesn't favour its own family. It gives the final score, and on a sample we measure how often the cheap judge agrees with it, per request type. We fix the bar before the run, say 85%. Below it, that request type isn't routed dynamically, and we tell you which types those are." (Blue: the bar is a human decision, like the floor. The reference grader itself is checked against human annotations before the full run.)
5. Red box "judge cost counts in total cost" — 🎤 "And the uncomfortable one: judging costs money. In our first simulation, with a fake judge, judging cost more than answering. That's a simulation, not a result, but it changed the design. So every strategy pays for its own judgements, the static router pays for its calibration once, and our charts split answer cost from judge cost. If the judge eats the saving, the saving isn't real."

❓ "Which costs more per day in your system: answering, or checking the answers?" (Take 2–3 answers, then stroke 5.)

**Which story we tell on stage — decided by the real run, not by us** (from `DISCUSSION.md` §7):
1. **Cheap judge for learning**, the expensive judge (GPT-5.6 Sol) for grading and for validating the cheap one. Closest to production. *Current plan.*
2. **Fewer judgements** (5–10%), accepting a slower reaction to traffic shifts, and saying so.
3. **Change the message**: the dynamic router isn't about saving money but about holding up when traffic shifts; its evaluation cost is the price of that safety. Weaker story, but true.

Rules for this segment: SIMULATED numbers are never quoted as results and never written on the board or a slide; the quality floor is a target the router is held to and measured against, never "guaranteed"; agreement per request type and the answer-vs-judge cost split come from the real run **[YOUR DATA]**.

Timing: this takes the ≈ 3 min of Part 9's room question. If late, skip the drawing and keep prepared answers 15–20 for Q&A.

---

## Part 10 — Close (0:55–1:00, A)

✏️ A, blue: circle **FLOOR** and **LOWER BOUND ≥ FLOOR** twice.
🎤 "Three questions: what is acceptable — a human decides. What proves a cheaper model is acceptable — evidence with a lower bound, end to end. How do you stay there — observe, re-benchmark, roll out carefully."
🎤 "Measure first. A human sets the floor. Prove each cheap route clears it. Then let the data pick the model."
🎤 "Monday morning: turn on invocation logging. Sample 500 requests from your biggest slice. Have humans label 200. Validate one judge. You'll know your first safe cheap route within a week."
🎤 "Everything we drew — pipeline, sizing calculator, demo code, runbook — is behind this QR code. **[YOUR DATA: repo / blog URL — required, the abstract promises a reference architecture]**"
Then clear the parking lot and take open questions until time.

---

## Final board (what the photo should look like at 1:00)

The board at 1:00 = the board plan (top of this file) with Drawings 1–7 and 7b in their zones. Photograph it at rehearsal.

---

## Prepared answers to hard questions

1. **"How is this 'without losing accuracy' if the average drops 3 points?"** — "Every slice stays above a floor the owner approved, proven with a lower bound. The average went from 96.45 to 93.55 and we showed it on purpose. If that's not acceptable, the floor should be higher."
2. **"Your table assumes you know the slice."** — "Right — that's why the policy is approved only after the full runtime path, router errors included, runs on the untouched test set. We report router accuracy, fallback rate and coverage."
3. **"Why trust an LLM judge?"** — "We don't by default: blind human labels per slice, focus on false passes, shuffled order, different model family, versioned rubric, re-validated on change. High-risk slices keep humans."
4. **"How many examples do I need?"** — "Depends how close to the floor. 93% against 90: 200 isn't enough, ~300 just passes, 500 is comfortable. Correlated requests need more — clustered bootstrap."
5. **"Why not Bedrock Intelligent Prompt Routing / caching / distillation?"** — "Use the managed router when it fits. Build this for your own KPI, a proven floor, cross-family candidates, pinned slices and auditability. Caching, batch and distillation stack on top and are measured the same way."
6. **"The abstract says ~80%. Where does that come from?"** — "It's the order of magnitude you get when most traffic is easy, like the board example: 79% with a 60/25/15 mix. We didn't want to quote a number you can't reproduce, so we showed you how to compute yours and measured one live. With 30% easy traffic instead of 60%, it's far less. Our own demo, with long reasoning answers, measured 63%."
7. **"Latency?"** — "It's a constraint in the policy: a candidate must clear the floor *and* the p95 budget. The demo showed median latency drops 72% because small models are faster, router time included. p95 barely moved — hard requests still go to the big model."
8. **"How often do you re-benchmark?"** — "On a schedule, and on every trigger: new model, deprecation, mix shift, judge change, online alarm."
9. **"Agents?"** — "Tool-calling reliability is its own slice; decide per step or per conversation; loops multiply calls, so savings grow."
10. **"Can users trick the router into the cheap model?"** — "Pinned high-risk slices, Guardrails everywhere, adversarial examples in the eval set, and fallback only goes up."
11. **"Is Strands Decider production-ready?"** — "It's new, open source, from Strands Labs. Treat it like any candidate router: benchmark it on your slices, measure calibration, and compare it to an embeddings classifier. We showed it because its confidence score maps directly to the fallback rule."
12. **"What does the eval pipeline cost?"** — "Human labeling plus judge runs on a few thousand examples — a one-off cost per benchmark cycle, small next to a monthly saving on production traffic. **[YOUR DATA: your actual eval cost]**"
13. **"Your routed demo scored 88%. Isn't that below your 90% floor?"** — "Floors are per slice, not on the blended average. The gap is mostly the reasoning slice, which is pinned to Sonnet anyway — Sonnet itself only passed 3 of 6 there. And all-Sonnet scored 90% on the same set: the routed run lost one request out of 50."
14. **"By your own rule, 50 requests prove nothing."** — "Correct, and we said so on stage. The demo shows the mechanism and measures cost and latency, which don't need a confidence bound. Approving a policy needs a few hundred held-out examples per slice."
15. **"How much of the saving does the judge eat?"** — "We count it in, so you can see it: every strategy pays for its own judgements, the static router pays for calibration once, and the charts split answer cost from judge cost. **[YOUR DATA: answer vs judge cost from the real run]**. In our first simulation, with a fake judge, judging cost more than answering. That's why the learning signal comes from a cheap judge, and the expensive judge only grades and checks it on a sample. If the judge still eats the saving, we'll say so."
16. **"Why not let the router judge itself?"** — "Because it's circular. The Decider decides before any answer exists, so it can't tell whether an answer is right. If it learned from itself, every time it wrongly called a request easy it would also accept the cheap model's wrong answer, and the threshold would never move. The learning judge has to see the answer and make mistakes independent of the Decider's: different base, ideally a different model family."
17. **"How do you know the cheap judge is right?"** — "We don't assume it. On a sample, per request type, we measure how often it agrees with the reference grader, GPT-5.6 Sol, and with the labels. The bar is fixed before the run, for example 85%. Below it, that request type isn't routed dynamically, and the agreement rates go on the slide. The reference grader is itself checked against human annotations first."
18. **"If the Decider picks which answers get judged, doesn't it hide its own mistakes?"** — "Yes, that's the blind spot: confidently wrong requests are never judged. So about 5% of answers are judged at random on top of the filter, weighted by the inverse of their chance of being drawn. We test it with a burst of hard requests confidently classified as easy; if the threshold doesn't move, the filter goes."
19. **"Why GPT-5.6 Sol as the reference? Isn't that just another bias?"** — "Every judge has biases; the one we can control is family bias. GPT-5.6 Sol is unrelated to both Nova Micro and Opus 5.5, so it has no own-family answers to favour. It's validated against human annotations before the full run, and its price is a promotional one we re-check."
20. **"So the dynamic router guarantees the floor?"** — "No. The floor is a target the router is held to and measured against, per request type, with a lower bound. In our first simulated tuning it didn't reach the floor with the current threshold cap, so we're changing the cap. The real run decides whether the claim is 'cheaper at the floor', 'cheaper with slower reaction', or 'safer under traffic shifts, at a price'."

---

## Prep checklist (speakers)

| Item | Status | Why |
|---|---|---|
| ~80% from the abstract: not claimed as a result (prepared answer #6) | ✅ decided | Still the first hard question you'll get |
| Agenda title locked → intro slide carries "Cut costs within a measured quality budget" | ✅ in script (Part 1) | Accurate promise |
| Build + rehearse the demo; record a backup run | ✅ built, recorded 2026-10-15 · ⏳ 5+ rehearsals | Part 7 |
| Decider: model ID, install, latency on the demo laptop, threshold T | ✅ T = 0.45, ~270–290 ms · ⏳ re-check managed availability and the README "≥ 0.9 → ~95%" claim | Parts 6–8 |
| Verify Bedrock prices in `demo/config.json` (set from secondary sources, 2026-10-15) on aws.amazon.com/bedrock/pricing, update `price_date`, then re-record the offline run | ⏳ | Demo cost numbers are only as good as the price table |
| Free disk space on the demo laptop (~2.5 GB left after the Decider download) | ⏳ | A full disk on stage breaks the server |
| Reference repo / blog + QR code | ⏳ user provides | The abstract promises an implementable architecture |
| Board matrix and traffic mix: keep illustrative or replace with real data | ⏳ check with co-speaker | Part 5 |
| Speaker names; who answers which question type (A business/governance, B technical/AWS) | ⏳ | Avoid both answering |
| Room check: whiteboard size, flip chart, 2 speaker mics + audience mic, screen for the demo | ⏳ | Board and demo |
| 2 full rehearsals on a real whiteboard with a timer; photograph the final board | ⏳ | Timing + backup |
