# COM322 storytelling

**Talk title (do not change):** Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

AWS re:Invent 2026 · chalk talk · Level 300 · Wednesday 2 December 2026 · 60 minutes.

## v9 storyline (30 Nov 2026): problem first, then the router built live

Agreed with Luca on 30 Nov. Deck: `talk/COM322.pptx` (30 slides, built by `talk/build_deck.py`; speaker notes carry the
source of every number). Live runs: `demo/LIVE-RUNS.md`. The v8 beats below are kept as an appendix for their
evidence and wording, but the order and framing here supersede them.

### Decisions behind v9

- Open on the problem (frontier-model overuse and the flat tier), not on the method.
- Bias + flat tier are one slide (slides 6 and 7 of the first draft merged).
- **Baseline = everything to Opus** (demo step 1): the habit from the opening, measured (93.1%, $26.50 for 2,697).
- **Solution #1, "route statically" = one model for everything, chosen by an eval on a representative sample** (demo
  step 2): Luna 73.9% / $0.19, Sonnet 86.3% / $8.81 (−6.8 pp, 67% cheaper), Opus 93.1% / $26.50. It needs a sample, not
  every message. Mixed set: Sonnet ties Opus (72.7% vs 72.9%) at −64%. The live run's `static` router takes a
  dataset → model mapping set by the user (`STATIC_MAP=arc=luna,drop=sonnet` or `all=sonnet`; unmapped datasets use
  the dev default), frozen with a hash; a second mapping needs a new run id.
- **Per-dataset choice = hindsight**, shown with its number and the comment that it is not affordable: 92.8% at −8.8%
  (ARC → Luna, DROP → Sonnet) needs every request's type and the traffic in advance. Hollow point on the curve.
- v1 is worse than static Sonnet (same accuracy, 50% more cost). The curve slide (cost axis reversed, best = up-right)
  says it: no version wins everywhere, v3 is a dial (two points), not a winner.
- **Feedback loop for the cascade and v3** (30 Nov 14:51): A = the method, offline, closed on the eval set (judged
  production samples grow it; on a trigger τ / λ are re-tuned, frozen with a parent hash, checked once on sealed
  held-out; held-out never feeds back; `live_loop.py retune`, reproduces frozen v3 on dev150). B = measured variant,
  online: Opus and Sol judge every answer (agree → signal, disagree → Astra / Fable or a human); cascade τ moves ±0.05
  per dataset, v3 categories move one tier up. Shown next to the earlier dynamic-router result (70.9% vs 85.6% static).
- Plan D (mixed set) follows as "real traffic doesn't come labelled": the first step that needs a classifier.
- Router versions unfold in order v1 → v2 → v3 (boards `a4`–`a6` drawn in the centre, numbers on `bv1`–`bv3`); ARC (`b4`) moves inside v2. `b8` is retired (`archive/board/`), replaced by `a8-loop`.
- The cascade stays and runs in the demo (`demo/src/routing_demo/routers/live_cascade.py`, design `docs/DESIGN-eval-driven-cascade.md`).
- The judge beat moves **after** the router versions. Judge protocol: two judges from different providers (Opus and Sol);
  agree → done; disagree → Astra and Fable, or a human.
- Per-turn routing with session information is design guidance; documents are out of this demo.
- Every router version gets a full live held-out run (Bedrock, $150 cap, recorded for offline replay).

### Slides, boards, demo

