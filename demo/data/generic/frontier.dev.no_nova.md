## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: final (Sol; OpenAI answers Sol AND DeepSeek); candidate set WITHOUT nova-micro (Luca 2026-11-01 08:32), never frozen. Latency source: clean.

Reference always-Opus 5.5 medium: quality 72.5%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:per_type@1.00 | 78.3% | +5.8 | +8.0 | $1.268 | -67 | -71 | -47 | ** QC | +6.5 | -68 | 100% |
| routed:per_type@0.98 | 77.8% | +5.3 | +7.3 | $1.200 | -69 | -71 | -49 | ** QC | +5.4 | -70 | 80% |
| routed:per_type@0.96 | 76.9% | +4.4 | +6.1 | $0.949 | -75 | -69 | -47 | ** QC | +5.7 | -76 | 80% |
| routed:per_type@0.94 | 76.7% | +4.2 | +5.7 | $0.820 | -78 | -73 | -48 | ** QC | +2.7 | -78 | 80% |
| always:sonnet-5.5:high | 76.7% | +4.2 | +5.7 | $1.563 | -59 | -38 | -25 |  | +5.7 | -59 | 20% |
| routed:per_type@0.90 | 75.8% | +3.3 | +4.6 | $0.818 | -79 | -76 | -48 | ** QC | -1.9 | -82 | 100% |
| routed:per_type@0.92 | 75.8% | +3.3 | +4.6 | $0.818 | -79 | -76 | -48 | ** QC | +1.1 | -80 | 80% |
| routed:gpt-6-luna:none@0.94 | 75.8% | +3.3 | +4.6 | $1.910 | -50 | -77 | -26 | ** | +2.7 | -52 | 60% |
| always:sonnet-5.5:low | 75.6% | +3.1 | +4.2 | $1.310 | -66 | -54 | -40 |  | +4.2 | -66 | 0% |
| always:sonnet-5.5:medium | 75.0% | +2.5 | +3.4 | $1.322 | -65 | -57 | -34 |  | +3.4 | -65 | 0% |
| routed:per_type@0.88 | 74.7% | +2.2 | +3.1 | $0.716 | -81 | -77 | -49 | ** QC | -3.4 | -82 | 80% |
| routed:gpt-6-luna:none@0.92 | 74.4% | +1.9 | +2.7 | $1.788 | -53 | -78 | -30 | ** | +2.3 | -54 | 100% |
| routed:gpt-6-luna:none@0.90 | 73.9% | +1.4 | +1.9 | $1.588 | -58 | -79 | -30 | ** | +0.4 | -60 | 100% |
| routed:gpt-6-luna:none@0.88 | 73.6% | +1.1 | +1.5 | $1.504 | -61 | -79 | -37 | ** | -1.1 | -67 | 100% |
| always:opus-5.5:high | 73.1% | +0.6 | +0.8 | $4.085 | +7 | -5 | +4 |  | +0.8 | +7 | 0% |
| always:opus-5.5:low | 72.5% | +0.0 | +0.0 | $3.372 | -12 | -31 | -15 |  | +0.0 | -12 | 0% |
| always:opus-5.5:medium | 72.5% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| routed:gpt-6-luna:none@0.86 | 71.7% | -0.8 | -1.1 | $1.257 | -67 | -79 | -38 | ** | -1.5 | -68 | 80% |
| routed:per_type@0.86 | 71.1% | -1.4 | -1.9 | $0.642 | -83 | -75 | -29 | ** QC | -4.6 | -85 | 100% |
| routed:gpt-6-luna:none@0.84 | 71.1% | -1.4 | -1.9 | $1.038 | -73 | -79 | -38 | ** | -1.5 | -70 | 80% |
| routed:per_type@0.84 | 70.3% | -2.2 | -3.1 | $0.473 | -88 | -77 | -41 | ** QC | -6.9 | -90 | 60% |
| routed:gpt-6-luna:none@0.82 | 70.0% | -2.5 | -3.4 | $0.936 | -75 | -79 | -41 | ** | -3.8 | -76 | 100% |
| routed:per_type@0.82 | 69.7% | -2.8 | -3.8 | $0.355 | -91 | -78 | -77 | ** QC | -8.8 | -93 | 100% |
| routed:gpt-6-luna:none@0.80 | 69.7% | -2.8 | -3.8 | $0.814 | -79 | -79 | -41 | ** | -5.4 | -81 | 100% |
| routed:per_type@0.80 | 69.2% | -3.3 | -4.6 | $0.286 | -93 | -79 | -70 | ** QC | -9.6 | -96 | 100% |
| routed:gpt-5.6-luna:none@0.92 | 69.2% | -3.3 | -4.6 | $1.734 | -54 | -80 | -30 | ** | -5.0 | -55 | 60% |
| routed:gpt-5.6-luna:high@0.80 | 68.9% | -3.6 | -5.0 | $0.903 | -76 | -71 | -58 |  | -6.1 | -81 | 60% |
| routed:gpt-5.6-luna:none@0.90 | 68.9% | -3.6 | -5.0 | $1.524 | -60 | -81 | -37 | ** | -5.7 | -60 | 60% |
| routed:gpt-5.6-luna:none@0.88 | 68.6% | -3.9 | -5.4 | $1.453 | -62 | -81 | -37 | ** | -6.5 | -63 | 80% |
| routed:gpt-5.6-luna:none@0.86 | 68.3% | -4.2 | -5.7 | $1.422 | -63 | -82 | -39 | ** | -6.9 | -64 | 100% |
| routed:gpt-5.6-luna:low@0.84 | 68.1% | -4.4 | -6.1 | $0.975 | -74 | -79 | -41 |  | -7.7 | -77 | 60% |
| routed:gpt-5.6-luna:low@0.82 | 67.8% | -4.7 | -6.5 | $0.854 | -78 | -81 | -41 | ** | -8.0 | -78 | 80% |
| routed:gpt-5.6-luna:none@0.84 | 67.8% | -4.7 | -6.5 | $1.392 | -63 | -82 | -39 | ** | -8.0 | -66 | 100% |
| routed:gpt-5.6-luna:none@0.82 | 67.5% | -5.0 | -6.9 | $1.302 | -66 | -82 | -39 | ** | -9.6 | -69 | 100% |
| routed:gpt-5.6-luna:low@0.80 | 66.9% | -5.6 | -7.7 | $0.672 | -82 | -81 | -41 | ** | -9.6 | -84 | 100% |
| always:gpt-5.6-luna:high | 65.3% | -7.2 | -10.0 | $0.109 | -97 | -74 | -66 | ** QC | -10.0 | -97 | 100% |
| always:gpt-6-luna:none | 65.0% | -7.5 | -10.3 | $0.024 | -99 | -82 | -79 | ** QC | -10.3 | -99 | 100% |
| always:gpt-5.6-terra:high | 65.0% | -7.5 | -10.3 | $0.837 | -78 | -72 | -63 |  | -10.3 | -78 | 0% |
| routed:gpt-5.6-luna:none@0.80 | 65.0% | -7.5 | -10.3 | $0.993 | -74 | -83 | -41 | ** | -10.7 | -74 | 100% |
| always:gpt-6-luna:low | 64.2% | -8.3 | -11.5 | $0.029 | -99 | -78 | -73 |  | -11.5 | -99 | 0% |
| always:gpt-5.6-terra:none | 63.9% | -8.6 | -11.9 | $0.588 | -85 | -81 | -77 |  | -11.9 | -85 | 0% |
| always:gpt-5.6-terra:low | 63.9% | -8.6 | -11.9 | $0.726 | -81 | -74 | -67 |  | -11.9 | -81 | 0% |
| always:gpt-5.6-luna:low | 63.3% | -9.2 | -12.6 | $0.074 | -98 | -82 | -82 | ** | -12.6 | -98 | 100% |
| always:gpt-5.6-sol:none | 63.3% | -9.2 | -12.6 | $1.156 | -70 | -76 | -75 |  | -12.6 | -70 | 0% |
| always:haiku-4.5:off | 62.5% | -10.0 | -13.8 | $0.389 | -90 | -69 | -73 |  | -13.8 | -90 | 0% |
| always:gpt-5.6-terra:medium | 62.2% | -10.3 | -14.2 | $0.754 | -80 | -72 | -68 |  | -14.2 | -80 | 0% |
| always:gpt-6-luna:medium | 61.7% | -10.8 | -14.9 | $0.040 | -99 | -73 | -63 |  | -14.9 | -99 | 0% |
| always:haiku-4.5:budget_1024 | 61.7% | -10.8 | -14.9 | $0.768 | -80 | -40 | -30 |  | -14.9 | -80 | 0% |
| always:gpt-5.6-luna:medium | 61.4% | -11.1 | -15.3 | $0.087 | -98 | -77 | -75 |  | -15.3 | -98 | 0% |
| always:gpt-5.6-sol:medium | 61.1% | -11.4 | -15.7 | $1.522 | -60 | -67 | -62 |  | -15.7 | -60 | 0% |
| always:gpt-6-luna:high | 60.3% | -12.2 | -16.9 | $0.044 | -99 | -70 | -62 |  | -16.9 | -99 | 0% |
| always:gpt-5.6-sol:high | 60.3% | -12.2 | -16.9 | $1.625 | -57 | -66 | -47 |  | -16.9 | -57 | 0% |
| always:gpt-5.6-luna:none | 59.7% | -12.8 | -17.6 | $0.061 | -98 | -85 | -86 | ** | -17.6 | -98 | 100% |
| always:haiku-4.5:budget_4096 | 59.4% | -13.1 | -18.0 | $0.874 | -77 | -42 | -27 |  | -18.0 | -77 | 0% |
| always:gpt-5.6-sol:low | 58.9% | -13.6 | -18.8 | $1.400 | -63 | -69 | -68 |  | -18.8 | -63 | 0% |

