# Chalk talk — Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy

Draft v1 (pre-review). AWS re:Invent 2026, chalk talk, 60 min, 2 speakers (Speaker A / Speaker B placeholders).
All numbers are ILLUSTRATIVE until replaced with the speakers' real data.

## Abstract (as submitted)

This session shows how to build an eval-driven LLM routing system: harvest a production eval dataset, define accuracy KPIs using LLM-as-judge, set a non-negotiable accuracy floor as the practitioner's decision, benchmark candidate models, and generate a routing policy optimized for cost within that floor. Result: approximately 80% cost reduction at maintained accuracy. A reference architecture you can start implementing immediately.

## Roles

- Speaker A "decision-maker": business framing, accuracy floor, results, trade-offs.
- Speaker B "builder": data, judge, benchmarking, policy generation, AWS architecture.
- Whoever is not at the board is "room runner": repeats audience questions into the mic, writes deferred questions in a parking-lot corner, keeps time with hand signals, asks the planned audience questions.

## Timeline (v1, before decision-model addition)

| Time | Segment | Lead | Cuttable? |
|---|---|---|---|
| 0:00–0:04 | Opening + audience poll | A | No |
| 0:04–0:09 | Problem: one model for everything | A | No |
| 0:09–0:11 | Insight: you can't route what you can't measure | B | No |
| 0:11–0:18 | Step 1: Harvest eval dataset | B | to 4 min |
| 0:18–0:27 | Step 2: Accuracy KPI + LLM-as-judge (+ judge validation vs humans) | B | to 6 min |
| 0:27–0:33 | Step 3: Accuracy floor (human decision, blue marker) | A | Never |
| 0:33–0:40 | Step 4: Benchmark candidate models (score matrix) | B | No |
| 0:40–0:45 | Step 5: Generate routing policy (cheapest model >= floor per class) | A+B | No |
| 0:45–0:50 | AWS reference architecture (runtime band) | B | to 3 min |
| 0:50–0:53 | Feedback loop + failure modes | A | to 1 min |
| 0:53–0:59 | Open Q&A + parking lot | Both | grows |
| 0:59–1:00 | Close + CTA | A | No |

## Segment content (summary)

- Opening: polls ("who runs LLMs in prod", "who sends everything to one model", "who knows the accuracy of their cheapest viable model on their own traffic"). Set chalk-talk rules, parking lot.
- Problem: red bar "frontier model on 100% of traffic". Ask room what share of traffic really needs the biggest model; write the guess.
- Insight: five empty boxes. "A router is an if-statement; knowing which branch is safe is an eval problem."
- Step 1 Harvest: real prod traffic, sample, PII scrub, dedupe, stratify by query class; "a few hundred labeled examples per class". AWS: Bedrock model invocation logging -> S3, Athena/Glue sampling, PII removal (Comprehend / Guardrails). Planned Q: how to get classes (clustering, LLM classifier, product intents).
- Step 2 KPI + judge: per-class KPI (rubric score, pass/fail, reference match). Strong judge model + written rubric; Bedrock Evaluations LLM-as-a-judge. Validate judge vs 100–200 human labels, agreement threshold. Biases: verbosity, position, self-preference; mitigations: swap order, different-family judge, strict rubric. Planned Q: same model as candidate and judge?
- Step 3 Floor: only blue box = human. Product/risk decision, not hyperparameter. Per-class floors (FAQ >= 90, regulated >= 98). Non-negotiable. Interactive: room picks a floor for a support bot; write 90%.
- Step 4 Benchmark matrix (illustrative):

| Class (traffic share) | Large | Medium | Small |
|---|---|---|---|
| FAQ (60%) | 97 | 96 | 93 |
| Extraction (25%) | 95 | 92 | 84 |
| Reasoning (15%) | 93 | 85 | 70 |
| Relative cost / query | 1.0 | 0.2 | 0.02 |

  Same dataset, same judge, record latency, multiple runs / variance. AWS: Step Functions or Bedrock batch inference, scores in S3/DynamoDB.
