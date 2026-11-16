## Nova Micro removed from routing: fixed configs x verdict rules (dev, n = 360, $0)

Luca 2026-11-01 08:32 Rome: Nova Micro removed from routing; OOS -> GPT-6 Luna none; Luna as low-cost small model, Sonnet evaluated in the mix.
Routed type counts (real classifier): {'faq': 77, 'extraction': 80, 'reasoning': 83, 'out_of_scope': 120}. Latency source: clean.

| config | rule | quality [95% CI] | dQ pp vs Opus [95% CI] | $ / 360 | dCost % | p50 s | p95 s |
|---|---|---|---|---|---|---|---|
| old_per_type_0.92_nova | sol | 75.8% [71.4%, 80.0%] | +3.3 [-0.8, +7.8] | $0.814 | -79 | 0.79 | 4.85 |
| old_per_type_0.92_nova | opus | 66.7% [61.7%, 71.7%] | -5.6 [-9.4, -1.4] | $0.814 | -79 | 0.79 | 4.85 |
| old_per_type_0.92_nova | sol_and_opus | 63.9% [58.9%, 68.9%] | -4.7 [-8.9, -0.6] | $0.814 | -79 | 0.79 | 4.85 |
| old_per_type_0.92_nova | sol_or_opus | 78.6% [74.4%, 82.5%] | +2.5 [-1.7, +6.7] | $0.814 | -79 | 0.79 | 4.85 |
| a_per_type_luna_oos | sol | 78.6% [74.4%, 82.8%] | +6.1 [+1.7, +10.6] | $0.818 | -79 | 1.03 | 4.85 |
| a_per_type_luna_oos | opus | 68.1% [63.3%, 72.8%] | -4.2 [-7.5, -0.8] | $0.818 | -79 | 1.03 | 4.85 |
| a_per_type_luna_oos | sol_and_opus | 64.2% [59.4%, 69.2%] | -4.4 [-7.8, -1.1] | $0.818 | -79 | 1.03 | 4.85 |
| a_per_type_luna_oos | sol_or_opus | 82.5% [78.6%, 86.4%] | +6.4 [+2.2, +10.6] | $0.818 | -79 | 1.03 | 4.85 |
| b_luna_ext_sonnet | sol | 74.4% [70.3%, 78.9%] | +1.9 [-2.8, +6.7] | $0.474 | -88 | 0.87 | 2.65 |
| b_luna_ext_sonnet | opus | 62.8% [58.1%, 67.5%] | -9.4 [-13.3, -5.8] | $0.474 | -88 | 0.87 | 2.65 |
| b_luna_ext_sonnet | sol_and_opus | 59.2% [54.2%, 64.2%] | -9.4 [-13.3, -5.6] | $0.474 | -88 | 0.87 | 2.65 |
| b_luna_ext_sonnet | sol_or_opus | 78.1% [73.9%, 82.2%] | +1.9 [-2.8, +6.7] | $0.474 | -88 | 0.87 | 2.65 |
| c_luna_faq_ext_sonnet | sol | 77.8% [73.6%, 81.9%] | +5.3 [+0.8, +9.7] | $0.820 | -78 | 1.03 | 5.21 |
| c_luna_faq_ext_sonnet | opus | 68.3% [63.9%, 73.1%] | -3.9 [-6.9, -0.8] | $0.820 | -78 | 1.03 | 5.21 |
| c_luna_faq_ext_sonnet | sol_and_opus | 64.2% [59.4%, 68.9%] | -4.4 [-7.8, -1.1] | $0.820 | -78 | 1.03 | 5.21 |
| c_luna_faq_ext_sonnet | sol_or_opus | 81.9% [78.1%, 85.8%] | +5.8 [+1.7, +10.3] | $0.820 | -78 | 1.03 | 5.21 |
| d_always_luna6_none | sol | 74.4% [70.3%, 78.9%] | +1.9 [-2.8, +6.7] | $0.024 | -99 | 0.77 | 1.95 |
| d_always_luna6_none | opus | 61.7% [56.7%, 66.4%] | -10.6 [-14.4, -6.7] | $0.024 | -99 | 0.77 | 1.95 |
| d_always_luna6_none | sol_and_opus | 59.2% [54.2%, 64.2%] | -9.4 [-13.3, -5.6] | $0.024 | -99 | 0.77 | 1.95 |
| d_always_luna6_none | sol_or_opus | 76.9% [72.8%, 81.1%] | +0.8 [-3.9, +5.6] | $0.024 | -99 | 0.77 | 1.95 |
| e_always_sonnet_best | sol | 75.0% [70.8%, 79.4%] | +2.5 [-1.1, +6.1] | $1.322 | -65 | 1.80 | 6.17 |
| e_always_sonnet_best | opus | 71.1% [66.7%, 75.6%] | -1.1 [-3.3, +1.1] | $1.322 | -65 | 1.80 | 6.17 |
| e_always_sonnet_best | sol_and_opus | 67.8% [63.3%, 72.5%] | -0.8 [-3.6, +1.7] | $1.322 | -65 | 1.80 | 6.17 |
| e_always_sonnet_best | sol_or_opus | 78.3% [74.4%, 82.5%] | +2.2 [-1.1, +5.3] | $1.322 | -65 | 1.80 | 6.17 |
| always_opus_medium | sol | 72.5% [67.5%, 76.9%] | +0.0 [+0.0, +0.0] | $3.811 | +0 | 4.21 | 9.29 |
| always_opus_medium | opus | 72.2% [67.5%, 76.7%] | +0.0 [+0.0, +0.0] | $3.811 | +0 | 4.21 | 9.29 |
| always_opus_medium | sol_and_opus | 68.6% [63.9%, 73.1%] | +0.0 [+0.0, +0.0] | $3.811 | +0 | 4.21 | 9.29 |
| always_opus_medium | sol_or_opus | 76.1% [71.7%, 80.3%] | +0.0 [+0.0, +0.0] | $3.811 | +0 | 4.21 | 9.29 |
| f_cheap_opus | sol | 76.9% [72.8%, 81.1%] | +4.4 [+1.1, +7.8] | $0.848 | -78 | 2.30 | 5.31 |
| f_cheap_opus | opus | 70.8% [66.4%, 75.3%] | -1.4 [-3.9, +1.1] | $0.848 | -78 | 2.30 | 5.31 |
| f_cheap_opus | sol_and_opus | 68.1% [63.3%, 72.8%] | -0.6 [-3.3, +2.2] | $0.848 | -78 | 2.30 | 5.31 |
| f_cheap_opus | sol_or_opus | 79.7% [75.8%, 83.6%] | +3.6 [+0.3, +6.9] | $0.848 | -78 | 2.30 | 5.31 |
| f_best_opus | sol | 76.4% [71.9%, 80.8%] | +3.9 [+0.3, +7.5] | $0.857 | -78 | 2.47 | 5.39 |
| f_best_opus | opus | 71.9% [67.5%, 76.4%] | -0.3 [-2.5, +2.2] | $0.857 | -78 | 2.47 | 5.39 |
| f_best_opus | sol_and_opus | 68.9% [63.9%, 73.6%] | +0.3 [-2.2, +2.8] | $0.857 | -78 | 2.47 | 5.39 |
| f_best_opus | sol_or_opus | 79.4% [75.6%, 83.3%] | +3.3 [+0.0, +6.7] | $0.857 | -78 | 2.47 | 5.39 |
| f_cheap_sol_and_opus | sol | 76.9% [72.8%, 81.1%] | +4.4 [+1.1, +8.1] | $0.844 | -78 | 1.88 | 5.31 |
| f_cheap_sol_and_opus | opus | 70.3% [65.8%, 74.7%] | -1.9 [-4.7, +0.8] | $0.844 | -78 | 1.88 | 5.31 |
| f_cheap_sol_and_opus | sol_and_opus | 68.3% [63.6%, 72.8%] | -0.3 [-3.1, +2.5] | $0.844 | -78 | 1.88 | 5.31 |
| f_cheap_sol_and_opus | sol_or_opus | 78.9% [75.0%, 83.1%] | +2.8 [-0.6, +6.1] | $0.844 | -78 | 1.88 | 5.31 |
| f_best_sol_and_opus | sol | 77.2% [73.1%, 81.7%] | +4.7 [+1.1, +8.3] | $0.851 | -78 | 1.86 | 5.06 |
| f_best_sol_and_opus | opus | 71.1% [66.7%, 75.6%] | -1.1 [-3.6, +1.4] | $0.851 | -78 | 1.86 | 5.06 |
| f_best_sol_and_opus | sol_and_opus | 69.2% [64.7%, 73.6%] | +0.6 [-2.2, +3.3] | $0.851 | -78 | 1.86 | 5.06 |
| f_best_sol_and_opus | sol_or_opus | 79.2% [75.0%, 83.3%] | +3.1 [-0.3, +6.7] | $0.851 | -78 | 1.86 | 5.06 |

