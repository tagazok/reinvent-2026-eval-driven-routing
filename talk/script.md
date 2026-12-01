# Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

Chalk talk, 60 minutes, level 300. Read it aloud.
Luca Bianchi, AWS AI Hero.
Numbers come from BENCHMARK.md, RESULTS.md, RESULTS-arc.md, RESULTS-more-datasets.md, the boards already drawn, and the PR #19 manifest. Where a number is not on a board and not in those sources, it says [TO CHECK].
The metric strip is at the bottom of boards 8, 9, 10, and 11, in the same place. The v1, v2, and v3 comparisons are also on the step 12 board, from BENCHMARK.md.

Board order: 1 misconception, 2 the curve, 3 the method, 4 ARC router v2, 5 plan D, 6 three datasets router v3, 7 the judge, 8 model versions, 9 router v1, 10 router v2, 11 router v3, 12 the open question, 13 the bonus, 14 the close.

---

## Open. The problem. About 4 minutes.

[BOARD: step 1, Drawing 1, The misconception, b1-misconception]

Good evening. I am Luca Bianchi, AWS AI Hero.

The title stays this. Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy.

We start from a habit, not from a model.

[BOARD: left, FLAT PLAN]

If you pay a flat fee, Opus and Luna feel like the same price. Always asking for the biggest model feels free.

[BOARD: right, PAY AS YOU GO]

On the API every token has a price. Opus costs more. Luna costs less. Always the biggest model stops being a habit and becomes a bill.

The question for the room is simple. Who pays per token today? Who would notice if the bill doubled?

Hold the answer. We come back to it.

---

## The question. A curve, not one number. About 5 minutes.

[BOARD: step 2, Drawing 2, The question, b2-question]

The problem is not a single score.

Horizontally we put cost and latency. Vertically, quality.

The black point at the top right is always the biggest model. It costs more. It is usually the most accurate.

The other points are choices. Less quality, for less cost and less latency. How much less is yours to decide.

There is no single answer. It depends on the task. It depends on who pays.

A person picks the point. The router does not pick it for you. It puts it on the table.

The percentages on the board are blank on purpose. They are yours. We pick them up when we get to ARC.

---

## The method. About 5 minutes.

[BOARD: step 3, Drawing 3, The method, b3-method]

The method is the same for the rest of the talk.

Take a labelled task set, public, pinned to a revision.

Run it on three cells. Small is GPT-6 Luna. Medium is Sonnet 5.5. Large is Opus 5.5, medium effort. The footer of the board says so.

Measure quality, cost, and latency.

Then split. Dev is where you choose the rule. Freeze the config and the hash before the test. Held-out is not touched, and it is read once.

The same generic prompt for every model. No prompt tuned per task. Every decision stays in the log.

The method does not change. The rule does. First v1, then v2, then v3. We do not compare them now. We tell that story after the judge, one board at a time.

---

## ARC. Router v2 puts the tradeoff on the table. About 6 minutes.

[BOARD: step 4, Drawing 4, ARC, b4-arc. Router v2. Held-out, 300 items, read once.]

ARC is a multiple-choice exam. Exact match. No judge.

This board is router v2. It is not v3. ARC under v3, if they ask later, is not on this sheet.

Routed is GPT-6 Luna, 300 of 300. Accuracy 97.3%. $0.000031 per answer. p50 0.55 s.

Always Opus 5.5 is 99.7%, at $0.004176, p50 2.2 s.

Always Sonnet 5.5 is 100%, at $0.001746, p50 1.5 s. Sonnet here is a baseline, not a choice the router makes. v2 does not call Sonnet.

Routed minus Opus: −2.33 points. Interval −4.33, −0.67. The sign is the same on the point and on the interval. The gap is not noise.

Cost is about 135 times lower. Latency about 4 times lower. Those are Opus-over-Luna ratios, not a second sign.

The rule was chosen on 40 dev items, then frozen.

The caveat is on the board. ARC is near the ceiling for the strong models. Sonnet 300/300. Opus 299/300.

Go back to the answers from before. You named a tolerance. 2.33 points less, with an interval that does not include zero, at a much lower cost. On a multiple-choice exam, is that acceptable?

I will not close it for you.

From here we go to a mix of request types. It is not the same router.

---

## Mixed tasks. Plan D, not v1, v2, or v3. About 6 minutes.

[BOARD: step 5, Drawing 5, Mixed tasks, b5-mixed. Fresh held-out, 1,350 items, read once.]

This is plan D. The freeze commit is 312db42, 3 Nov 2026. It is not the nine-dataset router.

