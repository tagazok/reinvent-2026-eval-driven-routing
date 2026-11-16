## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: final (Sol; OpenAI answers Sol AND DeepSeek). Latency source: clean.

Reference always-Opus 5.5 medium: quality 72.5%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:per_type@1.00 | 78.3% | +5.8 | +8.0 | $1.264 | -67 | -81 | -47 | ** QC | +6.1 | -68 | 100% |
| routed:per_type@0.98 | 77.8% | +5.3 | +7.3 | $1.196 | -69 | -80 | -49 | ** QC | +5.4 | -70 | 80% |
| routed:gpt-6-luna:none@1.00 | 77.2% | +4.7 | +6.5 | $2.245 | -41 | -59 | -26 |  | +5.4 | -42 | 60% |
| routed:gpt-6-luna:medium@1.00 | 77.2% | +4.7 | +6.5 | $2.250 | -41 | -54 | -26 |  | +6.1 | -42 | 60% |
| routed:per_type@0.96 | 76.9% | +4.4 | +6.1 | $0.944 | -75 | -77 | -47 | ** QC | +5.7 | -76 | 80% |
| routed:per_type@0.94 | 76.7% | +4.2 | +5.7 | $0.815 | -79 | -78 | -48 | ** QC | +2.7 | -78 | 80% |
| always:sonnet-5.5:high | 76.7% | +4.2 | +5.7 | $1.563 | -59 | -38 | -25 |  | +5.7 | -59 | 20% |
| routed:per_type@0.90 | 75.8% | +3.3 | +4.6 | $0.814 | -79 | -81 | -48 | ** QC | -1.9 | -82 | 100% |
| routed:per_type@0.92 | 75.8% | +3.3 | +4.6 | $0.814 | -79 | -81 | -48 | ** QC | +1.1 | -80 | 80% |
| always:sonnet-5.5:low | 75.6% | +3.1 | +4.2 | $1.310 | -66 | -54 | -40 |  | +4.2 | -66 | 0% |
| always:sonnet-5.5:medium | 75.0% | +2.5 | +3.4 | $1.322 | -65 | -57 | -34 |  | +3.4 | -65 | 0% |
| routed:per_type@0.88 | 74.7% | +2.2 | +3.1 | $0.711 | -81 | -81 | -49 | ** QC | -3.4 | -82 | 80% |
| always:opus-5.5:high | 73.1% | +0.6 | +0.8 | $4.085 | +7 | -5 | +4 |  | +0.8 | +7 | 0% |
| always:opus-5.5:low | 72.5% | +0.0 | +0.0 | $3.372 | -12 | -31 | -15 |  | +0.0 | -12 | 0% |
| always:opus-5.5:medium | 72.5% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| routed:per_type@0.86 | 71.1% | -1.4 | -1.9 | $0.637 | -83 | -81 | -29 | ** QC | -4.6 | -85 | 100% |
| routed:per_type@0.84 | 70.3% | -2.2 | -3.1 | $0.468 | -88 | -81 | -41 | ** QC | -6.9 | -90 | 80% |
| routed:per_type@0.82 | 69.7% | -2.8 | -3.8 | $0.351 | -91 | -81 | -77 | ** QC | -8.8 | -93 | 100% |
| routed:per_type@0.80 | 69.2% | -3.3 | -4.6 | $0.281 | -93 | -84 | -70 | ** QC | -9.6 | -97 | 100% |
| routed:gpt-5.6-luna:high@0.80 | 68.9% | -3.6 | -5.0 | $0.903 | -76 | -71 | -58 |  | -6.1 | -81 | 60% |
| routed:gpt-5.6-luna:none@0.88 | 68.6% | -3.9 | -5.4 | $1.453 | -62 | -81 | -37 |  | -6.5 | -63 | 60% |
| routed:nova-micro:none@0.80 | 68.3% | -4.2 | -5.7 | $1.510 | -60 | -86 | -26 | ** | -6.5 | -61 | 100% |
| routed:nova-micro:none@0.82 | 68.3% | -4.2 | -5.7 | $1.510 | -60 | -86 | -26 | ** | -5.4 | -59 | 100% |
| always:gpt-5.6-luna:high | 65.3% | -7.2 | -10.0 | $0.109 | -97 | -74 | -66 | ** QC | -10.0 | -97 | 100% |
| always:gpt-6-luna:none | 65.0% | -7.5 | -10.3 | $0.024 | -99 | -82 | -79 | ** QC | -10.3 | -99 | 100% |
| always:gpt-5.6-terra:high | 65.0% | -7.5 | -10.3 | $0.837 | -78 | -72 | -63 |  | -10.3 | -78 | 0% |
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
| always:nova-micro:none | 52.5% | -20.0 | -27.6 | $0.006 | -100 | -89 | -93 | ** QC | -27.6 | -100 | 100% |