| # | Slide | Board | Demo |
|---|---|---|---|
| 1 | Title | pre-drawn: title, columns, centre frame (`board-plan`) | |
| 2 | "Please stop using Claude Opus 5.5 for everything" | | |
| 3 | Thank you → on click "…maybe, not so fast." (fade-in) | | |
| 4 | Agenda | | |
| 5 | We use the biggest model for everything: the flat tier ($20 / $100 / $200, any model, so Opus) | b1 | |
| 6 | Pay as you go without going bankrupt: agents/APIs in production; regulated workloads (in-region, contract) | | |
| 7 | What if I want to stay on the flat tier? Token burn vs weekly allowance | | |
| 8 | Agents firing sub-agents: the bill multiplies | | |
| 9 | Route each request to the most efficient model that is still effective enough | b2 | |
| 10 | Nine public datasets, plus a mixed set (sources, held-out sizes) | | |
| 11 | Board placeholder: request on the left, Luna / Sonnet / Opus on the right, empty middle (say nothing) | a0 | |
| 12 | "The solution is a router. How should we route requests?" | b3 | |
| 13 | Solution #1: route statically | | |
| 14 | Baseline: everything to Opus (93.1% mean, $26.50 for 2,697) | a1 | step 1 |
| 15 | Route statically: one model for everything (Luna / Sonnet / Opus cards) | a2 (numbers: bm) | step 2 |
| 16 | Per dataset? Only with hindsight (92.8%, −8.8%; not affordable: questions unknown in advance) | | |
| 17 | Real traffic doesn't come labelled: Plan D on the mixed set (74.1% vs 72.9%, −51%) | a3, b5 | step 3 |
| 18 | Building the router, one version at a time | | |
| 19 | How to read the next slides (glossary) | | |
| 20 | Router v1: same accuracy as static Sonnet at 50% more cost | a4, bv1 | step 4 |
| 21 | Router v2: close to Opus, only 13.8% cheaper; ARC trade-off | a5, bv2, b4 | step 5 |
| 22 | Router v3: you set the price of accuracy (λ = $ per 1,000 answers per accuracy point; L50 / L80) | a6, bv3 | step 6 |
| 23 | Same method, different curves: SQuAD, IFEval, BigCodeBench | b6 | |
| 24 | Keep deciding: the cascade | a7, b9 | step 7 |
| 25 | Close the loop with the eval set (A offline method, B online variant) | a8 | step 8 |
| 26 | No version wins: you pick the point (cost axis reversed, best = up-right) | bc (b2 with the real points) | |
| 27 | Who judges the judge? | d7b | |
| 28 | "Is X% less quality acceptable…? Where would you stop?" | b2 | |
| 29 | The router is easy; the eval is the hard part (five takeaways) | b10 | |
| 30 | Thank you (real) | | |

Boards (`board/`, generated by `make_drawings.py`, talk order `V8` in that file): `a0`–`a8` are the centre-zone
architecture, drawn in place and extended one step at a time (request on the left, Luna / Sonnet / Opus on the right; the
dashed row underneath is how each version was decided offline). They mirror the hidden "Board · …" slides. The other
boards keep their columns (`board-plan`): B1/B2 left, B3 and D7b, B9 and B10 right. `bm`, `b4`, `b5`, `bv1`–`bv3`, `b6`
and `bc` carry numbers already on the slides; draw them only if time allows. `b2` has the reversed cost axis
(best = up-right), `b9` is the implemented cascade (Luna → DeepSeek check ≥ τ1 → Sonnet → check ≥ τ2 → Opus), `d7b` adds
the escalation (agree → verdict stands; disagree → Astra and Fable, or a human).

Numbers on slides 14–25 are the recorded held-out figures (BENCHMARK.md, board files, `demo/data/live/plan.json`). When
the live run lands (`demo/data/live/heldout-2026-11-30/summary.md`), slides 14, 15, 20–22, 24 and 25 switch to the live
figures; the cascade has no figures until then.

Hidden slides (not shown when presenting): after slides 15, 17, 20, 21, 22 and 24 there is a "Board · …" slide with
the architecture to draw for that version (static, Plan D, v1, v2, v3, cascade): runtime path on top, offline
dev → freeze + hash row below. The numbers in the table above count visible slides only (36 slides in the file).

### Demo plot

| step | what runs | how |
|---|---|---|
| 1 | Baseline: everything to Opus, nine held-out sets | recorded always-Opus arm; live: `ROUTERS=static STATIC_MAP=all=opus` |
| 2 | Static: one model for everything (the eval-chosen model) | live router `static` with `STATIC_MAP` (e.g. `all=sonnet`) |
| 3 | Plan D on the mixed set | `cli.py run --config headline --rule opus` (dev replay); held-out on b5 |
| 4 | Router v1 | router `v1` |
| 5 | Router v2 | router `v2` (`cli.py run --router v2` for the recorded replay) |
| 6 | Router v3, L50 and L80 | routers `v3_L50`, `v3_L80` (`cli.py run` for the recorded replay) |
| 7 | Cascade | router `cascade` |
| 8 | Online loops (B) | `ONLINE=1 ./live_all.sh`: `cascade_online`, `v3_online`; `live_loop report` |

Offline/online switch in the demo UI: pending (reads `demo/data/live/<run>/` when recorded, Bedrock when live).

### Timing (60 minutes)

| slides | part | min |
|---|---|---:|
| 1–4 | hook, fake ending, agenda | 3 |
| 5–8 | the problem | 8 |
| 9–12 | the idea, datasets, board, the question | 6 |
| 13–17 | baseline, static, hindsight, mixed traffic | 9 |
| 18–22 | glossary, v1 → v2 → v3 | 12 |
| 23–26 | curves, cascade, loop, scoreboard | 10 |
| 27 | judge | 3 |
| 28–30 | close | 3 |
| | Q&A | 6 |
| | **total** | **60** |

