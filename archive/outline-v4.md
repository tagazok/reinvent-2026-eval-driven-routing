# Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

AWS re:Invent 2026 · Chalk talk · 60 min · 2 speakers · Level 300–400
**v4** — full talk structure: what to say, what to draw, live demo. Reviewed 3 rounds by gpt-5.6-sol: READY.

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
| 9 | 0:50–0:55 | Day 90: stay inside the floor | A | Drawing 7 | "Name a production failure mode" |
| 10 | 0:55–1:00 | Close + questions | A | Circle the floor | Open questions |

~40 min scripted, ~20 min of audience time spread across all parts.
**If late, shorten in this order:** Part 1 (to 4 min) → Part 3 (to 7) → Part 9 (to 3) → Part 8 (to 2). **Never cut** Part 4, the demo, or the close.

### Board plan (where each drawing goes)

```
┌──────────────┬──────────────┬──────────────────┬───────────────────────┐
│ D1 problem   │ D3 evidence  │ D5 matrix        │ D6 runtime            │
│ D2 idea      │ D4 floor     │   + savings      │ D7 day-90 loop below  │
└──────────────┴──────────────┴──────────────────┴───────────────────────┘
          Parking lot = separate flip chart (or right edge of the board)
```

Pre-draw before the session: the title, the four column dividers, the EMPTY 3×3 grid for D5 (row and column labels only). Everything else is drawn live. Max 5–6 boxes per drawing.

---

## Part 1 — Intro, hook, the problem (0:00–0:06, A)

**What we're solving:** the default "biggest model for everything" — expensive and unmeasured.

🎤 Intro (30 s each): name, role, one sentence on why you care about this.

❓ Polls (show of hands):
1. "Who runs LLMs in production?"
2. "Who sends all traffic to one model?"
3. "Who knows the accuracy of their *cheapest viable* model on *their own* traffic?" → almost no hands. "That's what this hour is about."

🎤 The promise, precisely: "We'll show how to route each request to the cheapest model that is *proven* to be good enough. In our example that's about 79% cheaper **[YOUR DATA: your real result + where it comes from, or say 'illustrative']**. 'Without losing accuracy' has a precise meaning: every slice of traffic stays above a floor a human agreed on. It does not mean identical to the big model — we'll show you exactly where the gap is."

🎤 Rules: "This is a chalk talk. Interrupt us. Long questions go on the parking lot."

**Drawing 1 — the problem** (B draws while A talks)

```
   $$$  ┃██┃   100% of traffic
        ┃██┃   → Frontier model
        ┃██┃
        ┃██┃   "to be safe"
        ┗━━┛   safe? never measured
              ?% really needs it
```

✏️ B: one tall **red** bar. Label "100% → Frontier". Write "to be safe?" next to it.
🎤 A while it's drawn: "Teams pick the biggest model because it feels safe. But nobody measured whether it was needed — so it's not *safe*, it's *unknown*. And you're paying the frontier price for 'what are your opening hours?'."
❓ "What makes a request hard?" (reasoning depth, ambiguity, long context, regulated content). Then: "What % of your traffic really needs the big model?" ✏️ B writes the room's guess under the bar: "room: ~X%". **Keep it — you'll come back to it in Part 5.**

---

## Part 2 — The idea (0:06–0:08, B)

**What we're solving:** routing looks like an engineering problem; it's actually a measurement problem.

**Drawing 2 — the if-statement**

```
  request ──► [ router ] ──► small  $
                    ├──────► medium $$
                    └──────► large  $$$
                    ?
            "which branch is SAFE?"
```

✏️ B: one box "router", three arrows to small / medium / large (red $ signs). Big "?" under the router.
🎤 "A router is an if-statement. Anyone in this room can write it. The hard part is knowing which branch is *safe* for which request. That's not a routing problem. It's an eval problem. So the rest of this talk is about building the evidence."

---

## Part 3 — Evidence: data + judge (0:08–0:17, B)

**What we're solving:** you can't decide without a dataset that looks like your real traffic and a way to score answers at scale that you can trust.

**Drawing 3 — the evidence pipeline**

```
 prod logs ──► sample ──► slices: FAQ │ Extract │ Reason
   🔒 PII scrub            split: [select] [final test]
                              │
                              ▼
                        rubric + judge ⚖ ──► pass / fail
                              ▲
                        humans check judge
```

✏️ Draw left → right, in this order, talking as you go:

1. "prod logs → sample" — 🎤 "Real production traffic, not synthetic prompts. Sample it, remove duplicates."
2. 🔒 "PII scrub" — 🎤 "Governance is part of the design: consent to use prompts for evals, retention, access control. Scrub *before* storing long-term, and check the scrubbing worked. On AWS: Bedrock model invocation logging to S3 — it's off by default, per account and Region. Comprehend can *detect* PII and Guardrails can *mask* it; neither is a turnkey anonymizer, so verify."
3. "slices: FAQ │ Extract │ Reason" — 🎤 "Group traffic into slices — by task, intent or risk. The routing decision is made per slice. No slices yet? Use product intents, or cluster embeddings and have humans name the clusters."
4. "split: [select] [final test]" — 🎤 "Split now. You'll pick models on one set and *prove* the result on a set you never touched. Otherwise you'll fool yourself by picking the best of many tries."
5. "rubric + judge ⚖ → pass / fail" — 🎤 "Define 'acceptable' per slice as a rubric a business person would sign. Prefer pass/fail over a 1–10 score: easier to validate, easier to prove things about. A strong model applies the rubric — LLM-as-judge. On AWS: Bedrock Evaluations supports model-as-a-judge with custom metrics."
6. "humans check judge" (arrow up) — 🎤 "Never trust an unvalidated judge. Humans label a few hundred examples blind, per slice. The number that matters is **false passes**: the judge says pass, humans say fail. That's the error that lets a cheap model through silently. Bedrock runs the judge; it doesn't prove the judge is right for *your* data."

🎤 Judge biases (one breath): "Judges prefer longer answers, the first answer they see, and their own model family. So shuffle order, use a judge from a different family than the candidates, and version the rubric and judge — re-check them when either changes."

❓ "Would you use the same model as a candidate and as the judge?" (No — it favors itself.)

---

## Part 4 — The floor + proving it ⭐ (0:17–0:26, A then B)

**What we're solving:** "good enough" must be a human, accountable decision — and a number on 200 samples is not proof.

**Drawing 4 — floor and proof**

```
   🧍 owner ──► [ FLOOR  ≥ 90% ]        (blue)
                 regulated → pinned Large  (blue)

   Small on FAQ:  93%  on n=200
                 ├──────●
               89.4    93 (measured)
                 ▲ 95% lower bound < 90  ✗

        RULE:  LOWER BOUND ≥ FLOOR
```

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

```
               Large   Medium   Small
 FAQ    60%     97      96      93
 Extract 25%    96      94      85
 Reason 15%     95      86      70
 cost / req     1.0     0.2     0.02

 n=200: FAQ→M  Ext→M  Rea→L   = 0.32  → −68%
 n=500: FAQ→S  Ext→M  Rea→L   = 0.212 → −79%
```

✏️ B fills the grid row by row: scores in **green**, cost row in **red**.
🎤 While filling: "Each candidate is a model *plus its own prompt* — a prompt tuned for the big model often does worse on a small one, so tune per model or the comparison is unfair. Same selection set, same validated judge, several runs. Record latency and tokens too, not just pass rate. On AWS, Bedrock batch inference makes bulk runs cheap — but it's asynchronous and has no tool calling, structured output or prompt caching, so use on-demand calls when you need those."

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

```
 request ──► [ router ] ──► policy ──► S │ M │ L ──► guardrails ──► answer
              conf. low? ─────────────────► L   (fallback)

 alt (dotted):  request ──► S ──► check ✓ ──► answer
                                   ✗ ──► L        (cascade)
```

✏️ B: top line first (route), then the "conf. low → L" fallback, then the dotted cascade line underneath.

🎤 Two patterns:
- "**Route first**: a router picks the slice, the policy picks the model. One model call plus a small router cost. Best when slices are clear and latency is tight."
- "**Cascade**: always try Small, check the answer, escalate if it fails. No router, but escalated requests pay twice — in money and in latency. Best when checking is cheap, like validating extracted JSON against a schema."
- "Many teams combine them: route first, cascade only inside fuzzy slices."

🎤 The router is a model too — **evaluate it with the same method**: give it its own accuracy target on the test set. Options:
- embeddings + a small classifier
- a small LLM prompted to classify
- a **decision model** such as **Strands Decider** (open weights from Strands Labs, Oct 2026, Apache-2.0, on Hugging Face; e.g. `StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`. It picks from predefined options or rates on a scale, and returns a calibrated confidence with every decision; runs locally or as a small server). "Its README says that on unseen short tasks, answers at confidence ≥ 0.9 were right about 95% of the time. That's *their* benchmark — re-measure it on *your* slices. And the confidence threshold for fallback is itself chosen from your eval data, like everything else."

