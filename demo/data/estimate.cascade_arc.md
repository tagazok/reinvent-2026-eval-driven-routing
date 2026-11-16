# ARC cascade projection by first tier (estimate, $0, no Bedrock call)

ESTIMATE ($0, no Bedrock call). Cascade <first tier> -> Sonnet 5.5 medium -> Opus 5.5 medium on ARC dev 40 + held-out 300, independent cross-family check. First-tier figures are ESTIMATES unless token_source.kind == MEASURED; escalation rates are ASSUMED scenarios.

Baselines per held-out item: always-Sonnet $0.001746 (measured), always-Opus $0.004176 (measured), always-Luna (low) $8.06e-05 (ESTIMATE).

## Claude Haiku 5.5 (thinking off) (haiku-5.5, Haiku option (Luca 16 Nov); access in config: needs_access; tokens: ESTIMATE)
Checker on first-tier answers: deepseek-v3.2; on Sonnet answers: deepseek-v3.2.

| scenario | tokens | e1 | e2 | $/item held-out | dev | warmup | held-out | total | check share |
|---|---|---|---|---|---|---|---|---|---|
| low | p25 | 5.00% | 0% | 0.000589 | 0.0358 | 0.0008 | 0.1767 | 0.2134 | 74% |
| expected | mean | 19.52% | 25% | 0.001190 | 0.0397 | 0.0010 | 0.3572 | 0.3979 | 46% |
| high | p95 | 40.00% | 50% | 0.003288 | 0.0491 | 0.0016 | 0.9864 | 1.0370 | 23% |

Break-even e1 vs always-Sonnet: 36.8%; vs always-Opus: 112.4% (mean tokens, e2 = 25%). Expected vs always-Luna: 14.77x. Worst case: $69.72.

## Claude Haiku 4.5 (thinking off) (haiku-4.5, fallback only; access in config: invocable; tokens: ESTIMATE)
Checker on first-tier answers: deepseek-v3.2; on Sonnet answers: deepseek-v3.2.

| scenario | tokens | e1 | e2 | $/item held-out | dev | warmup | held-out | total | check share |
|---|---|---|---|---|---|---|---|---|---|
| low | p25 | 5.00% | 0% | 0.001320 | 0.0651 | 0.0081 | 0.3961 | 0.4693 | 33% |
| expected | mean | 19.52% | 25% | 0.002128 | 0.0772 | 0.0104 | 0.6382 | 0.7259 | 26% |
| high | p95 | 40.00% | 50% | 0.004707 | 0.1058 | 0.0158 | 1.4121 | 1.5337 | 16% |

Break-even e1 vs always-Sonnet: 7.6%; vs always-Opus: 83.3% (mean tokens, e2 = 25%). Expected vs always-Luna: 26.396x. Worst case: $72.21.

## GPT-6 Luna (effort low) (gpt-6-luna, alternative first tier; access in config: invocable; tokens: ESTIMATE)
Checker on first-tier answers: deepseek-v3.2; on Sonnet answers: deepseek-v3.2.

| scenario | tokens | e1 | e2 | $/item held-out | dev | warmup | held-out | total | check share |
|---|---|---|---|---|---|---|---|---|---|
| low | p25 | 5.00% | 0% | 0.000550 | 0.0343 | 0.0006 | 0.1651 | 0.2000 | 76% |
| expected | mean | 19.52% | 25% | 0.001139 | 0.0377 | 0.0008 | 0.3417 | 0.3802 | 45% |
| high | p95 | 40.00% | 50% | 0.003206 | 0.0458 | 0.0012 | 0.9619 | 1.0089 | 22% |

Break-even e1 vs always-Sonnet: 38.4%; vs always-Opus: 114.0% (mean tokens, e2 = 25%). Expected vs always-Luna: 14.132x. Worst case: $70.3.