Frozen curve (36 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:per_type@1.00: dQ pp +4.7 [+0.6, +8.9]; dCost % -68 [-72.1, -62.7]; dP50 % -71 [-80.8, -54.1]; dP95 % -42 [-59.8, -31.4]
- routed:per_type@0.98: dQ pp +3.9 [-0.3, +8.1]; dCost % -70 [-74.4, -66.2]; dP50 % -69 [-78.4, -52.5]; dP95 % -47 [-64.7, -32.7]
- routed:sonnet-5.5:low@0.98: dQ pp +4.7 [+1.9, +7.8]; dCost % -50 [-54.0, -46.6]; dP50 % -33 [-48.8, -12.4]; dP95 % -37 [-45.4, -24.6]
- routed:per_type@0.96: dQ pp +4.2 [+0.0, +8.6]; dCost % -76 [-79.3, -72.6]; dP50 % -70 [-79.0, -55.4]; dP95 % -47 [-64.2, -28.8]
- routed:per_type@0.94: dQ pp +1.9 [-2.5, +6.7]; dCost % -78 [-81.1, -74.4]; dP50 % -76 [-81.6, -61.5]; dP95 % -47 [-66.4, -32.7]
- routed:per_type@0.90: dQ pp -1.4 [-6.1, +3.6]; dCost % -82 [-84.7, -79.6]; dP50 % -77 [-82.0, -62.7]; dP95 % -47 [-67.0, -32.5]
- routed:per_type@0.92: dQ pp +0.8 [-3.9, +5.6]; dCost % -80 [-82.6, -77.6]; dP50 % -77 [-82.0, -60.8]; dP95 % -47 [-64.0, -31.1]
- routed:gpt-6-luna:none@0.94: dQ pp +1.9 [-1.9, +6.1]; dCost % -52 [-58.1, -46.2]; dP50 % -70 [-80.7, -53.5]; dP95 % -30 [-46.5, -5.3]
- routed:per_type@0.88: dQ pp -2.5 [-7.5, +2.5]; dCost % -82 [-85.1, -78.0]; dP50 % -77 [-82.2, -62.7]; dP95 % -40 [-64.2, -17.0]
- routed:gpt-6-luna:none@0.92: dQ pp +1.7 [-2.2, +5.8]; dCost % -54 [-60.0, -48.2]; dP50 % -78 [-83.4, -61.5]; dP95 % -30 [-49.8, -5.3]
- routed:gpt-6-luna:none@0.90: dQ pp +0.3 [-3.9, +4.4]; dCost % -60 [-66.0, -54.2]; dP50 % -79 [-83.6, -64.7]; dP95 % -37 [-54.7, -5.4]
- routed:gpt-6-luna:none@0.88: dQ pp -0.8 [-5.0, +3.6]; dCost % -67 [-73.2, -61.7]; dP50 % -79 [-84.0, -67.3]; dP95 % -37 [-57.3, -5.4]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- routed:gpt-6-luna:none@0.86: dQ pp -1.1 [-5.3, +3.3]; dCost % -68 [-74.0, -62.9]; dP50 % -79 [-84.0, -67.3]; dP95 % -37 [-57.3, -5.4]
- routed:per_type@0.86: dQ pp -3.3 [-8.1, +1.9]; dCost % -85 [-87.7, -81.1]; dP50 % -77 [-82.7, -63.8]; dP95 % -47 [-67.8, -18.2]
- routed:gpt-6-luna:none@0.84: dQ pp -1.1 [-5.3, +3.3]; dCost % -70 [-75.7, -64.5]; dP50 % -79 [-84.0, -67.3]; dP95 % -38 [-62.2, -5.4]
- routed:per_type@0.84: dQ pp -5.0 [-10.0, +0.0]; dCost % -90 [-92.0, -86.8]; dP50 % -78 [-82.8, -64.9]; dP95 % -64 [-73.3, -33.3]
- routed:gpt-6-luna:none@0.82: dQ pp -2.8 [-7.2, +1.9]; dCost % -76 [-81.5, -71.2]; dP50 % -79 [-84.1, -68.2]; dP95 % -41 [-76.8, -5.8]
- routed:per_type@0.82: dQ pp -6.4 [-11.4, -1.4]; dCost % -93 [-95.3, -90.6]; dP50 % -79 [-83.9, -67.9]; dP95 % -76 [-82.3, -64.6]
- routed:gpt-6-luna:none@0.80: dQ pp -3.9 [-8.6, +1.1]; dCost % -81 [-86.1, -76.4]; dP50 % -80 [-84.2, -69.4]; dP95 % -41 [-80.5, -5.8]
- routed:per_type@0.80: dQ pp -6.9 [-11.9, -1.9]; dCost % -96 [-97.6, -95.1]; dP50 % -80 [-84.1, -69.6]; dP95 % -79 [-84.0, -68.1]
- routed:gpt-5.6-luna:none@0.92: dQ pp -3.6 [-7.8, +0.6]; dCost % -55 [-61.2, -49.6]; dP50 % -81 [-85.5, -69.1]; dP95 % -30 [-53.1, -5.3]
- routed:gpt-5.6-luna:high@0.80: dQ pp -4.4 [-8.9, +0.0]; dCost % -81 [-85.7, -76.5]; dP50 % -72 [-78.7, -57.1]; dP95 % -63 [-75.1, -42.9]
- routed:gpt-5.6-luna:none@0.90: dQ pp -4.2 [-8.3, +0.0]; dCost % -60 [-65.4, -54.0]; dP50 % -81 [-85.7, -70.2]; dP95 % -39 [-57.9, -5.8]
- routed:gpt-5.6-luna:none@0.88: dQ pp -4.7 [-8.9, -0.6]; dCost % -63 [-68.1, -56.8]; dP50 % -82 [-86.1, -71.5]; dP95 % -39 [-64.7, -5.8]
- routed:gpt-5.6-luna:none@0.86: dQ pp -5.0 [-9.2, -0.8]; dCost % -64 [-69.7, -58.9]; dP50 % -82 [-86.1, -71.5]; dP95 % -39 [-64.7, -5.8]
- routed:gpt-5.6-luna:low@0.84: dQ pp -5.6 [-10.0, -0.8]; dCost % -77 [-81.7, -71.8]; dP50 % -80 [-84.9, -69.0]; dP95 % -41 [-81.6, -5.8]
- routed:gpt-5.6-luna:low@0.82: dQ pp -5.8 [-10.6, -1.1]; dCost % -78 [-83.1, -73.7]; dP50 % -80 [-84.9, -69.0]; dP95 % -41 [-81.6, -5.8]
- routed:gpt-5.6-luna:none@0.84: dQ pp -5.8 [-10.3, -1.4]; dCost % -66 [-71.4, -60.4]; dP50 % -82 [-86.4, -73.4]; dP95 % -39 [-65.6, -5.8]
- routed:gpt-5.6-luna:none@0.82: dQ pp -6.9 [-11.7, -2.5]; dCost % -69 [-74.8, -64.1]; dP50 % -83 [-86.8, -74.4]; dP95 % -41 [-73.4, -20.6]
- routed:gpt-5.6-luna:low@0.80: dQ pp -6.9 [-11.7, -1.9]; dCost % -84 [-87.7, -79.3]; dP50 % -81 [-85.4, -70.8]; dP95 % -41 [-82.3, -5.8]
- always:gpt-5.6-luna:high: dQ pp -7.2 [-11.9, -2.5]; dCost % -97 [-97.3, -97.0]; dP50 % -74 [-80.0, -61.9]; dP95 % -66 [-78.9, -57.8]
- always:gpt-6-luna:none: dQ pp -7.5 [-12.5, -2.5]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]
- routed:gpt-5.6-luna:none@0.80: dQ pp -7.8 [-12.5, -3.1]; dCost % -74 [-78.8, -68.2]; dP50 % -83 [-87.0, -74.5]; dP95 % -41 [-83.6, -20.6]
- always:gpt-5.6-luna:low: dQ pp -9.2 [-14.2, -4.2]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- always:gpt-5.6-luna:none: dQ pp -12.8 [-17.8, -7.8]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]

Recommended (frozen with the curve): **routed:per_type@0.92** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick {'faq': ('sonnet-5.5:low+ministral-3-14b:none', 'always_small'), 'extraction': ('sonnet-5.5:high+ministral-3-14b:none', 'always_small'), 'reasoning': ('gpt-6-luna:none+ministral-3-14b:none', 'always_small'), 'out_of_scope': ('gpt-6-luna:none+ministral-3-14b:none', 'always_small')}

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
