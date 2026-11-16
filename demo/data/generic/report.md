## Generic-prompt matrix on dev (360 items per cell)

Quality = final verdict (Sol; for OpenAI-family answers Sol AND DeepSeek). Cost = answer tokens only, per 360 requests. Latency = wall clock of the answer call (client side, us-east-1 runtime endpoint, 6 workers per cell; includes SDK retries); source: clean latency-only pass (one cell at a time, 10 warm-up calls discarded, 80 measured dev items per cell); p50 / p95 only, never the mean.

| cell | quality | Sol only | DeepSeek | answers $/360 | median out tok | p50 s | p95 s | faq | extr | reas | oos | max_tokens stops |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sonnet-5.5:high | **76.7%** | 76.7% | - | $1.563 | 364 | 2.6 | 7.0 | 82% | 79% | 99% | 44% | 0 |
| sonnet-5.5:low | **75.6%** | 75.6% | - | $1.310 | 264 | 2.0 | 5.6 | 82% | 74% | 99% | 45% | 0 |
| sonnet-5.5:medium | **75.0%** | 75.0% | - | $1.322 | 278 | 1.8 | 6.2 | 81% | 74% | 99% | 44% | 0 |
| opus-5.5:high | **73.1%** | 73.1% | - | $4.085 | 453 | 4.0 | 9.7 | 78% | 81% | 100% | 31% | 0 |
| opus-5.5:low | **72.5%** | 72.5% | - | $3.372 | 370 | 2.9 | 7.9 | 78% | 81% | 100% | 29% | 0 |
| opus-5.5:medium | **72.5%** | 72.5% | - | $3.811 | 404 | 4.2 | 9.3 | 78% | 82% | 100% | 28% | 0 |
| gpt-5.6-luna:high | **65.3%** | 76.1% | 74.2% | $0.109 | 151 | 1.1 | 3.1 | 61% | 55% | 100% | 48% | 0 |
| gpt-6-luna:none | **65.0%** | 74.4% | 73.3% | $0.024 | 54 | 0.8 | 2.0 | 52% | 59% | 95% | 60% | 0 |
| gpt-5.6-terra:high | **65.0%** | 75.8% | 74.7% | $0.837 | 112 | 1.2 | 3.4 | 57% | 60% | 100% | 46% | 0 |
| gpt-6-luna:low | **64.2%** | 75.8% | 70.3% | $0.029 | 78 | 0.9 | 2.6 | 44% | 65% | 99% | 59% | 0 |
| gpt-5.6-terra:none | **63.9%** | 73.9% | 71.9% | $0.588 | 65 | 0.8 | 2.2 | 62% | 52% | 98% | 45% | 0 |
| gpt-5.6-terra:low | **63.9%** | 75.3% | 71.1% | $0.726 | 94 | 1.1 | 3.0 | 57% | 55% | 100% | 46% | 0 |
| gpt-5.6-luna:low | **63.3%** | 73.9% | 70.6% | $0.074 | 100 | 0.7 | 1.7 | 55% | 61% | 95% | 46% | 0 |
| gpt-5.6-sol:none | **63.3%** | 72.2% | 73.3% | $1.156 | 65 | 1.0 | 2.4 | 57% | 57% | 99% | 44% | 0 |
| haiku-4.5:off | **62.5%** | 62.5% | - | $0.389 | 133 | 1.3 | 2.5 | 52% | 65% | 96% | 41% | 1 |
| gpt-5.6-terra:medium | **62.2%** | 73.3% | 71.4% | $0.754 | 101 | 1.2 | 3.0 | 55% | 55% | 99% | 44% | 0 |
| gpt-6-luna:medium | **61.7%** | 72.5% | 70.0% | $0.040 | 123 | 1.1 | 3.4 | 42% | 55% | 99% | 61% | 0 |
| haiku-4.5:budget_1024 | **61.7%** | 61.7% | - | $0.768 | 326 | 2.5 | 6.5 | 47% | 69% | 100% | 39% | 0 |
| gpt-5.6-luna:medium | **61.4%** | 72.5% | 70.8% | $0.087 | 116 | 1.0 | 2.3 | 50% | 55% | 100% | 46% | 0 |
| gpt-5.6-sol:medium | **61.1%** | 69.7% | 72.5% | $1.522 | 117 | 1.4 | 3.5 | 53% | 55% | 100% | 40% | 0 |
| gpt-6-luna:high | **60.3%** | 70.6% | 68.6% | $0.044 | 141 | 1.3 | 3.5 | 41% | 61% | 98% | 51% | 0 |
| gpt-5.6-sol:high | **60.3%** | 70.8% | 73.1% | $1.625 | 126 | 1.4 | 4.9 | 48% | 55% | 100% | 44% | 0 |
| gpt-5.6-luna:none | **59.7%** | 73.1% | 69.4% | $0.061 | 70 | 0.6 | 1.3 | 54% | 52% | 96% | 39% | 0 |
| haiku-4.5:budget_4096 | **59.4%** | 59.4% | - | $0.874 | 338 | 2.5 | 6.8 | 50% | 60% | 98% | 35% | 0 |
| gpt-5.6-sol:low | **58.9%** | 71.1% | 69.7% | $1.400 | 108 | 1.3 | 3.0 | 50% | 52% | 100% | 38% | 0 |
| nova-micro:none | **52.5%** | 52.5% | - | $0.006 | 26 | 0.4 | 0.7 | 48% | 55% | 46% | 62% | 0 |

Ministral 3 14B gate, pooled over all cells (min of agreement vs Sol and vs DeepSeek):

- extraction: vs Sol 70.9% (n=2080), vs DeepSeek 64.6% (n=1280) -> closed
- faq: vs Sol 74.1% (n=2002), vs DeepSeek 69.2% (n=1232) -> closed
- out_of_scope: vs Sol 54.8% (n=3120), vs DeepSeek 67.4% (n=1920) -> closed
- reasoning: vs Sol 79.8% (n=2158), vs DeepSeek 76.9% (n=1328) -> closed

Frontier vs always-Opus: frontier.dev.md (the selection output). select_policy.generic.*.md = the older margin-based joint CV, kept for reference only (no margin is used to pick).