---

## Appendix: v8 beats (superseded order, evidence still valid)

## One-line thesis

A router is an if-statement; evals let you choose a point on the cost/quality curve, freeze the rule, and measure whether you cut cost without leaving the accuracy tolerance you set.

---

## Audience and format

- **Who:** Level 300 builders (catalog: 300 — Advanced) who ship LLM features and pay per token.
- **Format:** 60-minute interactive chalk talk, 88 seats, one physical whiteboard in five columns, plus a laptop for the demo and the benchmark page.
- **Boards:** v8 sequence on `board/` (`b1`–`b6`, `d7b-judge`, `b8`–`b10`). Draw in talk order; keep earlier `d1`–`d8` off the live board (they are a different story).
- **Presenter stance:** vendor-independent; Luca is an AWS AI Hero. Report measured tradeoffs in the open and let the room judge. No client stories, no product pitch, no “guaranteed” outcomes.

---

## Narrative arc

Timing below sums to 60 minutes, including 7 minutes of Q&A. Interaction is written into the beats, not left to leftover time.

### Beat 1 — The misconception (4 min)

- **Purpose:** Name the habit before showing any router, so later tradeoffs have a reason to exist.
- **Key message:** “Always the best model” is a habit from flat-rate desktop plans, not a decision; once every token is billed, cost, quality and latency trade against each other, and a router starts to make sense.
- **Board:** `board/png/b1-misconception.png` (column 1 top).
- **Measured evidence:** none yet — this beat is the frame, not a result. Model names on the board (Opus, Luna) are the pool used later, not a claim about prices in this beat.
- **Audience interaction:** Ask: “Who here pays per token today? Who would notice if the bill doubled?” Keep a show of hands; it comes back on the ARC board.
- **Transition:** “If every request has a price, the question is no longer ‘which model is best?’ — it is ‘which point on a curve is acceptable?’”
- **Timing:** 4 min.

### Beat 2 — The audience question (5 min)

- **Purpose:** Turn the habit into a decision the room owns: a curve, not a single number.
- **Key message:** There is no single right model; a human picks a point — X percent less quality for Y percent less cost and latency — and that point depends on the task and on who pays.
- **Board:** `board/png/b2-question.png` (column 1 bottom).
- **Measured evidence:** none yet. The curve is the question; the points are filled from beats 4–6.
- **Audience interaction:** Ask two or three people for a tolerance (“Would you give up 2 points of accuracy to cut cost by 100×? By half?”). Write a couple of answers in the margin and tell them they will see a real point on ARC.
- **Transition:** “To put a real point on that curve, we need a method that does not fool us: tune on dev, freeze, and test once on held-out.”
- **Timing:** 5 min.

### Beat 3 — The method (5 min)

- **Purpose:** Show the experimental method that stays fixed for every dataset, and tease that the *rule* inside the freeze step evolved.
- **Key message:** Tune a generic router on a dev set, freeze the config with a hash before testing, and run the held-out set once — same prompts, no per-task tuning, every decision logged.
- **Board:** `board/png/b3-method.png` (column 2 top).
- **Measured evidence (method, not a quality claim):**
  - The loop itself: labelled task set → candidate tiers → measure quality, cost, latency → tune on dev → freeze config + hash → held-out once. Drawn on `board/png/b3-method.png`; also `WALKTHROUGH.md` (Plan D and ARC) and `ROUTER-V3.md`.
  - Tiers actually used in the measured runs: small = GPT-6 Luna, medium = Sonnet 5.5, large = Opus 5.5 (medium effort). Footer of `board/png/b3-method.png`. (The box that also says “Haiku” is leftover; Haiku was not in these run pools.)
  - **Tease, not a table yet:** the rule behind “tune the rule here” changed three times — v1, v2, then v3 — and beat 8 will show why. Do not spend this beat on the comparison; just say the method stayed the same while the rule did not. Sources for the later table: `BENCHMARK.md` (Router v3 held-out summary and the v1/v2 comparison) and `docs/benchmark/index.html` (“How we got to v3”).
- **Audience interaction:** Confirm the room would not retune on the test set. One sentence: “If we tune on the numbers we report, we are performing, not measuring.”
- **Transition:** “First held-out result: a task at the ceiling, where the rule sent everything to the cheap model. We will report the gap in the open.”
- **Timing:** 5 min.

### Beat 4 — ARC: put the tradeoff on the table (6 min)

