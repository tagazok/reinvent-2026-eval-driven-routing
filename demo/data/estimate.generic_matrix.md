## Generic-prompt matrix: dev cost estimate (ESTIMATE, $0)

ESTIMATE, no model called. Dev only (360 items). Token proxies and reasoning-token assumptions as in the module docstring.

Ledger $27.48 of $200.00; remaining $172.52.

| model | class | level | access | answers | Sol judge | Ministral | DeepSeek | typical (360) | reasoning slice only (80) | +1k reasoning | worst |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nova-micro | small | none | invocable | $0.01 | $0.95 | $0.024 | - | **$0.98** | $0.12 | $0.05 | $1.05 |
| gpt-5.6-luna | small | none | invocable | $0.04 | $0.95 | $0.024 | $0.11 | **$1.12** | $0.15 | $0.43 | $1.75 |
| gpt-5.6-luna | small | low | invocable | $0.17 | $0.95 | $0.024 | $0.11 | **$1.25** | $0.18 | $0.43 | $2.40 |
| gpt-5.6-luna | small | medium | invocable | $0.47 | $0.95 | $0.024 | $0.11 | **$1.55** | $0.24 | $0.43 | $3.70 |
| gpt-5.6-luna | small | high | invocable | $1.34 | $0.95 | $0.024 | $0.11 | **$2.42** | $0.44 | $0.43 | $6.29 |
| gpt-6-luna | small | none | invocable | $0.02 | $0.95 | $0.024 | $0.11 | **$1.10** | $0.14 | $0.18 | $1.36 |
| gpt-6-luna | small | low | invocable | $0.07 | $0.95 | $0.024 | $0.11 | **$1.15** | $0.16 | $0.18 | $1.63 |
| gpt-6-luna | small | medium | invocable | $0.20 | $0.95 | $0.024 | $0.11 | **$1.28** | $0.18 | $0.18 | $2.17 |
| gpt-6-luna | small | high | invocable | $0.56 | $0.95 | $0.024 | $0.11 | **$1.64** | $0.26 | $0.18 | $3.25 |
| haiku-4.5 | small | off | invocable | $0.18 | $0.95 | $0.024 | - | **$1.16** | $0.15 | $1.80 | $3.78 |
| haiku-4.5 | small | budget_1024 | invocable | $2.03 | $0.95 | $0.024 | - | **$3.00** | $0.56 | $1.80 | $5.62 |
| haiku-4.5 | small | budget_4096 | invocable | $5.58 | $0.95 | $0.024 | - | **$6.56** | $1.35 | $1.80 | $11.15 |
| sonnet-5.5 | medium | low | invocable | $1.66 | $1.08 | $0.035 | - | **$2.78** | $0.27 | $3.60 | $12.22 |
| sonnet-5.5 | medium | medium | invocable | $1.66 | $1.08 | $0.035 | - | **$2.78** | $0.27 | $3.60 | $23.02 |
| sonnet-5.5 | medium | high | invocable | $8.86 | $1.08 | $0.035 | - | **$9.98** | $1.87 | $3.60 | $44.62 |
| gpt-5.6-terra | medium | none | invocable | $1.94 | $1.08 | $0.035 | $0.13 | **$3.18** | $0.32 | $4.32 | $10.19 |
| gpt-5.6-terra | medium | low | invocable | $3.23 | $1.08 | $0.035 | $0.13 | **$4.48** | $0.61 | $4.32 | $14.51 |
| gpt-5.6-terra | medium | medium | invocable | $6.26 | $1.08 | $0.035 | $0.13 | **$7.50** | $1.28 | $4.32 | $27.47 |
| gpt-5.6-terra | medium | high | invocable | $14.90 | $1.08 | $0.035 | $0.13 | **$16.14** | $3.20 | $4.32 | $53.39 |
| opus-5.5 | large | low | invocable | $3.66 | $1.08 | $0.035 | - | **$4.77** | $0.45 | $7.92 | $25.54 |
| opus-5.5 | large | medium | invocable | $3.66 | $1.08 | $0.035 | - | **$4.77** | $0.45 | $7.92 | $49.30 |
| opus-5.5 | large | high | invocable | $19.50 | $1.08 | $0.035 | - | **$20.61** | $3.97 | $7.92 | $96.82 |
| gpt-5.6-sol | large | none | invocable | $3.33 | $1.08 | $0.035 | $0.13 | **$4.57** | $0.44 | $7.20 | $16.26 |
| gpt-5.6-sol | large | low | invocable | $5.49 | $1.08 | $0.035 | $0.13 | **$6.73** | $0.92 | $7.20 | $23.46 |
| gpt-5.6-sol | large | medium | invocable | $10.53 | $1.08 | $0.035 | $0.13 | **$11.77** | $2.04 | $7.20 | $45.06 |
| gpt-5.6-sol | large | high | invocable | $24.93 | $1.08 | $0.035 | $0.13 | **$26.17** | $5.24 | $7.20 | $88.26 |

Total (26 cells): typical **$149.46** (answers $120.26, Sol $26.47, Ministral $0.78, DeepSeek $1.95); worst $574.30. Invocable today (no new agreement): 26 cells, typical $149.46.
### Options vs the remaining $172.52 (PROPOSALS; typical only, worst cases exceed it)

- A. All 26 cells on the 80 dev reasoning items only: typical $25.25.
- B. Each model at its base level on all 360 dev items ($19.66) + every other level on the 80 reasoning items ($23.21) = typical $42.87; worst (scaled) $158.40. Part runnable without new agreements (Nova, Opus, Sol): $42.87.
- C. B without Opus high and Sol high: typical $33.66.

Every pass would stop at the $65 ledger cap (models.check_budget) whatever the estimate says.
