# Speaker script: Eval-Driven LLM Routing

AWS re:Invent 2026 · chalk talk · 60 min · **Luca** and **Olivier**

Follows `outline-v7.md` (2 Nov: plan, timings, drawings, prepared answers). **Every number is from the dev set (360 requests)** in `../RESULTS.md`, `../REPORT.md`, `../DECISIONS.md`, `../DISCUSSION.md` and `../demo/data/generic/report.md`, and is said as "dev". **[HELD-OUT TBD]** marks the final number from the one fresh held-out run, not done yet. Dev numbers are never final, nothing is "guaranteed", and simulated figures are never results. Board drawings d4, d5 and d7b are redrawn in PR `board/findings-v2`. Demo commands: `../demo/DEMO.md`.

## How to read this script

**LUCA:** Lines in this style are spoken. A name in bold, then what that person says.

**OLIVIER:** Same for Olivier. Say it in your own words; the content matters, not the exact wording.

> ✏️ **DRAW** (who): something to write or draw on the board.
>
> 🖥️ **SHOW** (who): something on the screen or laptop.
>
> ❓ **ROOM**: an interactive moment: wait for answers.
>
> 🎬 **ACTION**: a movement, handoff or timing cue.

Everything in a grey box is an indication, never read aloud. Everything outside the boxes is dialog.

**Roles.** Luca leads the content: business framing, the floor, the audience question, the demo (on his M4 Pro), operations, close. Olivier is the builder: data, judges, statistics, runtime, AWS. Whoever is not speaking is the **room runner**: repeats audience questions into the mic, writes deferred ones on the parking-lot flip chart, keeps time (five fingers = five minutes left in the part, touching an ear = wrap up now).

**Markers.** Black = structure. Green = quality scores. Red = cost. **Blue = human decisions only.**

---

## Before the session (15 min before doors)

> 🎬 **ACTION** (both): pre-draw the session title, the five column dividers, and the EMPTY d5 frame (column heads "Sol judge | Opus judge | cost", row labels only). Write "PARKING LOT" on the flip chart. Test every marker.
>
> ![Board plan](../board/board-plan.png)
>
> 🖥️ **SHOW** (Luca): open a terminal in `demo/` on the M4 Pro and check the replay runs (`uv run python cli.py run --config always-opus --limit 4 --speed 0`). Replay mode needs no network and no AWS credentials. Terminal font ≥ 24 pt, light theme, Do Not Disturb on. Keep `demo/artifacts/demo_no_nova.png` and `demo_no_nova.cast` ready as backups.
>
> 🖥️ **SHOW** (Luca): intro slide on screen: **"Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy"** with the subtitle **"Cut costs within a measured quality budget"**, speaker names, QR code to the repo.

---

## Part 1 — Intro, hook, the problem (0:00–0:06)

> 🎬 **ACTION**: Luca at the front, Olivier by the board with a red marker.

**LUCA:** Good morning, and thanks for picking a chalk talk. I'm Luca. *[one sentence: role, and why you care about LLM costs]*

**OLIVIER:** And I'm Olivier. *[one sentence: role]*. I'm the one who'll be drawing, so apologies in advance for my handwriting.

**LUCA:** Before we start, three quick questions. Hands up: who runs LLMs in production today?

> ❓ **ROOM**: hands up. Comment on what you see ("most of you").

**LUCA:** Keep them up if all of that traffic goes to one single model.

> ❓ **ROOM**: hands stay up for many.

**LUCA:** Last one. Keep your hand up if you know the accuracy of your *cheapest* model that could do the job, measured on *your own* traffic.

> ❓ **ROOM**: almost all hands go down.

**LUCA:** That's what this hour is about.

> 🖥️ **SHOW** (Luca): point at the intro slide.

**LUCA:** You'll notice our slide doesn't say exactly what the agenda says. The agenda says "without losing accuracy". Our slide says "within a measured quality budget". By the end of the hour you'll see why that's the honest version of the same promise.

**LUCA:** Here's the promise. We won't quote you a magic percentage, because the saving depends on your traffic. We'll show you one real experiment: four public datasets, 26 model configurations, two judges. You'll see a number that looks great and falls apart when the judge changes, and one that survives. Everything we show is our development set; the final test is one fresh held-out run, and we'll tell you exactly what's still open. And "without losing accuracy" will have a precise meaning: no measurable quality loss against the model you'd have paid for, under the strict judge, with error bars. It does not mean "identical on every request".