- **Purpose:** Give the room a real, slightly uncomfortable point on the beat-2 curve, and refuse to spin it.
- **Key message:** On ARC, **router v2** sent all 300 held-out items to Luna: 97.33% vs 99.67% for the best model we tested (Opus 5.5). It gives up 2.33 points [0.67, 4.33] — the interval excludes zero — at about 135× lower answer cost and about 4× lower latency. The router does not decide for you; it puts that tradeoff on the table.
- **Board:** `board/png/b4-arc.png` (column 2 bottom), **router v2**. Keep the label **routed = Luna**.
- **Measured evidence** (router v2, exact-match, no judge; 40 dev items then frozen; 300 held-out items, run once):

  | Arm | Accuracy | USD / answer | p50 |
  |---|---:|---:|---:|
  | routed v2 (300/300 to Luna) | 97.33% (292/300) | $0.000031 | 0.55 s |
  | always-Opus 5.5 | 99.67% (299/300) | $0.004176 | 2.2 s |
  | always-Sonnet 5.5 | 100% (300/300) | $0.001746 | 1.5 s |

  Router v2 gives up **2.33 points [0.67, 4.33]** versus the best model we tested (Opus 5.5), with 99.25% of answer cost saved and 74.6% lower p50 latency. Sources: `WALKTHROUGH.md` §4; `RESULTS-arc.md`; `demo/data/arc/heldout_arc/result.arc_v2.json`. Board rounding is 97.3% / 99.7% / “Opus over Luna +2.3 pp”; speak in points given up, not a bare signed gap.

  Caveat, already on the board: ARC is at the ceiling for the strong models. This is a cost/accuracy tradeoff, not a routing win.

  Do not quote router v3 ARC figures in this beat — drawing 4 is router v2. The v3 ARC number belongs in Q&A only.

- **Audience interaction:** Return to the beat-2 answers: “You said X. Router v2 gives up 2.33 points [0.67, 4.33] versus the best model we tested (Opus 5.5); the interval excludes zero. Is this acceptable on a multiple-choice exam?” Let the room split. Do not resolve it for them.
- **Transition:** “That was ARC under router v2, a task at the ceiling. What happens on a mixed bag of real request types?”
- **Timing:** 6 min.

### Beat 5 — Mixed held-out: a tie at about half the answer cost (6 min)

- **Purpose:** Show a case where the title’s promise holds on the point estimate: no accuracy loss, about half the answer cost.
- **Key message:** On a fresh 1,350-item mixed held-out set, the routed arm (Sonnet, plus Opus for unsure extraction) matched Opus on quality and cut answer cost by 51%.
- **Board:** `board/png/b5-mixed.png` (column 3 top). Keep the routed mix visible: Sonnet; Opus for unsure extraction (254 of 1,350 went to Opus).
- **Measured evidence** (Plan D, `heldout_v2`, run once, Opus 5.5 judge on every answer):

  | Arm | Accuracy | Answers USD | p50 |
  |---|---:|---:|---:|
  | routed (1,096 Sonnet + 254 Opus) | 74.1% (1001/1350) | $6.74 | 3.2 s |
  | always-Opus 5.5 | 72.9% (984/1350) | $13.84 | 5.1 s |
  | always-Sonnet 5.5 | 72.7% (982/1350) | $4.94 | 2.7 s |

  Routed − Opus: **+1.26 pp [−0.15, +2.59]** at **−51% answer cost** and −36% p50. The CI includes zero, so this is a tie on quality, not a claim that routed is better. Routed − Sonnet: +1.41 pp [0.00, +2.89] at +36% answer cost; the small edge is from extraction (+9.0 pp). Judging adds about $10.7 per arm on top and is not in the “answer cost” saving. Sources: `WALKTHROUGH.md` §4; `demo/data/generic/heldout_v2.headline.result.json`.

  Say clearly: this is a different router and a different task mix than ARC (no Luna in the routed mix here). Same method, not the same rule.

- **Audience interaction:** “On this mix, would you take the routed arm?” Then: “The interval is a tie; we're not claiming a win or ruling out a small loss.” (routed−Opus +1.26 pp [−0.15, +2.59], 51% of answer cost saved; `WALKTHROUGH.md` line 202).
- **Transition:** “Two tasks, two shapes. Does routing pay on other datasets — and can we turn the tradeoff with a dial?”
- **Timing:** 6 min.

### Beat 6 — Other datasets: where routing pays depends on the task (7 min)

