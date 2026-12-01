# Results at a glance (dev set, 2 Nov 2026)

One-page summary of the datasets, the 26-cell matrix and the routing results, for the talk. Every number is copied from [REPORT.md](docs/REPORT.md), [demo/DATASETS.md](demo/DATASETS.md) and [demo/data/generic/report.md](demo/data/generic/report.md); those files are the source of truth.

**Status.** Everything here is measured on the **dev** set (360 requests). The held-out set was used once, on 31 Oct, to test the earlier strategies (Nova Micro vs Opus with the old per-task prompts). The final test must carry that caveat or use a fresh sample.

## 1. Datasets

Four public datasets from the Hugging Face Hub, each pinned to a commit and a sha256. Dev comes only from **train** splits, held-out only from **test** splits. Seed 20261202; all cross-set overlap checks are 0.

| Request type | Dataset | Dev (train) | Held-out (test) | Licence |
|---|---|---|---|---|
| faq | [Banking77](https://huggingface.co/datasets/PolyAI/banking77) | 120 | 450 | CC BY 4.0 |
| extraction | [CUAD v1](https://huggingface.co/datasets/theatticusproject/cuad-qa) (contract clauses, ~3,000-character excerpts) | 80 | 300 | CC BY 4.0 |
| reasoning | [GSM8K](https://huggingface.co/datasets/openai/gsm8k) | 80 | 300 | MIT |
| out_of_scope | [CLINC150](https://huggingface.co/datasets/clinc/clinc_oos) (`plus`, oos class only) | 80 | 300 | CC BY 3.0 |
| **Total** | | **360** | **1,350** | |

A fifth set, **live50** (`demo/data/demo_live_50.jsonl`), is 50 hand-written synthetic retail requests replayed by the stage demo. It is not held out and backs no quality claim.

Caveat: the GSM8K test set has been public since 2021, so reasoning scores are probably optimistic (contamination). The CC BY licences require a credits slide citing all four datasets.

## 2. The 26-cell matrix

Same generic prompt for every cell, 360 dev items per cell. Cost is answer tokens per 360 requests. Latency is from the clean latency-only pass (p50).

**Read with care.** "Quality" is the original verdict: Sol for Anthropic and Amazon cells, but Sol AND DeepSeek for OpenAI cells (Sol is OpenAI too). That is why OpenAI cells sit about 10 points below their "Sol only" score, so the Quality column is not a fair cross-provider ranking; compare on "Sol only". The Opus-judge results are in section 4.

| Cell | Quality | Sol only | $ / 360 | p50 s | faq | extr. | reas. | oos |
|---|---|---|---|---|---|---|---|---|
| Sonnet 5.5 high | 76.7% | 76.7% | $1.563 | 2.6 | 82% | 79% | 99% | 44% |
| Sonnet 5.5 low | 75.6% | 75.6% | $1.310 | 2.0 | 82% | 74% | 99% | 45% |
| Sonnet 5.5 medium | 75.0% | 75.0% | $1.322 | 1.8 | 81% | 74% | 99% | 44% |
| Haiku 5.5 low (added 2026-11-29) | 73.3% | 73.3% | $0.073 | 1.8 | 71% | 80% | 98% | 46% |
| Opus 5.5 high | 73.1% | 73.1% | $4.085 | 4.0 | 78% | 81% | 100% | 31% |
| Opus 5.5 low | 72.5% | 72.5% | $3.372 | 2.9 | 78% | 81% | 100% | 29% |
| **Opus 5.5 medium (reference)** | 72.5% | 72.5% | $3.811 | 4.2 | 78% | 82% | 100% | 28% |
| Haiku 5.5 medium (added 2026-11-29) | 72.5% | 72.5% | $0.087 | 1.9 | 72% | 78% | 99% | 41% |
| Haiku 5.5 off (added 2026-11-29) | 71.9% | 71.9% | $0.053 | 1.3 | 70% | 69% | 98% | 52% |
| Haiku 5.5 high (added 2026-11-29) | 71.9% | 71.9% | $0.104 | 2.4 | 72% | 75% | 99% | 42% |
| GPT-5.6 Luna high | 65.3% | 76.1% | $0.109 | 1.1 | 61% | 55% | 100% | 48% |
| GPT-6 Luna none | 65.0% | 74.4% | $0.024 | 0.8 | 52% | 59% | 95% | 60% |
| GPT-5.6 Terra high | 65.0% | 75.8% | $0.837 | 1.2 | 57% | 60% | 100% | 46% |
| GPT-6 Luna low | 64.2% | 75.8% | $0.029 | 0.9 | 44% | 65% | 99% | 59% |
| GPT-5.6 Terra none | 63.9% | 73.9% | $0.588 | 0.8 | 62% | 52% | 98% | 45% |
| GPT-5.6 Terra low | 63.9% | 75.3% | $0.726 | 1.1 | 57% | 55% | 100% | 46% |
| GPT-5.6 Luna low | 63.3% | 73.9% | $0.074 | 0.7 | 55% | 61% | 95% | 46% |
| GPT-5.6 Sol none | 63.3% | 72.2% | $1.156 | 1.0 | 57% | 57% | 99% | 44% |
| Haiku 4.5 off | 62.5% | 62.5% | $0.389 | 1.3 | 52% | 65% | 96% | 41% |
| GPT-5.6 Terra medium | 62.2% | 73.3% | $0.754 | 1.2 | 55% | 55% | 99% | 44% |
| GPT-6 Luna medium | 61.7% | 72.5% | $0.040 | 1.1 | 42% | 55% | 99% | 61% |
| Haiku 4.5 budget 1024 | 61.7% | 61.7% | $0.768 | 2.5 | 47% | 69% | 100% | 39% |
| GPT-5.6 Luna medium | 61.4% | 72.5% | $0.087 | 1.0 | 50% | 55% | 100% | 46% |
| GPT-5.6 Sol medium | 61.1% | 69.7% | $1.522 | 1.4 | 53% | 55% | 100% | 40% |
| GPT-6 Luna high | 60.3% | 70.6% | $0.044 | 1.3 | 41% | 61% | 98% | 51% |
| GPT-5.6 Sol high | 60.3% | 70.8% | $1.625 | 1.4 | 48% | 55% | 100% | 44% |
| GPT-5.6 Luna none | 59.7% | 73.1% | $0.061 | 0.6 | 54% | 52% | 96% | 39% |
| Haiku 4.5 budget 4096 | 59.4% | 59.4% | $0.874 | 2.5 | 50% | 60% | 98% | 35% |
| GPT-5.6 Sol low | 58.9% | 71.1% | $1.400 | 1.3 | 50% | 52% | 100% | 38% |
| Nova Micro | 52.5% | 52.5% | $0.006 | 0.4 | 48% | 55% | 46% | 62% |

Higher reasoning levels did not buy quality (Opus low = medium = 72.5%).

**Haiku 5.5, added 2026-11-29.** Four Haiku 5.5 cells were added after the original 26 (Luca, re:Invent room: "Now redo the tests with Haiku and different levels of thinking"): thinking off, and adaptive thinking at effort low, medium and high. Same generic prompt, same 360 dev items, same Sol judging, same clean latency pass (80 measured items, 10 warm-up). Haiku 5.5 has effort levels, not the thinking budgets of Haiku 4.5, so its levels are not one-to-one with the Haiku 4.5 rows. These cells are not part of the 26-cell analyses (frontier, router, sections 3 and 5). Source: [demo/data/generic/addendum.report.md](demo/data/generic/addendum.report.md).

## 3. The router (classifier)

Routing uses the type predicted by the Decider (`StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`, local, $0), never the dataset label. Dev accuracy **87.2% (314/360)**:

| Slice | Correct | Misrouted |
|---|---|---|
| faq | 76/120 | 42 → out_of_scope, 2 → reasoning |
| extraction | 80/80 | — |
| reasoning | 80/80 | — |
| out_of_scope | 78/80 | 1 → reasoning, 1 → faq |

## 4. Judges

Sol and Opus agree on 86.3% of verdicts (κ 0.69), but not on out-of-scope:

| Type | Agree | κ | Sol pass | Opus pass |
|---|---|---|---|---|
| extraction | 91.1% | 0.73 | 75.7% | 82.5% |
| faq | 89.3% | 0.77 | 65.3% | 61.9% |
| out_of_scope | 63.4% | 0.27 | 49.9% | 13.3% (Opus requires an explicit scope statement) |
| reasoning | 100% | 1.00 | 97.0% | 97.0% |

**Haiku 5.5 under both judges (added 2026-11-29).** Every Haiku 5.5 answer got both a Sol and an Opus 5.5 verdict, with the same judge prompt and Opus setup as above. Opus judges its own family here (Anthropic).

| Cell | Sol | Opus | Agree | κ |
|---|---|---|---|---|
| Haiku 5.5 off | 71.9% | 65.0% | 84.2% | 0.64 |
| Haiku 5.5 low | 73.3% | 66.9% | 88.6% | 0.73 |
| Haiku 5.5 medium | 72.5% | 66.4% | 88.9% | 0.74 |
| Haiku 5.5 high | 71.9% | 66.7% | 86.4% | 0.68 |
| GPT-6 Luna none | 74.4% | 61.7% | 82.2% | 0.60 |
| GPT-5.6 Luna high | 76.1% | 63.9% | 83.9% | 0.62 |
| Haiku 4.5 off | 62.5% | 56.4% | 87.8% | 0.75 |

All Luna and Haiku 4.5 cells are in [demo/data/generic/addendum.report.md](demo/data/generic/addendum.report.md).

**Why Nova Micro was excluded.** On the 42 FAQs misrouted to out-of-scope, Opus passes 16.7% of Nova's answers against 52.4% for GPT-6 Luna, at about the same cost. Out-of-scope now goes to GPT-6 Luna.

## 5. Routing results vs always-Opus medium

Reference: always-Opus medium = 72.5% (Sol), 72.2% (Opus), $3.811 per 360, p50 4.2 s. Cells give Δ in points with the 95% CI.

**In-sample** (the config is scored on the same dev data it was chosen on, so these are optimistic):

| Config (faq / extraction / reasoning / OOS) | Sol only | Opus only | Sol AND Opus | Cost |
|---|---|---|---|---|
| Old per-type@0.92 with Nova (Sonnet low / Sonnet high / Luna 6 / Nova) | +3.3 [−0.8, +7.8] | −5.6 [−9.4, −1.4] | −4.7 [−8.9, −0.6] | $0.814 (−79%) |
| **a) Per-type, OOS → Luna 6** (decided) | +6.1 [+1.7, +10.6] | −4.2 [−7.5, −0.8] | −4.4 [−7.8, −1.1] | $0.818 (−79%) |
| b) Luna 6, extraction Sonnet | +1.9 [−2.8, +6.7] | −9.4 [−13.3, −5.8] | −9.4 [−13.3, −5.6] | $0.474 (−88%) |
| c) Luna 6, faq + extraction Sonnet | +5.3 [+0.8, +9.7] | −3.9 [−6.9, −0.8] | −4.4 [−7.8, −1.1] | $0.820 (−78%) |
| d) Always Luna 6 none | +1.9 [−2.8, +6.7] | −10.6 [−14.4, −6.7] | −9.4 [−13.3, −5.6] | $0.024 (−99%) |
| e) Always Sonnet medium | +2.5 [−1.1, +6.1] | −1.1 [−3.3, +1.1] | −0.8 [−3.6, +1.7] | $1.322 (−65%) |