The rule is Sonnet 5.5 medium, with Opus 5.5 if extraction is unsure. The quality target on dev is 0.98 of always-Opus. It is not a confidence threshold.

The judge on every answer is Opus 5.5.

Routed: quality 74.1%, answers $6.74, p50 3.2 s.
Always Opus: 72.9%, $13.84, p50 5.1 s.
Always Sonnet: 72.7%, $4.94, p50 2.7 s.

Routed versus Opus: +1.26 points, interval −0.15, +2.59, at −51% answer cost, and −36% p50.

The quality interval includes zero. It is not a win. It is not a ruled-out loss either. It is a tie on quality, at about half the answer cost.

Versus Sonnet: +1.4 points, interval 0.00, +2.89, at +36% cost. The small gap comes from extraction, +9.0 points.

Judging adds about $10.7 per arm, on top of answer cost. 254 of 1,350 items went to Opus.

Same method. Not the same rule as ARC.

---

## Three more datasets. Router v3, gold. About 7 minutes.

[BOARD: step 6, Drawing 6, b6-pending. Router v3, gold source. Models: GPT-6 Luna, Sonnet 5.5, Opus 5.5.]

The rule here is v3. Lambda is a dial chosen on dev and frozen. Held-out is read once.

The baselines in each box are the three models alone. The green line is the router.

SQuAD 2.0, 300 items. Luna 67.0. Sonnet 77.0. Opus 88.0.
v3, from L50 to L86, sends 295 items to Opus and 5 to Sonnet.
Routed 87.7%, interval 83.5–90.9.
Gives up 0.3 points, interval 0.0, 1.0. Saves 0.8% of cost.
On SQuAD the router barely leaves Opus.

IFEval, 300 items. Luna 85.0. Sonnet 87.7. Opus 94.0.
L50: 90.0%, interval 86.1–92.9. Gives up 4.0 points, interval 1.0, 7.3. Saves 61.4% of cost.
L80: 93.7%, and only 3.2% of cost saved.
On IFEval the saving depends on how much lambda you are willing to pay.

BigCodeBench, 297 held-out items, a pass rate. Luna 49.2. Sonnet 66.7. Opus 92.9.
L50: 86.9%, interval 82.6–90.2. Gives up 6.1 points, interval 3.4, 9.1. Saves 18.2%.
From L60 to L86 the pass rate is 92.9, and cost saved is zero. You are back on Opus.

[BOARD: bottom chart. Green dot, router v3 L50. Black dot, always Opus 5.5.]

The five chart comparisons, pass rate against Opus 5.5. SQuAD 87.7 against 88.0. IFEval 90.0 against 94.0. BigCodeBench 86.9 against 92.9. DROP 89.7 against 89.7. ARC under v3, 97.7 against 99.7.

ARC under v3 is not the previous board. If they ask at the close, the answer is here, not on the v2 sheet.

These three tasks use the reference answer, not the judge alone. The judge audit, in BENCHMARK.md, flags SQuAD, IFEval, and BigCodeBench POOR. It also flags DROP POOR. That is why judge-only is not the title of this board.

Where routing pays depends on the task, and on lambda.

---

## Who judges the judge. About 5 minutes.

[BOARD: step 7, Drawing 7b, d7b-judge. Dev, 360 requests. Not router v3.]

Two judges read every answer on the 360-item dev set.

GPT-5.6 Sol. Opus 5.5.

They agree 86.3%. Kappa 0.69.

On out-of-scope only: they agree 63.4%. Kappa 0.27.
Out-of-scope answers that pass: Sol 49.9%, Opus 13.3%.

Where the two disagree is where the routing errors are.

Judge cost goes into the total. Total equals answer dollars plus judging dollars.

On the mixed run just now, judging adds about $10.7 per arm.

If the two judges disagree on out-of-scope, whose verdict would you ship?

If judging costs almost as much as answering, what do you log?

The router was the if. The hard part is choosing the rule from data without fooling yourself. That is why the rule has three versions. We look at them one at a time.

---

## Model versions. Step 8. About 2 minutes, inside the 8-minute block.

[BOARD: step 8, Model versions, bm-models]

Where we are. The method is fixed. On the earlier boards the models did not yet have their full names.

The three cells of the nine-dataset held-out, from BENCHMARK.md.

Luna is GPT-6 Luna, effort none.
Sonnet is Sonnet 5.5 medium.
Opus is Opus 5.5 medium.
All on Bedrock, us-east-1.

v1 and v2 may call only Luna or Opus. Never Sonnet.
v3 may call Luna, Sonnet, or Opus.

