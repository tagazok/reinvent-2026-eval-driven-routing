## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: Opus 5.5 judge only (SENSITIVITY, not frozen); candidate set WITHOUT nova-micro (Luca 2026-11-01 08:32), never frozen. Latency source: clean.

Reference always-Opus 5.5 medium: quality 72.2%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:sonnet-5.5:medium@1.00 | 73.3% | +1.1 | +1.5 | $2.072 | -46 | -29 | -30 | ** QC | +1.2 | -47 | 20% |
| routed:sonnet-5.5:medium@0.96 | 73.1% | +0.8 | +1.2 | $1.905 | -50 | -30 | -34 | ** QC | -0.4 | -56 | 60% |
| routed:sonnet-5.5:medium@0.98 | 73.1% | +0.8 | +1.2 | $1.905 | -50 | -30 | -34 | ** QC | +1.2 | -50 | 100% |
| routed:opus-5.5:low@0.98 | 72.8% | +0.6 | +0.8 | $3.386 | -11 | -31 | -15 | ** | +0.4 | -11 | 20% |
| routed:opus-5.5:low@1.00 | 72.8% | +0.6 | +0.8 | $3.386 | -11 | -31 | -15 | ** | +0.4 | -11 | 20% |
| routed:per_type@1.00 | 72.5% | +0.3 | +0.4 | $1.554 | -59 | -60 | -34 | ** QC | -3.5 | -64 | 80% |
| always:opus-5.5:low | 72.2% | +0.0 | +0.0 | $3.372 | -12 | -31 | -15 |  | +0.0 | -12 | 20% |
| always:opus-5.5:medium | 72.2% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| always:opus-5.5:high | 72.2% | +0.0 | +0.0 | $4.085 | +7 | -5 | +4 |  | +0.0 | +7 | 0% |
| routed:sonnet-5.5:medium@0.92 | 71.9% | -0.3 | -0.4 | $1.481 | -61 | -54 | -34 | ** QC | -1.5 | -63 | 40% |
| routed:sonnet-5.5:medium@0.94 | 71.9% | -0.3 | -0.4 | $1.481 | -61 | -54 | -34 | ** QC | -0.4 | -60 | 80% |
| routed:sonnet-5.5:low@0.96 | 71.9% | -0.3 | -0.4 | $1.892 | -50 | -33 | -37 | ** | -2.3 | -55 | 60% |
| routed:sonnet-5.5:low@0.98 | 71.9% | -0.3 | -0.4 | $1.892 | -50 | -33 | -37 | ** | -1.2 | -49 | 40% |
| routed:per_type@0.98 | 71.7% | -0.6 | -0.8 | $1.081 | -72 | -65 | -34 | ** QC | -4.2 | -75 | 100% |
| routed:gpt-5.6-luna:medium@0.96 | 71.4% | -0.8 | -1.2 | $2.923 | -23 | -46 | -10 |  | -3.1 | -30 | 60% |
| routed:per_type@0.96 | 71.1% | -1.1 | -1.5 | $1.001 | -74 | -55 | -47 | ** QC | -6.5 | -78 | 100% |
| always:sonnet-5.5:medium | 71.1% | -1.1 | -1.5 | $1.322 | -65 | -57 | -34 |  | -1.5 | -65 | 100% |
| routed:sonnet-5.5:medium@0.80 | 71.1% | -1.1 | -1.5 | $1.322 | -65 | -57 | -34 |  | -1.5 | -65 | 100% |
| always:sonnet-5.5:high | 71.1% | -1.1 | -1.5 | $1.563 | -59 | -38 | -25 |  | -1.5 | -59 | 0% |
| routed:gpt-5.6-terra:medium@0.96 | 71.1% | -1.1 | -1.5 | $2.204 | -42 | -61 | -18 |  | -2.7 | -44 | 80% |
| routed:gpt-5.6-terra:none@0.96 | 70.8% | -1.4 | -1.9 | $2.608 | -32 | -68 | -14 | ** | -3.8 | -36 | 20% |
| routed:sonnet-5.5:low@0.92 | 70.6% | -1.7 | -2.3 | $1.471 | -61 | -51 | -38 |  | -2.7 | -62 | 80% |
| routed:gpt-5.6-terra:high@0.94 | 70.3% | -1.9 | -2.7 | $2.063 | -46 | -65 | -14 | ** | -4.2 | -47 | 40% |
| always:sonnet-5.5:low | 70.0% | -2.2 | -3.1 | $1.310 | -66 | -54 | -40 |  | -3.1 | -66 | 100% |
| routed:sonnet-5.5:low@0.80 | 70.0% | -2.2 | -3.1 | $1.310 | -66 | -54 | -40 |  | -3.1 | -66 | 100% |
| routed:gpt-5.6-luna:low@0.96 | 70.0% | -2.2 | -3.1 | $2.041 | -46 | -78 | -16 | ** | -4.6 | -49 | 20% |
| routed:gpt-5.6-luna:medium@0.94 | 70.0% | -2.2 | -3.1 | $2.268 | -40 | -70 | -14 |  | -3.8 | -38 | 60% |
| routed:gpt-5.6-terra:medium@0.94 | 69.7% | -2.5 | -3.5 | $1.895 | -50 | -68 | -18 | ** | -3.8 | -48 | 60% |
| routed:gpt-5.6-luna:low@0.94 | 69.7% | -2.5 | -3.5 | $1.928 | -49 | -78 | -16 | ** | -5.0 | -53 | 80% |
| routed:per_type@0.94 | 69.4% | -2.8 | -3.8 | $0.660 | -83 | -52 | -47 | ** QC | -6.9 | -82 | 60% |
| routed:gpt-5.6-terra:high@0.90 | 69.4% | -2.8 | -3.8 | $1.516 | -60 | -72 | -16 | ** | -5.8 | -61 | 20% |
| routed:gpt-5.6-terra:high@0.92 | 69.4% | -2.8 | -3.8 | $1.516 | -60 | -72 | -16 | ** | -4.2 | -54 | 80% |
| routed:gpt-6-luna:low@0.94 | 69.4% | -2.8 | -3.8 | $1.972 | -48 | -71 | -16 |  | -4.6 | -50 | 60% |
| routed:per_type@0.92 | 69.2% | -3.1 | -4.2 | $0.621 | -84 | -69 | -47 | ** QC | -10.4 | -87 | 40% |
| routed:gpt-5.6-terra:high@0.88 | 68.9% | -3.3 | -4.6 | $1.414 | -63 | -72 | -20 | ** | -5.8 | -65 | 80% |
| routed:gpt-5.6-terra:low@0.92 | 68.9% | -3.3 | -4.6 | $1.423 | -63 | -74 | -16 | ** | -5.0 | -59 | 40% |
| routed:gpt-5.6-luna:low@0.92 | 68.9% | -3.3 | -4.6 | $1.718 | -55 | -78 | -18 | ** | -8.1 | -64 | 20% |
| routed:gpt-5.6-luna:none@0.94 | 68.9% | -3.3 | -4.6 | $2.034 | -47 | -82 | -16 | ** | -6.9 | -51 | 100% |
| routed:gpt-5.6-terra:high@0.86 | 68.6% | -3.6 | -5.0 | $1.268 | -67 | -72 | -20 | ** | -6.5 | -69 | 40% |
| routed:gpt-5.6-terra:low@0.90 | 68.6% | -3.6 | -5.0 | $1.316 | -65 | -74 | -20 | ** | -6.9 | -68 | 60% |
| routed:gpt-5.6-terra:low@0.86 | 68.3% | -3.9 | -5.4 | $1.166 | -69 | -74 | -22 | ** | -6.5 | -69 | 60% |
| routed:gpt-5.6-terra:low@0.88 | 68.3% | -3.9 | -5.4 | $1.166 | -69 | -74 | -22 | ** | -6.5 | -68 | 60% |
| routed:gpt-6-luna:low@0.90 | 68.3% | -3.9 | -5.4 | $1.217 | -68 | -76 | -16 | ** | -6.2 | -67 | 40% |
| routed:gpt-5.6-terra:none@0.92 | 68.3% | -3.9 | -5.4 | $1.372 | -64 | -80 | -16 | ** | -5.8 | -56 | 80% |
| routed:gpt-5.6-terra:none@0.90 | 68.1% | -4.2 | -5.8 | $1.313 | -66 | -80 | -16 | ** | -6.9 | -64 | 80% |
| routed:gpt-5.6-luna:none@0.92 | 68.1% | -4.2 | -5.8 | $1.722 | -55 | -82 | -16 | ** | -8.1 | -64 | 100% |
| routed:gpt-5.6-terra:high@0.82 | 67.8% | -4.4 | -6.2 | $1.119 | -71 | -72 | -22 | ** | -6.5 | -72 | 0% |
| routed:gpt-5.6-terra:high@0.84 | 67.8% | -4.4 | -6.2 | $1.119 | -71 | -72 | -22 | ** | -6.5 | -69 | 20% |
| routed:gpt-5.6-terra:none@0.88 | 67.8% | -4.4 | -6.2 | $1.203 | -68 | -80 | -20 | ** | -7.7 | -70 | 80% |
| routed:gpt-5.6-terra:low@0.84 | 67.5% | -4.7 | -6.5 | $1.057 | -72 | -74 | -34 | ** | -6.5 | -70 | 80% |
| routed:gpt-6-luna:low@0.88 | 67.5% | -4.7 | -6.5 | $1.133 | -70 | -77 | -16 | ** | -7.7 | -73 | 20% |
| routed:gpt-5.6-terra:low@0.82 | 67.2% | -5.0 | -6.9 | $1.017 | -73 | -74 | -34 | ** | -6.9 | -74 | 80% |
| routed:gpt-5.6-terra:none@0.86 | 67.2% | -5.0 | -6.9 | $1.046 | -73 | -80 | -22 | ** | -9.2 | -75 | 60% |
| routed:gpt-5.6-terra:high@0.80 | 67.2% | -5.0 | -6.9 | $1.048 | -72 | -72 | -22 |  | -6.5 | -73 | 60% |
| routed:gpt-5.6-terra:low@0.80 | 66.9% | -5.3 | -7.3 | $0.943 | -75 | -74 | -34 | ** | -7.7 | -76 | 100% |
| routed:per_type@0.90 | 66.7% | -5.6 | -7.7 | $0.519 | -86 | -69 | -59 | ** QC | -12.3 | -90 | 20% |
| routed:gpt-5.6-luna:low@0.90 | 66.7% | -5.6 | -7.7 | $0.840 | -78 | -81 | -18 | ** | -8.5 | -71 | 0% |
| routed:gpt-5.6-luna:none@0.90 | 66.7% | -5.6 | -7.7 | $0.974 | -74 | -85 | -18 | ** | -8.5 | -73 | 60% |
| routed:gpt-5.6-luna:low@0.88 | 66.4% | -5.8 | -8.1 | $0.809 | -79 | -81 | -18 | ** | -8.5 | -78 | 60% |
| always:gpt-5.6-terra:high | 66.4% | -5.8 | -8.1 | $0.837 | -78 | -72 | -63 | ** | -8.1 | -78 | 100% |
| routed:gpt-5.6-luna:none@0.88 | 66.4% | -5.8 | -8.1 | $0.853 | -78 | -85 | -18 | ** | -8.5 | -78 | 80% |
| routed:gpt-5.6-terra:medium@0.84 | 66.4% | -5.8 | -8.1 | $0.903 | -76 | -72 | -65 | ** | -9.2 | -77 | 20% |
| routed:gpt-5.6-terra:medium@0.86 | 66.4% | -5.8 | -8.1 | $0.903 | -76 | -72 | -65 | ** | -8.5 | -75 | 40% |
| routed:gpt-5.6-terra:none@0.84 | 66.4% | -5.8 | -8.1 | $0.971 | -75 | -80 | -34 | ** | -9.2 | -76 | 40% |
| routed:gpt-5.6-terra:none@0.82 | 66.1% | -6.1 | -8.5 | $0.926 | -76 | -80 | -34 | ** | -9.2 | -77 | 40% |
| routed:per_type@0.88 | 65.8% | -6.4 | -8.8 | $0.368 | -90 | -70 | -64 | ** QC | -12.7 | -92 | 0% |
| routed:gpt-5.6-luna:low@0.86 | 65.8% | -6.4 | -8.8 | $0.575 | -85 | -82 | -20 | ** | -9.6 | -84 | 80% |
| always:gpt-5.6-terra:low | 65.8% | -6.4 | -8.8 | $0.726 | -81 | -74 | -67 | ** | -8.8 | -81 | 100% |
| routed:gpt-5.6-terra:none@0.80 | 65.8% | -6.4 | -8.8 | $0.810 | -79 | -81 | -34 | ** | -9.2 | -79 | 80% |
| routed:gpt-5.6-luna:high@0.84 | 65.6% | -6.7 | -9.2 | $0.488 | -87 | -74 | -20 | ** | -9.6 | -88 | 40% |
| routed:gpt-5.6-luna:none@0.86 | 65.6% | -6.7 | -9.2 | $0.611 | -84 | -85 | -18 | ** | -9.6 | -84 | 40% |
| always:gpt-5.6-terra:medium | 65.6% | -6.7 | -9.2 | $0.754 | -80 | -72 | -68 | ** | -9.2 | -80 | 100% |
| routed:gpt-5.6-terra:medium@0.80 | 65.6% | -6.7 | -9.2 | $0.754 | -80 | -72 | -68 | ** | -9.2 | -80 | 20% |
| routed:gpt-5.6-terra:medium@0.82 | 65.6% | -6.7 | -9.2 | $0.754 | -80 | -72 | -68 | ** | -9.2 | -79 | 0% |
| routed:gpt-5.6-luna:low@0.84 | 65.3% | -6.9 | -9.6 | $0.509 | -87 | -82 | -20 | ** | -10.4 | -90 | 40% |
| always:gpt-5.6-terra:none | 65.3% | -6.9 | -9.6 | $0.588 | -85 | -81 | -77 | ** | -9.6 | -85 | 100% |
| routed:gpt-5.6-luna:none@0.82 | 65.0% | -7.2 | -10.0 | $0.236 | -94 | -85 | -85 | ** QC | -10.8 | -95 | 40% |
| routed:gpt-5.6-luna:none@0.84 | 65.0% | -7.2 | -10.0 | $0.236 | -94 | -85 | -85 | ** QC | -10.8 | -89 | 20% |
| routed:per_type@0.84 | 64.7% | -7.5 | -10.4 | $0.134 | -96 | -80 | -79 | ** QC | -13.1 | -96 | 0% |
| always:gpt-5.6-luna:none | 64.4% | -7.8 | -10.8 | $0.061 | -98 | -85 | -86 | ** QC | -10.8 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.80 | 64.4% | -7.8 | -10.8 | $0.061 | -98 | -85 | -86 | ** QC | -10.8 | -97 | 20% |
| always:gpt-5.6-luna:low | 64.2% | -8.1 | -11.2 | $0.074 | -98 | -82 | -82 |  | -11.2 | -98 | 0% |
| always:gpt-5.6-luna:high | 63.9% | -8.3 | -11.5 | $0.109 | -97 | -74 | -66 |  | -11.5 | -97 | 0% |
| always:gpt-5.6-sol:none | 63.9% | -8.3 | -11.5 | $1.156 | -70 | -76 | -75 |  | -11.5 | -70 | 0% |
| routed:per_type@0.80 | 63.6% | -8.6 | -11.9 | $0.031 | -99 | -82 | -79 | ** QC | -11.9 | -98 | 40% |
| always:gpt-5.6-sol:high | 63.6% | -8.6 | -11.9 | $1.625 | -57 | -66 | -47 |  | -11.9 | -57 | 0% |
| always:gpt-5.6-sol:low | 63.3% | -8.9 | -12.3 | $1.400 | -63 | -69 | -68 |  | -12.3 | -63 | 0% |
| always:gpt-5.6-sol:medium | 63.1% | -9.2 | -12.7 | $1.522 | -60 | -67 | -62 |  | -12.7 | -60 | 0% |
| always:gpt-6-luna:low | 62.8% | -9.4 | -13.1 | $0.029 | -99 | -78 | -73 | ** QC | -13.1 | -99 | 100% |
| always:gpt-6-luna:none | 61.7% | -10.6 | -14.6 | $0.024 | -99 | -82 | -79 | ** QC | -14.6 | -99 | 100% |
| always:gpt-5.6-luna:medium | 61.7% | -10.6 | -14.6 | $0.087 | -98 | -77 | -75 |  | -14.6 | -98 | 0% |
| always:gpt-6-luna:high | 60.0% | -12.2 | -16.9 | $0.044 | -99 | -70 | -62 |  | -16.9 | -99 | 0% |
| always:gpt-6-luna:medium | 59.7% | -12.5 | -17.3 | $0.040 | -99 | -73 | -63 |  | -17.3 | -99 | 0% |
| always:haiku-4.5:budget_1024 | 56.9% | -15.3 | -21.2 | $0.768 | -80 | -40 | -30 |  | -21.2 | -80 | 0% |
| always:haiku-4.5:budget_4096 | 56.9% | -15.3 | -21.2 | $0.874 | -77 | -42 | -27 |  | -21.2 | -77 | 0% |
| always:haiku-4.5:off | 56.4% | -15.8 | -21.9 | $0.389 | -90 | -69 | -73 |  | -21.9 | -90 | 0% |

