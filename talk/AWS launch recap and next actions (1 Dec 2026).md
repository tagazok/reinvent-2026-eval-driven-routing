# COM322: launch recap and next actions (1 Dec 2026)

Dec 1, 2026 · @Luca Bianchi

## Bottom line

None of the three launches changes the COM322 thesis. Two support it, and only one touches the demo: Strands Decider v2 upgrades a component the repo already runs.

- **SageMaker AI optimizer:** the same "evaluate first" principle, productized. It selects one model and does not route. Mention it; do not demo it.
- **Strands Decider v2:** a direct upgrade of the local Decider (2610, v1, 2B) that classifies requests and judges answers in routers v1 to v3. Test it by swapping it into the same slot.
- **Amazon Ergo:** a new candidate answerer, announced today, with no price, license or benchmarks. Use it as an opening example; test it on dev only after the talk.

## The announcements

All figures are from the vendors' own announcements; none is independently verified, and I read only the announcement pages, not the repos or benchmark methods.

|  | SageMaker AI optimizer | Strands Decider v2 | Amazon Ergo |
| --- | --- | --- | --- |
| Date | Posted 29 Nov 2026 | Date not stated on the page I read | Announced 1 Dec 2026 |
| What it is | Agent-guided workflow: criteria, model leaderboard, deploy, monitor live traffic | Five open-weight (Apache-2.0) "system one" models on Gemma 4 (E2B to 31B) that score supplied options in one forward pass | 1.1T-parameter open-weight model for long-horizon agent tasks, tuned for coding |
| Role in our method | Evaluation and model selection | Router, escalation signal, judge screen | Candidate answerer |
| Routing | Not mentioned | Core use: cascade and routing | Not a router; Amazon engineers pick Claude or Ergo by time versus cost per task |
| Vendor numbers | None on quality | As a Haiku 5.5 / Sonnet 5.5 router: 94% of Sonnet's tasks at 44% of the cost; expected calibration error 0.027 (31B) | More than 400 output tokens/s on Bedrock/Trainium3; about 2,200 in turbo mode |
| Unknown | Pricing; named models; only us-east-1 and us-west-2 | Fit to our task mix; the repo's server interface | Price, license, quality benchmarks, confirmed Bedrock availability |

## How each fits the talk and the repo

**SageMaker AI optimizer: supports the thesis, does not compete.** It turns a use case into criteria, ranks candidate models including your current one, and deploys one that meets them, then scores a sample of live traffic. That is the "sometimes the best router is a static router" outcome, plus the online half of the feedback loop. When no model qualifies it offers customization (fine-tuning, DPO), not routing. It also builds its own criteria, which conflicts with the one generic rubric and no per-task tuning rule.

**Strands Decider v2: the one that fits the demo.** The repo's local Decider is already a Strands model, and it is the router's classifier and the free judge in router v3. Decider v2's cascade claim (94% of Sonnet's tasks at 44% of the cost) uses the same X%-for-Y% framing as your question to the audience, but it comes from public benchmarks and a vendor, so label it vendor-claimed. Its reported calibration matters because your thresholds depend on calibrated confidence.

**Ergo: a candidate, not a component.** Amazon engineers choose between Claude and Ergo by priority, not by evidence, which is the argument for an eval set. With no price there is no cost axis, and the 4-task mix is not agentic work, so a null result would mean little. The natural fair test is the BigCodeBench slice, with the pass criterion fixed first.

## What the repo check corrected

I read `main` of `aletheia/reinvent-2026-eval-driven-routing` (docs only, no paid calls). It contradicts three things I said earlier.