**OLIVIER:** One rule: this is a chalk talk, so please interrupt us. If a question needs more time, we'll write it on the parking lot over there and come back to it at the end.

> 🎬 **ACTION** (Olivier): point at the flip chart.

### Drawing 1 — the problem

> ✏️ **DRAW** (Olivier, red): one tall bar on the left of column 1. Label it "100% → Frontier". Write "to be safe?" next to it.
>
> ![Drawing 1](board/d1-problem.png)

**LUCA:** This is how most teams start. Everything goes to the biggest model, because it feels safe. But think about what "safe" means here. Nobody measured whether the big model was needed. So it's not safe. It's *unknown*. And you're paying frontier prices to answer "what are your opening hours?".

**LUCA:** So let me ask you: what makes a request *hard*? What actually needs a big model?

> ❓ **ROOM**: collect 2–3 answers. Expected: reasoning, ambiguity, long context, regulated or sensitive content. Repeat each one into the mic.

**LUCA:** Good. Now a guess: what percentage of *your* traffic really needs the big model?

> ❓ **ROOM**: collect a few numbers and pick the most common one.
>
> ✏️ **DRAW** (Olivier): under the bar, write "room: ~X%" with the room's guess. **Leave it there: Luca comes back to it in Part 5.**

**LUCA:** We'll keep that number. We'll come back to it.

> 🎬 **ACTION**: Luca hands over: "So, Olivier, why don't people just route?" Olivier steps to column 1, lower half.

---

## Part 2 — The idea (0:06–0:08)

**LUCA:** So, Olivier, if the answer is "use smaller models when you can", why doesn't everyone just do that?

**OLIVIER:** Because the routing part looks hard, but it isn't. Let me show you.

> ✏️ **DRAW** (Olivier, black): one box "router", three arrows out to "small", "medium", "large". Add red $ signs: one on small, two on medium, three on large. A big "?" under the router.
>
> ![Drawing 2](board/d2-idea.png)

**OLIVIER:** This is a router. It's an if-statement. Anyone in this room can write it in ten minutes. The hard part is this question mark: knowing which branch is *safe* for which request.

**OLIVIER:** So this isn't a routing problem. It's an eval problem. A router is an if-statement; knowing which branch is safe is an eval problem. That's the one sentence we'd like you to take home, and the rest of the hour is about building the evidence for that question mark.

> 🎬 **ACTION**: Olivier moves to column 2, top half.

---

## Part 3 — Evidence: data, one prompt, two judges (0:08–0:17)

**OLIVIER:** To answer that question, you need two things: a dataset that looks like your real traffic, and a way to score answers at scale that you can trust. Let's build both.

> ✏️ **DRAW** (Olivier, black), step 1: box "prod logs → sample".
>
> ![Drawing 3](board/d3-evidence.png)

**OLIVIER:** Step one: real production traffic. Not synthetic prompts that someone wrote on a Friday afternoon. You sample your logs and remove duplicates. On AWS, that's Bedrock model invocation logging, which sends prompts and responses to S3. One thing people miss: it's off by default, per account and per Region. If you turn it on today, you'll have a dataset in a week.

> ✏️ **DRAW** (Olivier), step 2: a padlock 🔒 and "PII scrub".

**OLIVIER:** Step two, and it's not optional: governance. You need consent to use these prompts for evaluation, a retention policy, access control. And you scrub personal data *before* you store it long-term. On AWS, Comprehend can *detect* PII and Guardrails can *mask* it. Neither is a turnkey anonymizer, so check that the scrubbing actually worked.

**LUCA:** That's usually the first question security asks, so it's worth doing first.

> ✏️ **DRAW** (Olivier), step 3: a box "slices" divided into "FAQ │ Extract │ Reason".

**OLIVIER:** Step three: we group traffic into request types: groups of requests that are the same kind of job. You might call them slices or intents. Ours are four, each one stood in for by a public dataset because we can't put customer traffic on stage: bank FAQs from Banking77, contract-clause extraction from CUAD, maths reasoning from GSM8K, and requests you shouldn't answer, from CLINC150's out-of-scope set. If you don't have request types yet, use your product's intents, or cluster embeddings and have a human name the clusters.

> ✏️ **DRAW** (Olivier), step 4: two boxes "select" and "final test".

