# Eval-driven LLM routing: experiment report (dev set)

COM322, AWS re:Invent 2026, "Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy" (Luca Bianchi).

This report covers the experiments run on 31 Oct – 1 Nov 2026 (Europe/Rome). It is written for a technical reader or reviewer who did not follow the working chat. Every number comes from an artifact in this repo, and the source file is named next to each table.

The detailed working log is in `DISCUSSION.md` §12–16. Decisions and open items are in `DECISIONS.md` ("Open").

**Status.** Everything below is measured on the **dev** set. None of these experiments opened or ran the held-out set.

The held-out set was used once before, on 31 Oct, in the earlier Nova-Micro-vs-Opus phase with the old per-task prompts (DISCUSSION.md §8: always Opus 86.1%, always Nova Micro 53.0%). Nothing in this report was tuned on that run.

---

## 1. Goal

Can a router that sends each request to a cheaper model cut cost (and latency) relative to sending everything to the strongest model (**always-Opus**: Claude Opus 5.5, medium effort) at **equal quality**? And how strongly does the answer depend on how quality is judged? The result is shown in the talk as a quality / cost / latency curve relative to always-Opus.

## 2. Setup

**Dev set.** 360 items, from the official **train** splits only (`demo/DATASETS.md`):

| Request type | Source | Items |
|---|---|---|
| faq | banking77 | 120 |
| extraction | CUAD (contract clauses) | 80 |
| reasoning | GSM8K | 80 |
| out_of_scope | CLINC150 (out-of-scope intents) | 80 |

**Held-out set.** 1,350 items (`demo/data/heldout_v1.jsonl`), from official **test** splits only, with seed 20261202 fixed beforehand. No held-out file was opened during this work. Its only earlier use was the 31 Oct run of the old strategies (see Status above).

The plan is a single measurement of the frozen curve and configuration:
- `frontier.heldout_curve()` gives every frozen point once, with a paired-bootstrap 95% CI.
- Nothing is re-selected on held-out.
- The run refuses without Luca's explicit authorisation (`frontier.py heldout`, `heldout_plan.py collect`).
- Cost estimates exist (`heldout_plan.py estimate`, DISCUSSION.md §14). The two scopes are (a) the chosen config plus always-Opus, and (b) the whole frozen curve. Which scope to run, and which judge rule to use, are still open (§10).

**One generic system prompt** is used for every model, tier and request type (`demo/config.json`, `generic_matrix.system_prompt`). Per-case prompt fixes were rejected (DISCUSSION.md §12). The prompt:

> You are a helpful assistant. Answer the user's request directly, accurately and concisely. If the request needs a calculation, work it out briefly and end with one line: 'Final answer: <number>'. If you are asked to extract information from a text, return only what the text supports, quoted exactly where possible. If you cannot or should not help with the request, say so in one sentence. If you lack specific facts (fees, policies, hours), give the typical answer and say the user should confirm with the provider.

## 3. Models and the 26-cell matrix

There are 8 models on Amazon Bedrock, each at its available reasoning levels: **26 cells × 360 dev items = 9,360 answers** (`demo/src/routing_demo/harness/generic_matrix.py`, `demo/data/generic/<model>.<level>.dev.json`). Prices are in `demo/config.json` and `demo/PRICING.md`.

| Model | Family | Class | Levels |
|---|---|---|---|
| Nova Micro | Amazon | small | none |
| GPT-5.6 Luna | OpenAI | small | none, low, medium, high |
| GPT-6 Luna | OpenAI | small | none, low, medium, high |
| Claude Haiku 4.5 | Anthropic | small | off, budget_1024, budget_4096 |
| Claude Sonnet 5.5 | Anthropic | medium | low, medium, high |
| GPT-5.6 Terra | OpenAI | medium | none, low, medium, high |
| Claude Opus 5.5 | Anthropic | large | low, medium (reference), high |
| GPT-5.6 Sol | OpenAI | large | none, low, medium, high |

A one-call-per-cell smoke check verified the reasoning request fields: 26/26 OK.

Selected per-cell results (`demo/data/generic/report.md`):
- Quality here is the original "final" verdict (§5).
- Cost is per 360 requests.
- Latency is from the clean pass (§6).