🎤 Safety rules: "Low confidence → fall back *up*, never down. Pin high-risk slices. Guardrails on every path, whatever model answers. And put adversarial examples in your eval set — users and prompt injections will try to push requests onto the cheap path."
(Adversarial routing is spoken-only — no board stroke. Don't cut it when shortening: it's a common security question.)
🎤 Agents (one sentence): "For agents, tool-calling reliability is its own slice, and since agent loops multiply calls, routing saves even more."

❓ "Your p95 latency budget is 1 second. Route or cascade?" (Route — cascades double the latency of escalated calls.)

Handoff → A: "Enough drawing. Let's run it."

---

## Part 7 — LIVE DEMO (0:40–0:47, B drives, A narrates)

**What it shows:** the policy from the board, running for real, measured on **cost and speed** — and a router you can trust because it tells you when it's unsure.

**Why this demo:** it makes the board real in 5 minutes, and it proves the speed claim: smaller models answer faster, so routing cuts latency as well as cost. Strands Decider runs on the laptop, so the routing step works without conference Wi-Fi.

### Act 1 — the router decides (≈ 1.5 min)

Terminal, large font. Decider is already running as a local server (started before the talk, model already downloaded).

```bash
M=StrandsAgents/strands-decider-2B-qwen3.5-v1-2610   # [VERIFY: latest model id in the README]

strands-decider ask $M \
  --state "What are your opening hours on Sunday?" \
  --choice "Which slice?=faq,extraction,reasoning"
# → faq (confidence = <rehearsal value>, ≥ threshold T)  → Small

strands-decider ask $M \
  --state "Compare our refund policy with the EU directive and tell me if we're compliant" \
  --choice "Which slice?=faq,extraction,reasoning"
# → reasoning (confidence = <rehearsal value>)  → Large

strands-decider ask $M \
  --state "hmm the thing from last week, can you redo it" \
  --choice "Which slice?=faq,extraction,reasoning"
# → some slice, confidence = <rehearsal value> < T  → fallback to Large
```

**Do not invent confidence values.** The README's own 3-way routing example returns 0.659, so a 2B model on 3 slices will often sit in the 0.6–0.8 range. Set the threshold **T** from your eval set (the confidence at which router accuracy on held-out data is high enough — e.g. ≥ 95%), not from a round number, and pick demo prompts whose real confidences land clearly on each side of T in rehearsal. If the 2B model is not confident enough on your slices, two options: (a) use a larger Decider (e.g. the Gemma 4 E4B variant — needs ~15 GB and ideally a GPU), or (b) ask per-slice yes/no questions (`--noul "Is this a simple FAQ about store information?"`), which are easier and usually more confident. Whichever you choose, the board point holds: the threshold came from evidence.

🎤 A: "First one: an easy FAQ, confidence above our threshold, goes to Small. Second: a compliance question, goes to Large. Third: ambiguous — the router still picks a slice, but its confidence is below the threshold, so we fall back *up* to Large. And that threshold isn't a guess: we chose it from the eval data. That confidence score is what makes the fallback arrow on the board possible."

### Act 2 — all-Large vs routed (≈ 3 min, run itself < 2 min)

❓ A first: "Guess: how much cheaper and how much faster will the routed run be?"

```bash
python demo.py --prompts final_test_50.jsonl --mode both
```

Live split-screen terminal, two columns updating as 50 held-out requests run:

```
                 ALL → LARGE        ROUTED
 requests          50 / 50          50 / 50
 cost (USD)        $0.412           $0.089     ▼ 78%
 p50 latency       2.8 s            0.9 s      ▼ 68%
 p95 latency       5.1 s            3.9 s
 pass rate (cached) 96%             94%   (floor 90 ✓ per slice)
 routing           —                S 29 │ M 13 │ L 8 (fallback 3)
 (cached) = replayed from the pre-talk judge run, NOT computed live
 router overhead included in ROUTED latency: Decider ~XX ms/decision on this laptop
```
(Numbers above are placeholders — they come from your rehearsal run. **[YOUR DATA]**)

