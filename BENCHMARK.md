# COM322 Benchmark: Routed vs Sonnet and Routed vs Opus

Measured held-out numbers only. No new Bedrock calls. Differences are Routed minus the baseline: a negative accuracy Δpp is points given up; a negative cost or latency Δ% is money or time saved. USD saved per 1,000 answers is scaled from held-out `answers_usd` and n; a negative dollar figure is extra spend. The exchange rate is computed only when both the accuracy point estimate and the cost point estimate are lower for Routed.

This report is about the difference, not about winning or losing. The current router is v3: Luna, Sonnet, or Opus, chosen by a cost-per-point rule (λ) frozen on dev and read once on held-out from cached answers. Router v1 (40 dev items) and router v2 (150 dev items) are carried alongside and labelled v1 and v2. Those two pick Luna or Opus only, never Sonnet. For each dataset the tables show how many accuracy points Routed gives up (Δpp, with a 95% CI), how much cost changes (Δ%, and dollars saved per 1,000 answers), and how much latency changes (p50 and p95 Δ%). Where Routed is both less accurate and cheaper, an exchange rate is given: the percent of cost saved per accuracy point given up. Elsewhere that cell is n/a. Whether a few points of accuracy are worth the saving is for the reader to decide.

## Router v3 (λ rule over Luna, Sonnet, and Opus), held out once

The router v1 and router v2 sections below are unchanged. Router v3 was pre-registered in [ROUTER-V3.md](docs/routers/ROUTER-V3.md) and frozen per dataset (`demo/data/frozen_router.<ds>.router_v3.json`) before any v3 held-out read. Held-out ran once, from the cached Luna, Sonnet, and Opus answers. The same figures are on one static page, [docs/benchmark/index.html](docs/benchmark/index.html), written by `demo/benchmark_html.py`.

The method is an automated offline framework. Re-tune it when prices or models change.

- Answer the dev set with every candidate model (done in v2: 150 items per dataset, Luna, Sonnet, and Opus).
- The Decider judges every dev answer on the frozen rubric (`demo/data/judge_rubric.v3.json`): five 5-level scores (correctness, completeness, relevancy, recall, hallucination-free) and two pairwise verdicts with margin (Luna vs Opus, Luna vs Sonnet; order randomised per item). The judge never sees gold.
- Audit the judge against ground truth. A dataset is flagged POOR when AUC(correctness) is below 0.65, or winner agreement is below 60% on at least 10 decisive pairs.
- Categories are the v2 Decider categories and labels, reused unchanged. No re-derivation.
- Per category, quality gain and extra cost are measured against Luna. The primary router uses gold pass/fail. The judge-only router uses the mean pairwise margin of each model over Luna. Categories with fewer than 5 dev items use the dataset-level choice. A label outside the policy goes to Opus.
- The λ rule keeps the model that maximises Δq − 1,000·Δc/λ. Luna's quality gain and extra cost are both zero. The cheapest model is kept unless a pricier one buys points at no more than λ per point. Ties go to the cheaper model.
- The five frozen λ values were chosen on dev only, gold source, pooled over the nine datasets: the smallest grid λ whose pooled dev answer cost reaches 50%, 60%, 70%, 80%, and 86% of always-Opus. The judge-only routers use those same five λ values. The labels are those dev targets, not the held-out cost.
- Dev cross-validation is 5-fold and 10 repeats, stratified by category. Held-out stats are a Wilson 95% CI on each routed point and a paired bootstrap (2,000) against Luna, Sonnet, and Opus. Router v1 and router v2 are carried alongside.

Frozen λ (USD per 1,000 answers per accuracy point), from `demo/data/summary/v3_dev.json`: L50 = 1.0, L60 = 1.2589254117941675, L70 = 2.5118864315095824, L80 = 5.011872336272725, L86 = null. No point on the gold dev curve, including λ = ∞, reaches 86% of always-Opus cost, so L86 is stored as null. Gold L80 and L86 are the same policy on every dataset, so the held-out gold curve has one point there. Judge L80 and L86 are not the same policy, so the judge curve keeps both points.

### Judge versus ground truth

Dev answers only. The flag column is the audit file's flag.

| dataset | n | gold pass (all 3 arms) | AUC correctness | AUC mean of 5 | pointwise agreement | Luna-vs-Opus winner agreement (decisive n) | Luna-vs-Sonnet winner agreement (decisive n) | flag |
|---|---|---|---|---|---|---|---|---|
| ARC (Easy+Challenge) | 150 | 99% | 0.97 | 0.97 | 98% | 0.67 (3) | 1.00 (1) |  |
| SQuAD 2.0 | 150 | 79% | 0.51 | 0.40 | 72% | 0.68 (34) | 0.52 (27) | POOR |
| IFEval | 150 | 87% | 0.61 | 0.59 | 69% | 0.72 (25) | 0.52 (29) | POOR |
| BigCodeBench (instruct, v0.1.4) | 147 | 71% | 0.51 | 0.51 | 70% | 0.59 (61) | 0.30 (30) | POOR |
| MMLU-Pro | 150 | 88% | 0.76 | 0.77 | 87% | 0.80 (35) | 0.79 (28) |  |
| BIG-Bench Hard | 150 | 88% | 0.74 | 0.70 | 86% | 0.90 (41) | 0.82 (38) |  |
| DROP | 150 | 77% | 0.52 | 0.57 | 74% | 0.68 (47) | 0.67 (46) | POOR |
| CLINC150 (plus) | 150 | 91% | 0.66 | 0.65 | 91% | 0.93 (15) | 0.69 (13) |  |
| Banking77 | 150 | 81% | 0.77 | 0.76 | 82% | 0.77 (22) | 0.61 (18) |  |

The audit file flags SQuAD 2.0, IFEval, BigCodeBench, and DROP as POOR.

### Held-out, nine datasets

Accuracy is the unweighted mean of the nine pass rates (each dataset once, including BigCodeBench). Cost is the sum of held-out answer cost across 2,697 scored items; cost saved is the change in that sum, flipped so a positive figure is money saved. Median latency saved is the unweighted mean of the nine per-dataset changes in median latency, flipped the same way. The result files store paired 95% CIs per dataset, not a pooled bootstrap, so this table has no 95% CI.

| point | λ | mean accuracy | total answer cost | vs Opus points given up | vs Opus cost saved | vs Opus median latency saved | vs Sonnet points given up | vs Sonnet cost saved | vs Sonnet median latency saved |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Luna |  | 73.9% | $0.19 | +19.2 | +99.3% | +76.9% | +12.5 | +97.8% | +58.9% |
| Sonnet |  | 86.3% | $8.81 | +6.8 | +66.8% | +43.1% | 0.0 | 0.0% | 0.0% |
| Opus |  | 93.1% | $26.50 | 0.0 | 0.0% | 0.0% | −6.8 | −200.9% | −79.8% |
| routed v1 |  | 86.3% | $13.20 | +6.8 | +50.2% | +42.8% | 0.0 | −49.8% | −6.6% |
| routed v2 |  | 91.4% | $22.84 | +1.7 | +13.8% | +17.7% | −5.1 | −159.3% | −51.8% |
| gold L50 | 1.0 | 90.3% | $14.93 | +2.8 | +43.7% | +38.5% | −3.9 | −69.5% | −14.2% |
| gold L60 | 1.2589254117941675 | 91.0% | $16.88 | +2.1 | +36.3% | +35.4% | −4.7 | −91.6% | −20.3% |
| gold L70 | 2.5118864315095824 | 91.8% | $18.89 | +1.3 | +28.7% | +27.1% | −5.4 | −114.5% | −35.4% |
| gold L80=L86 | 5.011872336272725 / ∞ | 92.5% | $22.91 | +0.6 | +13.5% | +16.4% | −6.2 | −160.1% | −54.3% |
| judge L50 | 1.0 | 85.1% | $8.68 | +8.0 | +67.3% | +38.7% | +1.2 | +1.5% | −4.6% |
| judge L60 | 1.2589254117941675 | 84.8% | $9.48 | +8.3 | +64.2% | +36.8% | +1.5 | −7.6% | −7.8% |
| judge L70 | 2.5118864315095824 | 85.6% | $11.73 | +7.5 | +55.7% | +33.8% | +0.8 | −33.2% | −13.3% |
| judge L80 | 5.011872336272725 | 89.7% | $16.83 | +3.4 | +36.5% | +26.6% | −3.4 | −91.0% | −31.4% |
| judge L86 | ∞ | 90.2% | $17.88 | +2.9 | +32.5% | +23.6% | −3.8 | −103.0% | −37.6% |

Against Opus, points given up / cost saved / median latency saved: routed v1 +6.8 / +50.2% / +42.8%; routed v2 +1.7 / +13.8% / +17.7%; gold L50 +2.8 / +43.7% / +38.5%; gold L80=L86 +0.6 / +13.5% / +16.4%; judge L50 +8.0 / +67.3% / +38.7%; judge L86 +2.9 / +32.5% / +23.6%.

Against Sonnet, points given up / cost saved / median latency saved: routed v1 0.0 / −49.8% / −6.6%; routed v2 −5.1 / −159.3% / −51.8%; gold L50 −3.9 / −69.5% / −14.2%; gold L80=L86 −6.2 / −160.1% / −54.3%; judge L50 +1.2 / +1.5% / −4.6%; judge L86 −3.8 / −103.0% / −37.6%.

The figure uses the unflipped sign: cost change and accuracy change are routed minus the baseline (negative accuracy change is points given up; negative cost change is money saved). Gold is the solid curve. Judge-only is the dashed curve, labelled J50, J60, J70, J80, and J86. L80=L86 is one marker where those two λ values are the same policy.

![Held-out cost change versus accuracy change](docs/benchmark/router_v3_tradeoff.png)

Median latency change is the same unweighted mean of per-dataset median changes. Negative is time saved. This panel has no pooled CI.

![Held-out median latency change](docs/benchmark/router_v3_latency.png)

### Per dataset

Positive points given up means a lower pass rate. Positive cost saved, median latency saved, and p95 latency saved means cheaper or faster. The 95% CI is the paired bootstrap stored on that comparison. The Wilson interval is on the pass rate. Gold L80 and L86 share a row where the frozen policies are equal. Judge L80 and L86 share a row only on the datasets where those policies are equal.

**Against Opus**

Gold source.

