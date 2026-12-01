# Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

AWS re:Invent 2026 · COM322 · Chalk talk · 60 min · Level 300 · Wed 2 Dec 2026 · Luca Bianchi (leads content, drives the demo on his M4 Pro) and Olivier Leplus (AWS)

**v7** (2026-11-02): the talk now runs on the measured **dev** results (360 requests) instead of the illustrative board example and the 15 Oct 50-request demo. Headline: **"Opus quality at half the cost" under the strict Opus judge.** The −79% per-type config is shown only as the cautionary contrast: it holds under the lenient judge, in-sample. `outline-v6.md` is kept unchanged for reference. `storyboard-v6.md` and `script.md` follow this file.

Sources of truth for every number: `../RESULTS.md`, `../REPORT.md`, `../DECISIONS.md`, `../DISCUSSION.md`, `../demo/data/generic/report.md`. Latency of the headline route: `../demo/data/generic/frontier.dev.opus_only.json`. Board drawings **d4, d5 and d7b** are redrawn with these figures in a separate PR (`board/findings-v2`). This file only references them.

Conventions
- **Luca** and **Olivier** by name. Whoever is not at the board is the **room runner**: repeats audience questions into the mic, writes deferred ones on the parking-lot flip chart, keeps time (5 fingers = 5 min left; touching an ear = wrap up).
- 🎤 = say this. ✏️ = draw this. ❓ = ask the room.
- **Every number in this file is dev (360 requests) and is said as "dev".** **[HELD-OUT TBD]** marks where the final held-out number goes. It comes from one fresh held-out run that has not been done yet. Dev numbers are never presented as final. Nothing is ever called "guaranteed". SIMULATED figures are never results and never go on the board or a slide.
- Markers: black = structure, green = quality, red = cost, **blue = human decisions only**.

---

## The talk on one page

**Problem we solve:** teams send all LLM traffic to their biggest model "to be safe". That's expensive, and the "safety" was never measured.

**Promise (precise):** put every cheaper configuration on a quality / cost / latency curve against the model you would otherwise pay for (here: always-Opus 5.5 medium), judged by more than one judge, and let a human pick the point. "Without losing accuracy" means: no measurable quality loss against that reference under the strict judge, with a confidence interval. It does NOT mean "identical on every request".

**What we measured (dev, 360 requests):**
- The headline route is **routed Sonnet 5.5 medium @0.98**. FAQ, reasoning and out-of-scope requests always go to Sonnet 5.5 medium. Extraction goes to Sonnet 5.5 medium when the Decider's confidence is at least 0.90, and to Opus 5.5 medium below that. "@0.98" is the per-type quality target used to select the route: each type must reach at least 98% of always-Opus quality on dev. It is a knob that traces the curve, not a margin and not a threshold.
- Under the strict Opus judge, out of fold (nested CV), it is **+0.8 pp [−0.8, +2.5] vs always-Opus medium at −50% cost** (dev). Latency: p50 2.97 s vs 4.21 s (−30%), p95 6.17 s vs 9.29 s (−34%) (dev, clean latency pass, 80 items per cell).
- Final number: **[HELD-OUT TBD]**.

**Three questions the talk answers:**
1. What does "acceptable" mean? → KPI, judge (and who judges the judge), reference
2. What proves a cheaper configuration is acceptable? → a curve vs the reference, out of fold, then one held-out run
3. How does production stay acceptable? → runtime, monitoring, rollback

**Tagline (say it 3 times):** "A router is an if-statement. Knowing which branch is safe is an eval problem."

**One takeaway:** "Measure first. A human sets the floor. Prove each cheap route clears it. Then let the data pick the model." **[DECISION: Luca]** This wording still implies a pass/fail rule. Proposal: "Measure first. Put every cheaper option on a curve against the model you'd pay for, judged twice. A human picks the point. Then let the data route." (See Open for held-out.)

---

## Timeline