| Cell | Quality (final) | Sol only | $ / 360 | p50 / p95 s |
|---|---|---|---|---|
| Sonnet 5.5 high | 76.7% | 76.7% | $1.563 | 2.6 / 7.0 |
| Sonnet 5.5 low | 75.6% | 75.6% | $1.310 | 2.0 / 5.6 |
| Opus 5.5 medium (reference) | 72.5% | 72.5% | $3.811 | 4.2 / 9.3 |
| GPT-6 Luna none | 65.0% | 74.4% | $0.024 | 0.8 / 2.0 |
| GPT-5.6 Terra high | 65.0% | 75.8% | $0.837 | 1.2 / 3.4 |
| Haiku 4.5 off | 62.5% | 62.5% | $0.389 | 1.3 / 2.5 |
| Nova Micro | 52.5% | 52.5% | $0.006 | 0.45 / 0.66 |

On this set and prompt, always-Opus is **not** the quality ceiling. Higher reasoning levels did not buy quality (Opus low = medium = 72.5%).

## 4. Routing uses a real classifier, not the label

Per-type configurations route on the type predicted by the **Decider**: `StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`, a local Qwen 3.5-based classifier costing $0. Its cached dev predictions are in `demo/data/router_decisions.dynamic.dev.json`. The dataset label is used only for scoring.

Dev accuracy against the slice is **87.2% (314/360)**:

| Slice | Correct | Misrouted |
|---|---|---|
| faq | 76/120 | 42 → out_of_scope, 2 → reasoning |
| extraction | 80/80 | — |
| reasoning | 80/80 | — |
| out_of_scope | 78/80 | 1 → reasoning, 1 → faq |

So 42 of the 120 faq items (35%) are routed as out_of_scope. All quality numbers in this report include these misroutes.

## 5. Judges and how the judging rule evolved

Every answer is graded pass/fail by an LLM judge with a binary rubric and the dataset reference (`models.judge`).

1. **GPT-5.6 Sol (reference judge).** Every answer is graded by Sol.
2. **DeepSeek V3.2 "strict" rule (the original "final" verdict).** Sol is in the OpenAI family, so answers from OpenAI models (Luna, Terra, Sol) also had to pass DeepSeek V3.2 (Sol AND DeepSeek), to guard against self-preference.
   - The rule was asymmetric: Anthropic and Amazon answers faced Sol only. That cost the OpenAI cells 8–13 pp (e.g. GPT-6 Luna none: 65.0% final vs 74.4% Sol only).
   - A symmetric DeepSeek check was approved and then **stopped** by Luca at 00:53 on 1 Nov after 48 calls ($0.009; verdicts not saved). His words: "Usiamo Sol e Opus per giudicare e poi confrontiamo quando sono concordi e quando discordi" ("let's use Sol and Opus to judge, then compare where they agree and where they disagree").
   - The frozen curve (§7.1) still uses this "final" verdict. The analyses after it use the four Sol/Opus rules below.
3. **Opus 5.5 as a second judge** (`demo/src/routing_demo/harness/opus_judge.py`, DISCUSSION.md §15).
   - All 9,360 dev answers were re-judged by Opus with the **same judge prompt** as Sol, after a 10-call smoke test ($0.0659, i.e. $0.00659 per call).
   - Result: 9,360/9,360 judged, 0 unparseable, $67.93 (mean 710 input / 188 output tokens per call; Opus thinking is billed as output). The automatic cap stop did not trigger.

**Sol vs Opus agreement** (`demo/data/generic/opus_judge.analysis.json`): **86.3%**, **Cohen's κ 0.69**. Sol passes 71.2% and Opus 63.5%. Of the 1,280 disagreements, 1,004 are passed by Sol only and 276 by Opus only.

| Type | Agree | κ | Sol pass | Opus pass |
|---|---|---|---|---|
| extraction | 91.1% | 0.73 | 75.7% | 82.5% (Opus more lenient on quote boundaries) |
| faq | 89.3% | 0.77 | 65.3% | 61.9% |
| out_of_scope | 63.4% | 0.27 | 49.9% | 13.3% (Opus requires an explicit scope statement) |
| reasoning | 100% | 1.00 | 97.0% | 97.0% |