**OLIVIER:** Step four: split the data now, before you look at any results. One set to *choose* configurations, and a final test set you don't touch until the very end. Our development set is 360 requests from the datasets' training splits; the held-out set comes only from their test splits. Everything we show today is dev.

> ✏️ **DRAW** (Olivier), step 5: box "rubric + judge ⚖ → pass / fail".

**OLIVIER:** Step five: what does "acceptable" mean? Per request type, write a rubric that a business person would sign. And prefer pass/fail over a score from 1 to 10: it's easier to validate and to do statistics on. Then a strong model applies that rubric to every answer. That's LLM-as-a-judge. Bedrock Evaluations supports it, with your own custom metrics. One more rule we kept: one generic system prompt for every model and every request type.

> ✏️ **DRAW** (Olivier), step 6: an arrow going up from the judge box, labelled "humans check judge".

**OLIVIER:** And step six, the one teams skip: never trust a judge you haven't checked. Humans label a few hundred examples blind, per slice, and you compare. The number to watch is **false passes**: the judge says pass, the human says fail. That's the error that lets a cheap model through without anyone noticing. Bedrock runs the judge for you. It doesn't prove the judge is right on *your* data.

**LUCA:** We actually got caught by this while building the experiment, didn't we?

**OLIVIER:** We did. Our first rubric was too strict. It failed an extraction answer with a perfectly correct IBAN, because the spaces had been removed. We only found it by reading through the failures. So: read your judge's failures.

**OLIVIER:** Three known biases, quickly. Judges prefer longer answers, they prefer whichever answer they see first, and they prefer their own model family. So shuffle the order, use more than one judge, from different families, and version the rubric and the judge. We used two: GPT-5.6 Sol and Claude Opus 5.5, on every answer.

**OLIVIER:** And one caveat on our data: GSM8K, our reasoning dataset, has been public since 2021, so the models have probably seen it. Read our reasoning scores as optimistic.

**LUCA:** Question for you all: would you use the same model as one of your candidates *and* as the judge?

> ❓ **ROOM**: take answers. The answer is no: it tends to favour its own answers. We had to live with it partly, because Opus is both a candidate and one of our two judges. Part 9 shows what that does.

> 🎬 **ACTION**: Olivier hands the blue marker to Luca: "...and now the machine stops and a human decides." Luca moves to column 2, bottom half.

---

## Part 4 — The floor nobody reaches ⭐ (0:17–0:26)

> 🎬 **ACTION**: the most important part of the talk. **Never cut it.**

### Luca: the human decision (0:17–0:21)

> ✏️ **DRAW** (Luca, **blue**): a stick figure labelled "owner", an arrow to a box "FLOOR ≥ __%". Leave the number empty.
>
> ![Drawing 4](board/d4-floor.png) *(d4, redrawn with dev numbers in PR `board/findings-v2`)*

**LUCA:** Look at the board. Everything Olivier drew is automation. This box is different: it's a person. This is the only blue thing you'll see today, and blue means a human decision.

**LUCA:** The floor is the minimum pass rate a request type must reach. It's a product and risk decision, signed like an SLA, by someone accountable. It is *not* a hyperparameter that an engineer tunes until the cost looks nice.

**LUCA:** Let's set one together. You run a customer-support bot. What floor would you set for FAQ answers?

> ❓ **ROOM**: take 2–3 answers. Discuss briefly if they differ (that's the point: it's a business choice).
>
> ✏️ **DRAW** (Luca, blue): write **≥ 90% ?** in the box.

**LUCA:** Let's say 90. And some request types don't get routed at all.

> ✏️ **DRAW** (Luca, blue): next to the box, "regulated → pinned Large".

**LUCA:** Anything regulated, legal or medical is pinned to the strongest model, maybe with a human review on top.

**LUCA:** So the human has decided. Olivier, which of our models clears 90?

### Olivier: what the data says (0:21–0:26)

> ✏️ **DRAW** (Olivier, green): the d4 axis from 60 to 100. A dot at 72.5 "always-Opus medium", a dot at 76.7 "best: Sonnet 5.5 high (Sol judge)". The floor at 90 as a dashed blue line. Write "nobody reaches it ✗".

**OLIVIER:** None of them. We ran eight models on Amazon Bedrock, at every reasoning level they offer: 26 configurations, 360 development requests each. The best one, Sonnet 5.5 at high effort, scores 76.7% under our main judge. Nobody gets near 90.