- **Purpose:** Fill the three empty frames and show that the same v3 method produces different curves; the human’s λ (cost per accuracy point) is the dial.
- **Key message:** Router v3, tuned on dev and frozen, does not always save money and does not always give up points — SQuAD barely moves off Opus, IFEval’s saving depends on λ, and BigCodeBench only saves if you accept a real gap.
- **Board:** `board/png/b6-pending.png` today, still labelled “pending runs / no numbers yet”. Redraw before the talk (see layout below). Optional: flash `docs/benchmark/index.html` on the laptop for the other six datasets.
- **Measured evidence** — always-arm pass rates from the same cached held-out answers (`RESULTS-more-datasets.md`; always-arm columns also in `BENCHMARK.md`). Router v3 gold source, held out once, from `BENCHMARK.md` (Against Opus) and `docs/benchmark/index.html`.

  Always-arm quality (not a v3 result by itself):

  | Dataset | n | Luna | Sonnet | Opus |
  |---|---:|---:|---:|---:|
  | SQuAD 2.0 | 300 | 67.0% | 77.0% | 88.0% |
  | IFEval | 300 | 85.0% | 87.7% | 94.0% |
  | BigCodeBench (instruct, v0.1.4) | 297 | 49.2% | 66.7% | 92.9% |

  Router v3, gold λ points (pass rate; points given up vs the best model we tested, Opus 5.5 [95% CI]; cost saved vs Opus):

  | Dataset | Point | Routed | vs Opus | Cost saved vs Opus |
  |---|---|---:|---|---|
  | SQuAD 2.0 | L50 through L80=L86 (same policy; 295/300 to Opus, 5 to Sonnet) | 87.7% (83.5–90.9) | 0.3 pp given up (0.0, 1.0) | 0.8% cost saved |
  | IFEval | L50 | 90.0% (86.1–92.9) | 4.0 pp given up (1.0, 7.3) | 61.4% cost saved |
  | IFEval | L80=L86 | 93.7% (90.3–95.9) | 0.3 pp given up (0.0, 1.0) | 3.2% cost saved |
  | BigCodeBench | L50 | 86.9% (82.6–90.2) | 6.1 pp given up (3.4, 9.1) | 18.2% cost saved |
  | BigCodeBench | L60 through L80=L86 | 92.9% (89.4–95.3) | 0.0 pp given up | 0.0% cost saved (always Opus) |

  How to say it, one sentence each:
  - **SQuAD:** 295 of 300 items go to Opus, 5 to Sonnet (`demo/data/squad/heldout_squad.result.v3.json`, gold L50–L86). Routed 87.7% vs 88.0% for the best model we tested (Opus 5.5); cost is 0.8% lower (BENCHMARK.md, Against Opus: 0.8% cost saved, interval 0.2%–1.7%). Routing barely pays.
  - **IFEval:** λ is visible — L50 gives up 4.0 points [1.0, 7.3] and saves 61.4% of cost; tighten to L80 and you almost tie Opus (93.7% vs 94.0%) with only 3.2% cost saved.
  - **BigCodeBench:** L50 gives up 6.1 points [3.4, 9.1] to save 18.2% of cost; from L60 the rule sends everything to Opus (92.9%, no cost saved). Coding only gets cheaper if you accept the gap.

  Headline these three on gold, not on the Decider-as-judge variant: the judge audit flags SQuAD, IFEval and BigCodeBench as POOR (`BENCHMARK.md`, Judge versus ground truth).

  **Proposed layout** (keep the three quality vs cost+latency axes already drawn):
  1. Retitle to “Three more task sets: same method, different curves.” Drop “pending runs / no numbers yet.”
  2. In each frame, mark always-Luna, always-Sonnet, always-Opus, then the v3 gold points (SQuAD: one point; IFEval: L50 and L80; BigCodeBench: L50 and L60=Opus).
  3. Footer: “v3 λ rule, gold source, held-out once. Where routing pays depends on the task — and on the λ you set.” One line: judge-only is not the headline here (POOR audit).
  4. Do not put all nine datasets on the chalk board; point to `docs/benchmark/index.html` for the rest.

  Do not use the older v2 routed figures in `RESULTS-more-datasets.md` (SQuAD 80.7%, IFEval 88.0%, BigCodeBench 88.9%) as if they were v3.

- **Audience interaction:** “On code, would you take L50’s 18% saving for 6 points? On IFEval, which λ would you freeze?” Reuse the beat-2 habit: a human picks the point.
- **Transition:** “These three use reference answers. We didn't headline the judge-only router, because the judge's agreement with the reference answers is rated POOR on SQuAD, IFEval and BigCodeBench. The mixed run is the one that was judged by Opus — so who judges the judge, and what does judging cost?”
- **Timing:** 7 min.