🎤 A narrates: "Same 50 requests from the untouched test set. Left: everything to Large. Right: the policy on the board. Look at cost. And look at latency — router time included: in our tests the small models answered faster, so most users got their answer quicker. That's not guaranteed for every model or Region; measure it for yours. The p95 drops less, because the hard requests still go to Large — by design."
🎤 B (honesty): "Cost and latency are live. The pass-rate line is *not* live: it's replayed from our judge run on these same 50 requests before the talk — judging 100 answers live would take too long. Those judge results are in the repo."
🎤 A: "Scale that to your monthly bill: **[YOUR DATA: e.g. X M requests/month → $Y saved]**."

### Demo build spec (what `demo.py` must do)

- Inputs: `final_test_50.jsonl` (prompt, true slice, cached judge verdict per model), `policy.json` (slice → model ID, confidence threshold, fallback model).
- Router: call the local Decider server (`/v1/systemone`, one `choice` question with the slice names); below the threshold → fallback model.
- Models: Bedrock Converse API (`boto3 bedrock-runtime converse`), one small / medium / large model of your choice. Measure wall-clock latency per call; cost = real token usage from the response × the on-demand price table in `prices.json` **[YOUR DATA: current Bedrock prices + date]**.
- Run both modes concurrently (e.g. 5 workers each) so the run takes < 2 min.
- Output: the two-column live table above (e.g. Python `rich`), plus the routing histogram.
- Include the router's own latency in the "routed" latency (honest overhead).
- `--offline` flag: replays a recorded run from `recorded_run.json` with the same timing, for when the network fails.

### Demo safety checklist

- Pre-download the Decider model; start the server before going on stage; test `ask` once backstage.
- Use a dedicated AWS demo account with a budget alarm; check model access in that Region.
- Terminal font ≥ 24 pt, dark-on-light theme, no notifications (Do Not Disturb), no secrets on screen.
- Backups, in order: `--offline` replay → screen recording of a rehearsal run → screenshot of the final table.
- Rehearse the demo 5+ times; keep it to 7 minutes including the guess (Act 1 ≈ 1.5, guess ≈ 0.5, Act 2 ≈ 3, buffer 2). If it overruns, Part 8 absorbs it (cuttable to 2 min).
- **Measure the router on the demo laptop and write the number into the script** ("Decider adds ~XX ms here"). README reference points for the 2B model: ~153 ms median on an M3 Pro Mac, ~115 ms on an RTX 3090 GPU; one CPU server example shows 489 ms. On Apple silicon use `--device mps` (or `mlx` when available) — not CPU.
- **Decision rule:** if in rehearsal routed p50 is not clearly below all-Large p50, drop the speed claim and present the demo as cost-only. Don't defend a number the room can see is wrong.
- Pre-warm the Decider server with one throwaway `ask` during the Part 6 → 7 handoff (the first call is slower than the warm median).

---

## Part 8 — AWS reference architecture (0:47–0:50, B)

**What we're solving:** "how do I build this in my account on Monday?"

✏️ B adds small AWS labels **under** the boxes of Drawing 6, and one line for the offline loop:

```
 router            policy            S │ M │ L          guardrails
 (Decider on       (AppConfig,       (Amazon            (Bedrock
  SageMaker/ECS)    versioned)        Bedrock)           Guardrails)

 offline: invocation logs → S3 → Athena → human labels → Bedrock Evaluations → benchmark (Step Functions) → new policy → reviewed AppConfig deploy
```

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

**Drawing 7 — the loop** (under Drawing 6)

```
     observe ──► drift? ──► re-benchmark (shadow) ──► reviewed rollout
        ▲                                                   │
        └──────────── alarm → rollback ◄────────────────────┘
   versions:  data · rubric · judge · model+prompt · policy
```

✏️ A draws the loop and writes the versions line underneath.
🎤 Talk track:
- "**Observe**: sample live traffic per route, judge it, publish metrics to CloudWatch — pass rate per slice, fallback rate, coverage, p95, dollars per acceptable answer. Alarm *before* a slice gets close to its floor. This is a pattern you build; Bedrock Evaluations doesn't alarm on production for you."
- "**Drift triggers**: traffic mix changes, a new kind of request after a product launch, a new model version or a deprecation, a judge or rubric change. Each one triggers a re-benchmark — plus a regular schedule."
- "**Rollout**: new candidates run in shadow on live traffic first. A new policy goes out gradually with AppConfig deployment strategies and rolls back automatically on alarm. Policy changes are reviewed — the floor owner signs."
- "**Versions**: every routing decision can be traced back to the data, rubric, judge, model+prompt and policy that approved it. That's your audit answer."

