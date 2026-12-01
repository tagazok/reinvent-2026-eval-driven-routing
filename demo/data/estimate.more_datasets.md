# SQuAD 2.0 / IFEval / BigCodeBench: $0 cost projection (no Bedrock call)

Ledger on this branch: $253.55 of $500.00 (remaining $246.45). Dev + held-out, 20 discarded warmup calls per arm. Output tokens are MEASURED on dev_v2 analogue slices with the same three cells, not on these datasets; routed expected assumes 50% Opus (no tier map yet). Worst = every output at the cell cap.

## SQuAD 2.0 (40 dev + 300 held-out)

Analogue: long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.02 | 0.02 | 0.28 |
| always-opus | 2.54 | 3.10 | 4.81 | 48.38 |
| always-sonnet | 0.97 | 1.14 | 1.54 | 21.99 |
| routed | 0.02 | 1.56 | 4.81 | 48.38 |
| phase A (one Sonnet call) | | 0.035 | | 0.078 |
| **total Luna + Opus + routed + phase A** | **2.61** | **4.72** | **9.67** | **97.13** |
| total incl. always-Sonnet | 3.58 | 5.86 | 11.21 | 119.12 |

Flag expected > $10: False; high > $10: True.

## IFEval (40 dev + 300 held-out)

Analogue: summarization, multi_turn, translation

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.03 | 0.06 | 0.28 |
| always-opus | 3.89 | 5.20 | 9.39 | 47.88 |
| always-sonnet | 1.12 | 1.43 | 2.08 | 21.76 |
| routed | 0.03 | 2.62 | 9.39 | 47.88 |
| phase A (one Sonnet call) | | 0.009 | | 0.038 |
| **total Luna + Opus + routed + phase A** | **3.95** | **7.86** | **18.84** | **96.08** |
| total incl. always-Sonnet | 5.07 | 9.28 | 20.93 | 117.84 |

Flag expected > $10: False; high > $10: True.

## BigCodeBench (instruct, v0.1.4) (40 dev + 300 held-out)

Analogue: code; output tokens x 3.59 = mean BigCodeBench reference code chars (661, code_prompt + canonical_solution) / mean MBPP reference chars (184); ASSUMPTION, conservative

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.05 | 0.08 | 0.28 |
| always-opus | 2.17 | 4.27 | 11.87 | 48.19 |
| always-sonnet | 0.90 | 1.70 | 3.80 | 21.91 |
| routed | 0.03 | 2.16 | 11.87 | 48.19 |
| phase A (one Sonnet call) | | 0.025 | | 0.062 |
| **total Luna + Opus + routed + phase A** | **2.26** | **6.50** | **23.85** | **96.73** |
| total incl. always-Sonnet | 3.16 | 8.20 | 27.65 | 118.64 |

Flag expected > $10: False; high > $10: True.

## MMLU-Pro (40 dev + 300 held-out)

Analogue: math_hard, long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.05 | 0.28 |
| always-opus | 2.34 | 3.54 | 7.31 | 32.30 |
| always-sonnet | 0.84 | 1.18 | 2.15 | 14.68 |
| routed | 0.02 | 1.78 | 7.31 | 32.30 |
| phase A (one Sonnet call) | | 0.019 | | 0.053 |
| **total Luna + Opus + routed + phase A** | **2.39** | **5.36** | **14.70** | **64.94** |
| total incl. always-Sonnet | 3.23 | 6.54 | 16.85 | 79.62 |

Flag expected > $10: False; high > $10: True.

## BIG-Bench Hard (40 dev + 300 held-out)

Analogue: math_hard, long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.01 | 0.02 | 0.05 | 0.28 |
| always-opus | 2.19 | 3.39 | 7.16 | 32.16 |
| always-sonnet | 0.78 | 1.11 | 2.09 | 14.62 |
| routed | 0.01 | 1.71 | 7.16 | 32.16 |
| phase A (one Sonnet call) | | 0.016 | | 0.049 |
| **total Luna + Opus + routed + phase A** | **2.24** | **5.13** | **14.40** | **64.64** |
| total incl. always-Sonnet | 3.01 | 6.24 | 16.48 | 79.26 |

Flag expected > $10: False; high > $10: True.

## DROP (40 dev + 300 held-out)

Analogue: long_doc_qa, math_hard

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.06 | 0.29 |
| always-opus | 2.74 | 3.93 | 7.71 | 32.70 |
| always-sonnet | 1.02 | 1.36 | 2.33 | 14.86 |
| routed | 0.02 | 1.98 | 7.71 | 32.70 |
| phase A (one Sonnet call) | | 0.046 | | 0.094 |
| **total Luna + Opus + routed + phase A** | **2.83** | **5.99** | **15.52** | **65.78** |
| total incl. always-Sonnet | 3.85 | 7.35 | 17.85 | 80.64 |

Flag expected > $10: False; high > $10: True.

## HotpotQA (distractor) (40 dev + 300 held-out)

Analogue: long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.05 | 0.06 | 0.06 | 0.32 |
| always-opus | 5.16 | 5.73 | 7.43 | 35.17 |
| always-sonnet | 2.16 | 2.34 | 2.73 | 15.99 |
| routed | 0.05 | 2.89 | 7.43 | 35.17 |
| phase A (one Sonnet call) | | 0.177 | | 0.289 |
| **total Luna + Opus + routed + phase A** | **5.45** | **8.85** | **15.10** | **70.94** |
| total incl. always-Sonnet | 7.61 | 11.19 | 17.82 | 86.93 |

Flag expected > $10: True; high > $10: True.

## CLINC150 (plus) (40 dev + 300 held-out)

Analogue: long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.03 | 0.03 | 0.03 | 0.29 |
| always-opus | 3.18 | 3.74 | 5.44 | 33.18 |
| always-sonnet | 1.25 | 1.43 | 1.82 | 15.08 |
| routed | 0.03 | 1.88 | 5.44 | 33.18 |
| phase A (one Sonnet call) | | 0.067 | | 0.125 |
| **total Luna + Opus + routed + phase A** | **3.30** | **5.72** | **10.98** | **66.77** |
| total incl. always-Sonnet | 4.55 | 7.15 | 12.80 | 81.86 |

Flag expected > $10: False; high > $10: True.

## Banking77 (40 dev + 300 held-out)

Analogue: long_doc_qa

| arm | low | expected | high | worst (cap) |
|---|---|---|---|---|
| always-luna | 0.02 | 0.03 | 0.03 | 0.29 |
| always-opus | 2.98 | 3.54 | 5.24 | 32.98 |
| always-sonnet | 1.16 | 1.34 | 1.73 | 14.99 |
| routed | 0.02 | 1.78 | 5.24 | 32.98 |
| phase A (one Sonnet call) | | 0.057 | | 0.110 |
| **total Luna + Opus + routed + phase A** | **3.08** | **5.40** | **10.57** | **66.36** |
| total incl. always-Sonnet | 4.24 | 6.74 | 12.30 | 81.35 |

Flag expected > $10: False; high > $10: True.

## All three datasets

| | low | expected | high | worst |
|---|---|---|---|---|
| Luna + Opus + routed + phase A | 28.10 | 55.53 | 133.63 | 689.37 |
| incl. always-Sonnet | 38.31 | 68.56 | 153.90 | 845.26 |