Mappings:

- old_per_type_0.92_nova: {'faq': 'sonnet-5.5:low', 'extraction': 'sonnet-5.5:high', 'reasoning': 'gpt-6-luna:none', 'out_of_scope': 'nova-micro:none'}
- a_per_type_luna_oos: {'faq': 'sonnet-5.5:low', 'extraction': 'sonnet-5.5:high', 'reasoning': 'gpt-6-luna:none', 'out_of_scope': 'gpt-6-luna:none'}
- b_luna_ext_sonnet: {'faq': 'gpt-6-luna:none', 'extraction': 'sonnet-5.5:high', 'reasoning': 'gpt-6-luna:none', 'out_of_scope': 'gpt-6-luna:none'}
- c_luna_faq_ext_sonnet: {'faq': 'sonnet-5.5:medium', 'extraction': 'sonnet-5.5:high', 'reasoning': 'gpt-6-luna:none', 'out_of_scope': 'gpt-6-luna:none'}
- d_always_luna6_none: {'faq': 'gpt-6-luna:none', 'extraction': 'gpt-6-luna:none', 'reasoning': 'gpt-6-luna:none', 'out_of_scope': 'gpt-6-luna:none'}
- e_always_sonnet_best: {'faq': 'sonnet-5.5:medium', 'extraction': 'sonnet-5.5:medium', 'reasoning': 'sonnet-5.5:medium', 'out_of_scope': 'sonnet-5.5:medium'}
- always_opus_medium: {'faq': 'opus-5.5:medium', 'extraction': 'opus-5.5:medium', 'reasoning': 'opus-5.5:medium', 'out_of_scope': 'opus-5.5:medium'}
- f_cheap_opus: {'faq': 'sonnet-5.5:low', 'extraction': 'gpt-6-luna:medium', 'reasoning': 'gpt-6-luna:low', 'out_of_scope': 'sonnet-5.5:low'}
- f_best_opus: {'faq': 'sonnet-5.5:medium', 'extraction': 'gpt-6-luna:medium', 'reasoning': 'gpt-6-luna:low', 'out_of_scope': 'sonnet-5.5:medium'}
- f_cheap_sol_and_opus: {'faq': 'sonnet-5.5:low', 'extraction': 'gpt-6-luna:low', 'reasoning': 'gpt-6-luna:low', 'out_of_scope': 'sonnet-5.5:low'}
- f_best_sol_and_opus: {'faq': 'sonnet-5.5:low', 'extraction': 'gpt-6-luna:low', 'reasoning': 'gpt-6-luna:low', 'out_of_scope': 'sonnet-5.5:medium'}