Frozen curve (24 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:per_type@1.00: dQ pp +4.4 [+0.3, +8.3]; dCost % -68 [-72.3, -62.8]; dP50 % -81 [-87.0, -64.7]; dP95 % -42 [-59.8, -31.4]
- routed:per_type@0.98: dQ pp +3.9 [+0.0, +8.1]; dCost % -70 [-74.5, -66.3]; dP50 % -77 [-84.5, -59.1]; dP95 % -47 [-64.7, -32.7]
- routed:sonnet-5.5:low@0.98: dQ pp +4.7 [+1.9, +7.8]; dCost % -50 [-54.0, -46.6]; dP50 % -33 [-48.8, -12.4]; dP95 % -37 [-45.4, -24.6]
- routed:gpt-6-luna:none@1.00: dQ pp +3.9 [+0.3, +7.8]; dCost % -42 [-48.1, -36.4]; dP50 % -60 [-71.7, -37.1]; dP95 % -26 [-39.5, +0.0]
- routed:gpt-6-luna:medium@1.00: dQ pp +4.4 [+0.6, +8.3]; dCost % -42 [-48.4, -36.6]; dP50 % -57 [-67.1, -31.6]; dP95 % -26 [-39.5, +0.0]
- routed:per_type@0.96: dQ pp +4.2 [+0.0, +8.3]; dCost % -76 [-79.4, -72.7]; dP50 % -77 [-83.8, -62.1]; dP95 % -47 [-64.2, -28.8]
- routed:per_type@0.94: dQ pp +1.9 [-2.2, +6.4]; dCost % -78 [-81.2, -74.5]; dP50 % -79 [-86.0, -67.6]; dP95 % -47 [-66.4, -32.7]
- routed:per_type@0.90: dQ pp -1.4 [-6.1, +3.3]; dCost % -82 [-84.9, -79.7]; dP50 % -81 [-87.4, -69.5]; dP95 % -47 [-67.0, -32.5]
- routed:per_type@0.92: dQ pp +0.8 [-3.9, +5.3]; dCost % -80 [-82.7, -77.7]; dP50 % -81 [-87.4, -69.6]; dP95 % -47 [-64.0, -31.1]
- routed:per_type@0.88: dQ pp -2.5 [-7.2, +2.2]; dCost % -82 [-85.2, -78.1]; dP50 % -81 [-87.4, -69.1]; dP95 % -40 [-64.2, -17.0]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- routed:per_type@0.86: dQ pp -3.3 [-8.1, +1.7]; dCost % -85 [-87.8, -81.2]; dP50 % -81 [-87.7, -69.6]; dP95 % -47 [-67.8, -18.2]
- routed:per_type@0.84: dQ pp -5.0 [-10.0, -0.3]; dCost % -90 [-92.1, -86.9]; dP50 % -84 [-88.4, -71.1]; dP95 % -64 [-73.3, -33.3]
- routed:per_type@0.82: dQ pp -6.4 [-11.1, -1.7]; dCost % -93 [-95.4, -90.7]; dP50 % -85 [-88.8, -74.1]; dP95 % -76 [-83.8, -64.6]
- routed:per_type@0.80: dQ pp -6.9 [-11.9, -1.9]; dCost % -97 [-97.7, -95.2]; dP50 % -85 [-88.9, -75.8]; dP95 % -79 [-85.9, -68.1]
- routed:gpt-5.6-luna:high@0.80: dQ pp -4.4 [-8.9, +0.0]; dCost % -81 [-85.7, -76.5]; dP50 % -72 [-78.7, -57.1]; dP95 % -63 [-75.1, -42.9]
- routed:gpt-5.6-luna:none@0.88: dQ pp -4.7 [-8.9, -0.6]; dCost % -63 [-68.1, -56.8]; dP50 % -82 [-86.1, -71.5]; dP95 % -39 [-64.7, -5.8]
- routed:nova-micro:none@0.80: dQ pp -4.7 [-9.7, +0.3]; dCost % -61 [-66.6, -55.3]; dP50 % -86 [-89.9, -57.6]; dP95 % -26 [-45.1, +0.0]
- routed:nova-micro:none@0.82: dQ pp -3.9 [-8.9, +0.8]; dCost % -59 [-64.4, -52.7]; dP50 % -85 [-89.7, -54.3]; dP95 % -26 [-43.8, +0.0]
- always:gpt-5.6-luna:high: dQ pp -7.2 [-11.9, -2.5]; dCost % -97 [-97.3, -97.0]; dP50 % -74 [-80.0, -61.9]; dP95 % -66 [-78.9, -57.8]
- always:gpt-6-luna:none: dQ pp -7.5 [-12.5, -2.5]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]
- always:gpt-5.6-luna:low: dQ pp -9.2 [-14.2, -4.2]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- always:gpt-5.6-luna:none: dQ pp -12.8 [-17.8, -7.8]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- always:nova-micro:none: dQ pp -20.0 [-26.4, -13.9]; dCost % -100 [-99.9, -99.8]; dP50 % -89 [-91.8, -83.4]; dP95 % -93 [-94.4, -89.8]

Recommended (frozen with the curve): **routed:per_type@0.92** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick {'faq': ('sonnet-5.5:low+ministral-3-14b:none', 'always_small'), 'extraction': ('sonnet-5.5:high+ministral-3-14b:none', 'always_small'), 'reasoning': ('gpt-6-luna:none+ministral-3-14b:none', 'always_small'), 'out_of_scope': ('nova-micro:none+ministral-3-14b:none', 'always_small')}

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
