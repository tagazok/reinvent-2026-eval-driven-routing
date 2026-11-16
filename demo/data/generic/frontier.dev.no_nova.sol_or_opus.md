## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: Sol OR Opus passes (SENSITIVITY, not frozen); candidate set WITHOUT nova-micro (Luca 2026-11-01 08:32), never frozen. Latency source: clean.

Reference always-Opus 5.5 medium: quality 76.1%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:per_type@1.00 | 85.3% | +9.2 | +12.0 | $1.200 | -69 | -71 | -49 | ** QC | +10.6 | -72 | 80% |
| routed:per_type@0.98 | 84.2% | +8.1 | +10.6 | $0.728 | -81 | -77 | -48 | ** QC | +7.7 | -84 | 100% |
| routed:per_type@0.96 | 83.9% | +7.8 | +10.2 | $0.661 | -83 | -78 | -49 | ** QC | +6.6 | -87 | 100% |
| routed:per_type@0.94 | 82.8% | +6.7 | +8.8 | $0.373 | -90 | -79 | -48 | ** QC | +4.7 | -95 | 100% |
| routed:per_type@0.92 | 80.8% | +4.7 | +6.2 | $0.153 | -96 | -79 | -70 | ** QC | +2.9 | -96 | 20% |
| routed:per_type@0.90 | 79.7% | +3.6 | +4.7 | $0.125 | -97 | -80 | -77 | ** QC | +1.5 | -97 | 20% |
| always:sonnet-5.5:high | 79.4% | +3.3 | +4.4 | $1.563 | -59 | -38 | -25 |  | +4.4 | -59 | 0% |
| routed:gpt-5.6-luna:none@0.96 | 79.4% | +3.3 | +4.4 | $1.607 | -58 | -81 | -30 | ** | +2.6 | -63 | 0% |
| routed:gpt-6-luna:none@0.88 | 79.2% | +3.1 | +4.0 | $0.614 | -84 | -80 | -40 | ** | +4.0 | -83 | 20% |
| routed:per_type@0.88 | 78.9% | +2.8 | +3.6 | $0.032 | -99 | -82 | -79 | ** QC | +1.8 | -98 | 20% |
| always:sonnet-5.5:low | 78.6% | +2.5 | +3.3 | $1.310 | -66 | -54 | -40 |  | +3.3 | -66 | 0% |
| always:gpt-6-luna:low | 78.3% | +2.2 | +2.9 | $0.029 | -99 | -78 | -73 | ** QC | +2.9 | -99 | 100% |
| routed:gpt-6-luna:low@0.80 | 78.3% | +2.2 | +2.9 | $0.029 | -99 | -78 | -73 | ** QC | +2.9 | -98 | 0% |
| routed:per_type@0.82 | 78.3% | +2.2 | +2.9 | $0.031 | -99 | -82 | -79 | ** | +2.6 | -99 | 100% |
| routed:per_type@0.84 | 78.3% | +2.2 | +2.9 | $0.031 | -99 | -82 | -79 | ** | +2.9 | -99 | 80% |
| routed:per_type@0.86 | 78.3% | +2.2 | +2.9 | $0.031 | -99 | -82 | -79 | ** | +3.3 | -99 | 80% |
| routed:gpt-6-luna:none@0.86 | 78.3% | +2.2 | +2.9 | $0.389 | -90 | -82 | -67 |  | +3.6 | -88 | 60% |
| always:gpt-5.6-terra:low | 78.3% | +2.2 | +2.9 | $0.726 | -81 | -74 | -67 |  | +2.9 | -81 | 0% |
| always:sonnet-5.5:medium | 78.3% | +2.2 | +2.9 | $1.322 | -65 | -57 | -34 |  | +2.9 | -65 | 0% |
| always:gpt-5.6-luna:high | 78.1% | +1.9 | +2.6 | $0.109 | -97 | -74 | -66 |  | +2.6 | -97 | 0% |
| always:gpt-5.6-terra:high | 78.1% | +1.9 | +2.6 | $0.837 | -78 | -72 | -63 |  | +2.6 | -78 | 0% |
| routed:gpt-5.6-luna:none@0.94 | 78.1% | +1.9 | +2.6 | $1.210 | -68 | -82 | -38 | ** | +1.5 | -72 | 80% |
| routed:gpt-5.6-luna:none@0.92 | 77.8% | +1.7 | +2.2 | $1.059 | -72 | -83 | -41 | ** | +0.4 | -79 | 60% |
| always:opus-5.5:high | 77.5% | +1.4 | +1.8 | $4.085 | +7 | -5 | +4 |  | +1.8 | +7 | 0% |
| routed:per_type@0.80 | 77.2% | +1.1 | +1.5 | $0.024 | -99 | -81 | -79 | ** QC | +0.7 | -99 | 20% |
| always:opus-5.5:low | 77.2% | +1.1 | +1.5 | $3.372 | -12 | -31 | -15 |  | +1.5 | -12 | 0% |
| always:gpt-6-luna:none | 76.9% | +0.8 | +1.1 | $0.024 | -99 | -82 | -79 | ** QC | +1.1 | -99 | 100% |
| routed:gpt-5.6-luna:none@0.90 | 76.7% | +0.6 | +0.7 | $0.358 | -91 | -85 | -81 | ** | -0.7 | -91 | 20% |
| always:gpt-5.6-terra:none | 76.7% | +0.6 | +0.7 | $0.588 | -85 | -81 | -77 |  | +0.7 | -85 | 0% |
| routed:gpt-5.6-luna:none@0.88 | 76.4% | +0.3 | +0.4 | $0.236 | -94 | -85 | -85 | ** | -0.7 | -93 | 40% |
| always:gpt-5.6-luna:low | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.80 | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.82 | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.84 | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.86 | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.88 | 76.1% | +0.0 | +0.0 | $0.074 | -98 | -82 | -82 | ** | +0.0 | -94 | 0% |
| always:opus-5.5:medium | 76.1% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| always:gpt-5.6-luna:none | 75.8% | -0.3 | -0.4 | $0.061 | -98 | -85 | -86 | ** | -0.4 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.80 | 75.8% | -0.3 | -0.4 | $0.061 | -98 | -85 | -86 | ** | -0.4 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.82 | 75.8% | -0.3 | -0.4 | $0.061 | -98 | -85 | -86 | ** | -0.4 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.84 | 75.8% | -0.3 | -0.4 | $0.061 | -98 | -85 | -86 | ** | -0.4 | -97 | 40% |
| routed:gpt-5.6-luna:none@0.86 | 75.8% | -0.3 | -0.4 | $0.061 | -98 | -85 | -86 | ** | -0.4 | -96 | 20% |
| always:gpt-5.6-terra:medium | 75.8% | -0.3 | -0.4 | $0.754 | -80 | -72 | -68 |  | -0.4 | -80 | 0% |
| always:gpt-6-luna:medium | 75.0% | -1.1 | -1.5 | $0.040 | -99 | -73 | -63 |  | -1.5 | -99 | 0% |
| always:gpt-5.6-sol:high | 75.0% | -1.1 | -1.5 | $1.625 | -57 | -66 | -47 |  | -1.5 | -57 | 0% |
| always:gpt-5.6-luna:medium | 74.2% | -1.9 | -2.6 | $0.087 | -98 | -77 | -75 |  | -2.6 | -98 | 0% |
| always:gpt-5.6-sol:none | 74.2% | -1.9 | -2.6 | $1.156 | -70 | -76 | -75 |  | -2.6 | -70 | 0% |
| always:gpt-5.6-sol:low | 74.2% | -1.9 | -2.6 | $1.400 | -63 | -69 | -68 |  | -2.6 | -63 | 0% |
| always:gpt-5.6-sol:medium | 73.6% | -2.5 | -3.3 | $1.522 | -60 | -67 | -62 |  | -3.3 | -60 | 0% |
| always:gpt-6-luna:high | 73.1% | -3.1 | -4.0 | $0.044 | -99 | -70 | -62 |  | -4.0 | -99 | 0% |
| always:haiku-4.5:off | 65.6% | -10.6 | -13.9 | $0.389 | -90 | -69 | -73 |  | -13.9 | -90 | 0% |
| always:haiku-4.5:budget_1024 | 64.2% | -11.9 | -15.7 | $0.768 | -80 | -40 | -30 |  | -15.7 | -80 | 0% |
| always:haiku-4.5:budget_4096 | 64.2% | -11.9 | -15.7 | $0.874 | -77 | -42 | -27 |  | -15.7 | -77 | 0% |

