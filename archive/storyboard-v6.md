# Storyboard, 6 Nov slide list and open items — follows `outline-v7.md`

COM322 · *Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy* · Chalk talk · 60 min · **Level 300** (catalog: "300 - Advanced")
Wed 2 Dec 2026, 16:30–17:30 PT (= Thu 3 Dec, 01:30–02:30 Rome) · Caesars Forum, Level 1, Alliance 305 · 88 seats · not recorded, not replayable (catalog `replayable: false`)

**What this is:** the beat-by-beat companion to **`outline-v7.md`** (2 Nov; it replaces `outline-v6.md`, commit `a38b4ae`, which is kept unchanged for reference). The outline is the talk plan: talk track, drawings, demo, prepared answers. This file adds:

1. the **[speaker mapping](#speaker-mapping)**,
2. a beat-by-beat **[Storyboard](#storyboard)** (34 rows + 32b) tied to the outline's Parts 1–10 and timings,
3. the **[Slide list for the 6 Nov deck](#slide-list-for-the-6-nov-deck)** (12 main + 2 hidden backups),
4. **[Remaining parts / open items](#remaining-parts--open-items)**: what v7 resolved from the v6 contradictions, open decisions, logistics/deadlines.

Every number in this file is measured on the **dev set (360 requests)** and comes from `RESULTS.md`, `REPORT.md`, `DECISIONS.md`, `DISCUSSION.md` and `demo/data/generic/report.md`; headline-route latency from `demo/data/generic/frontier.dev.opus_only.json`. Every number is said as "dev" on stage. **[HELD-OUT TBD]** marks where the final number from the one fresh held-out run goes (not run yet). Dev numbers are never presented as final, nothing is "guaranteed", and SIMULATED figures are never results. Board drawings d4, d5 and d7b are redrawn in PR #4 (`board/findings-v2`); this file references them by name and does not edit `board/`. **[VERIFY]** = check, **[DECIDE]** = Luca/Olivier decision.

---

## Speaker mapping

| Person | Covers |
|---|---|
| **Luca Bianchi**, Chief Technology and Innovation Officer, Associazione comPVter APS (as in the catalog). Leads content. | Part 1 (lead), Part 4 first half (floor, blue marker), Part 5 audience question + honest moment, **Part 7 drives the demo on his M4 Pro**, Part 9 (asks), Part 10; Q&A on governance, ops and the experiment |
| **Olivier Leplus**, Senior Developer Advocate, AWS (Paris) | Draws d1, Parts 2, 3, 4 second half (data), 5 (table + corrections), 6, 7 (narrates), 8, 9 (draws d7b); Q&A on AWS, runtime and stats |

- The demo is the `demo/cli.py` replay on Luca's M4 Pro (decision 24). [DECIDE] at DR1 whether Olivier wants a short live-coding moment (e.g. showing `route()` in `demo/event_router.py` at the Part 6 → 7 handoff, at most once).
- Luca owns the **blue marker** (blue = human decisions only): the floor in d4 and the circles at the close.

---

## Storyboard

One row per beat. The parts and times follow the **Timeline in `outline-v7.md`** (Parts 1–10). **SCREEN** = slide id (see the [slide list](#slide-list-for-the-6-nov-deck)), `LAPTOP` (Luca's terminal) or `blank` (projector muted / black slide, so all eyes go to the board). **BOARD** = what gets added in that beat (dN.k = drawing N, stroke k as numbered in `board/dN-*.png`). L = Luca, O = Olivier.

| # | Time | Part | Speaker | SCREEN | BOARD (added) | What's said (one line) | Room | Transition cue |
|---|---|---|---|---|---|---|---|---|
| 1 | 0:00–0:01 | 1 Intro | L | S01 Title | (pre-drawn: title, 5 columns, empty d5 grid) | "The agenda says 'without losing accuracy'; our slide says 'within a measured quality budget'. By the end you'll see why that's the honest version." | — | L: "Who are we?" → S02 |
| 2 | 0:01–0:02 | 1 Intro | L, then O | S02 Speakers | — | 30 s each: name, role, why we care about this. | — | O: "Before we draw anything, a few questions for you." → S03 |
| 3 | 0:02–0:03 | 1 Hook | L | S03 Three questions | — | Three polls; "almost nobody knows their cheapest viable model's accuracy: that's this hour." Rules: interrupt us, long questions go on the parking lot. | ✋ 3 polls | L walks to the board side; O picks up the red marker |
| 4 | 0:03–0:05 | 1 Problem | L talks, O draws | S04 Hook (or blank [DECIDE]) | d1.1 red bar "100% → frontier"; d1.2 "to be safe?" | "It's not *safe*, it's *unknown*. And you pay frontier prices for 'what are your opening hours?'." | ❓ "What makes a request hard?" | — |
| 5 | 0:05–0:06 | 1 Problem | L, O writes | S04 | d1.3 "room guess: ~__%" (write the room's number) | "Keep that number. We'll come back to it in 20 minutes." | ❓ "What % of your traffic really needs the big model?" | Screen → blank; L: "So why doesn't everyone route?" → O |
| 6 | 0:06–0:08 | 2 Idea | O | blank | d2: router box, 3 arrows S/M/L with red $, big "?" | Tagline #1: "A router is an if-statement. Knowing which branch is safe is an eval problem." | — | O: "So the rest is about building the evidence." |
| 7 | 0:08–0:10 | 3 Evidence | O | blank | d3.1 prod logs → sample; d3.2 🔒 PII scrub | Real traffic, not synthetic prompts. Governance is part of the design; invocation logging is off by default. | — | — |
| 8 | 0:10–0:12 | 3 Evidence | O | blank | d3.3 slices FAQ │ Extract │ Reason | Decide per slice; no slices yet → use intents, or cluster and let humans name the clusters. | ❓ (optional) "How would you slice your traffic?" | — |
| 9 | 0:12–0:13 | 3 Evidence | O | blank | d3.4 split [select] [final test] | "Split now, or you'll fool yourself by picking the best of many tries." | — | — |
| 10 | 0:13–0:15 | 3 Evidence | O | blank | d3.5 rubric + judge ⚖ → pass/fail | Binary rubric; **one generic system prompt for every model and request type** (per-task prompt fixes rejected, decision 28). Four public datasets stand in for four request types (credits on S10b). | — | — |
| 11 | 0:15–0:17 | 3 Evidence | O | blank | d3.6 blue stick figure "humans check the judge → count FALSE PASSES" | Judge biases: length, position, own family. Two judges from two families (GPT-5.6 Sol, Opus 5.5) on all 9,360 dev answers. GSM8K caveat: public since 2021, likely contaminated. Optional 15 s real example: our first rubric failed a correct IBAN because its spaces were removed. | ❓ "Same model as candidate and judge?" | O hands the blue marker to L: "Who decides what 'good enough' is?" |
| 12 | 0:17–0:19 | 4 Floor | L | blank | d4.1 owner → box "FLOOR ≥ __%" (blue, empty) | "Everything on this board is automation except this box. It's a person, signing like an SLA." | — | — |
| 13 | 0:19–0:21 | 4 Floor | L | blank | write "≥ 90% ?" in the box; d4.2 "regulated → pinned to Large" | Floors differ per slice; some slices are never routed. | ❓ "Support bot: what floor for FAQ?" (2–3 answers) | L: "But how do we know a model is *above* the floor?" → O |
| 14 | 0:21–0:23 | 4 Proof | O | blank | d4.3 axis 60–100: Opus 72.5, best cell Sonnet 5.5 high 76.7 (Sol judge), floor 90 dashed, "nobody reaches it ✗" | "No model reaches 90% on our dev set (360 requests). A floor nobody reaches cannot drive routing." | ❓ "Floor 90, best model 76.7: what now?" | — |
| 15 | 0:23–0:26 | 4 Proof | O | blank | d4.4 big box "FLOOR = always-Opus medium": 72.5% Sol judge · 72.2% Opus judge · $3.81 / 360 req · p50 4.2 s · p95 9.3 s | The floor becomes the model you would have paid for; every candidate is compared with it, with a 95% CI. | — | O: "So which config matches Opus, and for how much less?" |
| 16 | 0:26–0:28 | 5 Table | O | blank | d5.1 fill pre-drawn grid: Sol judge / Opus judge (green), cost (red), vs always-Opus medium | "Each point is a configuration: one model per *predicted* request type, or one model for everything, with **the same generic prompt**." Also: more reasoning didn't buy quality (Opus low = medium = 72.5%, Sol judge, dev). | — | — |
| 17 | 0:28–0:30 | 5 Table | O + L | blank | d5.1 IN-SAMPLE rows: a) per type (FAQ Sonnet low / extraction Sonnet high / reasoning + OOS GPT-6 Luna none) Sol +6.1 pp, Opus −4.2 pp [−7.5, −0.8], −79%; always Sonnet medium Sol +2.5, Opus −1.1, −65% | The two judges disagree on the same config: −79% looks free under Sol and costs 4 points under Opus. | ❓ "Which judge do you trust?" | O: "And chosen on one half, scored on the other?" |
| 18 | 0:30–0:31 | 5 Table | O, then L | blank | d5.2 OUT OF FOLD (nested CV): routed Sonnet medium @0.98, Opus judge +0.8 pp [−0.8, +2.5], −50% (circled); d5.3 bottom line; L draws an arrow from −50% back to the d1 room guess | "Opus quality at half the cost holds under the strict judge; −79% holds only under the lenient judge, in-sample." Dev set, 360 requests. | (callback to the room's guess) | — |
| 19 | 0:31–0:32 | 5 Honest | L | blank | — | Audience question over the curve: "Is X% less quality acceptable for Y% less cost and latency?" Then: "Under the strict judge, the −79% config is 4.2 points below Opus and the CI excludes zero. The in-sample best mixes lose 1.9–2.9 pp out of fold. All dev; final number [HELD-OUT TBD]." | ❓ "Where on the curve would *you* stop?" | L: "Olivier, two corrections the experts here are waiting for." |
| 20 | 0:32–0:34 | 5 Corrections | O | blank | — | (1) The table routes on the Decider's *predicted* type (87.2% on dev); every number includes its misroutes. (2) $/acceptable answer incl. router, retries, fallbacks and judging; the traffic mix drives the saving. | — | O: "So how does this run per request?" |
| 21 | 0:34–0:36 | 6 Runtime | O | blank | d6.1 request → router → policy → S\|M\|L → guardrails → answer | Route first: one model call plus a small router cost. | — | — |
| 22 | 0:36–0:37 | 6 Runtime | O | blank | d6.2 red "confidence low → fallback UP to L"; d6.3 dotted cascade S → check → ✗ → L | Cascade pays twice on escalation. In the headline route the fallback is real: extraction with Decider confidence < 0.90 goes up to Opus medium. | — | — |
| 23 | 0:37–0:39 | 6 Runtime | O | blank | — (spoken) | The router is a model too: Strands Decider 2B (Qwen 3.5, local, $0), generic type descriptions, 87.2% on dev; 42 of 120 FAQs go to out-of-scope (known failure mode, not fixed). Dynamic routing added nothing over static on our data. Fallback up, never down; pin risky slices; adversarial examples; agents = own slice. | ❓ "p95 budget 1 s: route or cascade?" | — |
| 24 | 0:39–0:40 | 6→7 | O, L | blank → LAPTOP | — | L opens the terminal (replay mode, no network) while O recaps d6 in one sentence. Tagline #2. | — | O: "Enough drawing. Luca, show them the run." |
| 25 | 0:40–0:41 | 7 Demo | L | S05 Demo setup (20 s) → LAPTOP | — | "A replay of our recorded dev run, $0: the router's prediction and confidence, the model that answered, both judges, cost and latency." | — | L switches to the terminal |
| 26 | 0:41–0:42:30 | 7 Reference | L drives, O narrates | LAPTOP `cli.py run --config always-opus` | (point at d4 FLOOR box) | A few requests on always-Opus medium: the reference every point is compared with. | — | L: "Now the cheap per-type route." |
| 27 | 0:42:30–0:43 | 7 Guess | L | LAPTOP (command typed, not run) | — | "Twelve dev requests through config a), judged by Opus. How much cheaper than always-Opus?" | ❓ Guess the saving (take 2–3) | L presses Enter |
| 28 | 0:43–0:46 | 7 Run | L drives, O narrates | LAPTOP `cli.py run --config no-nova --rule opus` (S06 / `demo/artifacts/demo_no_nova.png` if the laptop fails) | (point at d5 in-sample row) | O points out MISROUTED rows (FAQ → out-of-scope) and Sol PASS / Opus FAIL disagreements; summary reads the four judge rules. Read the screen; don't recite numbers. | (compare to the guesses) | O: "What should they *not* believe?" |
| 29 | 0:46–0:47 | 7 Honesty | O, then L | LAPTOP (summary frozen) | — | O's three honesty lines: replay of recorded dev answers and verdicts, nothing judged live; 12 requests have huge error bars, the full-dev numbers are on the board; this is the −79% route that doesn't survive the strict judge, the half-cost route on d5 is the one we defend. L: "Run this on 500 requests from your own logs." | — | O: "So how do you build this in your account?" → S07 |
| 30 | 0:47–0:50 | 8 AWS | O | S07 AWS reference architecture | grey AWS labels under d6 (Decider on SageMaker/ECS, AppConfig, Bedrock, Bedrock Guardrails); d8 one line under d6: logs → S3+Athena → **human labels** → Bedrock Evaluations → benchmark (Step Functions) → new policy → **reviewed AppConfig deploy** | Decider is open weights, not a managed Bedrock model [VERIFY before re:Invent]; why not Intelligent Prompt Routing; caching/batch/distillation stack. | ❓ "Where would this break in your account?" | O: "Day 1 is easy. Luca, day 90?" → screen blank |
| 31 | 0:50–0:53 | 9 Day 90 | L | blank | d7.1 observe → drift? → re-benchmark (shadow) → reviewed rollout; red "alarm → automatic rollback" | Observe per slice, drift triggers, shadow, gradual rollout with AppConfig, rollback on alarm. | — | — |
| 32 | 0:53–0:55 | 9 Day 90 | L | S08 Day 90 (as the photo slide) | d7.2 "versions: data · rubric · judge · model+prompt · policy" | "Every routing decision traces back to the evidence that approved it. That's your audit answer." | ❓ "Name a failure mode we haven't covered." (to the parking lot) | L: "Let's close." → S09 |
| 32b | 0:53–0:55 (takes beat 32's room time) | 9 Who judges the judge? | O draws, L asks | blank | d7b (column 5, under d7): route = routed Sonnet medium @0.98 (the d5 headline): Decider → Sonnet 5.5 medium $$ (FAQ, reasoning, out-of-scope; extraction when the Decider's confidence ≥ 0.90) / Opus 5.5 medium $$$ (extraction with confidence < 0.90) → answer → two judges, GPT-5.6 Sol and Opus 5.5, on every answer; agree 86.3% (kappa 0.69); out-of-scope only 63.4% (kappa 0.27), OOS answers passed Sol 49.9% vs Opus 13.3%; grey notes: 0.98 is the per-type quality target vs Opus, not a confidence cut; Nova Micro dropped (Opus passed 16.7% of its answers on the 42 misrouted FAQs); red "judge cost counts in total cost". Dev, 360 requests. | "Who judges the judge, and who pays for the judging?" Two judges from two families; where they disagree is where the routing errors are. Judge cost inside total cost. Never "guaranteed". | ❓ "Answering or checking the answers: which costs more per day?" (replaces beat 32's failure-mode question if late) | L: "Let's close." → S09 |
| 33 | 0:55–0:57 | 10 Close | L | S09 Takeaways | blue: circle FLOOR (d4.1) and "FLOOR = always-Opus medium" (d4.4) | Three answers + the one takeaway (tagline #3, wording **[DECISION: Luca]**, see O-20) + "Monday morning: turn on invocation logging, sample 500, label 200, validate one judge, add a second from another family." | — | → S10 |
| 34 | 0:57–1:00 | 10 Q&A | L + O | S10 Resources/QR → S10b Dataset credits → S11 Thank you + survey | (photo of the final board = board-plan with d1–d8 and d7b filled) | "The demo code, results and board drawings are behind this QR." Clear the parking lot, open questions. "Please fill in the session survey." | Open questions | Time's up: S11 stays on |

**34 beats + 32b.** Screen time: about 10 minutes on slides, about 7 on the laptop, the rest blank. The board is the main medium; the screen supports the open and the close, carries the demo, and holds the AWS slide for photos.

---

## Slide list for the 6 Nov deck

Use the **official re:Invent 2026 template**. Chalk-talk minimal: **12 main slides + 2 hidden backup slides**. The agenda title can't change; slides only *add* the precise subtitle. All visuals come from files already in this repo. **Due 6 Nov** (non-launch-dependent deadline; 13 Nov only applies to launch-dependent sessions [VERIFY which applies]).

| id | Title | Content (bullets) | Visual source | Speaker-notes line |
|---|---|---|---|---|
| **S01** | Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy | • Subtitle: **"Cut costs within a measured quality budget"** • COM322 · Chalk talk · Level 300 • Luca Bianchi · Olivier Leplus | Template title layout (no image) | "The agenda says 'without losing accuracy'; this subtitle is the honest version of the same promise." |
| **S02** | Your speakers | • **Luca Bianchi**, Chief Technology and Innovation Officer, Associazione comPVter APS • **Olivier Leplus**, Senior Developer Advocate, AWS [VERIFY exact title/photo with Olivier] • [DECIDE] AWS Hero badge for Luca if the template has one | Headshots (Heroes photo set / Olivier's) | "30 seconds each: who we are and why we care about routing." |
| **S03** | Three questions for this hour | • What does "acceptable" mean? → KPI, judge (and who judges the judge), reference • What proves a cheaper configuration is acceptable? → a quality/cost/latency curve vs the reference, out of fold, then one held-out run • How does production stay acceptable? → runtime, monitoring, rollback • Chalk talk: interrupt us; long questions → parking lot | Text only | "Show of hands first: who runs LLMs in production? All traffic to one model? Knows the accuracy of their cheapest viable model?" |
| **S04** | "To be safe"? *(optional hook, [DECIDE])* | • 100% of traffic → frontier model • Never measured • *What % of your traffic really needs it?* | `board/d1-problem.png` (or a plain single question on the slide) | "If we keep it, it only holds the question while Olivier draws d1. Otherwise go blank." |
| **S05** | Demo setup (dev replay) | • Replay of the recorded **dev** run (360 requests from Banking77, CUAD v1, GSM8K, CLINC150 oos), $0, offline • Router: Strands Decider 2B (Qwen 3.5, local), generic type descriptions, 87.2% on dev • Same generic prompt for every model • Judges: GPT-5.6 Sol and Claude Opus 5.5 on every answer • Reference: always Opus 5.5 medium • On screen: config a) per type (FAQ Sonnet 5.5 low / extraction Sonnet 5.5 high / reasoning + out-of-scope GPT-6 Luna none) | Text + small d6 crop (`board/d6-runtime.png`) | "Nothing is judged live: answers and verdicts are the recorded dev run." |
| **S06** | Demo backup: config a) under the Opus judge (dev replay) | • Backup only, shown if the laptop fails • Recorded `cli.py` replay: misroutes flagged, Sol vs Opus verdicts, summary vs always-Opus under four judge rules • Full dev (360): Sol +6.1 pp, Opus −4.2 pp [−7.5, −0.8], −79% cost, in-sample • Not a production claim; final number [HELD-OUT TBD] | `demo/artifacts/demo_no_nova.png` | "Same replay, recorded. This is the cautionary contrast; the half-cost route is on the board." |
| **S07** | Reference architecture on AWS | • Runtime: request → router (Decider on SageMaker / ECS / EKS, or a classifier) → policy (AWS AppConfig) → Amazon Bedrock S/M/L → Amazon Bedrock Guardrails • Low confidence → fallback **up** • Offline loop: invocation logs → S3 + Athena → **human labels** → Bedrock Evaluations → benchmark (Step Functions) → new policy → **reviewed AppConfig deployment** • Blue = a human decides | `board/d6-runtime.png` + `board/d8-aws-offline.png` (redraw in AWS icons [DECIDE]) | "Decider is open weights, not a managed Bedrock model as of Oct 2026 [VERIFY right before re:Invent]." |
| **S08** | Day 90: stay inside the floor | • Observe: pass rate per slice, fallback rate, coverage, p95, $ per acceptable answer (CloudWatch) • Drift triggers → re-benchmark in shadow • Gradual rollout, automatic rollback on alarm • Versions: data · rubric · judge · model+prompt · policy | `board/d7-day90.png` | "Shown after the board version so people can photograph it." |
| **S09** | Takeaways | • Measure first. A human sets the floor. Prove each cheap route clears it (**lower bound ≥ floor**). Then let the data pick the model. **[DECISION: Luca]** this rule conflicts with the headline (the headline route's lower bound is −0.8 pp vs always-Opus); proposal in O-20 • "Without losing accuracy" = no measurable loss vs always-Opus under the strict judge, with a CI (dev; [HELD-OUT TBD]), not identical answers • Monday: turn on invocation logging · sample 500 requests · label 200 · validate one judge, add a second from another family | Text (d4 "FLOOR = always-Opus medium" box as an accent, optional) | "Say the one takeaway slowly; it's the third time the tagline comes back." |
| **S10** | Resources | • Reference repo: demo, results, board drawings **[Luca to supply URL]** • QR code **[placeholder]** • Strands Decider (Hugging Face) · Bedrock Evaluations · Bedrock pricing page [links VERIFY] | QR image (generate once the URL exists) | "Everything we drew today is behind this QR." |
| **S10b** | Dataset credits | • Banking77 (PolyAI, CC BY 4.0) • CUAD v1 (The Atticus Project, CC BY 4.0) • GSM8K (OpenAI, MIT) • CLINC150 + oos (CC BY 3.0) • Links as in `RESULTS.md` §1. GSM8K caveat: public since 2021, reasoning scores likely optimistic | Text only | "The CC BY licences require this slide." |
| **S11** | Thank you | • Luca Bianchi · Olivier Leplus (contact / social handles [DECIDE]) • Please complete the session survey in the AWS Events app | Template thank-you/survey layout | "Leave this up during Q&A." |
| *X1 (hidden)* | Backup: decision table (dev, 360 requests) | • d5 complete: in-sample config a) Sol +6.1 / Opus −4.2 pp at −79%; always Sonnet medium +2.5 / −1.1 pp at −65%; out of fold routed Sonnet medium @0.98 Opus +0.8 pp at −50% | `board/d5-table.png` | "Only if the whiteboard is unusable or the room is too big to read it." |
| *X2 (hidden)* | Backup: floor (dev, 360 requests) | • FLOOR ≥ 90%? nobody reaches it (best cell 76.7%) • FLOOR = always-Opus medium: 72.5% Sol / 72.2% Opus, $3.81 per 360, p50 4.2 s / p95 9.3 s | `board/d4-floor.png` | "Same: board backup only." |

Notes for the deck:
- Every slide id in the storyboard (S01–S11, S10b) appears above. X1/X2 are hidden and only used if the board fails.
- No customer logos, no company pitches, no "~80%" anywhere in the deck. Every number labelled "dev"; [HELD-OUT TBD] where the final number goes.
- If the reviewers want an "agenda" slide, S03 is it.
- [DECIDE] `cli.py` has no config for the headline route (routed Sonnet medium @0.98). Either add one before DR2, or keep the demo on config a) as the contrast and leave the headline on the board (O-21).

---

---

## Remaining parts / open items

Legend: ✅ **resolved** (the repo already decides it) · 🟡 **[DECIDE]** for Luca/Olivier · 🔵 **[VERIFY]** · ⚠️ **contradiction** between `outline-v6.md` and the repo data.

### A. v6 contradictions: status in v7

The v6 contradictions C-1…C-9 were about the 15 Oct 50-request synthetic demo (`demo.py act1/act2`) and the illustrative board numbers. `outline-v7.md` removes that demo and those numbers, so most are superseded rather than fixed.

| id | v6 issue | Status in v7 |
|---|---|---|
| C-1, C-3, C-4, C-6, C-8 | 50-request demo: "held-out" label, router latency, per-request failures, per-slice floors | ✅ superseded: the demo is now the `cli.py` replay of the dev run; no 50-request numbers remain in the talk |
| C-2 | Level 300–400 | ✅ Level 300 |
| C-5 | "Clustered bootstrap / sizing calculator in the repo" | ✅ `demo/bootstrap.py` and `demo/sizing.py` now exist; v7 no longer cites the sizing line |
| C-7 | Decider README calibration claim | 🔵 still [VERIFY] (outline-v7 Part 6) |
| C-9 | Free disk space on the laptop | ✅ moot: Luca's M4 Pro, replay mode |

Kept from v6 and still true: the IBAN story (request #38 failed under rubric v1 because the spaces were removed and passed under v2; 46 of 150 verdicts flipped from rubric v1 to v2).

**Number mismatches between the source files (report, don't fix here):**
- Frozen per-type@0.92 out-of-fold CI: [−3.9, +5.3] in `REPORT.md` §7.1, `DECISIONS.md` and `DISCUSSION.md` §13 vs [−3.9, +5.6] in `RESULTS.md` §5, `REPORT.md` §7.4 and `DISCUSSION.md` §16. Not used on stage.
- `RESULTS.md` conclusion 4 ("Sonnet beats Opus") holds only under the Sol judge; under Opus, always Sonnet medium is −1.1 pp [−3.3, +1.1]. v7 never calls Sonnet an unqualified winner.
- Headline-route latency (p50 2.97 s / p95 6.17 s vs 4.21 / 9.29 s) is only in `demo/data/generic/frontier.dev.opus_only.json` (and the identical `frontier.dev.no_nova.opus_only.json`), not in `RESULTS.md` or `REPORT.md`.
- `DECISIONS.md` Open still lists the per-type@0.92 "−80%" talk decision; superseded by the v7 framing.

### B. Content decisions

| id | Item | Status | Resolution / what's needed |
|---|---|---|---|
| O-1 | "~80% cost reduction" in the catalog abstract | ✅ | Not claimed. Headline: Opus quality at half the cost under the strict Opus judge (routed Sonnet medium @0.98, out of fold, +0.8 pp [−0.8, +2.5], −50%, dev). −79% appears only as the cautionary contrast (lenient judge, in-sample). "~80%" is not on any slide (prepared answer #1). |
| O-2 | "Without losing accuracy" | ✅ | No measurable quality loss vs always-Opus medium under the strict judge, with a 95% CI, on dev; final number [HELD-OUT TBD]. Not "identical", never "guaranteed". |
| O-3 | Public datasets vs "harvest a production eval dataset" in the abstract | 🟡 | Say it in Part 3: the method starts from production logs; on stage four public datasets stand in for four request types. |
| O-4 | Agenda title locked | ✅ | S01 subtitle: "Cut costs within a measured quality budget". |
| O-5 | Level | ✅ | 300. |
| O-6 | Held-out | 🟡 Luca | The 31 Oct run already used the held-out set. The final number comes from a fresh held-out sample, run once (see "Open for held-out" in `outline-v7.md`). |
| O-7 | Headline latency | ✅ | p50 2965.8 ms vs 4209.75 ms (−29.5%), p95 6167.2 ms vs 9288.4 ms (−33.6%), dev, clean latency pass (80 items per cell). Said as "3.0 vs 4.2 s, 6.2 vs 9.3 s (dev)". |
| O-8 | Reference repo link + QR | 🟡 Luca | Placeholder on S10. The repo must be public and clean before the QR goes on a slide. [VERIFY] whether the deck can be updated after 6 Nov. |
| O-9 | Speaker names/titles on S01/S02 | 🟡 | Luca: "Chief Technology and Innovation Officer, Associazione comPVter APS" (catalog). Olivier: "Senior Developer Advocate, AWS" [VERIFY exact title + headshot with Olivier]. [DECIDE] Hero badge, social handles. |
| O-10 | Bedrock prices | 🔵 | Costs come from `demo/config.json` / `demo/PRICING.md`. GPT-5.6 Sol's price is promotional until at least 21 Nov 2026: re-check. |
| O-11 | Demo rehearsal | 🟡 Luca | `cli.py` replay on the M4 Pro at DR2; `--live` is paid, never run, needs Luca's OK and a spend cap. |
| O-12 | Prompt story | ✅ | One generic prompt (decision 28). The v6 per-model prompt story is removed. |
| O-13 | Live-coding moment | 🟡 Olivier | See [Speaker mapping](#speaker-mapping). Confirm at DR1. |
| O-14 | Hook slide S04 | 🟡 | Keep it, or go blank so the board gets full attention (recommended: blank). |
| O-15 | Demo backup image | ✅ | `demo/artifacts/demo_no_nova.png` (S06), `.cast` for replay. |
| O-16 | Board matrix / traffic mix (d5) | ✅ | Replaced on 2 Nov by the measured dev comparison vs always-Opus medium (Sol and Opus judges, in-sample vs out of fold). |
| O-17 | Decider managed availability; Intelligent Prompt Routing scope | 🔵 | Re-check the week before re:Invent (Part 8, S07 notes). |
| O-18 | Credits + caveats | 🟡 | S10b dataset credits (CC BY); GSM8K contamination caveat said in Part 3 and on S10b. |
| O-19 | Judge segment (Part 9) | ✅ | "Who judges the judge? What does judging cost?" now tells the measured story: Sol vs Opus 86.3% (κ 0.69), out-of-scope 63.4% (κ 0.27), tied to the 42 FAQs the Decider misroutes to out-of-scope (known failure mode, not fixed), Opus re-judging $67.93. |
| O-20 | **[DECISION: Luca]** S09 takeaway "lower bound ≥ floor" | 🟡 Luca | Conflicts with the headline: the headline route's lower bound is −0.8 pp vs always-Opus. Luca decided on 31 Oct (decision 34) not to set a margin himself. **Proposal:** replace the rule with the audience question over the curve, "Is X% less quality acceptable for Y% less cost and latency?", e.g. "Measure first. Put every cheaper option on a curve against the model you'd pay for, judged twice. A human picks the point. Then let the data route." Line left unchanged on S09 until Luca confirms. |
| O-21 | Demo config for the headline route | 🟡 | `cli.py` has no config for routed Sonnet medium @0.98; the demo shows config a) as the contrast. [DECIDE] add one. |
| O-22 | d7b grey note "Nova Micro dropped" (beat 32b mirrors it) | 🟡 | The board PR keeps one grey note naming the dropped model. [DECIDE] in PR #4 whether to drop it; the talk track only says "the earlier cheapest route was dropped". |

### C. Logistics and deadlines (Rome time unless stated)

| When | What | Owner | Notes |
|---|---|---|---|
| **Mon 2 Nov** | **DR1: structure run** with Veliswa Boya | Luca + Olivier | Aim for Monday: Veliswa is busy Wed 4 Nov. Walk through the storyboard + slide list; confirm the speaker mapping (O-13), S04 (O-14), the S09 takeaway (O-20). [VERIFY slot/invite] |
| by Thu 5 Nov | Speaker hotel rate deadline | Luca | Hotel booked via Heroes/Cvent (The Venetian); the extension to 28 Nov – 4 Dec was requested but isn't confirmed [VERIFY]. |
| before 6 Nov [DECIDE date] | **DR2: full run, both speakers**, demo + timer | Luca + Olivier | `cli.py` replay on Luca's M4 Pro (O-11), check the S06 backup image, photograph the board. |
| **Fri 6 Nov** | **Deck due**: S01–S11 + X1/X2 on the official 2026 template | Luca | The talk brief says 6 Nov is the deadline for non-launch-dependent sessions ("likely applies"); 13 Nov is for launch-dependent sessions [VERIFY]. |
| Nov [DECIDE date] | **DR3: polish** (timing, transitions, Q&A drill) | Luca + Olivier | Prices (O-10) and repo/QR (O-8) done by then. |
| ASAP | Olivier missing from the catalog listing (catalog lists only Luca) | Luca → **Paxton Hall** (halpaxto@amazon.com) | Ask to add Olivier as co-speaker. Nothing sent from here. |
| week of 23 Nov | Re-check Decider/Bedrock launches + prices | Olivier | O-10, O-17 |
| Sat 28 Nov | Travel LIN → LHR → LAS (arrive 18:50 PT) | Luca | |
| Sun 29 Nov | Onsite; speaker ready rooms open | both | Room check: whiteboard size, flip chart, 2 speaker mics + audience mic, screen, laptop connection. |
| Tue 1 Dec (evening) | Private Heroes event | Luca | |
| **Wed 2 Dec, 16:30–17:30 PT** (= **Thu 3 Dec, 01:30–02:30 Rome**) | **COM322**, Caesars Forum L1 Alliance 305, 88 seats | both | Not recorded or replayable, so the board photo, S07/S08 and the repo QR are what attendees take home. Arrive ≥ 30 min early to pre-draw the board. |
| Fri 4 Dec | Return flight 20:55 PT, lands Milan 5 Dec | Luca | |

**Draft email to Paxton Hall (NOT sent; Luca to approve and send):**
> **To:** halpaxto@amazon.com · **Subject:** COM322: please add Olivier Leplus as co-speaker in the catalog
> Hi Paxton, the COM322 catalog entry ("Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy", Wed 2 Dec 16:30 PT, Alliance 305) lists only me. Olivier Leplus (Senior Developer Advocate, AWS) is co-presenting. Could you add him as a speaker, or point me to who can? Thanks, Luca

---

## Changelog

- **2026-10-29: storyboard-v6 (this file).** Addendum to Luca's `outline-v6.md` (`a38b4ae`), which isn't modified. Adds the proposed A/B → Luca/Olivier mapping; a 34-beat storyboard (time, part, speaker, screen, board d1–d8, what's said, room interaction, transition cue) following v6's Parts 1–10 timings and story placement; the 11-slide + 2-backup list for the 6 Nov deck; the open items (18 items: resolved / [DECIDE] / [VERIFY]); 9 contradictions between v6 and the repo data with suggested fixes; logistics/deadlines up to 2 Dec; a draft (unsent) co-speaker request to Paxton Hall.
- **2026-10-31: judge segment.** Beat 32b and open item O-19 added: "Who judges the judge? What does judging cost?" (Part 9), board Drawing 7b `../board/d7b-judge.png` in column 3 under d5. Talk track in `outline-v6.md` Part 9 and `script.md` Part 9.
- **2026-10-31: board redraw.** All drawings regenerated in one style (1600×900, embedded Kalam font); board plan now has five columns in talk order (d7b in column 5 under d7, d8 under d6). Drawing content unchanged except: d3 adds "other family than the candidates" under the judge; d8 is titled "Drawing 8" and drawn on two rows; d4/d5 captions say "illustrative numbers".
- **2026-11-02: board findings.** d4, d5 and d7b redrawn with measured dev figures (360 requests): d4 shows that no model reaches the 90% floor and sets the floor at always-Opus medium; d5 compares configs vs always-Opus under both judges, in-sample vs out of fold; d7b drops Nova Micro and the uncertainty filter, routes as routed Sonnet medium @0.98 (Sonnet medium; extraction below 0.90 Decider confidence → Opus medium) and shows the Sol vs Opus agreement. Beats 13–19, 32b, 33, S09 visual, X1/X2, O-1, O-2 and O-16 updated to match.
- **2026-11-02: follows outline-v7.** Header, speaker mapping (Luca drives the demo on his M4 Pro), beats 10, 11, 16, 19, 20, 22–29, 33, 34, slides S03, S05, S06, S09 (takeaway flagged [DECISION: Luca]), S10, new S10b dataset credits, section A (v6 contradictions superseded, source mismatches) and section B (O-1…O-22) updated to the v7 framing. PR #4's edits to beats 13–15, 17, 18, 32b, the S09 visual and X1/X2 are kept as is.