**OLIVIER:** And a floor nobody reaches can't drive routing. It either blocks everything, or it gets quietly ignored. Both are worse than not having one.

**LUCA:** Floor 90, best model 76.7. What would you do?

> ❓ **ROOM**: take 2–3 answers. Expected: lower the floor, change the prompt, fix the judge, compare with the big model.

> ✏️ **DRAW** (Olivier, black, big box at the bottom of d4): **FLOOR = always-Opus medium**: 72.5% Sol judge · 72.2% Opus judge · $3.81 per 360 requests · p50 4.2 s · p95 9.3 s · "dev".

**OLIVIER:** So we change the question. The reference becomes the thing you'd do anyway: send everything to the biggest model, Opus 5.5 at medium effort. On our dev set that's 72.5% under one judge, 72.2% under the other, $3.81 per 360 requests, 4.2 seconds median, 9.3 at p95. Every cheaper configuration is measured against *that*, with a 95% interval.

**OLIVIER:** One more thing we didn't expect: more reasoning didn't buy quality. Opus at low effort and at medium both score 72.5% on dev. Higher effort cost more and wasn't better.

**LUCA:** And notice what we're *not* doing: I'm not picking a margin below Opus for you. That's the next board.

> 🎬 **ACTION**: Olivier moves to column 3 (the pre-drawn d5 frame), takes green and red markers.

---

## Part 5 — The curve: which judge, in-sample vs out of fold (0:26–0:34)

> ✏️ **DRAW** (Olivier): header of d5, "vs always-Opus medium: 72.5% Sol · 72.2% Opus · $3.81". Columns "Sol judge | Opus judge | cost". Quality in **green**, cost in **red**.
>
> ![Drawing 5](board/d5-table.png) *(d5, redrawn with dev numbers in PR `board/findings-v2`)*

**OLIVIER:** Every row on this board is a configuration: either one model for everything, or one model per request type, chosen by the router's *predicted* type. Every model gets the same generic system prompt. We tried per-model prompt fixes and threw them out: the result would have been about the prompts, not the routing. Each row is scored against always-Opus on quality, cost and latency, under two judges from two families: GPT-5.6 Sol and Opus 5.5.

### Row 1: the tempting one (in-sample)

> ✏️ **DRAW** (Olivier): "a) per type: FAQ Sonnet low / extract Sonnet high / reason + out-of-scope GPT-6 Luna none" → Sol **+6.1 pp** · Opus **−4.2 pp [−7.5, −0.8]** · **−79%**. Write "in-sample" next to it.

**OLIVIER:** This is the best per-type mix we found. Under Sol, it's six points *better* than always-Opus, at a fifth of the cost. Under Opus, it's 4.2 points *worse*, and the interval doesn't include zero. Same answers. Different judge.

**LUCA:** So which judge do you trust?

> ❓ **ROOM**: take answers. Don't resolve it yet: Part 9 comes back to it.

### Row 2: one model for everything (in-sample)

> ✏️ **DRAW** (Olivier): "always Sonnet medium" → Sol +2.5 pp · Opus −1.1 pp [−3.3, +1.1] · −65%.

**OLIVIER:** Sonnet medium for everything. Above Opus under Sol, a point below under Opus, and that interval crosses zero. So it's not "Sonnet beats Opus". It's a tie inside the error bars, and it depends on the judge.

### Row 3: the one we quote (out of fold)

**LUCA:** Wait. These configurations were picked on the same 360 requests you're scoring them on?

**OLIVIER:** Yes, and that's the trap. So we redo it with nested cross-validation: pick the configuration on four fifths of the data, score it on the fifth we didn't look at, five folds, five repeats.

> ✏️ **DRAW** (Olivier): "routed Sonnet medium @0.98 · out of fold" → Sol "—" · Opus **+0.8 pp [−0.8, +2.5]** · **−50%**. Circle the row.

**OLIVIER:** Here's the route it picks. FAQ, reasoning and out-of-scope requests always go to Sonnet 5.5 medium. Extraction goes to Sonnet medium when the router is at least 0.90 confident, and up to Opus medium below that. The "@0.98" is how we selected it: each request type had to reach at least 98% of always-Opus quality on dev. It's a knob that traces the curve. It's not a margin we promise you.