Frozen curve (21 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:per_type@1.00: dQ pp +8.1 [+4.2, +12.2]; dCost % -72 [-76.1, -68.3]; dP50 % -71 [-80.5, -55.0]; dP95 % -49 [-66.8, -40.3]
- routed:per_type@0.98: dQ pp +5.8 [+1.7, +10.3]; dCost % -84 [-86.6, -81.9]; dP50 % -77 [-82.4, -64.2]; dP95 % -47 [-70.0, -36.6]
- routed:per_type@0.96: dQ pp +5.0 [+0.6, +9.4]; dCost % -87 [-90.0, -84.7]; dP50 % -77 [-82.4, -64.5]; dP95 % -48 [-69.2, -39.0]
- routed:per_type@0.94: dQ pp +3.6 [-0.8, +8.1]; dCost % -95 [-95.7, -93.2]; dP50 % -79 [-83.9, -67.1]; dP95 % -61 [-75.3, -40.1]
- always:gpt-6-luna:low: dQ pp +2.2 [-2.5, +7.2]; dCost % -99 [-99.3, -99.2]; dP50 % -78 [-83.1, -66.0]; dP95 % -73 [-82.4, -65.6]
- routed:per_type@0.82: dQ pp +1.9 [-2.8, +6.7]; dCost % -99 [-99.3, -99.2]; dP50 % -82 [-85.8, -72.5]; dP95 % -79 [-85.4, -73.5]
- routed:per_type@0.84: dQ pp +2.2 [-2.5, +6.9]; dCost % -99 [-99.2, -99.1]; dP50 % -82 [-85.8, -72.6]; dP95 % -79 [-84.3, -73.5]
- routed:per_type@0.86: dQ pp +2.5 [-1.9, +7.2]; dCost % -99 [-99.2, -99.1]; dP50 % -82 [-85.8, -72.6]; dP95 % -79 [-84.3, -73.5]
- routed:gpt-6-luna:none@0.86: dQ pp +2.8 [-1.7, +7.2]; dCost % -88 [-91.3, -83.8]; dP50 % -81 [-85.2, -71.2]; dP95 % -41 [-79.4, -5.8]
- routed:gpt-5.6-luna:none@0.94: dQ pp +1.1 [-3.3, +5.0]; dCost % -72 [-76.9, -66.6]; dP50 % -83 [-86.6, -74.8]; dP95 % -41 [-64.2, -5.8]
- routed:gpt-5.6-luna:none@0.92: dQ pp +0.3 [-4.2, +4.4]; dCost % -79 [-83.2, -74.3]; dP50 % -83 [-87.0, -75.8]; dP95 % -41 [-80.5, -5.8]
- always:gpt-6-luna:none: dQ pp +0.8 [-3.9, +5.6]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]
- always:gpt-5.6-luna:low: dQ pp +0.0 [-4.4, +4.4]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.80: dQ pp +0.0 [-4.4, +4.4]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.82: dQ pp +0.0 [-4.4, +4.4]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.84: dQ pp +0.0 [-4.4, +4.4]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.86: dQ pp +0.0 [-4.4, +4.4]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- always:gpt-5.6-luna:none: dQ pp -0.3 [-4.7, +3.9]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.80: dQ pp -0.3 [-4.7, +3.9]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.82: dQ pp -0.3 [-4.7, +3.9]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]

Recommended (frozen with the curve): **always:gpt-6-luna:none** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick None

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