### Beat 7 — Who judges the judge? (5 min)

- **Purpose:** Make evaluation itself a first-class cost and a source of disagreement, not a footnote.
- **Key message:** The judge is part of the system: two judges do not always agree, disagreement concentrates where routing is hardest, and judge dollars count in total cost.
- **Board:** `board/png/d7b-judge.png` (column 4 top; still titled Drawing 7b). The live board is this one, not old `d7-day90`.
- **Measured evidence:** figures as drawn on `board/png/d7b-judge.png` (caption: dev, 360 requests): two judges agree 86.3% (kappa 0.69) overall, but only 63.4% (kappa 0.27) on out-of-scope; OOS pass rates Sol 49.9% vs Opus 13.3%; “judge cost counts, total = $ answers + $ judging.” On the mixed run, judging added about $10.7 per arm (`WALKTHROUGH.md` §4; board `b5` footer). Prefer the judge-agreement and judge-cost lines; the Decider diagram, “Sonnet medium @0.98,” and “Nova Micro dropped” are leftover from an earlier routing story and should be stripped or parked so this beat stays about judging.
- **Audience interaction:** “If the two judges disagree on out-of-scope, whose verdict would you ship?” Then: “If judging costs almost as much as answering, what do you log in production?”
- **Transition:** “The router was the easy if-statement. The hard part is choosing its rule from data without fooling yourself — and that is why the rule went through three versions.”
- **Timing:** 5 min.

### Beat 8 — Auto-tuning, and how v1 and v2 led to v3 (8 min)

- **Purpose:** This is the real problem the talk is about, and the place to show the router’s evolution: v1 and v2 are steps toward v3, not discarded sideshows.
- **Key message:** The hard part is tuning the rule automatically from dev data, freezing it, and only then testing; v1 saved a lot and missed quality, v2 recovered quality and spent the saving, v3 adds a middle model and a cost-per-point dial a human sets in advance.
- **Board:** `board/png/b8-tuning.png` (column 4 bottom) as drawn today still describes a “0.98 × Opus” quality target and a 90% floor that hurt — true lessons, but not yet the v1→v2→v3 story. Redraw or add a compact evolution strip (proposed below). Keep “what hurt,” but attribute it correctly: the 1.9–2.9 pp figure is from earlier mixed-task work (`RESULTS.md`, “The best mixes picked in-sample lose 1.9 to 2.9 points out of fold”), not v3. For v3, on the gold source, cross-validation sits 1.3 to 2.3 points below in-sample dev accuracy (1.329–2.316 pp; `BENCHMARK.md`, Dev cross-validation). Also: the judge changes the pick; dev can miss a failure mode (router v2 ARC concept questions: dev 16/16, held-out 8 misses).
- **Measured evidence** — same 2,697 held-out items, unweighted mean accuracy and summed answer cost; `BENCHMARK.md` (Held-out, nine datasets) and `docs/benchmark/index.html` (“How we got to v3”). Method sources: `ROUTER-V2.md`, `ROUTER-V3.md`.

  | Router | Dev | Pool and rule | Mean accuracy | Answer cost | vs Opus | Mix L / S / O |
  |---|---|---|---:|---:|---|---|
  | v1 | 40 items | Luna or Opus; a category goes to Opus if Opus beats Luna by more than 1 dev item | 86.3% | $13.20 | gives up 6.8 pp, 50.2% cost saved | 53.5 / 0 / 46.5% |
  | v2 | 150 items | Luna or Opus; margin max(1, 5% of the category) | 91.4% | $22.84 | gives up 1.7 pp, 13.8% cost saved | 24.0 / 0 / 76.0% |
  | v3 gold L50 | 150 items | Luna, Sonnet or Opus; λ = $1 per point per 1,000 answers | 90.3% | $14.93 | gives up 2.8 pp, 43.7% cost saved | 24.5 / 34.0 / 41.5% |
  | v3 gold L80=L86 | 150 items | same pool; λ ≈ $5.01 (and ∞ is the same gold policy) | 92.5% | $22.91 | gives up 0.6 pp, 13.5% cost saved | 11.3 / 20.2 / 68.5% |

  The story in three lines:
  1. **v1** asked “is Opus better on dev?” With 40 items it missed real advantages (and saved 50%).
  2. **v2** asked the same question with more evidence: Opus was better almost everywhere, 76% of items went to Opus, and the saving shrank to 13.8%.
  3. **v3** adds Sonnet and replaces the margin with λ: cheapest model unless a pricier one buys points at no more than λ. The human sets λ on dev, the config is hashed, held-out runs once.

  Open question already on the board: how much dev data before you trust a rule? Re-tune when a model, a price, or the traffic changes.

