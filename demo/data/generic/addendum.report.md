# Addendum cells (2026-11-29)

Same generic prompt, same 360 dev items, same Sol judging as the 26-cell matrix; Quality = Sol only for Anthropic cells. Cost = answer tokens per 360 requests. Latency p50 from the clean latency-only pass when available (else the matrix run, first 10 calls excluded).

| Cell | Quality | Sol only | $ / 360 | p50 s | p95 s | latency source | faq | extr. | reas. | oos | max_tokens stops | answers with thinking |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-5.5:off | 71.9% | 71.9% | $0.053 | 1.3 | 3.3 | clean | 70% | 69% | 98% | 52% | 0 | 0 |
| haiku-5.5:low | 73.3% | 73.3% | $0.073 | 1.8 | 4.0 | clean | 71% | 80% | 98% | 46% | 0 | 111 |
| haiku-5.5:medium | 72.5% | 72.5% | $0.087 | 1.9 | 5.7 | clean | 72% | 78% | 99% | 41% | 0 | 269 |
| haiku-5.5:high | 71.9% | 71.9% | $0.104 | 2.4 | 5.9 | clean | 72% | 75% | 99% | 42% | 0 | 346 |

## Sol and Opus 5.5 as judges

Same judge prompt (models.judge) for both; Opus 5.5 setup of opus_judge.py (us. profile, maxTokens 1200). Scores over answers with a parseable Opus verdict. Agreement = share of answers where Sol and Opus give the same verdict; kappa = Cohen's kappa. Judge cost = ledger cost of that judge's verdicts for the cell.

| Cell | n | Sol | Opus | Sol AND Opus | agreement | kappa | Sol judge $ | Opus judge $ |
|---|---|---|---|---|---|---|---|---|
| haiku-5.5:off | 360 | 71.9% | 65.0% | 60.6% | 84.2% | 0.64 | $0.960 | $2.702 |
| haiku-5.5:low | 360 | 73.3% | 66.9% | 64.4% | 88.6% | 0.73 | $1.006 | $2.732 |
| haiku-5.5:medium | 360 | 72.5% | 66.4% | 63.9% | 88.9% | 0.74 | $1.007 | $2.748 |
| haiku-5.5:high | 360 | 71.9% | 66.7% | 62.5% | 86.4% | 0.68 | $1.020 | $2.802 |
| gpt-5.6-luna:none (existing) | 360 | 73.1% | 64.4% | 61.7% | 85.8% | 0.67 | $0.862 | $2.537 |
| gpt-5.6-luna:low (existing) | 360 | 73.9% | 64.2% | 61.9% | 85.8% | 0.67 | $0.845 | $2.544 |
| gpt-5.6-luna:medium (existing) | 360 | 72.5% | 61.7% | 60.0% | 85.8% | 0.68 | $0.910 | $2.555 |
| gpt-5.6-luna:high (existing) | 360 | 76.1% | 63.9% | 61.9% | 83.9% | 0.62 | $0.894 | $2.556 |
| gpt-6-luna:none (existing) | 360 | 74.4% | 61.7% | 59.2% | 82.2% | 0.60 | $0.832 | $2.492 |
| gpt-6-luna:low (existing) | 360 | 75.8% | 62.8% | 60.3% | 81.9% | 0.58 | $0.830 | $2.478 |
| gpt-6-luna:medium (existing) | 360 | 72.5% | 59.7% | 57.2% | 82.2% | 0.61 | $0.866 | $2.516 |
| gpt-6-luna:high (existing) | 360 | 70.6% | 60.0% | 57.5% | 84.4% | 0.66 | $0.866 | $2.459 |
| haiku-4.5:off (existing) | 360 | 62.5% | 56.4% | 53.3% | 87.8% | 0.75 | $1.048 | $2.741 |
| haiku-4.5:budget_1024 (existing) | 360 | 61.7% | 56.9% | 54.4% | 90.3% | 0.80 | $1.036 | $2.722 |
| haiku-4.5:budget_4096 (existing) | 360 | 59.4% | 56.9% | 52.2% | 88.1% | 0.75 | $1.046 | $2.731 |

New ledger spend for the addendum: $15.51 of a $20.00 cap (ledger start $299.16).