- **The Decider is already Strands.** It is `strands-decider-2B-qwen3.5-v1-2610`, local on your Mac (MPS), $0. It labels each request with a category and a confidence, and in router v3 it also judges the dev answers; gold overrides it for quality.
- **Luna was already routed.** Routers v2 and v3 on the nine-dataset set choose among Luna, Sonnet and Opus from cached answers (v3 uses a λ cost-per-point rule). The 4-task headline run (heldout\_v2, 1,350 items, Opus judge) used Sonnet and Opus. What does not exist is a sequential Luna, Sonnet, Opus escalation.
- **The brief's "router" is a Decider rule.** The coded extraction rule sends Decider-predicted extraction with confidence below 0.90 straight to Opus, otherwise Sonnet. A repo planning note describes extraction as a Sonnet plus Ministral-3-14B cascade instead; the two should be reconciled before the talk.

**Naming collisions to fix on slides.** The repo says "v1/v2/v3" for routers, held-out sets and Deciders, and Strands now has its own "Decider v2". Use "Decider 2610" for what you run and "Decider v2" for the new release.

## Next actions

Steps 1 to 6 cost nothing and need no approval; the paid steps wait for your go-ahead, as `AGENTS.md` requires.

| # | Action | Cost | Approval |
| --- | --- | --- | --- |
| 1 | Confirm which held-out sets are still sealed (`DECISIONS.md` entry 38 said "held-out v3 still sealed" on 4 Nov) | $0 | None |
| 2 | Reconcile the extraction rule (Decider confidence 0.90 gate versus the Sonnet plus Ministral cascade) and fix the naming on slides | $0 | None |
| 3 | Add one positioning slide: SageMaker optimizer selects one model, Decider routes, Ergo shows manual selection; mark every vendor figure "vendor-claimed" | $0 | None |
| 4 | Check that Decider v2 runs on the repo's local server and endpoint; pick the model size | $0, local | None |
| 5 | Pre-register the swap: same slot as Decider 2610, dev labels and judge audit (AUC against gold) compared first, frozen threshold rule and hash, current Decider kept as control, random-split control added | $0 | None |
| 6 | Run dev, freeze, then read the sealed held-out once by replay over cached answers | $0 if answers are cached | Only if new answers are needed |
| 7 | Optional: Luna, Sonnet, Opus sequential escalation on the 4-task mix. Check Luna's dev numbers first; two thresholds need a frozen selection rule and p95 latency reporting | Paid; Luna answers missing for that mix | Yes, against the spend ledger and cap |
| 8 | After the talk: Ergo on the dev BigCodeBench slice once it has a price and Bedrock access | Paid, dev only | Yes |

Skip: running the SageMaker optimizer in the live demo. Its models, pricing and criteria handling are unknown, and a live agent workflow is a stage risk.

## Open questions and risks

- **Is a sealed held-out set left?** The whole swap plan depends on it. If none is, Decider v2 results can only be shown as dev-only.
- **Does Decider v2 match the repo's server interface?** Unchecked. The repo calls a `/v1/systemone` endpoint on a pinned v1 model.
- **Which Decider v2 size?** Smaller models fit the Mac and the stage; larger ones may be better calibrated. Pick it before looking at results.
- **Vendor numbers are not ours.** The 94% at 44% cost and the 400 tokens per second figures come from announcements, on public benchmarks or Amazon's own serving.
- **Existing bar-raiser risks still stand:** the Opus-only judge on the headline, the borderline tie against Opus (+1.26 pp \[−0.15, +2.59\]), and the unmeasured per-turn routing.

## Sources

- [Amazon SageMaker AI optimizer, agent-guided](https://aws.amazon.com/about-aws/whats-new/2026/11/sagemaker-ai-optimizer-agent-guided/)
- [Introducing Strands Decider v2](https://strandsagents.com/blog/introducing-strands-decider-v2/)
- [TechCrunch: Amazon releases its first open-weight model, Ergo](https://techcrunch.com/2026/12/01/amazon-releases-its-first-open-weight-model-ergo-to-protect-enterprise-exhaust/)
- Repo: `aletheia/reinvent-2026-eval-driven-routing`, `main` (docs read: `AGENTS.md`, router v2 and v3 notes, `demo/DYNAMIC_ROUTER.md`, `docs/fresh-heldout-plan.md`, `demo/decider.sh`, `demo/config.json`)