Nested CV of the f mixes (selected on training folds under the named rule; mean over 5 repeats, min..max dQ pp):

- f_cheap_opus: sol OOF 75.5% dQ +3.0 pp [+1.9..+4.4] dCost -75%; opus OOF 69.3% dQ -2.9 pp [-3.3..-2.5] dCost -75%; sol_and_opus OOF 66.9% dQ -1.7 pp [-2.5..-1.1] dCost -75%; sol_or_opus OOF 77.9% dQ +1.8 pp [+0.8..+3.1] dCost -75%
- f_best_opus: sol OOF 75.7% dQ +3.2 pp [+2.5..+3.9] dCost -74%; opus OOF 70.1% dQ -2.2 pp [-2.8..-1.7] dCost -74%; sol_and_opus OOF 67.5% dQ -1.1 pp [-1.9..-0.6] dCost -74%; sol_or_opus OOF 78.2% dQ +2.1 pp [+1.7..+2.5] dCost -74%
- f_cheap_sol_and_opus: sol OOF 75.4% dQ +2.9 pp [+2.2..+3.9] dCost -76%; opus OOF 69.2% dQ -3.1 pp [-3.6..-2.8] dCost -76%; sol_and_opus OOF 66.7% dQ -1.9 pp [-2.8..-1.4] dCost -76%; sol_or_opus OOF 77.9% dQ +1.8 pp [+0.8..+2.5] dCost -76%
- f_best_sol_and_opus: sol OOF 74.7% dQ +2.2 pp [+1.4..+3.1] dCost -76%; opus OOF 69.7% dQ -2.5 pp [-3.3..-2.2] dCost -76%; sol_and_opus OOF 66.7% dQ -1.9 pp [-2.8..-1.1] dCost -76%; sol_or_opus OOF 77.8% dQ +1.7 pp [+0.8..+1.9] dCost -76%

Cheapest config matching always-Opus (in-sample point estimate) per rule: sol: d_always_luna6_none; opus: None; sol_and_opus: f_best_sol_and_opus; sol_or_opus: d_always_luna6_none; final: old_per_type_0.92_nova

- DEV only, in-sample unless 'nested_cv'. Held-out not opened. $0 (cached answers and verdicts).
- Sonnet 'best level' in c/e chosen in-sample under the Opus-only rule.
- f_* mixes are selected in-sample; nested CV gives the out-of-fold view.
- 'final' = frozen basis (Sol; OpenAI answers Sol AND DeepSeek).