**OLIVIER:** Under the strict judge, out of fold: plus 0.8 points, with an interval from minus 0.8 to plus 2.5. In plain words: no measurable difference from always-Opus, at half the cost. And it's faster: median 3.0 seconds against 4.2, p95 6.2 against 9.3. All dev.

> ✏️ **DRAW** (Olivier, bottom of d5): "Opus quality at half the cost holds under the strict judge. −79% holds only under the lenient judge, in-sample."
>
> ✏️ **DRAW** (Luca): an arrow from "−50%" back to the room's guess under Drawing 1.

**LUCA:** And remember your guess at the start: X%.

### The audience question

**LUCA:** Now, I said I wouldn't pick a margin for you. Here's why. This board is a curve: more cost saving, a bit less quality; less saving, Opus-level quality. So here's my question to you: is X% less quality acceptable for Y% less cost and less latency? Where would *you* stop?

> ❓ **ROOM**: take 2–3 answers. Luca doesn't answer it for them: the point is that a human picks the point on the curve.

### The honest moment

**LUCA:** Two warnings. First: the best mixes we picked in-sample lose two to three points once you score them out of fold. That's overfitting, and it's why we don't quote them.

**LUCA:** Second: all of this is our development set. The number for the slide comes from one fresh held-out run, done once, with everything frozen: **[HELD-OUT TBD]**. We already used our held-out set once, on 31 October, for an older version of this experiment. So the final run uses a fresh sample.

**OLIVIER:** And two corrections, because the experts in the room are already thinking them.

**OLIVIER:** First: this board routes on the router's *predicted* type, not the true one. Our router is right 87.2% of the time on dev, and every number here already includes its mistakes. You'll see the biggest one in Part 9.

**OLIVIER:** Second: cost per request is a simplification. The real metric is **dollars per acceptable answer**: real tokens in and out, retries, the router's own cost, fallbacks, and the judging. And report **coverage**, the share of traffic that actually goes to a cheaper model.

**LUCA:** And your saving depends on your mix. That's why we're not quoting you a number for *your* traffic.

> 🎬 **ACTION**: Olivier moves to column 4, top half. Luca becomes room runner.

---

## Part 6 — Runtime: route or cascade (0:34–0:40)

**OLIVIER:** We have a policy. Now, how does it run on each request? There are two patterns.

> ✏️ **DRAW** (Olivier, black), top line first: "request → router → policy → S / M / L".
>
> ![Drawing 6](board/d6-runtime.png)

**OLIVIER:** Pattern one: **route first**. A router decides the slice, the policy maps the slice to a model. One model call, plus a small cost for the router. Best when slices are clear and latency is tight.

> ✏️ **DRAW** (Olivier): a branch from the router: "conf. low → L".

**OLIVIER:** And when the router isn't sure, we fall back *up*, to the big model. Never down.

> ✏️ **DRAW** (Olivier, dotted line underneath): "Small → check → escalate to L".

**OLIVIER:** Pattern two: **cascade**. No router. Always try the small model, check the answer, escalate if the check fails. Simple, but escalated requests pay twice, in money and in latency. It works best when checking is cheap, like validating extracted JSON against a schema. And many teams combine them: route first, cascade only inside the fuzzy slices.

**OLIVIER:** Now, the router is a model too. So it gets the same treatment as everything else on this board: its own accuracy, measured. You have a few options: embeddings with a small classifier, a small LLM prompted to classify, or a decision model.

**OLIVIER:** We used **Strands Decider**, the 2B model built on Qwen 3.5. It's open weights, on Hugging Face, and it runs locally, so routing costs nothing in model fees. It doesn't generate text: it picks one option from a list you give it and returns a confidence score with every decision. That confidence is what drives this fallback arrow: in our headline route, extraction requests it's less than 0.90 sure about go up to Opus. *[VERIFY the README calibration claim before quoting it.]*

**OLIVIER:** We kept its request-type descriptions generic, same rule as the prompt: no tuning to our datasets. On dev it's 87.2% accurate, 314 out of 360. Extraction and reasoning are perfect. FAQ is the weak spot: 42 of 120 bank FAQs get labelled out-of-scope. We didn't fix that. It's the known failure mode, and we'll come back to it.

**LUCA:** And could the router learn as it goes, from a judge?

**OLIVIER:** We built that. On our data it added nothing over the static route: on reasoning the cheap models already match Opus, and the learning judge only added cost. The small judge we'd have learned from also failed its agreement bar on every request type. So the route you see is static.