- **Audience interaction:** “If you had to freeze one operating point tonight, L50 or L80?” Point back to their IFEval / BigCodeBench answers.
- **Transition:** “One last pattern, as a bonus and a design, not a result: sometimes you decide once, sometimes you keep deciding, and sometimes you only care about staying up.”
- **Timing:** 8 min.

### Beat 9 — Bonus: decide once, keep deciding, stay up (4 min)

- **Purpose:** Widen the pattern without overselling a design that has not been run as an experiment.
- **Key message:** A router decides once, a cascade keeps deciding and escalates upward only, a gateway fallback stays up — and every switch still has to pass an eval.
- **Board:** `board/png/b9-cascade.png` (column 5 top). The board already says “a design + an open question, no results.” Keep it that way. Say “coding-agent cascades,” not a product name.
- **Measured evidence:** none — do not present estimates as results. `WALKTHROUGH.md` notes the cascade design has never been run on paid inference. Open question on the board: when does checking cost less than it saves?
- **Audience interaction:** “Where in your stack do you already cascade or fail over? Has that switch ever been evaluated like a model?”
- **Transition:** “Five takeaways, and one thing to do on Monday.”
- **Timing:** 4 min.

### Beat 10 — Close (3 min)

- **Purpose:** Land the thesis in five lines the room can photograph, and send them away with one concrete next step.
- **Key message:** A router is an if-statement; knowing which branch is good enough is an eval problem — so measure, freeze, and let a human pick the point.
- **Board:** `board/png/b10-close.png` (column 5 bottom).
- **Measured evidence:** none new; the five lines recap beats 1–9. Optional spoken callback (not new claims): mixed run, 51% of answer cost saved at a quality tie (`WALKTHROUGH.md` §4); router v2 on ARC gives up 2.33 points [0.67, 4.33] (`RESULTS-arc.md`); v3 as the dial (`BENCHMARK.md`). Do not quote router v3 ARC here — drawing 4 is still in view only if you walk back; the v3 ARC figure is for Q&A.
- **Audience interaction:** Photograph the close board. Monday line already at the bottom: turn on invocation logging, sample one request type, label it, validate one judge.
- **Transition:** “Questions.”
- **Timing:** 3 min.

### Q&A (7 min)

Park off-board questions on the flip-chart parking lot. If asked about spend, defer to the ledger Genio is reconciling (walkthrough text still cites $228.36 after ARC; the post-merge working total is about $299.16). If asked for a guarantee that routing will not lose accuracy, go to the Title check: it depends on the tolerance you set and on the task. If asked whether ARC can get closer to the best model we tested (Opus 5.5): that is **router v3** on ARC, not the drawing-4 (router v2) board — about 98% of Opus at 95% less cost (`BENCHMARK.md`, Against Opus, gold, all frozen λ: 97.7%, 95.3% cost saved). Do not put that figure on drawing 4.

---

## Timing (60 minutes)

| Beat | Board | Minutes |
|---|---|---:|
| 1 Misconception | b1 | 4 |
| 2 Audience question | b2 | 5 |
| 3 Method | b3 | 5 |
| 4 ARC | b4 | 6 |
| 5 Mixed held-out | b5 | 6 |
| 6 Other datasets (v3) | b6 (redraw) | 7 |
| 7 Judge | d7b | 5 |
| 8 Auto-tuning (v1→v2→v3) | b8 (update) | 8 |
| 9 Bonus cascade | b9 | 4 |
| 10 Close | b10 | 3 |
| Q&A | parking lot | 7 |
| **Total** |  | **60** |

If a beat overruns, cut from beat 9 first (design only), then shorten the v1/v2 table to three spoken lines and leave the numbers on the board.

---

## Title check

Official title, unchanged: **Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy**.

The title is a promise with two halves. The talk has to be honest about both.

**Where the evidence supports it**