| dataset | point | pass rate (Wilson 95%) | points given up (95% CI) | cost saved (95% CI) | median latency saved (95% CI) | p95 latency saved (95% CI) |
|---|---|---|---|---|---|---|
| ARC | L50 | 97.7% (95.3–98.9) | +2.0 (+0.3, +4.0) | +95.3% (+93.6%, +96.7%) | +73.1% (+72.2%, +74.9%) | +55.6% (+46.5%, +62.7%) |
| ARC | L60 | 97.7% (95.3–98.9) | +2.0 (+0.3, +4.0) | +95.3% (+93.6%, +96.7%) | +73.1% (+72.2%, +74.9%) | +55.6% (+46.5%, +62.7%) |
| ARC | L70 | 97.7% (95.3–98.9) | +2.0 (+0.3, +4.0) | +95.3% (+93.6%, +96.7%) | +73.1% (+72.2%, +74.9%) | +55.6% (+46.5%, +62.7%) |
| ARC | L80=L86 | 97.7% (95.3–98.9) | +2.0 (+0.3, +4.0) | +95.3% (+93.6%, +96.7%) | +73.1% (+72.2%, +74.9%) | +55.6% (+46.5%, +62.7%) |
| SQuAD 2.0 | L50 | 87.7% (83.5–90.9) | +0.3 (0.0, +1.0) | +0.8% (+0.2%, +1.7%) | +0.8% (0.0%, +2.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L60 | 87.7% (83.5–90.9) | +0.3 (0.0, +1.0) | +0.8% (+0.2%, +1.7%) | +0.8% (0.0%, +2.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L70 | 87.7% (83.5–90.9) | +0.3 (0.0, +1.0) | +0.8% (+0.2%, +1.7%) | +0.8% (0.0%, +2.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L80=L86 | 87.7% (83.5–90.9) | +0.3 (0.0, +1.0) | +0.8% (+0.2%, +1.7%) | +0.8% (0.0%, +2.0%) | 0.0% (0.0%, 0.0%) |
| IFEval | L50 | 90.0% (86.1–92.9) | +4.0 (+1.0, +7.3) | +61.4% (+55.0%, +67.7%) | +69.5% (+59.1%, +74.8%) | +25.3% (+12.7%, +44.8%) |
| IFEval | L60 | 90.0% (86.1–92.9) | +4.0 (+1.0, +7.3) | +61.4% (+55.0%, +67.7%) | +69.5% (+59.1%, +74.8%) | +25.3% (+12.7%, +44.8%) |
| IFEval | L70 | 89.7% (85.7–92.6) | +4.3 (+1.3, +7.3) | +51.4% (+44.1%, +58.7%) | +66.6% (+55.8%, +73.3%) | +14.3% (+6.0%, +33.7%) |
| IFEval | L80=L86 | 93.7% (90.3–95.9) | +0.3 (0.0, +1.0) | +3.2% (+1.3%, +5.6%) | +1.5% (0.0%, +5.4%) | 0.0% (0.0%, +1.1%) |
| BigCodeBench | L50 | 86.9% (82.6–90.2) | +6.1 (+3.4, +9.1) | +18.2% (+14.5%, +21.9%) | +10.9% (+6.5%, +17.0%) | +74.7% (0.0%, +76.2%) |
| BigCodeBench | L60 | 92.9% (89.4–95.3) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| BigCodeBench | L70 | 92.9% (89.4–95.3) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| BigCodeBench | L80=L86 | 92.9% (89.4–95.3) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| MMLU-Pro | L50 | 90.0% (86.1–92.9) | +2.7 (+0.7, +5.0) | +43.0% (+38.3%, +47.2%) | +21.7% (+16.9%, +25.1%) | +22.8% (+11.7%, +38.9%) |
| MMLU-Pro | L60 | 90.7% (86.8–93.5) | +2.0 (+0.3, +4.0) | +15.2% (+11.5%, +19.3%) | +4.8% (+2.0%, +11.1%) | +5.5% (0.0%, +13.0%) |
| MMLU-Pro | L70 | 90.7% (86.8–93.5) | +2.0 (+0.3, +4.0) | +15.2% (+11.5%, +19.3%) | +4.8% (+2.0%, +11.1%) | +5.5% (0.0%, +13.0%) |
| MMLU-Pro | L80=L86 | 90.7% (86.8–93.5) | +2.0 (+0.3, +4.0) | +15.2% (+11.5%, +19.3%) | +4.8% (+2.0%, +11.1%) | +5.5% (0.0%, +13.0%) |
| BBH | L50 | 98.0% (95.7–99.1) | +0.3 (0.0, +1.0) | +40.2% (+36.2%, +44.2%) | +28.7% (+22.6%, +33.2%) | +20.1% (+7.6%, +35.6%) |
| BBH | L60 | 98.0% (95.7–99.1) | +0.3 (0.0, +1.0) | +40.2% (+36.2%, +44.2%) | +28.7% (+22.6%, +33.2%) | +20.1% (+7.6%, +35.6%) |
| BBH | L70 | 98.0% (95.7–99.1) | +0.3 (0.0, +1.0) | +40.2% (+36.2%, +44.2%) | +28.7% (+22.6%, +33.2%) | +20.1% (+7.6%, +35.6%) |
| BBH | L80=L86 | 98.0% (95.7–99.1) | +0.3 (0.0, +1.0) | +40.2% (+36.2%, +44.2%) | +28.7% (+22.6%, +33.2%) | +20.1% (+7.6%, +35.6%) |
| DROP | L50 | 89.7% (85.7–92.6) | 0.0 (−2.3, +2.3) | +51.6% (+48.4%, +54.5%) | +37.3% (+33.6%, +41.0%) | +42.6% (+22.4%, +48.6%) |
| DROP | L60 | 89.7% (85.7–92.6) | 0.0 (−2.3, +2.3) | +51.6% (+48.4%, +54.5%) | +37.3% (+33.6%, +41.0%) | +42.6% (+22.4%, +48.6%) |
| DROP | L70 | 89.7% (85.7–92.6) | 0.0 (−2.3, +2.3) | +51.6% (+48.4%, +54.5%) | +37.3% (+33.6%, +41.0%) | +42.6% (+22.4%, +48.6%) |
| DROP | L80=L86 | 89.7% (85.7–92.6) | 0.0 (−2.3, +2.3) | +51.6% (+48.4%, +54.5%) | +37.3% (+33.6%, +41.0%) | +42.6% (+22.4%, +48.6%) |
| CLINC150 | L50 | 88.3% (84.2–91.5) | +8.3 (+5.0, +11.7) | +68.1% (+62.8%, +73.1%) | +67.6% (+63.8%, +71.1%) | +10.0% (+4.5%, +20.7%) |
| CLINC150 | L60 | 88.3% (84.2–91.5) | +8.3 (+5.0, +11.7) | +68.1% (+62.8%, +73.1%) | +67.6% (+63.8%, +71.1%) | +10.0% (+4.5%, +20.7%) |
| CLINC150 | L70 | 93.7% (90.3–95.9) | +3.0 (+1.0, +5.3) | +39.9% (+36.8%, +43.0%) | +32.2% (+26.8%, +37.0%) | +6.4% (0.0%, +14.6%) |
| CLINC150 | L80=L86 | 96.7% (94.0–98.2) | 0.0 (0.0, 0.0) | +1.2% (+0.3%, +2.3%) | +0.6% (−0.2%, +2.2%) | −1.0% (−5.2%, 0.0%) |
| Banking77 | L50 | 84.3% (79.8–88.0) | +1.7 (−1.0, +4.3) | +41.3% (+37.5%, +45.1%) | +36.9% (+30.3%, +40.5%) | +14.0% (−16.6%, +25.9%) |
| Banking77 | L60 | 84.3% (79.8–88.0) | +1.7 (−1.0, +4.3) | +41.3% (+37.5%, +45.1%) | +36.9% (+30.3%, +40.5%) | +14.0% (−16.6%, +25.9%) |
| Banking77 | L70 | 86.0% (81.6–89.5) | 0.0 (0.0, 0.0) | +3.9% (+2.6%, +5.5%) | +0.6% (−0.5%, +2.9%) | −1.2% (−12.5%, 0.0%) |
| Banking77 | L80=L86 | 86.0% (81.6–89.5) | 0.0 (0.0, 0.0) | +3.9% (+2.6%, +5.5%) | +0.6% (−0.5%, +2.9%) | −1.2% (−12.5%, 0.0%) |

Judge-only source.

| dataset | point | pass rate (Wilson 95%) | points given up (95% CI) | cost saved (95% CI) | median latency saved (95% CI) | p95 latency saved (95% CI) |
|---|---|---|---|---|---|---|
| ARC | L50 | 99.7% (98.1–99.9) | 0.0 (0.0, 0.0) | +1.3% (+0.4%, +2.4%) | +0.5% (0.0%, +2.2%) | 0.0% (0.0%, 0.0%) |
| ARC | L60 | 99.7% (98.1–99.9) | 0.0 (0.0, 0.0) | +1.3% (+0.4%, +2.4%) | +0.5% (0.0%, +2.2%) | 0.0% (0.0%, 0.0%) |
| ARC | L70 | 99.7% (98.1–99.9) | 0.0 (0.0, 0.0) | +1.3% (+0.4%, +2.4%) | +0.5% (0.0%, +2.2%) | 0.0% (0.0%, 0.0%) |
| ARC | L80=L86 | 99.7% (98.1–99.9) | 0.0 (0.0, 0.0) | +1.3% (+0.4%, +2.4%) | +0.5% (0.0%, +2.2%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L50 | 77.0% (71.9–81.4) | +11.0 (+7.0, +15.3) | +63.9% (+62.7%, +65.1%) | +44.3% (+42.0%, +47.1%) | +37.2% (+13.8%, +52.7%) |
| SQuAD 2.0 | L60 | 77.0% (71.9–81.4) | +11.0 (+7.0, +15.3) | +63.9% (+62.7%, +65.1%) | +44.3% (+42.0%, +47.1%) | +37.2% (+13.8%, +52.7%) |
| SQuAD 2.0 | L70 | 77.0% (71.9–81.4) | +11.0 (+7.0, +15.3) | +63.9% (+62.7%, +65.1%) | +44.3% (+42.0%, +47.1%) | +37.2% (+13.8%, +52.7%) |
| SQuAD 2.0 | L80=L86 | 77.0% (71.9–81.4) | +11.0 (+7.0, +15.3) | +63.9% (+62.7%, +65.1%) | +44.3% (+42.0%, +47.1%) | +37.2% (+13.8%, +52.7%) |
| IFEval | L50 | 89.3% (85.3–92.3) | +4.7 (+1.3, +8.0) | +74.9% (+72.7%, +77.1%) | +51.1% (+46.4%, +58.9%) | +49.4% (+40.7%, +56.0%) |
| IFEval | L60 | 87.7% (83.5–90.9) | +6.3 (+3.0, +10.0) | +68.2% (+66.4%, +69.7%) | +43.5% (+39.6%, +48.5%) | +45.3% (+36.9%, +52.5%) |
| IFEval | L70 | 90.3% (86.5–93.2) | +3.7 (+0.7, +6.7) | +54.5% (+50.1%, +58.5%) | +37.2% (+31.7%, +42.3%) | +23.6% (+2.3%, +42.1%) |
| IFEval | L80 | 90.3% (86.5–93.2) | +3.7 (+0.7, +6.7) | +54.5% (+50.1%, +58.5%) | +37.2% (+31.7%, +42.3%) | +23.6% (+2.3%, +42.1%) |
| IFEval | L86 | 90.7% (86.8–93.5) | +3.3 (+0.3, +6.3) | +51.3% (+46.9%, +55.7%) | +35.5% (+29.8%, +40.6%) | +21.1% (+1.8%, +36.1%) |
| BigCodeBench | L50 | 49.2% (43.5–54.8) | +43.8 (+38.0, +49.8) | +99.3% (+99.3%, +99.3%) | +79.8% (+78.7%, +80.9%) | +95.3% (+78.2%, +95.9%) |
| BigCodeBench | L60 | 49.2% (43.5–54.8) | +43.8 (+38.0, +49.8) | +99.3% (+99.3%, +99.3%) | +79.8% (+78.7%, +80.9%) | +95.3% (+78.2%, +95.9%) |
| BigCodeBench | L70 | 52.5% (46.9–58.1) | +40.4 (+34.7, +46.1) | +93.8% (+92.5%, +94.9%) | +76.2% (+73.7%, +77.7%) | +93.7% (+70.8%, +94.5%) |
| BigCodeBench | L80 | 88.2% (84.1–91.4) | +4.7 (+2.4, +7.4) | +18.0% (+14.3%, +22.0%) | +13.9% (+7.5%, +19.4%) | +77.7% (+5.4%, +80.7%) |
| BigCodeBench | L86 | 90.6% (86.7–93.4) | +2.4 (+0.7, +4.0) | +11.0% (+8.0%, +14.5%) | +6.6% (+1.9%, +11.2%) | +57.4% (0.0%, +74.0%) |
| MMLU-Pro | L50 | 91.0% (87.2–93.7) | +1.7 (0.0, +3.7) | +36.4% (+32.0%, +40.7%) | +17.6% (+12.1%, +22.1%) | +22.8% (+11.6%, +38.8%) |
| MMLU-Pro | L60 | 91.0% (87.2–93.7) | +1.7 (0.0, +3.7) | +36.4% (+32.0%, +40.7%) | +17.6% (+12.1%, +22.1%) | +22.8% (+11.6%, +38.8%) |
| MMLU-Pro | L70 | 91.7% (88.0–94.3) | +1.0 (−0.3, +2.7) | +8.6% (+5.6%, +12.2%) | +2.2% (+1.0%, +7.8%) | +5.5% (0.0%, +13.0%) |
| MMLU-Pro | L80=L86 | 91.7% (88.0–94.3) | +1.0 (−0.3, +2.7) | +8.6% (+5.6%, +12.2%) | +2.2% (+1.0%, +7.8%) | +5.5% (0.0%, +13.0%) |
| BBH | L50 | 96.3% (93.6–97.9) | +2.0 (0.0, +4.0) | +60.3% (+58.3%, +62.0%) | +37.7% (+33.6%, +40.9%) | +45.1% (+32.3%, +51.3%) |
| BBH | L60 | 96.3% (93.6–97.9) | +2.0 (0.0, +4.0) | +60.3% (+58.3%, +62.0%) | +37.7% (+33.6%, +40.9%) | +45.1% (+32.3%, +51.3%) |
| BBH | L70 | 96.3% (93.6–97.9) | +2.0 (0.0, +4.0) | +50.8% (+47.2%, +54.0%) | +35.5% (+30.4%, +38.1%) | +20.8% (+9.6%, +42.9%) |
| BBH | L80=L86 | 96.3% (93.6–97.9) | +2.0 (0.0, +4.0) | +50.8% (+47.2%, +54.0%) | +35.5% (+30.4%, +38.1%) | +20.8% (+9.6%, +42.9%) |
| DROP | L50 | 89.7% (85.7–92.6) | 0.0 (−2.3, +2.3) | +48.5% (+45.4%, +51.3%) | +29.1% (+25.5%, +33.3%) | +46.9% (+27.2%, +53.0%) |
| DROP | L60 | 89.0% (85.0–92.1) | +0.7 (−1.0, +2.3) | +29.0% (+25.1%, +32.7%) | +19.9% (+15.1%, +24.6%) | +31.5% (+9.2%, +39.9%) |
| DROP | L70 | 89.0% (85.0–92.1) | +0.7 (−1.0, +2.3) | +29.0% (+25.1%, +32.7%) | +19.9% (+15.1%, +24.6%) | +31.5% (+9.2%, +39.9%) |
| DROP | L80=L86 | 89.0% (85.0–92.1) | +0.7 (−1.0, +2.3) | +29.0% (+25.1%, +32.7%) | +19.9% (+15.1%, +24.6%) | +31.5% (+9.2%, +39.9%) |
| CLINC150 | L50 | 92.7% (89.1–95.1) | +4.0 (+1.7, +6.7) | +50.7% (+48.4%, +52.9%) | +40.4% (+36.5%, +44.0%) | +4.4% (−31.6%, +14.9%) |
| CLINC150 | L60 | 92.7% (89.1–95.1) | +4.0 (+1.7, +6.7) | +50.7% (+48.4%, +52.9%) | +40.4% (+36.5%, +44.0%) | +4.4% (−31.6%, +14.9%) |
| CLINC150 | L70 | 92.7% (89.1–95.1) | +4.0 (+1.7, +6.7) | +49.5% (+47.0%, +51.9%) | +40.4% (+36.5%, +44.0%) | +4.9% (−4.7%, +14.6%) |
| CLINC150 | L80=L86 | 93.0% (89.5–95.4) | +3.7 (+1.3, +6.3) | +47.2% (+44.6%, +49.8%) | +39.0% (+34.3%, +42.5%) | +4.9% (−4.7%, +14.1%) |
| Banking77 | L50 | 81.0% (76.2–85.0) | +5.0 (+2.0, +8.3) | +62.9% (+61.9%, +64.0%) | +47.9% (+45.7%, +50.2%) | +47.0% (−1200.7%, +55.1%) |
| Banking77 | L60 | 81.0% (76.2–85.0) | +5.0 (+2.0, +8.3) | +62.9% (+61.9%, +64.0%) | +47.9% (+45.7%, +50.2%) | +47.0% (−1200.7%, +55.1%) |
| Banking77 | L70 | 81.0% (76.2–85.0) | +5.0 (+2.0, +8.3) | +62.9% (+61.9%, +64.0%) | +47.9% (+45.7%, +50.2%) | +47.0% (−1200.7%, +55.1%) |
| Banking77 | L80 | 82.0% (77.3–85.9) | +4.0 (+1.0, +7.3) | +56.3% (+53.7%, +58.8%) | +46.5% (+43.6%, +49.0%) | +14.3% (−1200.7%, +45.8%) |
| Banking77 | L86 | 83.7% (79.1–87.4) | +2.3 (−0.3, +5.0) | +38.0% (+33.9%, +41.7%) | +28.7% (+21.9%, +34.8%) | +13.7% (−31.1%, +26.0%) |

**Against Sonnet**

Gold source.

| dataset | point | pass rate (Wilson 95%) | points given up (95% CI) | cost saved (95% CI) | median latency saved (95% CI) | p95 latency saved (95% CI) |
|---|---|---|---|---|---|---|
| ARC | L50 | 97.7% (95.3–98.9) | +2.3 (+0.7, +4.3) | +88.7% (+84.7%, +92.1%) | +61.9% (+60.4%, +64.0%) | +36.4% (+22.8%, +47.8%) |
| ARC | L60 | 97.7% (95.3–98.9) | +2.3 (+0.7, +4.3) | +88.7% (+84.7%, +92.1%) | +61.9% (+60.4%, +64.0%) | +36.4% (+22.8%, +47.8%) |
| ARC | L70 | 97.7% (95.3–98.9) | +2.3 (+0.7, +4.3) | +88.7% (+84.7%, +92.1%) | +61.9% (+60.4%, +64.0%) | +36.4% (+22.8%, +47.8%) |
| ARC | L80=L86 | 97.7% (95.3–98.9) | +2.3 (+0.7, +4.3) | +88.7% (+84.7%, +92.1%) | +61.9% (+60.4%, +64.0%) | +36.4% (+22.8%, +47.8%) |
| SQuAD 2.0 | L50 | 87.7% (83.5–90.9) | −10.7 (−15.0, −6.7) | −174.6% (−184.8%, −165.6%) | −78.2% (−87.8%, −71.6%) | −59.3% (−111.2%, −16.0%) |
| SQuAD 2.0 | L60 | 87.7% (83.5–90.9) | −10.7 (−15.0, −6.7) | −174.6% (−184.8%, −165.6%) | −78.2% (−87.8%, −71.6%) | −59.3% (−111.2%, −16.0%) |
| SQuAD 2.0 | L70 | 87.7% (83.5–90.9) | −10.7 (−15.0, −6.7) | −174.6% (−184.8%, −165.6%) | −78.2% (−87.8%, −71.6%) | −59.3% (−111.2%, −16.0%) |
| SQuAD 2.0 | L80=L86 | 87.7% (83.5–90.9) | −10.7 (−15.0, −6.7) | −174.6% (−184.8%, −165.6%) | −78.2% (−87.8%, −71.6%) | −59.3% (−111.2%, −16.0%) |
| IFEval | L50 | 90.0% (86.1–92.9) | −2.3 (−6.3, +1.3) | −21.2% (−40.8%, −2.3%) | +46.0% (+27.0%, +55.4%) | −36.6% (−66.7%, −2.4%) |
| IFEval | L60 | 90.0% (86.1–92.9) | −2.3 (−6.3, +1.3) | −21.2% (−40.8%, −2.3%) | +46.0% (+27.0%, +55.4%) | −36.6% (−66.7%, −2.4%) |
| IFEval | L70 | 89.7% (85.7–92.6) | −2.0 (−6.0, +2.0) | −52.7% (−74.6%, −30.5%) | +40.9% (+22.0%, +52.1%) | −56.8% (−77.0%, −22.7%) |
| IFEval | L80=L86 | 93.7% (90.3–95.9) | −6.0 (−9.7, −2.7) | −204.2% (−219.2%, −188.9%) | −74.4% (−90.0%, −62.1%) | −82.9% (−110.5%, −58.4%) |
| BigCodeBench | L50 | 86.9% (82.6–90.2) | −20.2 (−25.3, −15.5) | −223.4% (−242.2%, −205.3%) | −126.4% (−142.3%, −109.0%) | −179.2% (−1114.1%, −111.7%) |
| BigCodeBench | L60 | 92.9% (89.4–95.3) | −26.3 (−31.6, −20.9) | −295.2% (−307.0%, −285.0%) | −154.2% (−167.7%, −142.5%) | −1002.6% (−1191.9%, −123.8%) |
| BigCodeBench | L70 | 92.9% (89.4–95.3) | −26.3 (−31.6, −20.9) | −295.2% (−307.0%, −285.0%) | −154.2% (−167.7%, −142.5%) | −1002.6% (−1191.9%, −123.8%) |
| BigCodeBench | L80=L86 | 92.9% (89.4–95.3) | −26.3 (−31.6, −20.9) | −295.2% (−307.0%, −285.0%) | −154.2% (−167.7%, −142.5%) | −1002.6% (−1191.9%, −123.8%) |
| MMLU-Pro | L50 | 90.0% (86.1–92.9) | −2.7 (−5.0, −0.3) | −64.7% (−78.4%, −51.6%) | −27.4% (−35.8%, −21.9%) | −26.8% (−47.5%, −4.0%) |
| MMLU-Pro | L60 | 90.7% (86.8–93.5) | −3.3 (−6.3, −0.3) | −145.1% (−160.5%, −129.1%) | −55.0% (−62.5%, −44.4%) | −55.3% (−80.2%, −38.1%) |
| MMLU-Pro | L70 | 90.7% (86.8–93.5) | −3.3 (−6.3, −0.3) | −145.1% (−160.5%, −129.1%) | −55.0% (−62.5%, −44.4%) | −55.3% (−80.2%, −38.1%) |
| MMLU-Pro | L80=L86 | 90.7% (86.8–93.5) | −3.3 (−6.3, −0.3) | −145.1% (−160.5%, −129.1%) | −55.0% (−62.5%, −44.4%) | −55.3% (−80.2%, −38.1%) |
| BBH | L50 | 98.0% (95.7–99.1) | −1.7 (−3.7, +0.3) | −63.7% (−74.8%, −53.4%) | −21.1% (−28.6%, −13.7%) | −47.9% (−59.7%, −22.6%) |
| BBH | L60 | 98.0% (95.7–99.1) | −1.7 (−3.7, +0.3) | −63.7% (−74.8%, −53.4%) | −21.1% (−28.6%, −13.7%) | −47.9% (−59.7%, −22.6%) |
| BBH | L70 | 98.0% (95.7–99.1) | −1.7 (−3.7, +0.3) | −63.7% (−74.8%, −53.4%) | −21.1% (−28.6%, −13.7%) | −47.9% (−59.7%, −22.6%) |
| BBH | L80=L86 | 98.0% (95.7–99.1) | −1.7 (−3.7, +0.3) | −63.7% (−74.8%, −53.4%) | −21.1% (−28.6%, −13.7%) | −47.9% (−59.7%, −22.6%) |
| DROP | L50 | 89.7% (85.7–92.6) | −0.3 (−1.0, 0.0) | −25.9% (−34.0%, −18.3%) | −5.1% (−9.8%, −1.7%) | −27.0% (−52.2%, −12.7%) |
| DROP | L60 | 89.7% (85.7–92.6) | −0.3 (−1.0, 0.0) | −25.9% (−34.0%, −18.3%) | −5.1% (−9.8%, −1.7%) | −27.0% (−52.2%, −12.7%) |
| DROP | L70 | 89.7% (85.7–92.6) | −0.3 (−1.0, 0.0) | −25.9% (−34.0%, −18.3%) | −5.1% (−9.8%, −1.7%) | −27.0% (−52.2%, −12.7%) |
| DROP | L80=L86 | 89.7% (85.7–92.6) | −0.3 (−1.0, 0.0) | −25.9% (−34.0%, −18.3%) | −5.1% (−9.8%, −1.7%) | −27.0% (−52.2%, −12.7%) |
| CLINC150 | L50 | 88.3% (84.2–91.5) | +3.3 (0.0, +7.0) | +25.9% (+13.8%, +37.6%) | +43.8% (+37.2%, +50.6%) | −15.4% (−36.1%, +17.1%) |
| CLINC150 | L60 | 88.3% (84.2–91.5) | +3.3 (0.0, +7.0) | +25.9% (+13.8%, +37.6%) | +43.8% (+37.2%, +50.6%) | −15.4% (−36.1%, +17.1%) |
| CLINC150 | L70 | 93.7% (90.3–95.9) | −2.0 (−4.0, 0.0) | −39.6% (−46.8%, −32.8%) | −17.6% (−25.6%, −10.1%) | −20.1% (−39.7%, +8.4%) |
| CLINC150 | L80=L86 | 96.7% (94.0–98.2) | −5.0 (−8.0, −2.3) | −129.6% (−133.9%, −125.5%) | −72.3% (−80.0%, −62.1%) | −29.6% (−54.2%, +4.4%) |
| Banking77 | L50 | 84.3% (79.8–88.0) | −3.3 (−5.7, −1.3) | −58.5% (−69.1%, −48.6%) | −21.0% (−32.2%, −16.0%) | −62.5% (−120.4%, +92.0%) |
| Banking77 | L60 | 84.3% (79.8–88.0) | −3.3 (−5.7, −1.3) | −58.5% (−69.1%, −48.6%) | −21.0% (−32.2%, −16.0%) | −62.5% (−120.4%, +92.0%) |
| Banking77 | L70 | 86.0% (81.6–89.5) | −5.0 (−8.3, −2.0) | −159.2% (−168.3%, −150.1%) | −90.6% (−99.2%, −82.8%) | −91.0% (−126.8%, +92.0%) |
| Banking77 | L80=L86 | 86.0% (81.6–89.5) | −5.0 (−8.3, −2.0) | −159.2% (−168.3%, −150.1%) | −90.6% (−99.2%, −82.8%) | −91.0% (−126.8%, +92.0%) |

Judge-only source.

| dataset | point | pass rate (Wilson 95%) | points given up (95% CI) | cost saved (95% CI) | median latency saved (95% CI) | p95 latency saved (95% CI) |
|---|---|---|---|---|---|---|
| ARC | L50 | 99.7% (98.1–99.9) | +0.3 (0.0, +1.0) | −136.0% (−145.0%, −127.3%) | −41.2% (−47.6%, −36.3%) | −43.3% (−68.4%, −19.4%) |
| ARC | L60 | 99.7% (98.1–99.9) | +0.3 (0.0, +1.0) | −136.0% (−145.0%, −127.3%) | −41.2% (−47.6%, −36.3%) | −43.3% (−68.4%, −19.4%) |
| ARC | L70 | 99.7% (98.1–99.9) | +0.3 (0.0, +1.0) | −136.0% (−145.0%, −127.3%) | −41.2% (−47.6%, −36.3%) | −43.3% (−68.4%, −19.4%) |
| ARC | L80=L86 | 99.7% (98.1–99.9) | +0.3 (0.0, +1.0) | −136.0% (−145.0%, −127.3%) | −41.2% (−47.6%, −36.3%) | −43.3% (−68.4%, −19.4%) |
| SQuAD 2.0 | L50 | 77.0% (71.9–81.4) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L60 | 77.0% (71.9–81.4) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L70 | 77.0% (71.9–81.4) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| SQuAD 2.0 | L80=L86 | 77.0% (71.9–81.4) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| IFEval | L50 | 89.3% (85.3–92.3) | −1.7 (−4.3, +0.7) | +21.2% (+15.5%, +27.5%) | +13.4% (+5.6%, +25.8%) | +7.5% (0.0%, +14.2%) |
| IFEval | L60 | 87.7% (83.5–90.9) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| IFEval | L70 | 90.3% (86.5–93.2) | −2.7 (−5.0, −0.7) | −42.9% (−56.0%, −31.0%) | −11.2% (−21.4%, −4.4%) | −39.7% (−76.8%, −7.1%) |
| IFEval | L80 | 90.3% (86.5–93.2) | −2.7 (−5.0, −0.7) | −42.9% (−56.0%, −31.0%) | −11.2% (−21.4%, −4.4%) | −39.7% (−76.8%, −7.1%) |
| IFEval | L86 | 90.7% (86.8–93.5) | −3.0 (−5.3, −1.0) | −53.0% (−67.9%, −39.7%) | −14.2% (−26.1%, −6.9%) | −44.3% (−78.2%, −18.5%) |
| BigCodeBench | L50 | 49.2% (43.5–54.8) | +17.5 (+12.5, +22.6) | +97.3% (+97.2%, +97.4%) | +48.6% (+45.7%, +51.3%) | +47.8% (+39.2%, +60.6%) |
| BigCodeBench | L60 | 49.2% (43.5–54.8) | +17.5 (+12.5, +22.6) | +97.3% (+97.2%, +97.4%) | +48.6% (+45.7%, +51.3%) | +47.8% (+39.2%, +60.6%) |
| BigCodeBench | L70 | 52.5% (46.9–58.1) | +14.1 (+9.4, +18.9) | +75.5% (+70.6%, +79.9%) | +39.4% (+33.2%, +43.2%) | +30.3% (+18.2%, +46.8%) |
| BigCodeBench | L80 | 88.2% (84.1–91.4) | −21.5 (−26.3, −16.5) | −224.2% (−241.0%, −206.8%) | −118.9% (−137.8%, −103.5%) | −145.9% (−195.2%, −82.3%) |
| BigCodeBench | L86 | 90.6% (86.7–93.4) | −23.9 (−29.3, −18.9) | −251.6% (−266.7%, −236.3%) | −137.4% (−153.6%, −121.8%) | −369.8% (−1161.9%, −117.2%) |
| MMLU-Pro | L50 | 91.0% (87.2–93.7) | −3.7 (−6.0, −1.3) | −83.7% (−97.7%, −71.0%) | −34.1% (−43.6%, −26.9%) | −26.8% (−47.5%, −5.2%) |
| MMLU-Pro | L60 | 91.0% (87.2–93.7) | −3.7 (−6.0, −1.3) | −83.7% (−97.7%, −71.0%) | −34.1% (−43.6%, −26.9%) | −26.8% (−47.5%, −5.2%) |
| MMLU-Pro | L70 | 91.7% (88.0–94.3) | −4.3 (−7.0, −1.7) | −164.1% (−178.5%, −149.0%) | −59.2% (−65.6%, −49.2%) | −55.3% (−80.2%, −38.1%) |
| MMLU-Pro | L80=L86 | 91.7% (88.0–94.3) | −4.3 (−7.0, −1.7) | −164.1% (−178.5%, −149.0%) | −59.2% (−65.6%, −49.2%) | −55.3% (−80.2%, −38.1%) |
| BBH | L50 | 96.3% (93.6–97.9) | 0.0 (0.0, 0.0) | −8.7% (−12.8%, −5.2%) | −5.8% (−8.8%, −2.1%) | −1.6% (−23.3%, +0.7%) |
| BBH | L60 | 96.3% (93.6–97.9) | 0.0 (0.0, 0.0) | −8.7% (−12.8%, −5.2%) | −5.8% (−8.8%, −2.1%) | −1.6% (−23.3%, +0.7%) |
| BBH | L70 | 96.3% (93.6–97.9) | 0.0 (0.0, 0.0) | −34.7% (−43.5%, −26.9%) | −9.6% (−14.7%, −5.6%) | −46.6% (−59.3%, −8.9%) |
| BBH | L80=L86 | 96.3% (93.6–97.9) | 0.0 (0.0, 0.0) | −34.7% (−43.5%, −26.9%) | −9.6% (−14.7%, −5.6%) | −46.6% (−59.3%, −8.9%) |
| DROP | L50 | 89.7% (85.7–92.6) | −0.3 (−1.0, 0.0) | −34.0% (−41.4%, −27.2%) | −18.9% (−25.4%, −12.6%) | −17.5% (−31.6%, −6.8%) |
| DROP | L60 | 89.0% (85.0–92.1) | +0.3 (−1.3, +2.0) | −84.7% (−94.8%, −75.0%) | −34.3% (−43.7%, −26.3%) | −51.5% (−72.9%, −33.1%) |
| DROP | L70 | 89.0% (85.0–92.1) | +0.3 (−1.3, +2.0) | −84.7% (−94.8%, −75.0%) | −34.3% (−43.7%, −26.3%) | −51.5% (−72.9%, −33.1%) |
| DROP | L80=L86 | 89.0% (85.0–92.1) | +0.3 (−1.3, +2.0) | −84.7% (−94.8%, −75.0%) | −34.3% (−43.7%, −26.3%) | −51.5% (−72.9%, −33.1%) |
| CLINC150 | L50 | 92.7% (89.1–95.1) | −1.0 (−2.7, +0.3) | −14.6% (−20.0%, −9.6%) | −3.4% (−6.9%, −0.3%) | −22.7% (−43.3%, 0.0%) |
| CLINC150 | L60 | 92.7% (89.1–95.1) | −1.0 (−2.7, +0.3) | −14.6% (−20.0%, −9.6%) | −3.4% (−6.9%, −0.3%) | −22.7% (−43.3%, 0.0%) |
| CLINC150 | L70 | 92.7% (89.1–95.1) | −1.0 (−2.7, +0.3) | −17.4% (−23.1%, −11.9%) | −3.4% (−6.9%, −0.3%) | −22.0% (−40.7%, +3.3%) |
| CLINC150 | L80=L86 | 93.0% (89.5–95.4) | −1.3 (−3.0, 0.0) | −22.8% (−28.7%, −16.7%) | −5.7% (−11.5%, −1.9%) | −22.0% (−42.1%, +3.3%) |
| Banking77 | L50 | 81.0% (76.2–85.0) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| Banking77 | L60 | 81.0% (76.2–85.0) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| Banking77 | L70 | 81.0% (76.2–85.0) | 0.0 (0.0, 0.0) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) | 0.0% (0.0%, 0.0%) |
| Banking77 | L80 | 82.0% (77.3–85.9) | −1.0 (−2.3, 0.0) | −17.9% (−25.1%, −11.6%) | −2.7% (−5.9%, −0.6%) | −61.9% (−116.4%, 0.0%) |
| Banking77 | L86 | 83.7% (79.1–87.4) | −2.7 (−5.0, −0.7) | −67.3% (−78.4%, −57.3%) | −36.7% (−49.7%, −25.0%) | −63.1% (−120.9%, +90.9%) |

### Judge-only minus gold

Held-out pass rate of the judge-only router minus the gold router, in percentage points, at the same λ. A negative figure is a lower judge-only pass rate.

| dataset | flag | L50 | L60 | L70 | L80 | L86 |
|---|---|---:|---:|---:|---:|---:|
| ARC |  | +2.0 | +2.0 | +2.0 | +2.0 | +2.0 |
| SQuAD 2.0 | POOR | −10.7 | −10.7 | −10.7 | −10.7 | −10.7 |
| IFEval | POOR | −0.7 | −2.3 | +0.7 | −3.3 | −3.0 |
| BigCodeBench | POOR | −37.7 | −43.8 | −40.4 | −4.7 | −2.4 |
| MMLU-Pro |  | +1.0 | +0.3 | +1.0 | +1.0 | +1.0 |
| BBH |  | −1.7 | −1.7 | −1.7 | −1.7 | −1.7 |
| DROP | POOR | 0.0 | −0.7 | −0.7 | −0.7 | −0.7 |
| CLINC150 |  | +4.3 | +4.3 | −1.0 | −3.7 | −3.7 |
| Banking77 |  | −3.3 | −3.3 | −5.0 | −4.0 | −2.3 |

Judge-only pass rate minus the gold router, same λ. SQuAD 2.0 is lower for the judge-only router at every frozen λ (−10.7 to −10.7 pp); IFEval ranges from −3.3 to +0.7 pp; BigCodeBench is lower for the judge-only router at every frozen λ (−43.8 to −2.4 pp); DROP ranges from −0.7 to 0.0 pp. The five datasets the audit does not flag span −5.0 to +4.3 pp.

### Dev cross-validation

From `demo/data/summary/v3_dev.json`. In-sample and CV accuracy are the item-weighted rates stored there (BigCodeBench dev contributes 147 items, the other datasets 150). Positive in-sample minus CV means CV sits below in-sample.

| point | in-sample accuracy | CV accuracy | in-sample − CV, pp |
|---|---:|---:|---:|
| gold L50 | 92.205% | 89.889% | +2.316 |
| gold L60 | 92.799% | 90.891% | +1.908 |
| gold L70 | 93.170% | 91.663% | +1.507 |
| gold L80 | 93.541% | 92.071% | +1.470 |
| gold L86 | 93.541% | 92.212% | +1.329 |
| judge L50 | 84.929% | 84.981% | −0.052 |
| judge L60 | 84.929% | 85.048% | −0.119 |
| judge L70 | 85.895% | 86.756% | −0.861 |
| judge L80 | 89.384% | 89.117% | +0.267 |
| judge L86 | 89.903% | 89.985% | −0.082 |

On the gold source, CV sits below the in-sample dev accuracy by 1.329 pp (L86) to 2.316 pp (L50). That range does not match a 1.4–2.3 pp band. On the judge source, in-sample minus CV runs from −0.861 pp (L70) to +0.267 pp (L80); CV is below in-sample only at judge L80 (+0.267 pp).

### Caveats

- The held-out items, their v2 labels, and the always-arm held-out results were already seen when v2 was reported. v3 does not tune on them: the λ grid and the selection rule were fixed before the held-out read, and each frozen file records `heldout_used` false ([ROUTER-V3.md](docs/routers/ROUTER-V3.md)).
- Judge-only versus gold is not one gap. On the datasets the audit flags POOR, SQuAD 2.0 and BigCodeBench are lower for the judge-only router at every frozen λ; IFEval and DROP are not. The table above is the whole comparison.
- On the gold source, CV sits below the in-sample dev accuracy by 1.329 pp (L86) to 2.316 pp (L50). That range does not match a 1.4–2.3 pp band. On the judge source, in-sample minus CV runs from −0.861 pp (L70) to +0.267 pp (L80); CV is below in-sample only at judge L80 (+0.267 pp).

Sources: `demo/data/<ds>/heldout_<ds>.result.v3.json`, `demo/data/frozen_router.<ds>.router_v3.json`, `demo/data/summary/judge_audit_v3.json`, `demo/data/summary/v3_dev.json`. This section and the two figures are produced by `demo/router_v3_report.py` from those files. Frozen router sha256, first eight hex characters: ARC `cdbcfb7c`, SQuAD 2.0 `d42737d6`, IFEval `d84c93bc`, BigCodeBench `da032a6b`, MMLU-Pro `af9cf17f`, BBH `ddde6b14`, DROP `1e74def5`, CLINC150 `6a7a3a81`, Banking77 `c4e23c6e`.

## Router v2 (150 dev items, criteria v3), next to router v1

Everything below this section is **router v1** (40 dev items) and is unchanged. Router v2 was pre-registered in
[ROUTER-V2.md](docs/routers/ROUTER-V2.md) and frozen per dataset (`demo/data/frozen_router.<ds>.router_v2.json`, commit a9d5b8e,
pushed) **before** the Decider labelled any held-out item. Held-out ran once. What changed:

- **Dev set:** 150 items per dataset instead of 40 (the 40 v1 items + 110 new non-held-out items; zero overlap with
  held-out by source id, normalized prompt and passage / message text).
- **Categories (criteria v3):** derived by Sonnet 5.5 from the 150 dev prompts **plus each item's dev outcome**
  (Luna failed / Opus passed, etc.), asking for categories that isolate the items Luna gets wrong. CLINC150 also got
  dev gold scope labels and a tight out-of-scope definition. A second derivation round ran where round 1 failed a
  pre-registered dev check (ARC, SQuAD 2.0).
- **Margin rule:** a category goes to Opus if Opus beats Luna on its dev items by more than max(1, floor(5% of the
  category)). Router still picks Luna or Opus only.
- **Routed held-out answers are the cached always-Luna / always-Opus answers** for the chosen model (no new held-out
  call). v1 routed answers were fresh draws, so part of any v1 − v2 difference is answer-to-answer noise.

**What happened, in short.** v2 recovers most of the accuracy v1 gave up, mainly by sending far more to Opus: it now
gives up 0 to 3 points against Opus on seven datasets, but those seven save only 0 to 20% of Opus's cost (DROP and
BigCodeBench route everything to Opus, so they save nothing). The two places v2 still saves a lot are ARC (all Luna,
unchanged from v1) and CLINC150, where v2 is **worse than v1**: 8.3 points below Opus (v1 4.3) for 69% less cost
(v1 36%). The CLINC out-of-scope over-labelling is fixed (45 held-out items labelled out-of-scope vs 55 gold, was
188; 29 of the 45 are gold out-of-scope), but more items now go to Luna (212 vs 112 in v1) and Luna got 31 of them wrong (27 in-scope, 4 out-of-scope). Across all nine
datasets (equal weight), v2 is 1.7 points below Opus (v1 6.8) for 14% less cost (v1 50%); against Sonnet it is 5.1
points above for 159% more cost (v1: same accuracy, 50% more cost).

Not included in routed latency (same as v1): the Decider's own time, median 0.2-0.6 s per item on the Mac (MPS).

| dataset | n | Luna | Sonnet | Opus | routed v1 | routed v2 (95% CI) | v2 − v1, pts (95% CI) | sent to Opus v1 → v2 |
|---|---|---|---|---|---|---|---|---|
| ARC | 300 | 97.3% | 100.0% | 99.7% | 97.3% | **97.3%** (94.8–98.6) | 0.0 (−1.7, +1.7) | 0 → 0 of 300 |
| SQuAD 2.0 | 300 | 67.0% | 77.0% | 88.0% | 80.7% | **87.7%** (83.5–90.9) | +7.0 (+3.3, +11.0) | 169 → 295 of 300 |
| IFEval | 300 | 85.0% | 87.7% | 94.0% | 88.0% | **94.0%** (90.7–96.2) | +6.0 (+2.3, +9.7) | 99 → 283 of 300 |
| BigCodeBench | 297 | 49.2% | 66.7% | 92.9% | 88.9% | **92.9%** (89.4–95.3) | +4.0 (+0.7, +7.4) | 251 → 297 of 297 |
| MMLU-Pro | 300 | 78.3% | 87.3% | 92.7% | 78.3% | **90.0%** (86.1–92.9) | +11.7 (+7.3, +16.0) | 38 → 236 of 300 |
| BBH | 300 | 76.3% | 96.3% | 98.3% | 81.7% | **97.3%** (94.8–98.6) | +15.7 (+11.0, +20.3) | 154 → 278 of 300 |
| DROP | 300 | 50.7% | 89.3% | 89.7% | 87.7% | **89.7%** (85.7–92.6) | +2.0 (−0.3, +4.3) | 264 → 300 of 300 |
| CLINC150 | 300 | 84.7% | 91.7% | 96.7% | 92.3% | **88.3%** (84.2–91.5) | −4.0 (−7.0, −1.0) | 188 → 88 of 300 |
| Banking77 | 300 | 76.3% | 81.0% | 86.0% | 82.0% | **85.7%** (81.2–89.2) | +3.7 (0.0, +7.3) | 90 → 273 of 300 |

**Against Opus** (accuracy points given up: positive = routed lower; cost / latency saved: positive = routed cheaper / faster; 95% paired-bootstrap CI)

| dataset | router | points given up (95% CI) | cost saved (95% CI) | median latency saved | p95 latency saved |
|---|---|---|---|---|---|
| ARC | v1 | +2.3 (+0.7, +4.3) | +99% (+99, +99) | +75% | +71% |
| ARC | v2 | +2.3 (+0.7, +4.3) | +99% (+99, +99) | +74% | +67% |
| SQuAD 2.0 | v1 | +7.3 (+3.7, +11.3) | +40% (+34, +46) | +17% | +2% |
| SQuAD 2.0 | v2 | +0.3 (0.0, +1.0) | +1% (0, +3) | +1% | 0% |
| IFEval | v1 | +6.0 (+2.3, +9.7) | +72% (+65, +78) | +70% | +43% |
| IFEval | v2 | 0.0 (0.0, 0.0) | +4% (+2, +7) | +2% | 0% |
| BigCodeBench | v1 | +4.0 (+0.7, +7.4) | +13% (+9, +17) | +11% | +79% |
| BigCodeBench | v2 | 0.0 (0.0, 0.0) | 0% (0, 0) | 0% | 0% |
| MMLU-Pro | v1 | +14.3 (+10.0, +18.7) | +89% (+86, +92) | +75% | +55% |
| MMLU-Pro | v2 | +2.7 (+0.7, +4.7) | +20% (+15, +26) | +12% | +6% |
| BBH | v1 | +16.7 (+12.3, +21.3) | +49% (+43, +55) | +44% | +19% |
| BBH | v2 | +1.0 (0.0, +2.3) | +5% (+3, +7) | +2% | +7% |
| DROP | v1 | +2.0 (−0.3, +4.3) | +12% (+8, +16) | +7% | +13% |
| DROP | v2 | 0.0 (0.0, 0.0) | 0% (0, 0) | 0% | 0% |
| CLINC150 | v1 | +4.3 (+2.0, +7.0) | +36% (+31, +41) | +16% | −3% |
| CLINC150 | v2 | +8.3 (+5.0, +11.7) | +69% (+64, +74) | +68% | +11% |
| Banking77 | v1 | +4.0 (+0.3, +7.7) | +70% (+64, +75) | +70% | +25% |
| Banking77 | v2 | +0.3 (0.0, +1.3) | +7% (+5, +10) | +1% | 0% |

**Against Sonnet** (accuracy points given up: positive = routed lower; cost / latency saved: positive = routed cheaper / faster; 95% paired-bootstrap CI)

| dataset | router | points given up (95% CI) | cost saved (95% CI) | median latency saved | p95 latency saved |
|---|---|---|---|---|---|
| ARC | v1 | +2.7 (+1.0, +4.7) | +98% (+98, +98) | +64% | +58% |
| ARC | v2 | +2.7 (+1.0, +4.7) | +98% (+98, +98) | +63% | +53% |
| SQuAD 2.0 | v1 | −3.7 (−8.3, +1.3) | −67% (−84, −50) | −49% | −57% |
| SQuAD 2.0 | v2 | −10.7 (−15.0, −6.7) | −173% (−184, −163) | −78% | −59% |
| IFEval | v1 | −0.3 (−4.7, +4.3) | +12% (−11, +32) | +47% | −5% |
| IFEval | v2 | −6.3 (−10.0, −3.0) | −201% (−216, −186) | −74% | −83% |
| BigCodeBench | v1 | −22.2 (−27.6, −16.8) | −245% (−264, −227) | −126% | −132% |
| BigCodeBench | v2 | −26.3 (−31.6, −20.9) | −295% (−307, −285) | −154% | −1003% |
| MMLU-Pro | v1 | +9.0 (+4.7, +13.3) | +69% (+59, +78) | +60% | +27% |
| MMLU-Pro | v2 | −2.7 (−5.7, +0.3) | −130% (−149, −111) | −44% | −55% |
| BBH | v1 | +14.7 (+10.3, +19.0) | −40% (−57, −22) | +4% | −49% |
| BBH | v2 | −1.0 (−3.3, +1.3) | −160% (−171, −149) | −66% | −72% |
| DROP | v1 | +1.7 (−1.0, +4.7) | −129% (−140, −118) | −56% | −93% |
| DROP | v2 | −0.3 (−2.7, +2.0) | −160% (−166, −154) | −68% | −121% |
| CLINC150 | v1 | −0.7 (−3.7, +2.3) | −49% (−62, −36) | −45% | −32% |
| CLINC150 | v2 | +3.3 (0.0, +7.0) | +28% (+16, +40) | +45% | −15% |
| Banking77 | v1 | −1.0 (−4.3, +2.3) | +18% (+3, +32) | +42% | −41% |
| Banking77 | v2 | −4.7 (−8.0, −1.3) | −151% (−162, −140) | −90% | −89% |

**All nine datasets, equal weight per dataset** (mean accuracy; total answer cost for the 2,697 scored items)

| arm | mean accuracy | total answer cost |
|---|---|---|
| luna | 73.9% | $0.19 |
| sonnet | 86.3% | $8.81 |
| opus | 93.1% | $26.50 |
| routed v1 | 86.3% | $13.20 |
| routed v2 | 91.4% | $22.84 |

![Points given up vs cost saved, v1 to v2](docs/benchmark/router_v2_tradeoff.png)

Sources: `demo/data/<ds>/heldout_<ds>.result.v2.json` (`demo/ds_v2.py analyse`), summary
`demo/data/summary/router_v2.summary.json` and `router_v2.md` (`demo/router_v2_report.py`), dev evidence at freeze
`demo/data/summary/router_v2_dev.md`.

## Points given up vs money saved

One point per dataset. Horizontal and vertical whiskers are the paired-bootstrap 95% CI on cost Δ% and accuracy Δpp. The shaded region is where accuracy is given up and money is saved. Left of the vertical axis is a cost saving; below the horizontal axis is a lower pass rate.

![Points given up vs money saved](docs/benchmark/scatter-accuracy-vs-cost.png)

Exchange rate: percent of cost saved per accuracy point given up. n/a when Routed is not both less accurate and cheaper.

### Routed vs Sonnet

| dataset | Acc. Δpp | Cost Δ% | USD saved / 1,000 answers | % cost saved per pp given up |
|---|---:|---:|---:|---|
| ARC (Easy+Challenge) | −2.67 | −98.2% | +$1.72 | 36.8% / pp |
| SQuAD 2.0 | +3.67 | +67.2% | −$1.29 | n/a |
| IFEval | +0.33 | −11.6% | +$0.84 | n/a |
| BigCodeBench (instruct, v0.1.4) | +22.22 | +245.0% | −$13.53 | n/a |
| MMLU-Pro | −9.00 | −68.6% | +$2.18 | 7.6% / pp |
| BIG-Bench Hard | −14.67 | +40.2% | −$0.89 | n/a |
| DROP | −1.67 | +129.3% | −$2.93 | n/a |
| CLINC150 (plus) | +0.67 | +49.2% | −$1.35 | n/a |
| Banking77 | +1.00 | −18.2% | +$0.48 | n/a |

### Routed vs Opus

| dataset | Acc. Δpp | Cost Δ% | USD saved / 1,000 answers | % cost saved per pp given up |
|---|---:|---:|---:|---|
| ARC (Easy+Challenge) | −2.33 | −99.3% | +$4.14 | 42.5% / pp |
| SQuAD 2.0 | −7.33 | −39.6% | +$2.10 | 5.4% / pp |
| IFEval | −6.00 | −71.9% | +$16.31 | 12.0% / pp |
| BigCodeBench (instruct, v0.1.4) | −4.04 | −12.7% | +$2.77 | 3.1% / pp |
| MMLU-Pro | −14.33 | −89.1% | +$8.20 | 6.2% / pp |
| BIG-Bench Hard | −16.67 | −48.8% | +$2.94 | 2.9% / pp |
| DROP | −2.00 | −11.8% | +$0.70 | 5.9% / pp |
| CLINC150 (plus) | −4.33 | −35.8% | +$2.28 | 8.3% / pp |
| Banking77 | −4.00 | −69.7% | +$4.93 | 17.4% / pp |

## Routed vs Sonnet, per dataset

Held-out answer cost only. USD saved per 1,000 answers = (Sonnet cost − Routed cost) / n × 1,000.

| dataset | n | Acc. Δpp | 95% CI | Cost Δ% | 95% CI | USD saved / 1,000 answers | p50 Δ% | 95% CI | p95 Δ% | % cost saved per pp given up |
|---|---:|---:|---|---:|---|---:|---:|---|---:|---|
| ARC (Easy+Challenge) | 300 | −2.67 | [−4.67, −1.00] | −98.2% | [−98.3%, −98.2%] | +$1.72 | −63.9% | [−65.4%, −62.7%] | −57.8% | 36.8% / pp |
| SQuAD 2.0 | 300 | +3.67 | [−1.33, +8.33] | +67.2% | [+50.4%, +84.4%] | −$1.29 | +49.3% | [+28.2%, +60.5%] | +56.7% | n/a |
| IFEval | 300 | +0.33 | [−4.33, +4.67] | −11.6% | [−31.8%, +10.8%] | +$0.84 | −46.7% | [−53.4%, −34.5%] | +4.7% | n/a |
| BigCodeBench (instruct, v0.1.4) | 297 | +22.22 | [+16.84, +27.61] | +245.0% | [+226.5%, +263.7%] | −$13.53 | +126.1% | [+117.0%, +144.4%] | +132.1% | n/a |
| MMLU-Pro | 300 | −9.00 | [−13.33, −4.67] | −68.6% | [−77.9%, −58.6%] | +$2.18 | −60.1% | [−63.0%, −56.8%] | −26.6% | 7.6% / pp |
| BIG-Bench Hard | 300 | −14.67 | [−19.00, −10.33] | +40.2% | [+22.4%, +57.3%] | −$0.89 | −4.4% | [−32.6%, +8.0%] | +49.2% | n/a |
| DROP | 300 | −1.67 | [−4.67, +1.00] | +129.3% | [+118.0%, +140.2%] | −$2.93 | +55.7% | [+47.8%, +62.0%] | +93.3% | n/a |
| CLINC150 (plus) | 300 | +0.67 | [−2.33, +3.67] | +49.2% | [+36.5%, +62.0%] | −$1.35 | +45.2% | [+35.7%, +52.3%] | +32.0% | n/a |
| Banking77 | 300 | +1.00 | [−2.33, +4.33] | −18.2% | [−32.4%, −3.0%] | +$0.48 | −42.0% | [−48.7%, −34.0%] | +40.7% | n/a |

## Routed vs Opus, per dataset

Held-out answer cost only. USD saved per 1,000 answers = (Opus cost − Routed cost) / n × 1,000.

| dataset | n | Acc. Δpp | 95% CI | Cost Δ% | 95% CI | USD saved / 1,000 answers | p50 Δ% | 95% CI | p95 Δ% | % cost saved per pp given up |
|---|---:|---:|---|---:|---|---:|---:|---|---:|---|
| ARC (Easy+Challenge) | 300 | −2.33 | [−4.33, −0.67] | −99.3% | [−99.3%, −99.2%] | +$4.14 | −74.6% | [−75.8%, −73.8%] | −70.6% | 42.5% / pp |
| SQuAD 2.0 | 300 | −7.33 | [−11.33, −3.67] | −39.6% | [−45.7%, −33.6%] | +$2.10 | −16.9% | [−28.9%, −10.8%] | −1.7% | 5.4% / pp |
| IFEval | 300 | −6.00 | [−9.67, −2.33] | −71.9% | [−78.0%, −65.1%] | +$16.31 | −69.9% | [−73.8%, −63.5%] | −42.8% | 12.0% / pp |
| BigCodeBench (instruct, v0.1.4) | 297 | −4.04 | [−7.41, −0.67] | −12.7% | [−17.2%, −8.6%] | +$2.77 | −11.1% | [−14.1%, −5.1%] | −78.9% | 3.1% / pp |
| MMLU-Pro | 300 | −14.33 | [−18.67, −10.00] | −89.1% | [−92.4%, −85.6%] | +$8.20 | −75.5% | [−77.2%, −73.6%] | −55.4% | 6.2% / pp |
| BIG-Bench Hard | 300 | −16.67 | [−21.33, −12.33] | −48.8% | [−55.4%, −42.6%] | +$2.94 | −43.7% | [−59.9%, −35.7%] | −19.4% | 2.9% / pp |
| DROP | 300 | −2.00 | [−4.33, +0.33] | −11.8% | [−16.1%, −7.8%] | +$0.70 | −7.2% | [−11.3%, −4.4%] | −12.6% | 5.9% / pp |
| CLINC150 (plus) | 300 | −4.33 | [−7.00, −2.00] | −35.8% | [−41.4%, −30.5%] | +$2.28 | −16.2% | [−19.9%, −13.1%] | +2.9% | 8.3% / pp |
| Banking77 | 300 | −4.00 | [−7.67, −0.33] | −69.7% | [−75.0%, −64.2%] | +$4.93 | −69.7% | [−73.4%, −65.3%] | −25.5% | 17.4% / pp |

## Accuracy

Paired-bootstrap 95% CI on Routed − baseline, in percentage points. A negative value is points given up.

![Accuracy Δpp](docs/benchmark/accuracy-delta.png)

### Routed vs Sonnet

| dataset | n | Routed | Sonnet | Δpp | 95% CI |
|---|---:|---:|---:|---:|---|
| ARC (Easy+Challenge) | 300 | 97.3% | 100.0% | −2.67 | [−4.67, −1.00] |
| SQuAD 2.0 | 300 | 80.7% | 77.0% | +3.67 | [−1.33, +8.33] |
| IFEval | 300 | 88.0% | 87.7% | +0.33 | [−4.33, +4.67] |
| BigCodeBench (instruct, v0.1.4) | 297 | 88.9% | 66.7% | +22.22 | [+16.84, +27.61] |
| MMLU-Pro | 300 | 78.3% | 87.3% | −9.00 | [−13.33, −4.67] |
| BIG-Bench Hard | 300 | 81.7% | 96.3% | −14.67 | [−19.00, −10.33] |
| DROP | 300 | 87.7% | 89.3% | −1.67 | [−4.67, +1.00] |
| CLINC150 (plus) | 300 | 92.3% | 91.7% | +0.67 | [−2.33, +3.67] |
| Banking77 | 300 | 82.0% | 81.0% | +1.00 | [−2.33, +4.33] |

### Routed vs Opus

| dataset | n | Routed | Opus | Δpp | 95% CI |
|---|---:|---:|---:|---:|---|
| ARC (Easy+Challenge) | 300 | 97.3% | 99.7% | −2.33 | [−4.33, −0.67] |
| SQuAD 2.0 | 300 | 80.7% | 88.0% | −7.33 | [−11.33, −3.67] |
| IFEval | 300 | 88.0% | 94.0% | −6.00 | [−9.67, −2.33] |
| BigCodeBench (instruct, v0.1.4) | 297 | 88.9% | 92.9% | −4.04 | [−7.41, −0.67] |
| MMLU-Pro | 300 | 78.3% | 92.7% | −14.33 | [−18.67, −10.00] |
| BIG-Bench Hard | 300 | 81.7% | 98.3% | −16.67 | [−21.33, −12.33] |
| DROP | 300 | 87.7% | 89.7% | −2.00 | [−4.33, +0.33] |
| CLINC150 (plus) | 300 | 92.3% | 96.7% | −4.33 | [−7.00, −2.00] |
| Banking77 | 300 | 82.0% | 86.0% | −4.00 | [−7.67, −0.33] |

## Cost

Held-out answer cost only (the 300 answers, or 297 on BigCodeBench), not phase-A or dev spend. A negative Δ% is money saved. USD saved per 1,000 answers is the same difference, scaled.

![Cost Δ%](docs/benchmark/cost-delta.png)

### Routed vs Sonnet

| dataset | n | Routed $ | Sonnet $ | Δ% | 95% CI | USD saved / 1,000 answers |
|---|---:|---:|---:|---:|---|---:|
| ARC (Easy+Challenge) | 300 | $0.0094 | $0.52 | −98.2% | [−98.3%, −98.2%] | +$1.72 |
| SQuAD 2.0 | 300 | $0.96 | $0.57 | +67.2% | [+50.4%, +84.4%] | −$1.29 |
| IFEval | 300 | $1.91 | $2.17 | −11.6% | [−31.8%, +10.8%] | +$0.84 |
| BigCodeBench (instruct, v0.1.4) | 297 | $5.66 | $1.64 | +245.0% | [+226.5%, +263.7%] | −$13.53 |
| MMLU-Pro | 300 | $0.30 | $0.96 | −68.6% | [−77.9%, −58.6%] | +$2.18 |
| BIG-Bench Hard | 300 | $0.93 | $0.66 | +40.2% | [+22.4%, +57.3%] | −$0.89 |
| DROP | 300 | $1.56 | $0.68 | +129.3% | [+118.0%, +140.2%] | −$2.93 |
| CLINC150 (plus) | 300 | $1.23 | $0.82 | +49.2% | [+36.5%, +62.0%] | −$1.35 |
| Banking77 | 300 | $0.64 | $0.79 | −18.2% | [−32.4%, −3.0%] | +$0.48 |

### Routed vs Opus

| dataset | n | Routed $ | Opus $ | Δ% | 95% CI | USD saved / 1,000 answers |
|---|---:|---:|---:|---:|---|---:|
| ARC (Easy+Challenge) | 300 | $0.0094 | $1.25 | −99.3% | [−99.3%, −99.2%] | +$4.14 |
| SQuAD 2.0 | 300 | $0.96 | $1.59 | −39.6% | [−45.7%, −33.6%] | +$2.10 |
| IFEval | 300 | $1.91 | $6.81 | −71.9% | [−78.0%, −65.1%] | +$16.31 |
| BigCodeBench (instruct, v0.1.4) | 297 | $5.66 | $6.48 | −12.7% | [−17.2%, −8.6%] | +$2.77 |
| MMLU-Pro | 300 | $0.30 | $2.76 | −89.1% | [−92.4%, −85.6%] | +$8.20 |
| BIG-Bench Hard | 300 | $0.93 | $1.81 | −48.8% | [−55.4%, −42.6%] | +$2.94 |
| DROP | 300 | $1.56 | $1.77 | −11.8% | [−16.1%, −7.8%] | +$0.70 |
| CLINC150 (plus) | 300 | $1.23 | $1.91 | −35.8% | [−41.4%, −30.5%] | +$2.28 |
| Banking77 | 300 | $0.64 | $2.12 | −69.7% | [−75.0%, −64.2%] | +$4.93 |

## Latency

Median (p50) and 95th percentile (p95) latency as Δ% of the baseline, with paired-bootstrap 95% CI. A negative value is time saved.

![Latency Δ% for p50 and p95](docs/benchmark/latency-delta.png)

### Routed vs Sonnet

| dataset | n | Routed p50 | Sonnet p50 | p50 Δ% | 95% CI | Routed p95 | Sonnet p95 | p95 Δ% | 95% CI |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| ARC (Easy+Challenge) | 300 | 0.55 s | 1.52 s | −63.9% | [−65.4%, −62.7%] | 0.96 s | 2.28 s | −57.8% | [−65.5%, −51.2%] |
| SQuAD 2.0 | 300 | 1.73 s | 1.16 s | +49.3% | [+28.2%, +60.5%] | 3.44 s | 2.19 s | +56.7% | [+8.7%, +90.1%] |
| IFEval | 300 | 2.74 s | 5.14 s | −46.7% | [−53.4%, −34.5%] | 15.2 s | 14.5 s | +4.7% | [−14.9%, +25.9%] |
| BigCodeBench (instruct, v0.1.4) | 297 | 7.09 s | 3.14 s | +126.1% | [+117.0%, +144.4%] | 13.2 s | 5.68 s | +132.1% | [+75.2%, +157.9%] |
| MMLU-Pro | 300 | 0.81 s | 2.03 s | −60.1% | [−63.0%, −56.8%] | 3.56 s | 4.85 s | −26.6% | [−41.2%, −11.7%] |
| BIG-Bench Hard | 300 | 1.46 s | 1.52 s | −4.4% | [−32.6%, +8.0%] | 3.98 s | 2.67 s | +49.2% | [+37.0%, +65.9%] |
| DROP | 300 | 1.72 s | 1.11 s | +55.7% | [+47.8%, +62.0%] | 3.77 s | 1.95 s | +93.3% | [+60.6%, +116.3%] |
| CLINC150 (plus) | 300 | 1.50 s | 1.03 s | +45.2% | [+35.7%, +52.3%] | 3.02 s | 2.29 s | +32.0% | [−6.7%, +58.1%] |
| Banking77 | 300 | 0.62 s | 1.06 s | −42.0% | [−48.7%, −34.0%] | 3.08 s | 2.19 s | +40.7% | [−94.4%, +61.1%] |

### Routed vs Opus

| dataset | n | Routed p50 | Opus p50 | p50 Δ% | 95% CI | Routed p95 | Opus p95 | p95 Δ% | 95% CI |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| ARC (Easy+Challenge) | 300 | 0.55 s | 2.15 s | −74.6% | [−75.8%, −73.8%] | 0.96 s | 3.26 s | −70.6% | [−75.2%, −66.3%] |
| SQuAD 2.0 | 300 | 1.73 s | 2.08 s | −16.9% | [−28.9%, −10.8%] | 3.44 s | 3.49 s | −1.7% | [−20.6%, +5.0%] |
| IFEval | 300 | 2.74 s | 9.10 s | −69.9% | [−73.8%, −63.5%] | 15.2 s | 26.5 s | −42.8% | [−53.8%, −32.2%] |
| BigCodeBench (instruct, v0.1.4) | 297 | 7.09 s | 7.97 s | −11.1% | [−14.1%, −5.1%] | 13.2 s | 62.6 s | −78.9% | [−82.1%, −9.1%] |
| MMLU-Pro | 300 | 0.81 s | 3.31 s | −75.5% | [−77.2%, −73.6%] | 3.56 s | 7.98 s | −55.4% | [−65.5%, −46.3%] |
| BIG-Bench Hard | 300 | 1.46 s | 2.59 s | −43.7% | [−59.9%, −35.7%] | 3.98 s | 4.93 s | −19.4% | [−29.5%, −5.0%] |
| DROP | 300 | 1.72 s | 1.85 s | −7.2% | [−11.3%, −4.4%] | 3.77 s | 4.31 s | −12.6% | [−25.7%, +9.9%] |
| CLINC150 (plus) | 300 | 1.50 s | 1.79 s | −16.2% | [−19.9%, −13.1%] | 3.02 s | 2.93 s | +2.9% | [−7.6%, +13.1%] |
| Banking77 | 300 | 0.62 s | 2.04 s | −69.7% | [−73.4%, −65.3%] | 3.08 s | 4.13 s | −25.5% | [−45.4%, −12.0%] |

## Pass rates, all four arms

![Pass rates for Luna, Sonnet, Opus, and Routed](docs/benchmark/pass-rates.png)

| dataset | n | Luna | Sonnet | Opus | Routed |
|---|---:|---:|---:|---:|---:|
| ARC (Easy+Challenge) | 300 | 97.3% | 100.0% | 99.7% | 97.3% |
| SQuAD 2.0 | 300 | 67.0% | 77.0% | 88.0% | 80.7% |
| IFEval | 300 | 85.0% | 87.7% | 94.0% | 88.0% |
| BigCodeBench (instruct, v0.1.4) | 297 | 49.2% | 66.7% | 92.9% | 88.9% |
| MMLU-Pro | 300 | 78.3% | 87.3% | 92.7% | 78.3% |
| BIG-Bench Hard | 300 | 76.3% | 96.3% | 98.3% | 81.7% |
| DROP | 300 | 50.7% | 89.3% | 89.7% | 87.7% |
| CLINC150 (plus) | 300 | 84.7% | 91.7% | 96.7% | 92.3% |
| Banking77 | 300 | 76.3% | 81.0% | 86.0% | 82.0% |

## Routing split

The router picks only Luna or Opus. Share sent to Opus 5.5 medium; the rest went to GPT-6 Luna (none).

![Share sent to Opus](docs/benchmark/routing-split.png)

| dataset | n | to Opus | to Luna | share to Opus |
|---|---:|---:|---:|---:|
| ARC (Easy+Challenge) | 300 | 0 | 300 | 0.0% |
| SQuAD 2.0 | 300 | 169 | 131 | 56.3% |
| IFEval | 300 | 99 | 201 | 33.0% |
| BigCodeBench (instruct, v0.1.4) | 297 | 251 | 46 | 84.5% |
| MMLU-Pro | 300 | 38 | 262 | 12.7% |
| BIG-Bench Hard | 300 | 154 | 146 | 51.3% |
| DROP | 300 | 264 | 36 | 88.0% |
| CLINC150 (plus) | 300 | 188 | 112 | 62.7% |
| Banking77 | 300 | 90 | 210 | 30.0% |

## Aggregates, as differences

Total cost is the sum of held-out answer costs across all nine datasets (2,697 scorable items). Mean pass rate is unweighted: each dataset counts once, including BigCodeBench (n = 297). USD saved per 1,000 answers uses the same 2,697 items.

| arm | total held-out answer cost | unweighted mean pass rate |
|---|---:|---:|
| Luna | $0.19 | 73.9% |
| Sonnet | $8.81 | 86.3% |
| Routed | $13.20 | 86.3% |
| Opus | $26.50 | 93.1% |

| comparison | Acc. Δpp (unweighted mean) | Cost Δ% (summed) | USD saved / 1,000 answers | % cost saved per pp given up |
|---|---:|---:|---:|---|
| Routed vs Sonnet | −0.01 | +49.8% | −$1.63 | n/a |
| Routed vs Opus | −6.78 | −50.2% | +$4.93 | 7.4% / pp |

## Caveats

- The router picks only Luna or Opus, never Sonnet.
- Each router was derived from 40 dev items and frozen before any held-out routed answer. Held-out ran once.
- MMLU-Pro and BIG-Bench Hard have a taxonomy issue: categories in which Opus has the held-out lead were tiered to Luna on the dev evidence, and Routed is 14 to 17 points behind Opus.
- On CLINC150 the Decider labelled 188 of 300 items `out_of_scope`; the gold set has 55 out-of-scope items, so the routed arm is Opus-heavy.
- ARC is at ceiling (Sonnet 300/300, Opus 299/300, Luna and Routed 292/300), so the accuracy gap is small and the cost gap is large.
- HotpotQA was stopped at dev (projected $11.81, above the $10 cap). GPQA was skipped because the dataset is gated. BigCodeBench n = 297 of 300; three canonical solutions fail offline and are masked in every arm.
- Model cells: Luna = GPT-6 Luna, effort none; Opus = Opus 5.5 medium; Sonnet = Sonnet 5.5 medium. All on Bedrock `us-east-1`. Tables use held-out answer cost, not criteria or dev spend. Ledger: ARC ≈ $2.33, other datasets $56.79, running total ≈ $285.13 of $500.

## Reproducibility

- Repo: `aletheia/reinvent-2026-eval-driven-routing` (fork).
- Result sources: `feat/more-datasets` at `140c1b7` for SQuAD 2.0, IFEval, BigCodeBench, MMLU-Pro, BIG-Bench Hard, DROP, CLINC150, and Banking77 (`demo/data/<ds>/heldout_<ds>.result.json`); ARC from `feat/arc-dataset` at `08c4744` (`demo/data/arc/heldout_arc/result.arc_v2.json`, copied to `demo/data/summary/arc.result.arc_v2.08c4744.json`).
- This report and the figures under `docs/benchmark/` are produced by `demo/benchmark_report.py` from those JSONs ($0).
- Analysis scripts: `demo/ds_run.py analyse --set heldout_<ds>` (paired bootstrap, 2,000 resamples; Wilson 95% CI on each arm) and, for ARC, `demo/arc_run.py analyse --criteria v2 --set heldout_arc`. Cross-dataset summary: `demo/summarise_more_datasets.py`.
- Frozen router config sha256: ARC (Easy+Challenge) `7440637c`, SQuAD 2.0 `1f215406`, IFEval `02c1931b`, BigCodeBench (instruct, v0.1.4) `18d7fb93`, MMLU-Pro `25e7be64`, BIG-Bench Hard `9c11991e`, DROP `9c727137`, CLINC150 (plus) `ee3ef796`, Banking77 `ab3654ed`.
- The plan D frozen router `201743fe…f024c27` was left untouched.
- Cheap tier: `gpt-6-luna:none`. Strong tier: `opus-5.5:medium`. Sonnet baseline: `sonnet-5.5:medium`. Region: Bedrock `us-east-1`.
- Pre-registrations: `DATASETS-arc.md` and `DATASETS-*.md`. Method notes: `RESULTS-arc.md`, `RESULTS-more-datasets.md`.