| # | Time | Part | Lead | Board | ❓ Room |
|---|---|---|---|---|---|
| 1 | 0:00–0:06 | Intro, hook, the problem | Luca | Drawing 1 | 3 polls + "what % needs the big model?" |
| 2 | 0:06–0:08 | The idea | Olivier | Drawing 2 | — |
| 3 | 0:08–0:17 | Evidence: data, one prompt, two judges | Olivier | Drawing 3 | "Same model as candidate and judge?" |
| 4 | 0:17–0:26 | The floor nobody reaches ⭐ | Luca → Olivier | Drawing 4 (d4) | "Floor 90, best model 76.7: what now?" |
| 5 | 0:26–0:34 | The curve: which judge, in-sample vs out of fold | Olivier + Luca | Drawing 5 (d5) | "Is X% less quality OK for Y% less cost and latency?" · "Which judge do you trust?" |
| 6 | 0:34–0:40 | Runtime: route or cascade, a generic router | Olivier | Drawing 6 | "p95 budget 1 s: route or cascade?" |
| 7 | 0:40–0:47 | **DEMO** (replay of the dev run, $0) | Luca drives, Olivier narrates | Luca's laptop | "Guess the saving" before the summary |
| 8 | 0:47–0:50 | AWS reference architecture | Olivier | Labels on Drawing 6, Drawing 8 | "Where would this break in your account?" |
| 9 | 0:50–0:55 | Day 90 + who judges the judge? What does judging cost? | Luca (Olivier draws d7b) | Drawings 7, 7b (d7b) | "Answering or checking: which costs more?" |
| 10 | 0:55–1:00 | Close + questions | Luca | Circle the reference and the curve | Open questions |

~40 min scripted, ~20 min of audience time spread across all parts.
**If late, shorten in this order:** Part 1 (to 4 min) → Part 3 (to 7) → Part 9 (to 3) → Part 8 (to 2). **Never cut** Part 4, Part 5, the demo, or the close.

### Board plan

![Board plan](../board/board-plan.png)

Pre-draw before the session: the title, the five column dividers, and the EMPTY d5 frame (column heads "Sol judge | Opus judge | cost", row labels only, as in `board/d5-table.png`). Everything else is drawn live. Columns follow the talk: D1 + D2 · D3 + D4 · D5 (whole column) · D6 + D8 underneath · D7 + D7b.

---

## Part 1 — Intro, hook, the problem (0:00–0:06, Luca)

🎤 Intro (30 s each): name, role, one sentence on why you care.

❓ Polls (show of hands):
1. "Who runs LLMs in production?"
2. "Who sends all traffic to one model?"
3. "Who knows the accuracy of their *cheapest viable* model on *their own* traffic?" → almost no hands. "That's this hour."

🖥️ **Intro slide.** The agenda title can't change, so the slide adds a precise subtitle:
> **Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy**
> *Cut costs within a measured quality budget*

🎤 Luca: "The agenda says 'without losing accuracy'. By the end you'll see what that means when you measure it: compared with what, judged by whom, and with which error bars."

🎤 The promise: "We won't quote you a magic percentage. We'll show you one real experiment: four public datasets, 26 model configurations, two judges. You'll see a number that looks great and falls apart when the judge changes, and one that survives. Everything we show is our development set. The final test is a fresh held-out run, and we'll tell you exactly what's still open."

🎤 Rules: "This is a chalk talk. Interrupt us. Long questions go on the parking lot."

**Drawing 1 — the problem** (`board/d1-problem.png`, unchanged)

✏️ Olivier: one tall **red** bar "100% → Frontier", "to be safe?".
🎤 Luca: "Teams pick the biggest model because it feels safe. Nobody measured whether it was needed, so it isn't *safe*, it's *unknown*."
❓ "What makes a request hard?" Then: "What % of your traffic really needs the big model?" ✏️ Olivier writes the room's guess "room: ~X%". **Keep it: Part 5 comes back to it.**

---

## Part 2 — The idea (0:06–0:08, Olivier)

**Drawing 2 — the if-statement** (`board/d2-idea.png`, unchanged)

✏️ Olivier: "router" box, three arrows to small / medium / large (red $), big "?".
🎤 "A router is an if-statement. Anyone here can write it. The hard part is knowing which branch is *safe* for which request. That's an eval problem, so the rest of the hour is about the evidence."

---

## Part 3 — Evidence: data, one prompt, two judges (0:08–0:17, Olivier)

**Drawing 3 — the evidence pipeline** (`board/d3-evidence.png`, unchanged)