Frozen curve (54 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:sonnet-5.5:medium@0.96: dQ pp -0.3 [-2.2, +1.9]; dCost % -56 [-59.3, -53.2]; dP50 % -50 [-61.1, -23.7]; dP95 % -34 [-48.2, -21.4]
- routed:sonnet-5.5:medium@0.98: dQ pp +0.8 [-0.8, +2.5]; dCost % -50 [-53.6, -46.4]; dP50 % -30 [-48.3, -9.1]; dP95 % -34 [-47.7, -21.4]
- routed:per_type@1.00: dQ pp -2.5 [-5.6, +0.3]; dCost % -64 [-68.0, -60.3]; dP50 % -58 [-64.7, -40.1]; dP95 % -41 [-62.6, -19.8]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- routed:sonnet-5.5:medium@0.94: dQ pp -0.3 [-2.2, +1.9]; dCost % -60 [-62.7, -57.9]; dP50 % -54 [-61.9, -32.7]; dP95 % -34 [-48.2, -21.4]
- routed:sonnet-5.5:low@0.96: dQ pp -1.7 [-4.2, +0.8]; dCost % -55 [-58.6, -52.2]; dP50 % -41 [-56.1, -18.9]; dP95 % -38 [-46.2, -24.7]
- routed:per_type@0.98: dQ pp -3.1 [-6.1, +0.0]; dCost % -75 [-77.1, -72.5]; dP50 % -58 [-68.7, -42.7]; dP95 % -41 [-63.3, -19.8]
- routed:gpt-5.6-luna:medium@0.96: dQ pp -2.2 [-4.4, -0.3]; dCost % -30 [-34.9, -25.0]; dP50 % -63 [-73.5, -36.2]; dP95 % -13 [-34.0, +0.0]
- routed:per_type@0.96: dQ pp -4.7 [-8.3, -1.1]; dCost % -78 [-81.3, -75.4]; dP50 % -67 [-74.1, -50.6]; dP95 % -47 [-61.3, -19.4]
- always:sonnet-5.5:medium: dQ pp -1.1 [-3.3, +1.1]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.80: dQ pp -1.1 [-3.3, +1.1]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.82: dQ pp -1.1 [-3.3, +1.1]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.84: dQ pp -1.1 [-3.3, +1.1]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.86: dQ pp -1.1 [-3.3, +1.1]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.90: dQ pp -1.1 [-3.3, +1.1]; dCost % -64 [-65.3, -62.3]; dP50 % -54 [-62.9, -32.7]; dP95 % -34 [-48.2, -21.4]
- routed:gpt-5.6-terra:medium@0.96: dQ pp -1.9 [-4.4, +0.6]; dCost % -44 [-49.1, -39.1]; dP50 % -61 [-69.8, -41.7]; dP95 % -18 [-43.7, -3.0]
- routed:sonnet-5.5:low@0.92: dQ pp -1.9 [-4.7, +0.6]; dCost % -62 [-64.2, -60.2]; dP50 % -48 [-57.9, -29.4]; dP95 % -38 [-46.3, -24.7]
- always:sonnet-5.5:low: dQ pp -2.2 [-5.0, +0.3]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.80: dQ pp -2.2 [-5.0, +0.3]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.82: dQ pp -2.2 [-5.0, +0.3]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.84: dQ pp -2.2 [-5.0, +0.3]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.86: dQ pp -2.2 [-5.0, +0.3]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:gpt-5.6-luna:medium@0.94: dQ pp -2.8 [-5.0, -0.6]; dCost % -38 [-43.2, -32.5]; dP50 % -70 [-77.0, -51.5]; dP95 % -13 [-34.8, +0.0]
- routed:gpt-5.6-terra:medium@0.94: dQ pp -2.8 [-5.3, +0.0]; dCost % -48 [-53.6, -43.7]; dP50 % -67 [-73.8, -48.5]; dP95 % -18 [-46.2, -3.0]
- routed:gpt-5.6-luna:low@0.94: dQ pp -3.6 [-6.1, -1.4]; dCost % -53 [-58.5, -47.2]; dP50 % -78 [-82.8, -65.5]; dP95 % -18 [-42.8, -3.0]
- routed:per_type@0.94: dQ pp -5.0 [-8.3, -1.7]; dCost % -82 [-84.6, -79.4]; dP50 % -63 [-71.4, -47.5]; dP95 % -41 [-60.0, -19.4]
- routed:gpt-5.6-terra:high@0.92: dQ pp -3.1 [-5.6, -0.6]; dCost % -54 [-58.0, -49.3]; dP50 % -68 [-75.1, -44.0]; dP95 % -15 [-39.0, -0.3]
- routed:gpt-6-luna:low@0.94: dQ pp -3.3 [-5.6, -1.1]; dCost % -50 [-55.6, -44.0]; dP50 % -72 [-78.7, -57.0]; dP95 % -16 [-39.0, -1.1]
- routed:gpt-5.6-terra:high@0.88: dQ pp -4.2 [-6.9, -1.4]; dCost % -65 [-68.9, -61.9]; dP50 % -72 [-76.9, -56.7]; dP95 % -20 [-54.1, -4.5]
- routed:gpt-5.6-luna:none@0.94: dQ pp -5.0 [-7.5, -2.5]; dCost % -51 [-56.9, -45.5]; dP50 % -83 [-86.5, -73.7]; dP95 % -16 [-41.5, -1.1]
- routed:gpt-5.6-terra:low@0.90: dQ pp -5.0 [-8.1, -1.9]; dCost % -68 [-71.1, -63.9]; dP50 % -73 [-78.1, -58.9]; dP95 % -20 [-57.2, -4.5]
- routed:gpt-5.6-terra:low@0.86: dQ pp -4.7 [-7.8, -1.7]; dCost % -69 [-72.6, -65.6]; dP50 % -74 [-78.4, -59.7]; dP95 % -22 [-67.3, -5.9]
- routed:gpt-5.6-terra:low@0.88: dQ pp -4.7 [-7.8, -1.7]; dCost % -68 [-71.8, -64.7]; dP50 % -73 [-78.1, -58.9]; dP95 % -22 [-64.0, -5.9]
- routed:gpt-5.6-terra:none@0.92: dQ pp -4.2 [-6.9, -1.7]; dCost % -56 [-60.9, -51.6]; dP50 % -79 [-83.6, -69.0]; dP95 % -16 [-44.0, -1.1]
- routed:gpt-5.6-terra:none@0.90: dQ pp -5.0 [-8.1, -2.2]; dCost % -64 [-68.7, -60.0]; dP50 % -80 [-84.1, -70.0]; dP95 % -20 [-60.9, -4.5]
- routed:gpt-5.6-luna:none@0.92: dQ pp -5.8 [-8.6, -3.1]; dCost % -64 [-69.1, -58.2]; dP50 % -83 [-86.7, -75.1]; dP95 % -16 [-41.5, -1.1]
- routed:gpt-5.6-terra:none@0.88: dQ pp -5.6 [-8.6, -2.5]; dCost % -70 [-73.8, -66.4]; dP50 % -80 [-84.1, -70.0]; dP95 % -20 [-72.1, -4.5]
- routed:gpt-5.6-terra:low@0.84: dQ pp -4.7 [-7.8, -1.7]; dCost % -70 [-73.4, -66.5]; dP50 % -74 [-78.4, -59.7]; dP95 % -34 [-71.4, -8.5]
- routed:gpt-5.6-terra:low@0.82: dQ pp -5.0 [-8.1, -1.9]; dCost % -74 [-76.7, -71.0]; dP50 % -74 [-78.4, -59.7]; dP95 % -34 [-71.4, -8.5]
- routed:gpt-5.6-terra:none@0.86: dQ pp -6.7 [-10.0, -3.6]; dCost % -75 [-78.1, -71.6]; dP50 % -80 [-84.1, -70.0]; dP95 % -22 [-75.2, -5.9]
- routed:gpt-5.6-terra:high@0.80: dQ pp -4.7 [-7.8, -1.7]; dCost % -73 [-75.2, -69.9]; dP50 % -72 [-77.1, -57.8]; dP95 % -44 [-72.4, -10.0]
- routed:gpt-5.6-terra:low@0.80: dQ pp -5.6 [-8.9, -2.5]; dCost % -76 [-78.4, -73.4]; dP50 % -74 [-78.4, -59.7]; dP95 % -44 [-74.6, -11.1]
- routed:gpt-5.6-luna:none@0.90: dQ pp -6.1 [-9.4, -3.1]; dCost % -73 [-78.1, -68.1]; dP50 % -83 [-87.0, -75.8]; dP95 % -18 [-45.6, -3.0]
- routed:gpt-5.6-luna:low@0.88: dQ pp -6.1 [-9.2, -3.1]; dCost % -78 [-82.3, -73.0]; dP50 % -81 [-85.4, -71.0]; dP95 % -20 [-63.1, -3.0]
- always:gpt-5.6-terra:high: dQ pp -5.8 [-8.9, -2.8]; dCost % -78 [-79.3, -76.8]; dP50 % -72 [-77.1, -57.8]; dP95 % -63 [-73.5, -40.2]
- routed:gpt-5.6-luna:none@0.88: dQ pp -6.1 [-9.4, -3.1]; dCost % -78 [-82.1, -72.6]; dP50 % -84 [-87.4, -76.7]; dP95 % -18 [-47.9, -3.0]
- routed:gpt-5.6-luna:low@0.86: dQ pp -6.9 [-10.3, -3.9]; dCost % -84 [-87.5, -79.5]; dP50 % -82 [-85.8, -72.2]; dP95 % -20 [-81.8, -3.1]
- always:gpt-5.6-terra:low: dQ pp -6.4 [-9.7, -3.3]; dCost % -81 [-82.0, -79.8]; dP50 % -74 [-78.4, -60.0]; dP95 % -67 [-76.9, -60.0]
- routed:gpt-5.6-terra:none@0.80: dQ pp -6.7 [-10.0, -3.6]; dCost % -79 [-81.5, -76.0]; dP50 % -80 [-84.1, -70.0]; dP95 % -67 [-80.9, -11.1]
- always:gpt-5.6-terra:medium: dQ pp -6.7 [-10.0, -3.6]; dCost % -80 [-81.3, -79.1]; dP50 % -72 [-77.2, -59.4]; dP95 % -68 [-75.0, -61.3]
- always:gpt-5.6-terra:none: dQ pp -6.9 [-10.3, -3.9]; dCost % -85 [-85.5, -83.6]; dP50 % -81 [-84.6, -70.4]; dP95 % -77 [-83.1, -69.0]
- always:gpt-5.6-luna:none: dQ pp -7.8 [-11.4, -4.4]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- always:gpt-6-luna:low: dQ pp -9.4 [-13.1, -5.8]; dCost % -99 [-99.3, -99.2]; dP50 % -78 [-83.1, -66.0]; dP95 % -73 [-82.4, -65.6]
- always:gpt-6-luna:none: dQ pp -10.6 [-14.4, -6.7]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]

Recommended (frozen with the curve): **routed:sonnet-5.5:medium@0.98** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick {'faq': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small'), 'extraction': ('sonnet-5.5:medium+ministral-3-14b:none', 'static:0.9'), 'reasoning': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small'), 'out_of_scope': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small')}

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