❓ "Name a production failure mode we haven't covered." (Write good ones on the parking lot.)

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

```
┌────────────────┬──────────────────────┬──────────────────┬─────────────────────────────┐
│ ┃██┃ 100%→Big  │ logs→sample→slices   │      L   M   S    │ req→[router]→policy→S│M│L   │
│ ┃██┃ room:~X%   │ 🔒   [select][test]   │ FAQ 97 (96) 93→◯ │  conf low → L               │
│                │       rubric+judge ⚖  │ Ext 96 (94) 85    │  ...S→check→L (cascade)     │
│ req→[router]→? │       ▲ humans        │ Rea(95) 86  70    │  AWS labels under boxes     │
│                │ 🧍→[FLOOR ≥90%] blue  │ −68% → −79%       │ observe→drift→shadow→rollout│
│                │  93% n=200 ├─┼─┤ ✗    │                   │   ▲──── alarm/rollback ─┘   │
│                │ LOWER BOUND ≥ FLOOR   │                   │ versions d·r·j·m·p          │
└────────────────┴──────────────────────┴──────────────────┴─────────────────────────────┘
```

---

## Prepared answers to hard questions

1. **"How is this 'without losing accuracy' if the average drops 3 points?"** — "Every slice stays above a floor the owner approved, proven with a lower bound. The average went from 96.45 to 93.55 and we showed it on purpose. If that's not acceptable, the floor should be higher."
2. **"Your table assumes you know the slice."** — "Right — that's why the policy is approved only after the full runtime path, router errors included, runs on the untouched test set. We report router accuracy, fallback rate and coverage."
3. **"Why trust an LLM judge?"** — "We don't by default: blind human labels per slice, focus on false passes, shuffled order, different model family, versioned rubric, re-validated on change. High-risk slices keep humans."
4. **"How many examples do I need?"** — "Depends how close to the floor. 93% against 90: 200 isn't enough, ~300 just passes, 500 is comfortable. Correlated requests need more — clustered bootstrap."
5. **"Why not Bedrock Intelligent Prompt Routing / caching / distillation?"** — "Use the managed router when it fits. Build this for your own KPI, a proven floor, cross-family candidates, pinned slices and auditability. Caching, batch and distillation stack on top and are measured the same way."
6. **"Where does the 80% come from?"** — **[YOUR DATA]** workload, baseline, token mix, price date, fallback rate, period — or "illustrative; here's how it depends on the mix".
7. **"Latency?"** — "It's a constraint in the policy: a candidate must clear the floor *and* the p95 budget. The demo showed median latency drops because small models are faster; the router's own time is counted."
8. **"How often do you re-benchmark?"** — "On a schedule, and on every trigger: new model, deprecation, mix shift, judge change, online alarm."
9. **"Agents?"** — "Tool-calling reliability is its own slice; decide per step or per conversation; loops multiply calls, so savings grow."
10. **"Can users trick the router into the cheap model?"** — "Pinned high-risk slices, Guardrails everywhere, adversarial examples in the eval set, and fallback only goes up."
11. **"Is Strands Decider production-ready?"** — "It's new, open source, from Strands Labs. Treat it like any candidate router: benchmark it on your slices, measure calibration, and compare it to an embeddings classifier. We showed it because its confidence score maps directly to the fallback rule."
12. **"What does the eval pipeline cost?"** — "Human labeling plus judge runs on a few thousand examples — a one-off cost per benchmark cycle, small next to a monthly saving on production traffic. **[YOUR DATA: your actual eval cost]**"

---

## Prep checklist (speakers)

| Item | Why |
|---|---|
| Real source for the ~80% (workload, baseline, period) — or label it illustrative | First hard question you'll get |
| Reference repo / blog + QR code | The abstract promises an implementable architecture |
| Title / abstract still editable? Ask your re:Invent content lead | "Cut Costs Within a Measured Quality Budget" is easier to defend; if locked, the minute-1 definition covers it |
| Build + rehearse the demo; record a backup run | Part 7 |
| Decider: confirm model ID, install, measure latency on the demo laptop, calibrate threshold T on your eval set, re-check managed availability | Parts 6–8 |
| Replace the matrix and traffic mix with your data | Part 5 |
| Speaker names, who answers which question type (A business/governance, B technical/AWS) | Avoid both answering |
| Room check: whiteboard size, flip chart, 2 speaker mics + audience mic, screen for the demo | Board and demo |
| 2 full rehearsals on a real whiteboard with a timer; photograph the final board | Timing + backup |