**Out of fold** (nested cross-validation: each config is scored on data it was not chosen from; these are the numbers to quote). Frontier re-selected **without Nova** (`demo/data/generic/frontier.dev.no_nova*.json`):

| Judge rule | Recommended | ΔQ pp [95% CI] | Δcost |
|---|---|---|---|
| final (frozen basis) | routed per-type@0.92 without Nova (= config a, OOS → Luna 6) | +0.8 [−3.9, +5.6] | −80% |
| Sol only | always GPT-6 Luna none | +1.9 [−2.8, +6.7] | −99% |
| **Opus only** | **routed Sonnet 5.5 medium@0.98** | **+0.8 [−0.8, +2.5]** | **−50%** |
| Sol AND Opus | routed Sonnet 5.5 medium@0.96 | +0.3 [−1.9, +2.5] | −52% |
| Sol OR Opus | always GPT-6 Luna none | +0.8 [−3.9, +5.6] | −99% |

The old frozen per-type@0.92 **with** Nova Micro (`frontier.dev.json`, `frontier.frozen.json`) is +0.8 [−3.9, +5.3] out of fold on the same basis; both intervals are correct, for different configs.

The best "mixes" picked in-sample lose 1.9 to 2.9 points out of fold (overfit), so they are not quoted.

## 6. Conclusions