- Step 5 Policy: blue line at 90; circle cheapest >= 90 per row: FAQ->Small, Extraction->Medium, Reasoning->Large. Cost 0.6*0.02 + 0.25*0.2 + 0.15*1.0 = 0.21 -> ~79% cheaper. Honest moment: blended accuracy ~95.9 -> ~92.8; "maintained" = every class stays above floor, not identical to frontier.
- AWS architecture: Request -> classifier -> policy lookup (AppConfig/DynamoDB) -> Bedrock model -> response. Low-confidence fallback to Large. Compare to Bedrock Intelligent Prompt Routing (managed, within a model family) vs this approach (explicit floor you own, your own traffic). Router cost small vs savings.
- Feedback loop: arrow from response back to harvest (sample -> re-eval). Failure modes: distribution shift (re-benchmark on schedule and on new model release), judge drift (recheck vs human set), classifier errors (fallback), shadow/canary on policy change.
- Q&A prepared: who judges the judge, is the floor arbitrary, where does 80% come from, latency, re-benchmark cadence, agents / multi-step.
- Close: circle the floor. "Measure first, set your floor, let the data pick the model. Start with 200 examples per class and one judge you've checked against humans." CTA: repo/blog QR.

## Whiteboard (summary)

Zones: Zone 1 offline pipeline (top band), Zone 2 runtime (bottom band), Zone 3 score matrix + cost math (top right), Zone 4 parking lot (bottom right). Colors: black structure, red cost, green accuracy, blue human decisions (floor only). 20 scripted strokes; final main stroke = feedback arrow runtime -> Harvest. Pre-drawn: zone lines, parking lot label, title.

## Proposed addition: decision models as the router (from last turn)

- Strands Decider 2B (Strands Labs, released 2026-10-01): open ~2B decision model, runs locally, picks among predefined options/typed questions, returns label + confidence, no text generation. Same category: TypeSafe AI's Jev (closed API), Cloudflare Clef. (Source: launch press coverage only; not tested.)
- Fits as: the classifier box; its confidence drives the low-confidence fallback; answers "router cost" objection; and the router itself gets evaluated with the same method (router accuracy on harvested set, its own floor, benchmark Decider vs Jev vs embeddings classifier vs small LLM).
- Timing: architecture 0:45–0:54 (+4 min), feedback/failure 0:54–0:56, Q&A 0:56–0:59.
- Open: is Decider available on Bedrock or self-host only (SageMaker/ECS)? No independent accuracy numbers seen.

## Self-identified gaps (Kiro, before external review)

1. Classify-then-route vs CASCADING (try small, escalate on verifier/judge/confidence failure) is not covered. It is the most common alternative the audience will raise; needs its own board moment and trade-off (cascade = extra latency + double cost on escalations, no classifier needed).
2. Statistical rigor of the floor: with n=200 per class at p≈0.9, 95% CI ≈ ±4 pts. FAQ Small at 93 is not reliably above a 90 floor. Policy rule should be "lower confidence bound >= floor", plus per-class sample-size guidance. This is the strongest technical hole.
3. Title says "without losing accuracy" but the example blended accuracy drops ~3 pts. Must be framed up front (floor-based definition), or skeptics will call it out.
4. The 80% claim: need real source (customer/workload, baseline model, time window). If illustrative, say so.
5. Other cost levers the audience will compare: prompt caching, batch inference, model distillation (Bedrock Model Distillation), provisioned throughput, prompt compression. Position routing as composable with them, not a replacement.
6. Prompt portability: a prompt tuned for the Large model may underperform on Small; per-model prompt variants must be part of the benchmark (benchmark model+prompt pairs).
7. Multi-turn / agentic: route per request vs per conversation; switching models mid-conversation; tool-calling reliability differs by model; agent loops multiply cost so routing matters more.
8. Online evaluation: production sampling with judge (not just offline), alarms when per-class judged accuracy approaches floor (CloudWatch), automated rollback of policy.
9. Multi-objective: latency (TTFT/p95) and throughput/quotas as constraints alongside cost; throttling fallback; cross-region inference.
10. Judge cost and eval cost: the offline judge pass costs money; show it amortizes. Also judge model choice changes over time -> version the judge + rubric with the dataset.
11. Governance: using production prompts for evals (consent, retention, access control, PII), and responsible AI: guardrails apply regardless of routed model; high-risk classes pinned to stronger model.
12. Versioning/reproducibility: dataset version + judge version + rubric version + model version + policy version = audit trail; policy as config with change review.
13. Cold start: what if you have no production traffic yet (new app)? Synthetic seed set, then replace with harvested data.
14. Takeaway artifact: abstract promises "reference architecture you can start implementing immediately" — need a repo/blog/QR or a printed one-pager, otherwise the promise is unfulfilled.
15. Audience level / persona: re:Invent chalk talks are usually 300–400 level; audience = ML engineers, platform/architects, some FinOps/eng managers. Tailor depth; avoid basic LLM intros.