- **Mixed held-out (Plan D, 1,350 items).** Routed 74.1% vs 72.9% for the best model we tested (Opus 5.5) vs Sonnet 72.7%, with routed−Opus +1.26 pp [−0.15, +2.59] and **51% of answer cost saved** (`WALKTHROUGH.md` line 202; `demo/data/generic/heldout_v2.headline.result.json`). The interval is a tie; we are not claiming a win or ruling out a small loss. This is the cleanest on-title result in the deck.
- **Router v3, tighter λ, nine datasets.** Gold L80=L86 gives up 0.6 pp versus the best model we tested (Opus 5.5) on the unweighted mean, with 13.5% of answer cost saved (`BENCHMARK.md`, Held-out, nine datasets). On some tasks the title holds almost tightly: SQuAD 87.7% vs 88.0% (0.3 pp given up, CI touches 0); BigCodeBench from L60 ties Opus at 92.9% (but then there is no cost saved); IFEval at L80 is 93.7% vs 94.0%, with 3.2% cost saved.
- **The “eval-driven” half is supported throughout:** tune on dev, freeze with a hash, test once on held-out, same generic prompts (`board/png/b3-method.png`, `ROUTER-V3.md`, `WALKTHROUGH.md`).

**Where the evidence does not support a blanket reading**

- **ARC (router v2, 300 items).** Routed = Luna at 97.33% vs 99.67% for the best model we tested (Opus 5.5): router v2 **gives up 2.33 points [0.67, 4.33]** — the interval excludes zero — in exchange for about 135× lower answer cost and about 4× lower latency (`RESULTS-arc.md`, `WALKTHROUGH.md` §4). If “without losing accuracy” means “no gap vs the best model we tested (Opus 5.5),” this ARC result does not support the title. (A closer ARC point, about 98% of Opus at 95% less cost, is **router v3** and is a Q&A answer only — not drawing 4.)
- **Router v3 at a cheap λ is the same kind of trade, not a free lunch.** Gold L50 gives up 2.8 pp versus the best model we tested (Opus 5.5) on the nine-dataset mean, with 43.7% cost saved. IFEval L50 gives up 4.0 points [1.0, 7.3] to save 61.4% of cost. BigCodeBench L50 gives up 6.1 points [3.4, 9.1] to save 18.2% (`BENCHMARK.md`, Against Opus). These are measured gaps at a chosen operating point, and on IFEval L50 and BigCodeBench L50 the interval excludes zero.

**How the story frames that, without changing the title**

- “Without losing accuracy” does not mean “always matches the best model we tested (Opus 5.5) on every task.” It means **within a tolerance you choose and measure** — a quality target or a λ — then freeze, and report the held-out gap in the open.
- Beats 2 and 4 exist so the room, not the speaker, decides whether router v2 on ARC, which gives up 2.33 points [0.67, 4.33], is acceptable. The board line to protect: “the router does not decide for you; it puts the tradeoff on the table.”
- Beats 5 and 6 show both sides of the title on measured data: a mixed-task tie at half the answer cost, and other datasets where you either stay with the expensive model or you knowingly give up points.
- Beat 8 is the punchline under the title: eval-driven routing is how you *choose* that point (v1→v2→v3), not a promise that every point will hold accuracy.
- Never say the title is guaranteed. If a questioner presses, repeat the mixed-run interval and the ARC interval, and let them pick the operating point.

**Catalog abstract and the 80%.** The live catalog abstract (29 Sep talk brief, `operations/personal-branding/talks/20261202 - AWS-reInvent/talk-brief.md`) says “approximately 80% cost reduction at maintained accuracy”. Luca’s reading (29 Nov): the 80% is a quality floor, the router keeps at least 80% of the score of the best model we tested (Opus 5.5). Measured that way it holds with room to spare: 93% to 100% of Opus on every held-out benchmark (BigCodeBench lowest at about 93%, worst interval end about 90%). Never claim a flat 80% cost cut; the saving depends on the task: about 1% on SQuAD, 18% BigCodeBench, 43% MMLU-Pro, 51% mixed run, 61% IFEval, 95% ARC (router v3). Abstract-shaped line: “never more than 10% below the best model we tested, at a cost cut that depends on the task: about half on mixed traffic, up to 95% on easy reasoning.” Drop “non-negotiable accuracy floor”; v3 uses the cost-accuracy dial. The title stays unchanged. Drawing 5’s “tie” is our reading of +1.26 points [−0.15, +2.59].

---

## Board implications (for the redraw before 2 December)

1. Fill `b6`; it is the only board still empty, and it is now the v3 proof that “it depends on the task.”
2. On `b3` and when speaking, say **same method, not always the same rule** — ARC (v2, all Luna), mixed (Plan D, Sonnet+Opus), and b6 (v3 λ) must not be heard as one router.
3. Use `b8` (and a short tease on `b3`) for the v1→v2→v3 evolution, with the table in beat 8.
4. Keep official wording of the title unchanged everywhere it is printed; the board-plan short header “Eval-Driven LLM Routing” is a space constraint, not a rename.
