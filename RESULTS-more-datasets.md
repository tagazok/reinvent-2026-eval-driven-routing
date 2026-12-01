# Cross-dataset held-out results: Luna / Sonnet / Opus / routed (16 Nov 2026)

All numbers are on held-out, and each arm ran exactly once. Method (ARC v2 / Luna): phase A criteria come from dev
prompts only. Luca's Mac Decider labels every item. A category goes to Opus 5.5 medium only if Opus passed MORE THAN
ONE more dev item than GPT-6 Luna (none) in that category. There is no confidence fallback. Each router is frozen,
committed and pushed before any routed answer. Always-Sonnet 5.5 medium is an extra baseline.

Wilson 95% CIs. Paired bootstrap with 2,000 resamples. "cost vs Opus" = answer-cost change of routed relative to
always-Opus. Built with `demo/summarise_more_datasets.py`, which also writes `demo/data/summary/more_datasets.summary.json`.
Per-dataset detail: `demo/data/<ds>/heldout_<ds>.result.json`. Pre-registrations: `DATASETS-*.md`.

| dataset | n | Luna | Sonnet | Opus | routed (95% CI) | routed − Opus, pp (95% CI) | cost vs Opus | to Opus |
|---|---|---|---|---|---|---|---|---|
| ARC (Easy+Challenge) | 300 | 97.3 | 100.0 | 99.7 | **97.3** (94.8–98.6) | -2.3 (-4.3, -0.7) | -99% | 0/300 |
| SQuAD 2.0 | 300 | 67.0 | 77.0 | 88.0 | **80.7** (75.8–84.7) | -7.3 (-11.3, -3.7) | -40% | 169/300 |
| IFEval | 300 | 85.0 | 87.7 | 94.0 | **88.0** (83.8–91.2) | -6.0 (-9.7, -2.3) | -72% | 99/300 |
| BigCodeBench (instruct, v0.1.4) | 297 | 49.2 | 66.7 | 92.9 | **88.9** (84.8–92.0) | -4.0 (-7.4, -0.7) | -13% | 251/297 |
| MMLU-Pro | 300 | 78.3 | 87.3 | 92.7 | **78.3** (73.3–82.6) | -14.3 (-18.7, -10.0) | -89% | 38/300 |
| BIG-Bench Hard | 300 | 76.3 | 96.3 | 98.3 | **81.7** (76.9–85.6) | -16.7 (-21.3, -12.3) | -49% | 154/300 |
| DROP | 300 | 50.7 | 89.3 | 89.7 | **87.7** (83.5–90.9) | -2.0 (-4.3, +0.3) | -12% | 264/300 |
| CLINC150 (plus) | 300 | 84.7 | 91.7 | 96.7 | **92.3** (88.8–94.8) | -4.3 (-7.0, -2.0) | -36% | 188/300 |
| Banking77 | 300 | 76.3 | 81.0 | 86.0 | **82.0** (77.3–85.9) | -4.0 (-7.7, -0.3) | -70% | 90/300 |

Notes
- ARC row: feat/arc-dataset @08c4744 (`RESULTS-arc.md`; result file copied to `demo/data/summary/`).
- BigCodeBench: 297 of 300 held-out items are scorable. Three canonical solutions fail offline (network) and are
  masked in every arm.
- Not run on held-out: HotpotQA (distractor) stopped at dev, because its measured projection was $11.81 against the
  $10 rule; on dev all three arms scored 29/40. GPQA was skipped because the dataset is gated.
- MMLU-Pro routed equals always-Luna in accuracy (235/300 each). It sends 38/300 to Opus, and the categories with
  Opus's biggest held-out lead were tiered to Luna on dev evidence.
- BBH: two categories (state_tracking, quick_lookup_judgment) were tiered to Luna on dev evidence, and Luna loses most
  of its held-out ground there.
- CLINC150: the Decider labelled 188/300 as out_of_scope (the gold has 55 oos), so the routed arm is Opus-heavy.
- These are held-out observations. The frozen routers are not re-tuned on them.

Router config sha256: SQuAD 1f215406, IFEval 02c1931b, BCB 18d7fb93, MMLU-Pro 25e7be64, BBH 9c11991e, DROP 9c727137,
CLINC ee3ef796, Banking77 ab3654ed.

Spend on feat/more-datasets (USD, every step including phase A and dev): SQuAD 3.70, IFEval 13.21 (cap $25),
BigCodeBench 16.41 (cap $25), MMLU-Pro 4.57, BBH 4.03, DROP 4.71, HotpotQA 1.09 (dev only), CLINC150 4.77,
Banking77 4.32. **Total $56.79.** The branch ledger is $285.13 of $500 (it includes the $228.34 inherited from ARC).