**OLIVIER:** A few safety rules. Low confidence goes *up*, never down. High-risk request types are pinned. Guardrails on every path, whatever model answers. And put adversarial examples in your eval set, because users and prompt injections will try to push requests onto the cheap path.

**OLIVIER:** One sentence on agents: tool-calling reliability is its own request type, and since agent loops multiply model calls, routing matters even more there.

**LUCA:** Question for the room: your p95 latency budget is one second. Route or cascade?

> ❓ **ROOM**: answer is route. Cascades roughly double the latency of every escalated request.

**OLIVIER:** Enough drawing. Luca, show them the run.

> 🎬 **ACTION**: Luca goes to his laptop (replay mode, no network needed). Olivier stands next to the screen.

---

## Part 7 — Demo: replay of the dev run (0:40–0:47)

> 🎬 **ACTION**: **never cut.** Luca types, Olivier narrates. Commands run from the `demo/` folder (`demo/DEMO.md`). Replay mode: recorded dev answers and verdicts, $0. Never pass `--live` on stage.

**LUCA:** What you'll see is our development run, replayed request by request. For each one: the type the router predicted and how sure it was, the model that answered, both judges' verdicts, and the cost and latency. Nothing is judged live: it's the recorded run.

### The reference (≈ 1 min)

> 🖥️ **SHOW** (Luca): `uv run python cli.py run --config always-opus --speed 1.0`

**OLIVIER:** This is always-Opus, the reference from Drawing 4. Every request costs the most, and this is the quality everything else is compared with.

### The cheap per-type route (≈ 4 min)

**LUCA:** Now config a), the per-type route from the top row of the board, judged by Opus. Twelve requests. Before I press Enter: how much cheaper than always-Opus?

> ❓ **ROOM**: collect 2–3 guesses (about 30 seconds).
>
> 🖥️ **SHOW** (Luca): `uv run python cli.py run --config no-nova --rule opus --speed 1.5`

**OLIVIER:** *(while it runs)* See the yellow MISROUTED flag? That's a bank FAQ the router called out-of-scope. Watch what the judges do with it.

**OLIVIER:** And here: Sol says PASS, Opus says FAIL. Read the two reasons. Opus wants the answer to say explicitly that the request is out of scope.

> 🖥️ **SHOW**: the result panel: quality under four judge rules with CIs, the delta vs always-Opus, cost per 360, p50/p95, then the full-dev table. **Read the numbers off the screen; don't recite them.**

**LUCA:** *(reading the screen)* Much cheaper, and under Sol it looks better than Opus. Now look at the Opus-judge column. And the guesses from the room were... *(compare with the guesses)*.

**OLIVIER:** Three honesty points, because you should ask them. One: this is a replay of recorded dev answers and verdicts. Nothing was judged live.

**OLIVIER:** Two: twelve requests have huge error bars. The numbers that count are the full-dev table at the bottom: 360 requests, and still dev. The held-out run is still to come.

**OLIVIER:** Three: this is the −79% route, the one that doesn't survive the strict judge. The route we'd defend is the half-cost one circled on the board.

**LUCA:** So to get *your* number, run this on 500 requests from your own logs. The code is in the repo.

> 🎬 **ACTION**: if something breaks, don't debug on stage:
> - Rendering broken → re-run with `--no-color`.
> - Laptop down → show `demo/artifacts/demo_no_nova.png` (or play `demo_no_nova.cast`). Say: "Here's the same replay, recorded."
>
> 🎬 **ACTION**: Olivier goes back to the board, Drawing 6.

---

## Part 8 — AWS reference architecture (0:47–0:50)

> 🎬 **ACTION**: cuttable to 2 minutes if the demo ran long.

**LUCA:** People always ask: how do I build this in my account on Monday?

> ✏️ **DRAW** (Olivier, small): AWS names under each box of Drawing 6, then one line for the offline loop.
>
> ![Offline loop](board/d8-aws-offline.png)

**OLIVIER:** The router: a classifier, or Decider self-hosted on SageMaker, ECS or EKS. Decider is open weights. As of October it's not a managed Bedrock model. *[re-check right before re:Invent]*

**OLIVIER:** The policy: a versioned config in AWS AppConfig. Slice to model, threshold, fallback. Changing the policy is a reviewed deployment, not a code change.