On 2 Nov 2026, RESULTS.md, we measured 26 cells on 360 dev items. Other efforts, and other models, are there. They have no nine-dataset held-out arm on these boards. Not measured.

That led to router v1. A frozen rule, Luna or Opus, from 40 dev items.

---

## Router v1. Step 9. About 2 minutes.

[BOARD: step 9, Router v1, bv1-router]

Where we are. A hand-picked cell, or a mix chosen on the same data you score it on, can fool you. RESULTS.md says so for the 2 Nov mixes.

16 Nov 2026. Freeze bfa56b9 and b7d1b9b. Held-out in commit 140c1b7. Sources: RESULTS-more-datasets.md and the v1 section of BENCHMARK.md.

What this version tried. A frozen rule, not a hand-picked cell.
40 dev items per dataset, frozen before any routed held-out answer.
Models: GPT-6 Luna none, or Opus 5.5 medium.
Never Sonnet.
Opus only if on dev it passed more than one more item than Luna.
Held-out once, nine datasets.

The comparison numbers, the mean across the nine datasets, are on the strip at the bottom, and also on step 12. We read them there, together, so the jump is visible.

That led to v2. The same question, with more dev evidence.

---

## Router v2. Step 10. About 2 minutes.

[BOARD: step 10, Router v2, bv2-router]

Where we are. v1 left accuracy on the table, and never called Sonnet.

16 Nov 2026. Freeze a9d5b8e, before held-out. Held-out 87c66e6. Source: the v2 section of BENCHMARK.md.

What changed. 150 dev items. The 40 from v1, plus 110 new. No overlap with held-out.
The categories, criteria v3, are derived by Sonnet 5.5 from the prompts and the dev outcomes.
Opus if it beats Luna by more than max(1, floor(5% of the category)).
Still only GPT-6 Luna or Opus 5.5 medium. Never Sonnet.
Routed held-out answers are the cached always-Luna or always-Opus answers.
v1 routed answers were fresh draws, so part of any gap is noise.

v2 sent far more to Opus. The saving shrank. The exact points are on the strip at the bottom, and on step 12.

That led to v3. It needed Sonnet, and a cost-per-point dial.

---

## Router v3. Step 11. About 2 minutes.

[BOARD: step 11, Router v3, bv3-router]

Where we are. v2 used Opus more, and still could not pick Sonnet.

16 Nov 2026. Pre-registration 05c6181. Freeze 42b2f8f. Held-out ffe39d7. Source: the v3 section of BENCHMARK.md.

What changed. Sonnet 5.5 medium enters the pool.
Categories stay the v2 labels. They are not derived again.
Lambda keeps the cheapest model, unless a pricier one buys points at no more than lambda.
Lambda is frozen on dev only, gold source, nine datasets pooled.
Held-out is one read of the cached Luna, Sonnet, and Opus answers.
L50, L60, L70, L80, and L86 are dev cost targets, not a held-out score.
On gold, L86 is the same policy as L80.

That led to the open question. How much dev before you trust it, and which lambda do you freeze?

---

## The open question, with the numbers side by side. Step 12. About 2 minutes, to close the 8.

[BOARD: step 12, Drawing 8, b8-tuning]

The four numbers below are the same held-out. Unweighted mean across the nine datasets. Answer cost summed. Mix Luna, Sonnet, Opus. They are already on this board. The same strip, without the mix, is at the bottom of boards 8, 9, 10, and 11.

v1, 40 dev. 86.3%. $13.20. Gives up 6.8 points to Opus, and saves 50.2% of cost. Mix 53.5 / 0 / 46.5.

v2, 150 dev. 91.4%. $22.84. Gives up 1.7 points, and saves 13.8%. Mix 24.0 / 0 / 76.0.

v3 L50, lambda $1. 90.3%. $14.93. Gives up 2.8 points, and saves 43.7%. Mix 24.5 / 34.0 / 41.5.

v3 L80, lambda $5.01. 92.5%. $22.91. Gives up 0.6 points, and saves 13.5%. Mix 11.3 / 20.2 / 68.5.

In three sentences. v1 asked whether Opus was better on dev, with 40 items, and saved a lot. v2 asked the same question with more evidence, sent most items to Opus, and the saving shrank. v3 adds Sonnet and replaces the margin with lambda. The cheapest, unless a pricier model buys points at no more than lambda. A person sets lambda on dev. Then you freeze. Then held-out, once.