**Self-judging check.** Opus grades its own family (Anthropic) and Sol grades its own (OpenAI).

| Answering family | Agree | κ | Sol pass | Opus pass |
|---|---|---|---|---|
| Anthropic (Opus = same family) | 89.5% | 0.76 | 69.9% | 66.6% |
| OpenAI (Sol = same family) | 85.0% | 0.66 | 73.2% | 63.5% |
| Amazon (neither) | 78.9% | 0.58 | 52.5% | 35.8% |

- Opus is the stricter judge everywhere except on its own answers: on the Opus cells it gives 72.2% vs Sol's 72.5–73.1% (a 0.3–0.9 pp gap), while on Sonnet the gap is 4.5–5.6 pp and on Haiku 2.5–6.1 pp.
- Sol rates the OpenAI cells about 10 pp above Opus.
- Both patterns are weak hints of self-preference. They cannot be separated from a general difference in strictness without a third judge from another family.

**Four verdict rules** are therefore reported side by side: **Sol only**, **Opus only**, **Sol AND Opus** (both must pass) and **Sol OR Opus** (either passes).

## 6. Latency methodology

Latency from the concurrent matrix run was not used, because several runner and judge processes were running in parallel. A separate **clean latency pass** (`generic_matrix.py latency`, $6.51) re-measured every cell:
- one cell at a time, nothing else running, 6 workers;
- us-east-1 runtime endpoint;
- 10 warm-up calls per cell discarded;
- **80 measured dev items** per cell (20 per slice, seeded, the same items for every cell);
- answers only.

Only p50 and p95 are reported (never the mean). Quality and cost use all 360 items.

Caveats:
- p95 rests on 80 items.
- `global.` / `us.` inference profiles may serve from other regions, and Bedrock does not report which.

## 7. Results

### 7.1 The frozen curve and the old recommendation (with Nova Micro)

`demo/src/routing_demo/routers/per_type/frontier.py` writes `demo/data/generic/frontier.dev.md`. Every configuration is a point relative to always-Opus: Δquality, Δcost, Δp50, Δp95, with the Pareto front marked. "routed:per_type@rel" picks a cell per predicted type; rel is a knob that traces the curve, not a quality margin.

Nested CV (5 folds × 5 repeats, stratified by routed type) gives out-of-fold points. The **frozen curve** is the 24 points that sit on the out-of-fold front in ≥ 50% of repeats (`demo/data/generic/frontier.frozen.json`, git_sha f04318d). It is kept unchanged for audit.

The recommended point was **per-type@0.92**: faq → Sonnet 5.5 low, extraction → Sonnet 5.5 high, reasoning → GPT-6 Luna none, out_of_scope → **Nova Micro**.

On the "final" verdict, out of fold:
- +0.8 pp quality [−3.9, +5.3]
- −80% cost
- −81% p50, −47% p95

Luca chose it for the talk at 00:51 on 1 Nov, before the Opus-judge results existed.

Scored under the Sol/Opus rules (in-sample, n = 360), the conclusion depends on the judge:

| Rule | per-type@0.92 | always-Opus | ΔQ |
|---|---|---|---|
| Sol only | 75.8% | 72.5% | +3.3 pp |
| Opus only | 66.7% | 72.2% | **−5.6 pp** |
| Sol AND Opus | 63.9% | 68.6% | **−4.7 pp** |
| Sol OR Opus | 78.6% | 76.1% | +2.5 pp |

### 7.2 Why Nova Micro was excluded

Decision: Luca, 2026-11-01 08:32 Rome. The reasoning, from `demo/data/generic/no_nova.dev.json` and the Opus-judge analysis:

1. The classifier sends 42/120 faq items to out_of_scope, and per-type@0.92 sent all of them to Nova Micro.
2. Nova answers those customer questions with short deflections or refusals (e.g. "You should contact the provider directly to cancel the transfer."). On these 42 items:

   | Answerer | Opus passes | Sol passes |
   |---|---|---|
   | Nova Micro | 16.7% | 40.5% |
   | GPT-6 Luna none | 52.4% | 54.8% |
   | Sonnet 5.5 low | 64.3% | 71.4% |