**OLIVIER:** The models: Amazon Bedrock. And here's a cost lever we found while preparing: for Anthropic models, a global cross-Region inference profile costs 10% less than a US-only one. Check your data residency requirements before using it, but it's 10% that costs you nothing in accuracy.

**OLIVIER:** Guardrails on every path. And other cost levers stack *on top* of routing, and you measure them the same way: prompt caching for long repeated prefixes, batch inference for offline work, and Bedrock Model Distillation. A distilled model is just one more column in the table.

**LUCA:** And the question you're all thinking: why not Bedrock Intelligent Prompt Routing?

**OLIVIER:** Use it when it fits. It routes within a model family, with a quality setting and a fallback model you configure. Build this when you need *your* business KPI, a proven floor per slice, candidates across model families or distilled ones, pinned slices, and an audit trail. They work together: the managed router can be a column in your table. And whichever you pick: measure the router's cost and latency and include them.

**LUCA:** Where would this break in *your* account?

> ❓ **ROOM**: expected answers: logging is off, quotas, data residency, nobody to label data. Write good ones on the parking lot.

> 🎬 **ACTION**: Luca moves to column 5, top half, black marker.

---

## Part 9 — Day 90: staying above the floor (0:50–0:55)

> 🎬 **ACTION**: cuttable to 3 minutes.

**LUCA:** Here's the uncomfortable part. The policy we just built is right on day one. On day ninety, it's quietly wrong. Traffic changes, models change, and nobody notices. So we need a loop.

> ✏️ **DRAW** (Luca, black): the loop in column 5, top half: observe → drift? → re-benchmark → shadow → roll out / roll back. Then the "versions" line underneath.
>
> ![Drawing 7](board/d7-day90.png)

**LUCA:** Observe. Sample live traffic on every route, judge it, and publish metrics to CloudWatch: pass rate per slice, fallback rate, coverage, p95, dollars per acceptable answer. And alarm *before* a slice gets close to its floor, not after. This is something you build: Bedrock Evaluations doesn't alarm on production for you.

**LUCA:** Drift triggers. A change in traffic mix. A new kind of request after a product launch. A new model version, or a deprecation. A change to the judge or the rubric. Each one triggers a re-benchmark, plus a regular schedule.

**LUCA:** Rollout. A new candidate runs in shadow on live traffic first. A new policy rolls out gradually with AppConfig deployment strategies, and rolls back automatically if an alarm fires. And policy changes are reviewed: the floor owner signs.

**LUCA:** Versions. Every routing decision can be traced back to the data, the rubric, the judge, the model and prompt, and the policy that approved it. When an auditor asks "why did this customer get the small model?", that's your answer.

**LUCA:** Your turn: name a production failure mode we haven't covered.

> ❓ **ROOM**: take answers. Write the good ones on the parking lot.

### Who judges the judge? What does judging cost? (≈ 3 min, inside Part 9)

> 🎬 **ACTION**: if short on time, skip the failure-mode question above and go straight here. Olivier takes the black and green markers and goes to column 5, under Drawing 7. Luca stays in the room and asks the questions the audience is about to ask.
>
> ✏️ **DRAW** (Olivier), Drawing 7b (**d7b**, redrawn in PR `board/findings-v2`): Decider → Sonnet 5.5 medium $$ (FAQ, reasoning, out-of-scope; extraction when confidence ≥ 0.90) / Opus 5.5 medium $$$ (extraction below 0.90) → answer → two judges, GPT-5.6 Sol and Opus 5.5, on every answer → "agree 86.3% (κ 0.69) · out-of-scope 63.4% (κ 0.27)". Red box last: "judge cost counts in total cost".
>
> ![Drawing 7b](../board/d7b-judge.png)

**LUCA:** Olivier, you just showed us two judges disagreeing on the same answers. Who judges the judge? And who pays for all that judging?

**OLIVIER:** We don't trust one judge, so we ran two, from two families, on all 9,360 dev answers. They agree on 86.3% of verdicts, kappa 0.69. On reasoning they agree 100%. But on out-of-scope requests, only 63.4%, kappa 0.27. Sol passes about half of those answers; Opus passes 13%, because Opus wants an explicit "this is outside what I can help with".

**LUCA:** And out-of-scope is where the router makes its big mistake.

**OLIVIER:** Exactly. 42 of our 120 bank FAQs get labelled out-of-scope by the router. So a real customer question gets answered as if it shouldn't be answered, and then judged against the out-of-scope rubric, by two judges who don't agree on what that rubric means. Where the judges disagree is where the routing errors are.

