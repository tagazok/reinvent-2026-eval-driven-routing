## Small candidates: cost matrix (ESTIMATE, $0)

ESTIMATE, no model called. Token lengths: measured dev means (answerer: Nova Micro's visible answer as a length proxy; judge: Ministral learning-judge prompt lengths). Reasoning tokens: ASSUMPTION from config small_candidates.reasoning_tokens_assumption. Held-out: dev per-slice means x DECISIONS #3 counts (held-out files not opened).

typical = candidate tokens + eval overhead (answerer: Sol + Ministral LJ [+ DeepSeek for OpenAI family]; judge: DeepSeek cross-check where flagged; OpenAI-family judges: DeepSeek on all answers, column 'cross'). +1k = extra $ per +1,000 reasoning tokens per call. worst = every call at max_tokens.

| model | access | level | role | dev: model only | dev cross | dev typical | dev +1k | dev worst | held-out: model only | held-out cross | held-out typical | held-out worst | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nova-lite | invocable | none | answerer | $0.01 | - | $0.98 | $0.09 | $1.01 | $0.04 | - | $3.68 | $3.80 |  |
| nova-lite | invocable | none | judge | $0.02 | $0.11 | $0.13 | $0.17 | $0.15 | $0.07 | $0.41 | $0.48 | $0.55 | judges Nova Micro answers (Amazon) |
| nova-2-lite | invocable | off | answerer | $0.08 | - | $1.05 | $0.99 | $1.40 | $0.29 | - | $3.94 | $5.26 |  |
| nova-2-lite | invocable | off | judge | $0.12 | $0.11 | $0.23 | $1.98 | $0.44 | $0.43 | $0.41 | $0.84 | $1.66 | judges Nova Micro answers (Amazon) |
| nova-2-lite | invocable | low | answerer | $0.37 | - | $1.35 | $0.99 | $2.99 | $1.40 | - | $5.05 | $11.20 |  |
| nova-2-lite | invocable | low | judge | $0.41 | $0.11 | $0.52 | $1.98 | $2.19 | $1.55 | $0.41 | $1.96 | $8.19 | judges Nova Micro answers (Amazon) |
| nova-2-lite | invocable | medium | answerer | $1.07 | - | $2.04 | $0.99 | $4.97 | $4.00 | - | $7.65 | $18.63 |  |
| nova-2-lite | invocable | medium | judge | $1.11 | $0.11 | $1.22 | $1.98 | $4.17 | $4.14 | $0.41 | $4.56 | $15.62 | judges Nova Micro answers (Amazon) |
| nova-2-lite | invocable | high | answerer | $3.05 | - | $4.02 | $0.99 | $64.37 | $11.43 | - | $15.07 | $241.38 |  |
| nova-2-lite | invocable | high | judge | $3.09 | $0.11 | $3.20 | $1.98 | $126.93 | $11.57 | $0.41 | $11.98 | $475.97 | judges Nova Micro answers (Amazon) |
| ministral-3-3b | invocable | none | answerer | $0.01 | - | $0.98 | $0.04 | $1.00 | $0.05 | - | $3.69 | $3.74 | same family as the learning judge (Ministral) |
| ministral-3-3b | invocable | none | judge | $0.03 | - | $0.03 | $0.07 | $0.04 | $0.11 | - | $0.11 | $0.14 |  |
| ministral-3-8b | invocable | none | answerer | $0.02 | - | $0.99 | $0.05 | $1.01 | $0.07 | - | $3.71 | $3.79 | same family as the learning judge (Ministral) |
| ministral-3-8b | invocable | none | judge | $0.04 | - | $0.04 | $0.11 | $0.06 | $0.17 | - | $0.17 | $0.21 |  |
| ministral-3-14b | invocable | none | answerer | $0.02 | - | $1.00 | $0.07 | $1.02 | $0.09 | - | $3.74 | $3.83 | same family as the learning judge (Ministral) |
| ministral-3-14b | invocable | none | judge | $0.06 | - | $0.06 | $0.14 | $0.08 | $0.22 | - | $0.22 | $0.28 |  |
| magistral-small | invocable | default | answerer | $0.62 | - | $1.59 | $0.54 | $3.19 | $2.31 | - | $5.96 | $11.95 | same family as the learning judge (Ministral) |
| magistral-small | invocable | default | judge | $0.70 | - | $0.70 | $1.08 | $2.30 | $2.61 | - | $2.61 | $8.64 |  |
| llama3.1-8b | invocable | none | answerer | $0.03 | - | $1.00 | $0.08 | $1.03 | $0.10 | - | $3.75 | $3.85 |  |
| llama3.1-8b | invocable | none | judge | $0.07 | - | $0.07 | $0.16 | $0.08 | $0.24 | - | $0.24 | $0.31 |  |
| llama4-scout | invocable | none | answerer | $0.03 | - | $1.00 | $0.24 | $1.09 | $0.11 | - | $3.75 | $4.07 |  |
| llama4-scout | invocable | none | judge | $0.05 | - | $0.05 | $0.48 | $0.11 | $0.20 | - | $0.20 | $0.40 |  |
| gemma-3-4b | invocable | none | answerer | $0.01 | - | $0.98 | $0.03 | $0.99 | $0.02 | - | $3.67 | $3.70 |  |
| gemma-3-4b | invocable | none | judge | $0.01 | - | $0.01 | $0.06 | $0.02 | $0.05 | - | $0.05 | $0.07 |  |
| gemma-3-12b | invocable | none | answerer | $0.01 | - | $0.99 | $0.10 | $1.02 | $0.05 | - | $3.70 | $3.84 |  |
| gemma-3-12b | invocable | none | judge | $0.03 | - | $0.03 | $0.21 | $0.05 | $0.11 | - | $0.11 | $0.19 |  |
| gemma-3-27b | invocable | none | answerer | $0.03 | - | $1.00 | $0.14 | $1.05 | $0.11 | - | $3.76 | $3.94 |  |
| gemma-3-27b | invocable | none | judge | $0.07 | - | $0.07 | $0.27 | $0.10 | $0.26 | - | $0.26 | $0.37 |  |
| qwen3-32b | invocable | default | answerer | $0.24 | - | $1.21 | $0.22 | $1.85 | $0.90 | - | $4.55 | $6.95 |  |
| qwen3-32b | invocable | default | judge | $0.26 | - | $0.26 | $0.43 | $0.91 | $0.99 | - | $0.99 | $3.40 |  |
| qwen3-next-80b | invocable | default | answerer | $0.47 | - | $1.44 | $0.43 | $2.72 | $1.75 | - | $5.39 | $10.18 |  [price proxy] |
| qwen3-next-80b | invocable | default | judge | $0.48 | - | $0.48 | $0.86 | $1.77 | $1.80 | - | $1.80 | $6.63 |  [price proxy] |
| gpt-oss-20b | invocable | low | answerer | $0.04 | $0.11 | $1.13 | $0.11 | $1.31 | $0.17 | $0.41 | $4.22 | $4.90 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-20b | invocable | low | judge | $0.05 | $0.24 | $0.30 | $0.22 | $0.48 | $0.21 | $0.92 | $1.12 | $1.80 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-20b | invocable | medium | answerer | $0.12 | $0.11 | $1.20 | $0.11 | $1.52 | $0.45 | $0.41 | $4.51 | $5.71 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-20b | invocable | medium | judge | $0.13 | $0.24 | $0.37 | $0.22 | $0.70 | $0.49 | $0.92 | $1.41 | $2.61 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-20b | invocable | high | answerer | $0.34 | $0.11 | $1.42 | $0.11 | $1.95 | $1.26 | $0.41 | $5.32 | $7.33 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-20b | invocable | high | judge | $0.35 | $0.24 | $0.59 | $0.22 | $1.13 | $1.30 | $0.92 | $2.22 | $4.23 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | low | answerer | $0.09 | $0.11 | $1.17 | $0.22 | $1.53 | $0.34 | $0.41 | $4.40 | $5.74 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | low | judge | $0.11 | $0.24 | $0.36 | $0.43 | $0.72 | $0.42 | $0.92 | $1.34 | $2.70 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | medium | answerer | $0.24 | $0.11 | $1.32 | $0.22 | $1.96 | $0.90 | $0.41 | $4.96 | $7.36 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | medium | judge | $0.26 | $0.24 | $0.51 | $0.43 | $1.15 | $0.99 | $0.92 | $1.90 | $4.32 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | high | answerer | $0.67 | $0.11 | $1.76 | $0.22 | $2.83 | $2.52 | $0.41 | $6.58 | $10.60 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-oss-120b | invocable | high | judge | $0.70 | $0.24 | $0.94 | $0.43 | $2.02 | $2.61 | $0.92 | $3.52 | $7.56 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| deepseek-v3.2 | invocable | none | answerer | $0.09 | - | $1.07 | $0.67 | $1.31 | $0.36 | - | $4.00 | $4.90 | same family as the cross-family checker (DeepSeek) |
| deepseek-v3.2 | invocable | none | judge | $0.19 | - | $0.19 | $1.33 | $0.34 | $0.72 | - | $0.72 | $1.27 | is the cross-family checker's family |
| glm-4.7-flash | invocable | default | answerer | $0.16 | - | $1.13 | $0.14 | $1.56 | $0.59 | - | $4.24 | $5.83 |  |
| glm-4.7-flash | invocable | default | judge | $0.17 | - | $0.17 | $0.29 | $0.60 | $0.63 | - | $0.63 | $2.24 |  |
| haiku-4.5 | needs_access | off | answerer | $0.18 | - | $1.16 | $1.80 | $1.80 | $0.69 | - | $4.33 | $6.75 |  |
| haiku-4.5 | needs_access | off | judge | $0.32 | $0.13 | $0.46 | $3.60 | $0.86 | $1.22 | $0.50 | $1.72 | $3.21 | judges Opus 5.5 answers (Anthropic) |
| haiku-4.5 | needs_access | budget_1024 | answerer | $2.03 | - | $3.00 | $1.80 | $3.64 | $7.60 | - | $11.25 | $13.66 |  |
| haiku-4.5 | needs_access | budget_1024 | judge | $4.01 | $0.13 | $4.15 | $3.60 | $4.54 | $15.04 | $0.50 | $15.55 | $17.03 | judges Opus 5.5 answers (Anthropic) |
| haiku-4.5 | needs_access | budget_4096 | answerer | $5.58 | - | $6.56 | $1.80 | $9.17 | $20.94 | - | $24.58 | $34.40 |  |
| haiku-4.5 | needs_access | budget_4096 | judge | $7.52 | $0.13 | $7.66 | $3.60 | $15.60 | $28.22 | $0.50 | $28.72 | $58.50 | judges Opus 5.5 answers (Anthropic) |
| haiku-5.5 | needs_access | off | answerer | $0.02 | - | $0.99 | $0.18 | $1.05 | $0.07 | - | $3.71 | $3.96 |  |
| haiku-5.5 | needs_access | off | judge | $0.03 | $0.13 | $0.17 | $0.36 | $0.21 | $0.12 | $0.50 | $0.63 | $0.77 | judges Opus 5.5 answers (Anthropic) |
| haiku-5.5 | needs_access | low | answerer | $0.07 | - | $1.04 | $0.18 | $1.34 | $0.27 | - | $3.92 | $5.04 |  |
| haiku-5.5 | needs_access | low | judge | $0.09 | $0.13 | $0.22 | $0.36 | $0.52 | $0.32 | $0.50 | $0.83 | $1.96 | judges Opus 5.5 answers (Anthropic) |
| haiku-5.5 | needs_access | medium | answerer | $0.20 | - | $1.17 | $0.18 | $1.70 | $0.74 | - | $4.39 | $6.39 |  |
| haiku-5.5 | needs_access | medium | judge | $0.21 | $0.13 | $0.35 | $0.36 | $0.88 | $0.80 | $0.50 | $1.30 | $3.31 | judges Opus 5.5 answers (Anthropic) |
| haiku-5.5 | needs_access | high | answerer | $0.56 | - | $1.53 | $0.18 | $2.42 | $2.09 | - | $5.74 | $9.09 |  |
| haiku-5.5 | needs_access | high | judge | $0.57 | $0.13 | $0.71 | $0.36 | $1.60 | $2.15 | $0.50 | $2.65 | $6.01 | judges Opus 5.5 answers (Anthropic) |
| gpt-5.6-luna | needs_access | none | answerer | $0.04 | $0.11 | $1.12 | $0.43 | $1.28 | $0.15 | $0.41 | $4.21 | $4.79 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | none | judge | $0.07 | $0.24 | $0.31 | $0.86 | $0.41 | $0.25 | $0.92 | $1.17 | $1.52 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | low | answerer | $0.17 | $0.11 | $1.25 | $0.43 | $1.97 | $0.64 | $0.41 | $4.69 | $7.38 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | low | judge | $0.20 | $0.24 | $0.44 | $0.86 | $1.17 | $0.74 | $0.92 | $1.65 | $4.37 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | medium | answerer | $0.47 | $0.11 | $1.55 | $0.43 | $2.83 | $1.77 | $0.41 | $5.83 | $10.62 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | medium | judge | $0.50 | $0.24 | $0.74 | $0.86 | $2.03 | $1.87 | $0.92 | $2.79 | $7.61 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | high | answerer | $1.34 | $0.11 | $2.42 | $0.43 | $4.56 | $5.01 | $0.41 | $9.07 | $17.10 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-5.6-luna | needs_access | high | judge | $1.36 | $0.24 | $1.61 | $0.86 | $3.76 | $5.11 | $0.92 | $6.03 | $14.09 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | none | answerer | $0.02 | $0.11 | $1.10 | $0.18 | $1.16 | $0.07 | $0.41 | $4.13 | $4.37 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | none | judge | $0.03 | $0.24 | $0.28 | $0.36 | $0.32 | $0.12 | $0.92 | $1.04 | $1.19 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | low | answerer | $0.07 | $0.11 | $1.15 | $0.18 | $1.45 | $0.27 | $0.41 | $4.33 | $5.45 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | low | judge | $0.09 | $0.24 | $0.33 | $0.36 | $0.63 | $0.32 | $0.92 | $1.24 | $2.37 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | medium | answerer | $0.20 | $0.11 | $1.28 | $0.18 | $1.81 | $0.74 | $0.41 | $4.80 | $6.80 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | medium | judge | $0.21 | $0.24 | $0.46 | $0.36 | $0.99 | $0.80 | $0.92 | $1.71 | $3.72 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | high | answerer | $0.56 | $0.11 | $1.64 | $0.18 | $2.53 | $2.09 | $0.41 | $6.15 | $9.50 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
| gpt-6-luna | needs_access | high | judge | $0.57 | $0.24 | $0.82 | $0.36 | $1.71 | $2.15 | $0.92 | $3.06 | $6.42 | SAME FAMILY AS FINAL JUDGE (Sol, OpenAI) |