1. **Routing cuts cost by 50–80%.** Without a significant quality loss it holds only for the config that matches the judge you trust. Under the strict Opus judge, the decided per-type config is −4.2 pp with a CI that excludes zero, so it is a real drop. Routed Sonnet medium is the config that holds parity under Opus (+0.8 pp out of fold, −50% cost).
2. **The judge is part of the experiment.** Sol and Opus agree on 86% overall but only 63% on out-of-scope (κ 0.27). Where they disagree is where the routing errors are.
3. **Nova Micro was a trap.** It looked cheap and fine until the Opus judge exposed the 42 misrouted FAQs. Luna costs the same and is better under every judge.
4. **More reasoning does not buy quality.** Sonnet vs Opus depends on the judge: always-Sonnet 5.5 medium vs always-Opus 5.5 medium is +2.5 pp [−1.1, +6.1] under Sol (75.0% vs 72.5%) but −1.1 pp [−3.3, +1.1] under the Opus judge (71.1% vs 72.2%). Neither CI excludes zero, so "Sonnet beats Opus" holds only as a Sol point estimate (in-sample, full dev, `demo/data/generic/no_nova.dev.md`).
5. **Dynamic routing adds nothing** over static per-type routing, and the small Ministral judge failed its agreement gate on every type.
6. **Headline that survives the strict judge:** "Opus quality at half the cost." The −80% holds only under Sol.

Spend to date: $156.05 of the $200 cap.