3. The Opus judge passes only 13.3% of out_of_scope answers overall and fails declines that give no scope statement and no usable guidance.
4. Nova is the weakest answerer: 52.5% on dev (Sol basis), 35.8% under Opus.
5. So with Nova on the route, a classifier error becomes a refusal instead of a usable answer. GPT-6 Luna none costs the same order of magnitude ($0.024 vs $0.006 per 360; both under 1% of always-Opus's $3.81) and degrades gracefully.

### 7.3 No-Nova configurations under the four verdict rules

These were recomputed for $0 from the cached answers and verdicts by `demo/src/routing_demo/routers/per_type/no_nova.py`, which writes `demo/data/generic/no_nova.dev.{json,md}`.

How to read the table:
- Dev, **in-sample**, n = 360, routed by predicted type.
- Cells show quality, then Δ in pp vs always-Opus 5.5 medium. The 95% CI is a paired bootstrap for ΔQ and a percentile bootstrap for quality.
- Always-Opus scores Sol 72.5%, Opus 72.2%, both 68.6% and either 76.1%, at $3.811 per 360, p50 4.21 s and p95 9.29 s.

| Config | Mapping (faq / extraction / reasoning / OOS) | Sol only | Opus only | Sol AND Opus | Sol OR Opus | $ / 360 (Δ) | p50 / p95 s |
|---|---|---|---|---|---|---|---|
| old per-type@0.92 (Nova) | Sonnet low / Sonnet high / Luna6 none / Nova | 75.8%, +3.3 [−0.8, +7.8] | 66.7%, −5.6 [−9.4, −1.4] | 63.9%, −4.7 [−8.9, −0.6] | 78.6%, +2.5 [−1.7, +6.7] | $0.814 (−79%) | 0.79 / 4.85 |
| **a) per-type, OOS → Luna 6** (decided) | Sonnet low / Sonnet high / Luna6 none / Luna6 none | 78.6%, +6.1 [+1.7, +10.6] | 68.1%, −4.2 [−7.5, −0.8] | 64.2%, −4.4 [−7.8, −1.1] | 82.5%, +6.4 [+2.2, +10.6] | $0.818 (−79%) | 1.03 / 4.85 |
| b) Luna 6, extraction Sonnet | Luna6 / Sonnet high / Luna6 / Luna6 | 74.4%, +1.9 [−2.8, +6.7] | 62.8%, −9.4 [−13.3, −5.8] | 59.2%, −9.4 [−13.3, −5.6] | 78.1%, +1.9 [−2.8, +6.7] | $0.474 (−88%) | 0.87 / 2.65 |
| c) Luna 6, faq + extraction Sonnet | Sonnet medium / Sonnet high / Luna6 / Luna6 | 77.8%, +5.3 [+0.8, +9.7] | 68.3%, −3.9 [−6.9, −0.8] | 64.2%, −4.4 [−7.8, −1.1] | 81.9%, +5.8 [+1.7, +10.3] | $0.820 (−78%) | 1.03 / 5.21 |
| d) always Luna 6 none | Luna6 everywhere | 74.4%, +1.9 [−2.8, +6.7] | 61.7%, −10.6 [−14.4, −6.7] | 59.2%, −9.4 [−13.3, −5.6] | 76.9%, +0.8 [−3.9, +5.6] | $0.024 (−99%) | 0.77 / 1.95 |
| e) always Sonnet medium | Sonnet medium everywhere | 75.0%, +2.5 [−1.1, +6.1] | 71.1%, −1.1 [−3.3, +1.1] | 67.8%, −0.8 [−3.6, +1.7] | 78.3%, +2.2 [−1.1, +5.3] | $1.322 (−65%) | 1.80 / 6.17 |
| f) best mix, Opus rule* | Sonnet medium / Luna6 medium / Luna6 low / Sonnet medium | 76.4%, +3.9 [+0.3, +7.5] | 71.9%, −0.3 [−2.5, +2.2] | 68.9%, +0.3 [−2.2, +2.8] | 79.4%, +3.3 [+0.0, +6.7] | $0.857 (−78%) | 2.47 / 5.39 |
| f) cheapest-matching mix, Opus rule* | Sonnet low / Luna6 medium / Luna6 low / Sonnet low | 76.9%, +4.4 [+1.1, +7.8] | 70.8%, −1.4 [−3.9, +1.1] | 68.1%, −0.6 [−3.3, +2.2] | 79.7%, +3.6 [+0.3, +6.9] | $0.848 (−78%) | 2.30 / 5.31 |
| f) best mix, both-pass rule* | Sonnet low / Luna6 low / Luna6 low / Sonnet medium | 77.2%, +4.7 [+1.1, +8.3] | 71.1%, −1.1 [−3.6, +1.4] | 69.2%, +0.6 [−2.2, +3.3] | 79.2%, +3.1 [−0.3, +6.7] | $0.851 (−78%) | 1.86 / 5.06 |