✏️ Left → right, talking as you go:
1. "prod logs → sample". 🎤 "Real traffic is the goal. On stage we can't show customer traffic, so our experiment uses four public datasets as stand-ins for four request types." (Say them once, they are also on the credits slide: Banking77 for FAQ, CUAD v1 for contract extraction, GSM8K for reasoning, CLINC150 out-of-scope for requests you shouldn't answer.)
2. 🔒 "PII scrub". 🎤 Governance as in v6: consent, retention, access control; Bedrock invocation logging is off by default per account and Region; Comprehend detects PII, Guardrails masks it; verify the scrub.
3. "slices: FAQ │ Extract │ Reason". 🎤 "Group traffic into request types. Ours are four: FAQ, extraction, reasoning, out-of-scope."
4. "split: [select] [final test]". 🎤 "Split before you look. Our dev set is 360 requests from the *train* splits; the held-out set is 1,350 from the *test* splits, zero overlap. Everything we show today is dev."
5. "rubric + judge ⚖ → pass / fail". 🎤 "Binary rubric, one generic system prompt for every model and every request type. We tried per-task prompt fixes and threw them out: the result would have been a property of the prompts, not of the routing."
6. "humans check judge" (arrow up). 🎤 "Never trust an unvalidated judge. Count false passes."

🎤 Judge biases (one breath): longer answers, first position, own family. "So we used two judges from two families, GPT-5.6 Sol and Claude Opus 5.5, on every one of the 9,360 dev answers. Hold that thought: in Part 9 you'll see where they disagree."

🎤 Caveats, say once: "GSM8K has been public since 2021, so reasoning scores are probably optimistic: the models have likely seen it."

❓ "Would you use the same model as a candidate and as the judge?" (No. And we had to, partly: Opus judges Opus. We'll show what that does.)

---

## Part 4 — The floor nobody reaches ⭐ (0:17–0:26, Luca then Olivier)

**Drawing 4 — the floor** (**d4**, redrawn in PR `board/findings-v2`: `board/d4-floor.png`)

**Luca — the human decision (0:17–0:21):**
✏️ Luca, **blue**: stick figure "owner" → box "FLOOR ≥ __%".
🎤 "Everything on this board is automation except this box. The floor is a product and risk decision, signed like an SLA."
❓ "You run a support bot. What floor for FAQ answers?" Take 2–3 answers. ✏️ Write **≥ 90% ?** in blue.
✏️ Luca, blue: "regulated → pinned Large". 🎤 "Some slices are never routed."
🎤 Handoff: "So, Olivier, which model clears 90?"

**Olivier — what the data says (0:21–0:26):**
✏️ Olivier (d4 axis 60–100): always-Opus 5.5 medium at **72.5**, best cell Sonnet 5.5 high at **76.7** (Sol judge), floor 90 dashed, "nobody reaches it ✗".
🎤 "None of our 26 configurations reaches 90% on dev. The best is Sonnet 5.5 high at 76.7%. A floor nobody reaches can't drive routing: it either blocks everything or gets quietly ignored."
❓ "Floor 90, best model 76.7. What now?"
✏️ Olivier (d4 bottom box): **FLOOR = always-Opus medium**: 72.5% Sol judge · 72.2% Opus judge · $3.81 per 360 requests · p50 4.2 s · p95 9.3 s (dev).
🎤 "So the reference becomes the model you would have paid for: always Opus 5.5 at medium effort. Every candidate is compared with it, with a 95% interval."
🎤 "And Luca doesn't pick a margin below Opus for you. That's the next part: we put every option on a curve and ask *you*."
🎤 One more finding (say, don't draw): "More reasoning didn't buy quality here: Opus low and Opus medium both score 72.5% (Sol judge, dev). Higher effort cost more and wasn't better."

---

## Part 5 — The curve: which judge, in-sample vs out of fold (0:26–0:34, Olivier + Luca)

**Drawing 5 — the decision table** (**d5**, redrawn in PR `board/findings-v2`: `board/d5-table.png`; frame pre-drawn)

✏️ Header: "vs always-Opus medium: 72.5% Sol · 72.2% Opus · $3.81".

🎤 Olivier: "Each point on our curve is a configuration: one model per predicted request type, or one model for everything, scored against always-Opus on quality, cost, p50 and p95. Two judges side by side."

**Row 1 — in-sample (the tempting one):**
✏️ "a) per type (FAQ Sonnet low / extraction Sonnet high / reasoning + out-of-scope GPT-6 Luna none)": Sol **+6.1 pp**, Opus **−4.2 pp [−7.5, −0.8]**, cost **−79%** (dev, in-sample).
🎤 "Under Sol this looks free: six points better at a fifth of the cost. Under Opus it's 4.2 points worse, and the interval excludes zero. Same answers, different judge."
❓ "Which judge do you trust?"

**Row 2 — in-sample:**
✏️ "always Sonnet medium": Sol +2.5 pp, Opus −1.1 pp [−3.3, +1.1], −65% (dev, in-sample).
🎤 "Sonnet scores above Opus under Sol on this set, and within noise of it under Opus. That's not a winner; it's a tie inside the error bars."

**Row 3 — out of fold (the one we quote):**
🎤 Luca: "And these were chosen and scored on the same 360 requests?" Olivier: "Yes. So we redo it with nested cross-validation: choose on four fifths, score on the fifth we didn't look at."
✏️ "routed Sonnet medium @0.98, out of fold": Opus judge **+0.8 pp [−0.8, +2.5]**, cost **−50%** (circle it). Sol cell "—" (selected under the Opus rule).
🎤 "The route: FAQ, reasoning and out-of-scope always go to Sonnet 5.5 medium. Extraction goes to Sonnet medium when the router is at least 0.90 confident, otherwise up to Opus medium. The @0.98 is how we selected it: each type had to reach at least 98% of Opus's quality on dev. It's a knob that traces the curve, not a margin."
🎤 Latency (say): "It's also faster: p50 3.0 against 4.2 seconds, p95 6.2 against 9.3 (dev)."
✏️ d5 bottom line: "Opus quality at half the cost holds under the strict judge; −79% holds only under the lenient judge, in-sample."
✏️ Luca: arrow from "−50%" back to the room's guess in Drawing 1. 🎤 "You guessed X%."

**The audience question (Luca):**
❓ "Here's the curve. Is X% less quality acceptable for Y% less cost and latency? Where would *you* stop?" (Luca does not answer it for them: the point is that the human picks the point on the curve.)

**The honest moment (Luca):**
🎤 "Two warnings. One: the best mixes we picked in-sample lose 1.9 to 2.9 points out of fold. That's overfitting, and it's why we don't quote them. Two: all of this is dev. The number for the slide comes from one fresh held-out run: **[HELD-OUT TBD]**. We used the held-out set once already, on 31 October, for an older version of this experiment, so the final run uses a fresh sample."

**Two corrections (Olivier):**
1. 🎤 "This table routes on the router's *predicted* type, not the label. Our router is 87.2% accurate on dev, and every number here includes its mistakes. You'll see the biggest one in Part 9."
2. 🎤 "The real metric is dollars per acceptable answer, including the router, retries, fallbacks and judging. And the saving depends on your traffic mix."

---

## Part 6 — Runtime: route or cascade, a generic router (0:34–0:40, Olivier)

**Drawing 6 — runtime** (`board/d6-runtime.png`, unchanged)

✏️ Olivier: top line first (route), then "conf. low → L", then the dotted cascade line.
🎤 Two patterns: **route first** (one model call plus a small router cost) and **cascade** (try cheap, check, escalate; escalations pay twice). "Many teams combine them."
🎤 "The fallback arrow is real in our headline route: extraction requests the router is less than 0.90 sure about go up to Opus. Up, never down."

🎤 The router is a model too, **evaluate it with the same method**:
- "We use the Strands Decider, `StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`, a 2B Qwen 3.5-based decision model running locally, so routing costs $0 in model fees. It returns a confidence with every decision."
- "We kept its request-type descriptions generic on purpose, the same rule as the prompt: no tuning to these datasets. On dev it's 87.2% accurate (314 of 360). Extraction and reasoning are perfect. FAQ is the weak spot: 42 of 120 FAQ questions get labelled out-of-scope. We didn't fix that. We show it, because it's exactly the failure you'll have too." **[VERIFY managed availability and the README calibration claim before re:Invent.]**

🎤 "And the dynamic part? We built a router that learns its threshold per request type from a judge. On our data it added nothing over the static per-type route: on reasoning the cheap tiers already match Opus, and the learning judge just adds cost. The small learning judge (Ministral 3 14B) also failed its agreement bar on every request type. So the route you see is static."

🎤 Safety rules: low confidence → fall back *up*; pin high-risk slices; Guardrails on every path; adversarial examples in the eval set. Agents: tool-calling reliability is its own slice.

❓ "Your p95 budget is 1 second. Route or cascade?" (Route.)

Handoff → Luca: "Enough drawing. Luca, show them the run."

---

## Part 7 — DEMO (0:40–0:47, Luca drives on his M4 Pro, Olivier narrates)

**What it shows:** the dev run, request by request: the router's predicted type and confidence (misroutes flagged), the model that answered, both judges' verdicts with their reasons when they disagree, cost and latency, then a summary against always-Opus. It is a **replay of recorded dev answers and verdicts: $0, offline, deterministic**. No held-out file is opened.

**Setup:** `../demo/cli.py` (rich, 120 columns), commands in `../demo/DEMO.md`. Router predictions are the Decider's cached dev predictions; answers and Sol/Opus verdicts are cached from the dev matrix.

```bash
cd demo
uv run python cli.py run --config always-opus --speed 1.0      # the reference, a few requests
uv run python cli.py run --config no-nova --rule opus --speed 1.5   # config a), the −79% per-type route
```

🎤 Luca, before Enter: "Twelve dev requests. Watch where each one goes, how sure the router is, and the two judges."
🎤 Olivier narrates while it runs:
- "MISROUTED in yellow: a bank FAQ the router called out-of-scope. Watch what the judges do with it."
- "Here Sol says PASS and Opus says FAIL: Opus wants an explicit scope statement. That's the disagreement from the board."
- At the summary: "Read the four judge rules: under Sol it's ahead of Opus, under Opus it's behind. Same requests."
❓ Before the summary panel: "Guess the saving." Then compare.

🎤 Olivier, honesty (say all three):
1. "This is a replay of the recorded dev run. Nothing is judged live."
2. "Twelve requests have huge error bars. The numbers that count are the full-dev table at the bottom: 360 requests, still dev, and the held-out run is still to come."
3. "This is the −79% route, the one that doesn't survive the strict judge. The route we'd defend is the half-cost one on the board."

**Open:** the CLI has no config for the headline route (routed Sonnet medium @0.98). Until one is added, the demo shows config a) as the cautionary contrast and the board carries the headline. Live mode (`--live`) costs money, needs Luca's OK and a spend cap, and has never been run.

### If something breaks

| Problem | Do | Say |
|---|---|---|
| Terminal / rich rendering broken | `--no-color` | — |
| Laptop down | Show the recorded artifact `../demo/artifacts/demo_no_nova.png` (or play `demo_no_nova.cast`) | "Here's the same replay, recorded." |

### Demo checklist
- Luca's M4 Pro, `uv sync` and `uv run python -m pytest -q tests/test_cli.py` the day before. Terminal font ≥ 24 pt, light theme, Do Not Disturb, no secrets on screen.
- Replay mode needs no network and no AWS credentials. Never pass `--live` on stage without a decided spend cap.
- Rehearse 5+ times; keep it to 7 minutes including the guess.

---

## Part 8 — AWS reference architecture (0:47–0:50, Olivier)

✏️ Olivier adds AWS labels under Drawing 6 and the offline loop (`board/d6-runtime.png`, `board/d8-aws-offline.png`, unchanged).

🎤 As in v6: router = a classifier or the Decider self-hosted on SageMaker, ECS or EKS (open weights, not a managed Bedrock model as of Oct 2026, **[VERIFY before re:Invent]**); policy = versioned AWS AppConfig config, changes are reviewed deployments; models on Amazon Bedrock (mind data residency with cross-Region profiles); Guardrails on every path; caching, batch and distillation stack on top and are measured the same way; Bedrock Intelligent Prompt Routing when it fits, this when you need your KPI, cross-family candidates, pinned slices and an audit trail. "Measure the router's own cost and latency."

❓ "Where would this break in your account?"

---

## Part 9 — Day 90 + who judges the judge? (0:50–0:55, Luca; Olivier draws d7b)

**Drawing 7 — the loop** (`board/d7-day90.png`, unchanged)

🎤 Luca: observe (pass rate per type, fallback rate, coverage, p95, $ per acceptable answer in CloudWatch), drift triggers (mix change, new request kind, model version or deprecation, judge or rubric change), shadow, gradual rollout with automatic rollback, versions (data · rubric · judge · model+prompt · policy).

### Discussion: Who judges the judge? What does judging cost? (≈ 3 min, Olivier draws d7b, Luca asks)

**Drawing 7b** (**d7b**, redrawn in PR `board/findings-v2`: `../board/d7b-judge.png`): Decider → Sonnet 5.5 medium $$ (FAQ, reasoning, out-of-scope; extraction when the Decider's confidence ≥ 0.90) / Opus 5.5 medium $$$ (extraction below 0.90) → answer → GPT-5.6 Sol and Opus 5.5 judge every answer → agreement; red box "judge cost counts in total cost".

🎤 Luca: "Olivier, you just showed us two judges disagreeing. Who judges the judge? And who pays for all this judging?"

1. **Who judges the judge.** 🎤 Olivier: "Two judges from two families on all 9,360 dev answers. They agree on 86.3% of verdicts, kappa 0.69. On reasoning they agree 100%. On out-of-scope only 63.4%, kappa 0.27: Sol passes 49.9% of out-of-scope answers, Opus 13.3%, because Opus wants an explicit 'this is outside my scope'."
2. **The 42 FAQs (the known failure mode).** 🎤 "Now connect it to the router. 42 of our 120 bank FAQs are labelled out-of-scope by the router. So the request type where the judges disagree most is also the one that catches the router's biggest mistake. A misrouted FAQ gets judged against an out-of-scope rubric, by two judges who don't agree on what that rubric means. Where the judges disagree is where the routing errors are."
   🎤 "We could fix this by rewriting the router's type descriptions for Banking77. We didn't: the router stays generic, like the prompt. It's on the board as a known failure mode, and it's the first thing we'd look at in your traffic."
   🎤 (If asked what the misrouted FAQs cost) "It's why the cheapest model we started with was dropped: it answered those 42 with short deflections or refusals. On the same 42, GPT-6 Luna none gets 52.4% from Opus and Sonnet low 64.3% (dev)."
3. **Self-judging.** 🎤 "Opus is the stricter judge everywhere except on its own answers, and Sol rates its own family about 10 points above Opus. Weak hints of self-preference; we can't separate them from strictness without a third judge."
4. **What judging costs.** 🎤 "Judging is a model call per answer. Having Opus re-judge every dev answer cost $67.93, more than generating all 26 configurations' answers. So judge cost counts in total cost, and the judge you choose changes the headline: −79% under one judge, −50% under the other."

❓ "Which costs more per day in your system: answering, or checking the answers?"

Rules for this segment: dev numbers only, said as dev; SIMULATED numbers are never quoted; the reference is a target the route is measured against, never "guaranteed".

---

## Part 10 — Close (0:55–1:00, Luca)

✏️ Luca, blue: circle **FLOOR = always-Opus medium** (d4) and the circled out-of-fold row on d5.
🎤 "Three questions. What is acceptable? A human decides, against the model you'd pay for, with a judge you've checked. What proves a cheaper route is acceptable? A curve, out of fold, under the strict judge, then one held-out run. How do you stay there? Observe, re-benchmark, roll out carefully."
🎤 Takeaway (tagline #3, then the one takeaway, **[DECISION: Luca]** on wording, see the one-page section).
🎤 "Monday morning: turn on invocation logging. Sample 500 requests from your biggest request type. Have humans label 200. Validate one judge, then add a second one from another family."
🎤 "Everything we drew, the demo code and the dev results are behind this QR code. **[YOUR DATA: repo URL]**"
🖥️ Credits slide before Thank you: Banking77, CUAD v1, GSM8K, CLINC150 (+oos), with their licences.

---

## Prepared answers to hard questions

1. **"The abstract says ~80%. Where is it?"** — "Under the lenient judge, in-sample, a per-type route is −79%. Under the strict judge it's 4.2 points below Opus with an interval that excludes zero, so we don't claim it. What survives the strict judge out of fold is half the cost, on dev. The final number comes from the held-out run: [HELD-OUT TBD]."
2. **"Isn't +0.8 pp with an interval from −0.8 just 'no difference'?"** — "Yes, and that's the claim: no measurable difference from always-Opus under the strict judge, at half the cost, on dev. Not 'better'."
3. **"Why trust an LLM judge?"** — "We don't by default: two families, agreement and kappa per request type, disagreements read by hand. They agree 86.3% overall and 63.4% on out-of-scope (dev)."
4. **"So Sonnet beats Opus?"** — "Under Sol, on this set and prompt, Sonnet cells score above Opus. Under Opus, always-Sonnet medium is −1.1 pp [−3.3, +1.1]. Within noise. It depends on the judge, which is the point."
5. **"Why not more reasoning effort?"** — "On dev it didn't buy quality: Opus low and medium both 72.5% (Sol judge)."
6. **"Your router misroutes a third of the FAQs."** — "42 of 120, yes, and every number includes it. We kept the router generic instead of tuning it to this dataset; in your traffic you'd measure and fix this first."
7. **"Why not let the router learn from a judge (dynamic routing)?"** — "We built it. On our data it added nothing over static per-type routing and added judging cost; the small learning judge failed its agreement bar on every type."
8. **"Is GSM8K contaminated?"** — "Probably; reasoning scores are optimistic. We say it on the slide."
9. **"You picked the config on the same data you report?"** — "The −79% row is in-sample, and we label it that way. The headline is out of fold (nested CV). The best in-sample mixes lose 1.9 to 2.9 points out of fold, which is why we don't quote them. Held-out is the real test."
10. **"Did you look at the held-out set?"** — "Once, on 31 October, for an older version of the experiment with different prompts. So the final number comes from a fresh held-out sample, run once, with everything frozen."
11. **"What does 0.98 mean? A threshold?"** — "No. It's the per-type quality target used to select the route: each type had to reach at least 98% of Opus's dev quality. The only confidence threshold in that route is 0.90, on extraction."
12. **"Latency?"** — "The half-cost route: p50 2.97 s vs 4.21 s, p95 6.17 s vs 9.29 s (dev, clean latency pass, 80 items per cell, p50/p95 only)."
13. **"What did this cost to run?"** — "$156.05 of a $200 cap for the whole dev experiment; the Opus re-judging alone was $67.93."
14. **"Why not Bedrock Intelligent Prompt Routing / caching / distillation?"** — As in v6: use it when it fits; build this for your KPI, cross-family candidates, pinned slices and audit; the others stack on top and are measured the same way.
15. **"Agents?"** — Tool-calling reliability is its own slice; loops multiply calls.
16. **"Can users trick the router into the cheap model?"** — Pinned high-risk slices, Guardrails everywhere, adversarial examples, fallback only goes up.
17. **"So the route guarantees Opus quality?"** — "No. It's measured against Opus, on dev, with an interval. The held-out run decides what we can say."

---

## Prep checklist (speakers)

| Item | Status |
|---|---|
| Title unchanged; subtitle "Cut costs within a measured quality budget" | ✅ |
| Every number on slides and board labelled "dev, 360 requests"; [HELD-OUT TBD] in place of the final number | ⏳ deck due 6 Nov |
| d4, d5, d7b redrawn with dev figures | ⏳ PR `board/findings-v2` |
| Credits slide: Banking77 (CC BY 4.0), CUAD v1 (CC BY 4.0), GSM8K (MIT), CLINC150 + oos (CC BY 3.0) | ⏳ |
| GSM8K contamination caveat on a slide | ⏳ |
| Demo on Luca's M4 Pro: `cli.py` replay rehearsed, recorded artifact as backup | ⏳ |
| Decider managed availability and README claim | 🔵 re-check before re:Invent |
| Repo URL + QR | ⏳ Luca |

---

## Open for held-out

1. **Fresh held-out sample.** The 31 Oct run already used the held-out set (old strategies, per-task prompts). Draw a fresh sample from the test splits, run it once, with everything frozen. Its number replaces every [HELD-OUT TBD].
2. **What is frozen and measured.** At least the headline route (routed Sonnet medium @0.98), always-Opus medium, and config a) as the contrast. Whether to re-freeze the whole curve without the dropped model first, and whether to run scope (a) or the whole curve (REPORT.md §10).
3. **Judge rule.** Opus only, Sol and Opus side by side, or both-must-pass, fixed before the run.
4. **Cost estimate and Luca's OK.** Paid run; re-estimate against the $200 cap ($156.05 spent), including the Opus judge.
5. **Latency** under the same rules (one region, 6 workers, warm-up discarded, p50/p95 only).
6. **[DECISION: Luca] Takeaway wording.** "Prove each cheap route clears it (lower bound ≥ floor)" conflicts with the headline: the headline route's lower bound is −0.8 pp. Luca decided on 31 Oct not to set a margin himself. Proposal: replace the rule with the audience question over the curve, "is X% less quality acceptable for Y% less cost and latency?", for Luca to confirm.
7. **Demo config.** Add a `cli.py` config for the headline route, or keep showing config a) as the contrast.