Median latency saved against Opus, as a percent, is on the version-board strips. v1 +42.8%. v2 +17.7%. Gold L50 +38.5%. Gold L80 equals L86 +16.4%. It is not a pooled p50 in seconds. That pooled p50 in seconds is not in the table: [TO CHECK] if you need it in seconds.

What worked, with the date on the board. 2 Nov 2026, pick out of fold. 31 Oct 2026, freeze plus hash. The same day, one generic prompt.

What hurt, without mixing the dates. 31 Oct, the 90% floor: nobody reached it. 2 Nov, the earlier mix lost 1.9 to 2.9 points out of fold. That is not the v3 gap. v3, on the gold source, in cross-validation sits 1.329 to 2.316 points below in-sample. 2 Nov, the judge changes the pick. On ARC v2, the concepts: 16/16 on dev, 8 misses on held-out.

The open question stays. How much dev before you trust a rule? Re-tune when a model, a price, or the traffic changes.

If you had to freeze one point tonight, L50 or L80? Think back to IFEval and BigCodeBench.

---

## The unified dataset, and the live moment. About 3 minutes, taken from the margin of block 6 and block 8 if you need it.

The file is not on this branch. It is in PR 19, branch data/mixed-unified, manifest demo/data/mixed_unified/manifest.json.

Eleven sources. 759 dev. 4347 held-out. Four BigCodeBench items dropped because the gold test needs the network. One is dev, dbcb-hard-0018. Three are held-out, hobcb-hard-0010, hobcb-hard-0052, hobcb-hard-0094.

The eleven sources in the manifest: mixed_v1, ARC, SQuAD, IFEval, BigCodeBench, MMLU-Pro, BBH, DROP, CLINC150, Banking77, HotpotQA.
mixed_v1 is 360 dev and 1350 held-out. BigCodeBench is 39 dev and 297 held-out. The other nine, from ARC through HotpotQA, are 40 dev and 300 held-out each.

It is not a routing result. It is the set a demo can walk without mixing the splits.

The zero-cost v3 demo, from PR 22, commit f0ded20:

```bash
cd demo && uv run routing-demo run --no-color
```

The header is router=v3 source=gold mode=REPLAY cost_usd=0. It replays gold L50 and L80. With --router v2 it stays on v2.

What is on main, in demo/DEMO.md, is a different router. Do not call it v3.

```bash
cd demo
uv run routing-demo run --config headline --rule opus --speed 1.5
```

That is plan D. Sonnet 5.5 medium at 0.98. Replay, zero dollars. If tonight's demo has to be v3, this command is not enough.

---

## Bonus. Decide once, keep deciding, stay up. About 4 minutes.

[BOARD: step 13, Bonus, b9-cascade. A design. No results.]

Three ways to switch models. None of them has a measurement on this board.

Decide once. The router. Before the call, from quality already measured. One cell.

Keep deciding. A cascade, as in coding-agent cascades. Small first. An independent check. If it passes, the answer goes out. If not, you go up, from medium to large. Upward only. The handoff carries the work so far.

Stay up. A gateway fallback. Primary, then backup, on an error or a timeout. That is availability, not quality.

Every switch has to pass an eval. The open question is on the board. When does checking cost less than it saves?

If you already cascade, or fail over, in your stack, has that switch been measured like a model?

---

## Close. About 3 minutes.

[BOARD: step 14, Drawing 10, b10-close]

A router is an if.

Knowing which branch is good enough, inside the tolerance you chose, is an eval problem.

Five lines.

Always the best model is a flat-plan habit, not a decision.

Measure quality, cost, and latency on your own tasks.

Tune on dev, freeze, test once on held-out.

The router puts the tradeoff in front of you. A person picks the point.

Router, cascade, fallback. Every switch passes an eval.

Monday. Turn on invocation logging. Sample one request type. Label it. Validate one judge.

Photographs, now.

Then questions.

---

## Questions. About 7 minutes.

If they ask for a guarantee that routing will not lose accuracy, go back to the title. It depends on the tolerance, and on the task.

If they ask about ARC closer to Opus, that is not board 4. It is v3, on the chart of board 6. 97.7 against 99.7. In BENCHMARK.md, against Opus, ARC gold at every frozen lambda gives up 2.0 points, interval +0.3, +4.0, and saves 95.3% of cost. The pass rate is 97.7%, interval 95.3–98.9. Do not move that onto the v2 board.

If they ask about spend, do not invent a total out loud. The ledger is not updated in this talk.

If they ask for the v1, v2, and v3 numbers side by side, the strip is at the bottom of boards 8, 9, 10, and 11, and the pool numbers are also on step 12, and in BENCHMARK.md.