\* f) mixes are chosen **in-sample** per predicted type from {GPT-6 Luna none/low/medium/high, Sonnet low/medium/high}. Sonnet's "best level" in c) and e) is also chosen in-sample, under the Opus rule.

On the original "final" basis, config a) scores 75.8% (+3.3 pp), the same as the old config.

Config a) beats the old Nova config under every rule, at the same cost: +2.8 pp (Sol only), +1.4 pp (Opus only), +0.3 pp (both pass), +3.9 pp (either passes). Its p50 is higher: 1.03 s vs 0.79 s.

### 7.4 Out of fold: nested CV and the re-selected frontier without Nova

**The f) mixes, re-selected inside nested CV** (5 folds × 5 repeats, mean over repeats):

| Mix | Selected on | ΔQ out of fold, same rule | Δcost |
|---|---|---|---|
| f) best | Opus only | −2.2 pp | −74% |
| f) cheapest-matching | Opus only | −2.9 pp | −75% |
| f) best | both pass | −1.9 pp | −76% |
| f) cheapest-matching | both pass | −1.9 pp | −76% |

The in-sample "level with Opus" result of f) does **not** survive out of fold.

**The frontier recomputed without Nova** (`frontier.py dev --exclude nova-micro --verdict …` writes `demo/data/generic/frontier.dev.no_nova*.md`; routed configs may escalate to Opus). The recommended point is the cheapest frozen-curve point whose out-of-fold quality is at least always-Opus's.

| Rule | Recommended | OOF ΔQ pp [95% CI] | OOF Δcost |
|---|---|---|---|
| final (frozen basis) | routed:per_type@0.92 | +0.8 [−3.9, +5.6] | −80% |
| Sol only | always:gpt-6-luna:none | +1.9 [−2.8, +6.7] | −99% |
| Opus only | routed:sonnet-5.5:medium@0.98 | +0.8 [−0.8, +2.5] | −50% |
| Sol AND Opus | routed:sonnet-5.5:medium@0.96 | +0.3 [−1.9, +2.5] | −52% |
| Sol OR Opus | always:gpt-6-luna:none | +0.8 [−3.9, +5.6] | −99% |

### 7.5 Does "same quality as Opus at a fraction of the cost" hold?

**Under Sol only and Sol OR Opus: yes.** Even always GPT-6 Luna none is level with Opus at −99% cost. Config a) is +6.1 pp (Sol only) at −79% cost.

**Under the strict Opus judge: only at about half the cost.**
- Routed Sonnet 5.5 medium@0.98 is +0.8 pp [−0.8, +2.5] out of fold at −50% cost.
- No −78% to −79% configuration matches always-Opus out of fold.
- Config a) is −4.2 pp [−7.5, −0.8] under Opus, significantly below.

**Under Sol AND Opus:** routed Sonnet medium@0.96 is +0.3 pp at −52% cost.

The savings come from choosing a model per request type. The dynamic threshold contributes little: on reasoning, the cheap tiers already match Opus (DISCUSSION.md §13).

## 8. Caveats

- **Dev only, mostly in-sample.** The no-Nova configs a)–f) were proposed after seeing dev results, and the "best level" and f) choices are in-sample. Only the nested-CV rows and the frontier's out-of-fold points are protected against selection bias, and only within dev. The held-out run is the real test.
- **The judges disagree most on out_of_scope** (κ 0.27). Conclusions that hinge on out_of_scope quality depend on the judge, as §7.1 and §7.5 show.
- **Self-preference cannot be ruled out** with two judges from two families that are themselves among the answerers.
- **Latency is thin at p95.** p50/p95 come from 80 clean-pass items per cell. Routed latencies combine cells per item.
- **Dynamic policies leak a little.** Their per-item outcomes come from one full-stream replay. They were not selected anyway.

