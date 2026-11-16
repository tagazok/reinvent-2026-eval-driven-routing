# Datasets v2: dev cost estimate (no calls; `uv run --group data python estimate_datasets_v2.py`)

Prices from config.json only. Missing prices: none. Opus judge at models.large $4.4/$22.0 per 1M. MATH L5 official solutions are 3.03x GSM8K's (866 vs 286 chars), used to scale math output. Typical = assumptions in the module docstring; worst = every answer at its max_tokens cap and every verdict at 1,200 tokens.

| cell | math_hard (n=90) | code (n=80) | long_doc_qa (n=60) | multi_turn (n=78) | summarization (n=60) | translation (n=60) | answers $ | Opus judge $ | total $ | worst $ |
|---|---|---|---|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 0.97 | 0.65 | 2.42 | 1.97 | 2.85 | 1.31 | 7.35 | 2.81 | 10.16 | 59.60 |
| always Sonnet 5.5 medium (baseline) | 0.40 | 0.19 | 1.08 | 1.25 | 1.72 | 0.73 | 2.74 | 2.63 | 5.37 | 35.24 |
| always GPT-6 Luna none (cheap) | 0.11 | 0.01 | 0.03 | 0.74 | 1.13 | 0.49 | 0.08 | 2.43 | 2.50 | 15.93 |
| always Haiku 4.5 off | 0.31 | 0.07 | 0.38 | 0.86 | 1.31 | 0.57 | 1.00 | 2.50 | 3.50 | 24.85 |
| router (config a, ASSUMED class mapping) | 0.11 | 0.01 | 1.08 | 1.25 | 1.96 | 0.90 | 2.56 | 2.73 | 5.29 | 25.28 |

Per-type cells = answers + Opus judge for that cell. Judge only on summarization, translation, multi_turn and 30% of math (local metrics elsewhere).

Mean tokens per item (input fit / assumed output):

| cell | math_hard | code | long_doc_qa | multi_turn | summarization | translation |
|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 238 / 377 | 283 / 310 | 8529 / 125 | 470 / 533 | 2667 / 701 | 454 / 472 |
| always Sonnet 5.5 medium (baseline) | 238 / 269 | 283 / 184 | 8529 / 89 | 470 / 416 | 2667 / 415 | 454 / 280 |
| always GPT-6 Luna none (cheap) | 168 / 152 | 196 / 113 | 5243 / 50 | 311 / 67 | 1655 / 257 | 300 / 173 |
| always Haiku 4.5 off | 173 / 376 | 204 / 127 | 5777 / 124 | 331 / 167 | 1815 / 288 | 319 / 194 |
| router (config a, ASSUMED class mapping) | 168 / 152 | 196 / 113 | 8529 / 96 | 470 / 411 | 2667 / 691 | 454 / 465 |

## Plans vs $43.95 left on the $200 cap (typical / worst, USD)

| step | typical | worst |
|---|---|---|
| dev, priority 3 cells, all 428 | 18.04 | 110.78 |
| dev, priority 3 cells, 40/type (240) | 10.95 | 60.29 |
| dev, Opus + Sonnet only, 40/type (240) | 9.42 | 51.59 |
| held-out v3, priority 3 cells, all 871 | 39.30 | 221.00 |
| held-out v3, Opus + Sonnet only, all 871 | 33.52 | 188.17 |
| dev, priority 3 cells, 30/type (180) | 8.21 | 45.22 |
| held-out v3, priority 3 cells, 70/type fixed-seed subsample (420) | 19.16 | 105.51 |
| router on held-out (replay of the 3 cells) | 0.00 | 0.00 |
| Sol second judge, held-out, 40/type x 3 types x Opus+Sonnet | 1.64 | 8.53 |
| Sol second judge, held-out, 20/type x 3 types x Opus+Sonnet | 0.82 | 4.26 |
| config-a router as its own cell (Sonnet low/high + Luna), held-out | 11.88 | 53.14 |
| ORIGINAL held-out (heldout_v2, 1,350): routed Sonnet medium@0.98 + always-Opus + always-Sonnet medium, Opus judge | 58.39 | 516.39 |
| ORIGINAL held-out, always-Sonnet reusing the routed run's Sonnet first-tier answers (needs Luca's OK) | 45.55 | 432.14 |

| plan | typical | high (x1.3) | worst | fits $43.95 (typical) | cap needed (typical) | cap needed (high + $3 guard) |
|---|---|---|---|---|---|---|
| A  original + v2 full (dev 428 + held-out v3 871 + Sol 40/type) | 117.37 | 152.58 | 856.70 | NO | 273.42 | 311.63 |
| B  original + v2 lean dev (dev 40/type + held-out v3 871 + Sol 40/type) | 110.28 | 143.36 | 806.21 | NO | 266.33 | 302.41 |
| C  original + v2 small (dev 30/type + held-out v3 70/type + Sol 20/type) | 86.58 | 112.55 | 671.38 | NO | 242.63 | 271.60 |
| D  original + v2 dev 40/type now; held-out v3 stays sealed for a later full run | 69.34 | 90.14 | 576.68 | NO | 225.39 | 249.19 |
| D30  original + v2 dev 30/type now; held-out v3 sealed | 66.60 | 86.58 | 561.61 | NO | 222.65 | 245.63 |
| D30-reuse  original (Sonnet reuse) + v2 dev 30/type; held-out v3 sealed | 53.76 | 69.89 | 477.36 | NO | 209.81 | 228.94 |

Held-out = dev per-type mean x held-out count (manifest). Router on held-out = replay of the three cells' answers ($0) once its per-type choice is frozen on dev. Worst = every answer at the type cap and every verdict at its max tokens; models.check_budget() stops any run at the ledger cap.