**LUCA:** Why not just fix the router?

**OLIVIER:** We could rewrite its type descriptions for this dataset and the number would go up. We didn't, for the same reason we kept one generic prompt: then we'd be measuring our tuning, not the method. So it stays on the board as the known failure mode, and it's the first thing we'd check in your traffic. It's also why the cheapest model we started with was dropped: it answered those 42 with short deflections or refusals.

**LUCA:** And are the judges biased toward their own family?

**OLIVIER:** Maybe a little. Opus is the stricter judge everywhere except on its own answers, and Sol rates its own family about ten points above Opus. Weak hints. We can't separate them from plain strictness without a third judge.

**LUCA:** And the cost?

**OLIVIER:** Every judgement is a model call. Having Opus re-judge every dev answer cost $67.93, more than generating all the answers for all 26 configurations. So rule one: judge cost counts in total cost. And the judge you pick changes the headline: minus 79% under one, minus 50% under the other.

> ✏️ **DRAW** (Olivier, red): box "judge cost counts in total cost".

**LUCA:** Question for you all: in your system, what costs more per day, answering or checking the answers?

> ❓ **ROOM**: take 2–3 answers. Then: "If you don't know, you have the same problem we had."

> 🎬 **ACTION**: dev numbers only, always said as "dev". Never quote simulated numbers or write them on the board. The reference is a target we measure against, never "guaranteed". Prepared answers in `outline-v7.md` cover the follow-ups.

> 🎬 **ACTION**: Luca takes the blue marker and goes to column 2 (Drawing 4).

---

## Part 10 — Close and questions (0:55–1:00)

> ✏️ **DRAW** (Luca, **blue**): circle **FLOOR = always-Opus medium** on d4 and the circled out-of-fold row on d5.

**LUCA:** If you remember one board, it's this one. Three questions. What is acceptable? A human decides, against the model you'd have paid for, with a judge you've checked. What proves a cheaper route is acceptable? A curve, out of fold, under the strict judge, then one held-out run. How do you stay there? Observe, re-benchmark, roll out carefully.

**OLIVIER:** A router is an if-statement. Knowing which branch is safe is an eval problem.

**LUCA:** Measure first. A human sets the floor. Prove each cheap route clears it. Then let the data pick the model.

> 🎬 **ACTION**: **[DECISION: Luca]** this takeaway still implies a pass/fail rule ("lower bound ≥ floor" on S09), which conflicts with the headline route's lower bound of −0.8 pp. Proposed replacement, for Luca to confirm: "Measure first. Put every cheaper option on a curve against the model you'd pay for, judged twice. A human picks the point. Then let the data route."

**OLIVIER:** And on Monday morning: turn on invocation logging. Sample 500 requests from your biggest request type. Have humans label 200 of them. Validate one judge, then add a second from another family.

> 🖥️ **SHOW** (Luca): the resources slide with the QR code, then the dataset credits slide (Banking77, CUAD v1, GSM8K, CLINC150 + oos).

**LUCA:** Everything we drew today, the demo code and the dev results, is behind this QR code.

**LUCA:** Let's go back to the parking lot first.

> 🎬 **ACTION**: answer parking-lot questions, then open questions until time. Prepared answers are in `outline-v7.md` ("Prepared answers to hard questions"). Photograph the final board.

---

## Timing cheat sheet

| Clock | Part | Speaking | If late |
|---|---|---|---|
| 0:00 | 1 Intro and problem | Luca (Olivier draws) | Cut to 4 min |
| 0:06 | 2 The idea | Olivier | — |
| 0:08 | 3 Evidence | Olivier | Cut to 7 min |
| 0:17 | 4 The floor nobody reaches ⭐ | Luca → Olivier | **Never cut** |
| 0:26 | 5 The curve: which judge, in-sample vs out of fold | Olivier + Luca | **Never cut** |
| 0:34 | 6 Runtime | Olivier | — |
| 0:40 | 7 Demo (dev replay) | Luca types, Olivier narrates | **Never cut** |
| 0:47 | 8 AWS architecture | Olivier | Cut to 2 min |
| 0:50 | 9 Day 90 + who judges the judge | Luca (Olivier draws d7b) | Cut to 3 min: skip the failure-mode question, keep d7b short |
| 0:55 | 10 Close and Q&A | Luca + Olivier | **Never cut** |