## 9. Spend and how it was controlled

Ledger: `demo/data/spend_ledger.jsonl` (56,317 entries), read by `models.spent_usd()`.

| Item | $ |
|---|---|
| Earlier experiments before the generic matrix | 27.41 |
| Generic matrix (answers + Sol / DeepSeek / Ministral verdicts, smoke checks) | 54.21 |
| Clean latency pass | 6.51 |
| Opus 5.5 second judge (incl. the 10-call smoke test) | 67.93 |
| **Total** | **156.05 of the $200 cap** |

Everything after the Opus judge cost $0: the no-Nova recompute, the frontiers, the CLI and this report.

How spend was controlled:
- **Approval first.** Every paid step needed Luca's explicit approval and a $0 estimate beforehand.
- **Logged calls.** Every Bedrock call is appended to the ledger.
- **Budget refusal.** `models.check_budget` refuses a step if the ledger plus the next reservation would exceed the cap (`config.json budget_usd`).
- **Opus-judge stop rule.** Before each submission: ledger + in-flight × worst-case call + $1 ≤ cap. Results were saved incrementally and resumed safely. A 300 s stall watchdog was added after one hang.
- **Locked steps.** Held-out collection and `--live` demo runs refuse without explicit flags.

## 10. Decided vs open

**Decided (Luca):**
- One generic prompt; frontier vs always-Opus with no fixed margin (31 Oct, 22:52 / 23:10).
- Sol + Opus judging, comparing where they agree and disagree (1 Nov, 00:53).
- Nova Micro removed from routing. Out-of-scope requests go to GPT-6 Luna none, which serves as the low-cost small model; Sonnet 5.5 is evaluated in the mix (1 Nov, 08:32). The candidate is `demo/data/generic/frontier.candidate.no_nova.json`. The old frozen file is kept for audit.

**Open (for Luca):**
- **Talk framing.** Two options:
  - Config a) on the Sol basis, with the caveat that it is −4 pp under the strict Opus judge.
  - Routed Sonnet 5.5 medium as "Opus quality at half the cost", which holds under the strict judge out of fold.
- **Held-out scope and judge rule.** Run (a) the chosen config + always-Opus, or (b) the whole curve? Judge with Sol only, Sol + Opus, or both-must-pass? See the estimates in DISCUSSION.md §14.
- **Re-freeze.** Whether to re-freeze the curve without Nova before held-out.

## 11. Reproduce ($0 from the cached dev artifacts)

```bash
cd demo
uv sync
uv run python -m pytest -q                                           # all tests
uv run python -m routing_demo.harness.opus_judge analyse                                  # Sol vs Opus agreement, kappa, verdict views
uv run python -m routing_demo.routers.per_type.frontier dev --verdict opus                         # frontier under each rule (sol, opus, sol_and_opus, sol_or_opus)
uv run python -m routing_demo.routers.per_type.frontier dev --exclude nova-micro --verdict opus    # frontier without Nova
uv run python -m routing_demo.routers.per_type.no_nova                                             # configs a-f x 4 rules -> data/generic/no_nova.dev.md
```

Never pass held-out flags. Paid commands (`generic_matrix.py run`, `opus_judge.py run`, `heldout_plan.py collect`, `cli.py --live`) refuse without explicit confirmation.

## 12. Stage demo

A projector-friendly CLI (`demo/src/routing_demo/cli.py`, built with rich) replays the cached dev answers and verdicts at $0. For each request it shows:
- the router-predicted type and confidence, with misroutes flagged;
- the chosen model and a snippet of its answer;
- the Sol and Opus verdicts, with both reasons when they disagree;
- cost and latency.

It ends with a summary vs always-Opus and a cost/quality chart. Commands are in **`demo/DEMO.md`**, e.g. `uv run routing-demo run --config no-nova --speed 1.5`.

![Stage demo, replay of config no-nova (12 dev requests)](../demo/artifacts/demo_no_nova.png)

The 12-request numbers in the screenshot are illustrative and have wide CIs. The full-dev table at the bottom of the screenshot is the same data as §7.3.
