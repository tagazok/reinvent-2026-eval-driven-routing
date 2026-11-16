## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: Sol only (SENSITIVITY, not frozen). Latency source: clean.

Reference always-Opus 5.5 medium: quality 72.5%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:gpt-6-luna:low@1.00 | 80.3% | +7.8 | +10.7 | $1.914 | -50 | -71 | -26 | ** QC | +8.4 | -59 | 80% |
| routed:gpt-6-luna:medium@1.00 | 80.0% | +7.5 | +10.3 | $1.665 | -56 | -58 | -26 | ** QC | +9.2 | -58 | 40% |
| routed:gpt-6-luna:none@0.98 | 79.7% | +7.2 | +10.0 | $1.656 | -57 | -66 | -26 | ** QC | +7.7 | -59 | 0% |
| routed:gpt-6-luna:medium@0.98 | 79.4% | +6.9 | +9.6 | $1.061 | -72 | -65 | -26 | ** QC | +8.8 | -72 | 100% |
| routed:gpt-6-luna:low@0.98 | 79.4% | +6.9 | +9.6 | $1.398 | -63 | -74 | -30 | ** | +8.8 | -62 | 80% |
| routed:gpt-6-luna:medium@0.96 | 78.9% | +6.4 | +8.8 | $0.982 | -74 | -68 | -30 | ** QC | +7.7 | -75 | 0% |
| routed:per_type@1.00 | 78.6% | +6.1 | +8.4 | $0.664 | -83 | -84 | -49 | ** QC | +2.7 | -88 | 100% |
| routed:gpt-6-luna:low@0.94 | 78.6% | +6.1 | +8.4 | $0.903 | -76 | -77 | -30 |  | +7.3 | -79 | 60% |
| routed:gpt-6-luna:low@0.92 | 77.8% | +5.3 | +7.3 | $0.618 | -84 | -77 | -40 | ** QC | +6.5 | -85 | 20% |
| routed:per_type@0.98 | 77.5% | +5.0 | +6.9 | $0.400 | -90 | -79 | -48 | ** QC | +1.1 | -91 | 40% |
| routed:gpt-5.6-luna:high@0.96 | 77.5% | +5.0 | +6.9 | $0.468 | -88 | -74 | -57 | ** | +6.1 | -85 | 0% |
| routed:per_type@0.96 | 77.2% | +4.7 | +6.5 | $0.366 | -90 | -81 | -49 | ** QC | +1.9 | -93 | 0% |
| routed:gpt-6-luna:low@0.88 | 77.2% | +4.7 | +6.5 | $0.394 | -90 | -78 | -67 | ** | +6.5 | -89 | 60% |
| routed:gpt-6-luna:low@0.86 | 76.9% | +4.4 | +6.1 | $0.328 | -91 | -78 | -67 | ** QC | +6.1 | -93 | 60% |
| routed:gpt-6-luna:none@0.90 | 76.7% | +4.2 | +5.7 | $0.614 | -84 | -80 | -40 |  | +5.7 | -86 | 60% |
| always:sonnet-5.5:high | 76.7% | +4.2 | +5.7 | $1.563 | -59 | -38 | -25 |  | +5.7 | -59 | 0% |
| routed:gpt-6-luna:low@0.82 | 76.4% | +3.9 | +5.4 | $0.206 | -95 | -78 | -70 | ** QC | +5.0 | -96 | 40% |
| routed:gpt-6-luna:low@0.84 | 76.4% | +3.9 | +5.4 | $0.206 | -95 | -78 | -70 | ** QC | +5.4 | -94 | 60% |
| always:gpt-5.6-luna:high | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -97 | 40% |
| routed:gpt-5.6-luna:high@0.80 | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -97 | 40% |
| routed:gpt-5.6-luna:high@0.82 | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -97 | 40% |
| routed:gpt-5.6-luna:high@0.84 | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -97 | 40% |
| routed:gpt-5.6-luna:high@0.86 | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -97 | 20% |
| routed:gpt-5.6-luna:high@0.88 | 76.1% | +3.6 | +5.0 | $0.109 | -97 | -74 | -66 | ** QC | +5.0 | -95 | 0% |
| always:gpt-6-luna:low | 75.8% | +3.3 | +4.6 | $0.029 | -99 | -78 | -73 | ** QC | +4.6 | -99 | 100% |
| routed:gpt-6-luna:low@0.80 | 75.8% | +3.3 | +4.6 | $0.029 | -99 | -78 | -73 | ** QC | +4.6 | -98 | 40% |
| routed:gpt-6-luna:none@0.88 | 75.8% | +3.3 | +4.6 | $0.389 | -90 | -82 | -67 | ** | +5.0 | -91 | 100% |
| always:gpt-5.6-terra:high | 75.8% | +3.3 | +4.6 | $0.837 | -78 | -72 | -63 |  | +4.6 | -78 | 0% |
| routed:gpt-6-luna:none@0.86 | 75.6% | +3.1 | +4.2 | $0.323 | -92 | -82 | -67 | ** | +3.4 | -92 | 60% |
| always:sonnet-5.5:low | 75.6% | +3.1 | +4.2 | $1.310 | -66 | -54 | -40 |  | +4.2 | -66 | 0% |
| routed:per_type@0.94 | 75.3% | +2.8 | +3.8 | $0.294 | -92 | -82 | -73 | ** | +1.1 | -95 | 40% |
| always:gpt-5.6-terra:low | 75.3% | +2.8 | +3.8 | $0.726 | -81 | -74 | -67 |  | +3.8 | -81 | 0% |
| routed:gpt-6-luna:none@0.82 | 75.0% | +2.5 | +3.4 | $0.201 | -95 | -82 | -78 | ** | +2.7 | -97 | 40% |
| routed:gpt-6-luna:none@0.84 | 75.0% | +2.5 | +3.4 | $0.201 | -95 | -82 | -78 | ** | +3.1 | -95 | 80% |
| routed:gpt-5.6-luna:low@0.94 | 75.0% | +2.5 | +3.4 | $0.436 | -89 | -82 | -76 | ** | +2.7 | -89 | 60% |
| always:sonnet-5.5:medium | 75.0% | +2.5 | +3.4 | $1.322 | -65 | -57 | -34 |  | +3.4 | -65 | 0% |
| always:gpt-6-luna:none | 74.4% | +1.9 | +2.7 | $0.024 | -99 | -82 | -79 | ** QC | +2.7 | -99 | 100% |
| routed:gpt-6-luna:none@0.80 | 74.4% | +1.9 | +2.7 | $0.024 | -99 | -82 | -79 | ** QC | +2.7 | -98 | 40% |
| routed:gpt-5.6-luna:low@0.90 | 74.4% | +1.9 | +2.7 | $0.249 | -93 | -82 | -81 | ** | +1.9 | -95 | 20% |
| routed:gpt-5.6-luna:low@0.92 | 74.4% | +1.9 | +2.7 | $0.249 | -93 | -82 | -81 | ** | +1.9 | -94 | 40% |
| routed:gpt-5.6-luna:none@0.94 | 74.4% | +1.9 | +2.7 | $0.660 | -83 | -84 | -41 | ** | +1.5 | -88 | 20% |
| always:gpt-5.6-luna:low | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -98 | 100% |
| routed:gpt-5.6-luna:low@0.80 | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -98 | 100% |
| routed:gpt-5.6-luna:low@0.82 | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -98 | 100% |
| routed:gpt-5.6-luna:low@0.84 | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -98 | 100% |
| routed:gpt-5.6-luna:low@0.86 | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -98 | 80% |
| routed:gpt-5.6-luna:low@0.88 | 73.9% | +1.4 | +1.9 | $0.074 | -98 | -82 | -82 | ** | +1.9 | -97 | 60% |
| routed:per_type@0.90 | 73.9% | +1.4 | +1.9 | $0.119 | -97 | -86 | -79 | ** | +0.4 | -98 | 20% |
| routed:per_type@0.92 | 73.9% | +1.4 | +1.9 | $0.119 | -97 | -86 | -79 | ** | +0.0 | -97 | 20% |
| always:gpt-5.6-terra:none | 73.9% | +1.4 | +1.9 | $0.588 | -85 | -81 | -77 |  | +1.9 | -85 | 0% |
| routed:gpt-5.6-luna:none@0.90 | 73.6% | +1.1 | +1.5 | $0.236 | -94 | -85 | -85 | ** | +0.8 | -95 | 20% |
| routed:gpt-5.6-luna:none@0.92 | 73.6% | +1.1 | +1.5 | $0.236 | -94 | -85 | -85 | ** | +1.1 | -94 | 40% |
| always:gpt-5.6-terra:medium | 73.3% | +0.8 | +1.1 | $0.754 | -80 | -72 | -68 |  | +1.1 | -80 | 0% |
| routed:per_type@0.82 | 73.1% | +0.6 | +0.8 | $0.026 | -99 | -86 | -80 | ** | -0.8 | -99 | 100% |
| routed:per_type@0.84 | 73.1% | +0.6 | +0.8 | $0.026 | -99 | -86 | -80 | ** | +0.0 | -99 | 80% |
| routed:per_type@0.86 | 73.1% | +0.6 | +0.8 | $0.026 | -99 | -86 | -80 | ** | +0.4 | -99 | 100% |
| routed:per_type@0.88 | 73.1% | +0.6 | +0.8 | $0.026 | -99 | -86 | -80 | ** | +0.8 | -99 | 40% |
| always:gpt-5.6-luna:none | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.80 | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.82 | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.84 | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.86 | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 60% |
| routed:gpt-5.6-luna:none@0.88 | 73.1% | +0.6 | +0.8 | $0.061 | -98 | -85 | -86 | ** | +0.8 | -98 | 40% |
| always:opus-5.5:high | 73.1% | +0.6 | +0.8 | $4.085 | +7 | -5 | +4 |  | +0.8 | +7 | 0% |
| always:gpt-6-luna:medium | 72.5% | +0.0 | +0.0 | $0.040 | -99 | -73 | -63 |  | +0.0 | -99 | 0% |
| always:gpt-5.6-luna:medium | 72.5% | +0.0 | +0.0 | $0.087 | -98 | -77 | -75 |  | +0.0 | -98 | 0% |
| always:opus-5.5:low | 72.5% | +0.0 | +0.0 | $3.372 | -12 | -31 | -15 |  | +0.0 | -12 | 0% |
| always:opus-5.5:medium | 72.5% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| always:gpt-5.6-sol:none | 72.2% | -0.3 | -0.4 | $1.156 | -70 | -76 | -75 |  | -0.4 | -70 | 0% |
| routed:per_type@0.80 | 71.7% | -0.8 | -1.1 | $0.019 | -99 | -86 | -80 | ** QC | -2.3 | -99 | 100% |
| always:gpt-5.6-sol:low | 71.1% | -1.4 | -1.9 | $1.400 | -63 | -69 | -68 |  | -1.9 | -63 | 0% |
| always:gpt-5.6-sol:high | 70.8% | -1.7 | -2.3 | $1.625 | -57 | -66 | -47 |  | -2.3 | -57 | 0% |
| always:gpt-6-luna:high | 70.6% | -1.9 | -2.7 | $0.044 | -99 | -70 | -62 |  | -2.7 | -99 | 0% |
| always:gpt-5.6-sol:medium | 69.7% | -2.8 | -3.8 | $1.522 | -60 | -67 | -62 |  | -3.8 | -60 | 0% |
| always:haiku-4.5:off | 62.5% | -10.0 | -13.8 | $0.389 | -90 | -69 | -73 |  | -13.8 | -90 | 0% |
| always:haiku-4.5:budget_1024 | 61.7% | -10.8 | -14.9 | $0.768 | -80 | -40 | -30 |  | -14.9 | -80 | 0% |
| always:haiku-4.5:budget_4096 | 59.4% | -13.1 | -18.0 | $0.874 | -77 | -42 | -27 |  | -18.0 | -77 | 0% |
| always:nova-micro:none | 52.5% | -20.0 | -27.6 | $0.006 | -100 | -89 | -93 | ** QC | -27.6 | -100 | 100% |

Frozen curve (35 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:gpt-6-luna:low@1.00: dQ pp +6.1 [+2.2, +10.3]; dCost % -59 [-64.3, -52.5]; dP50 % -74 [-79.9, -59.5]; dP95 % -30 [-48.8, -5.3]
- routed:gpt-6-luna:medium@0.98: dQ pp +6.4 [+2.2, +10.6]; dCost % -72 [-77.1, -66.7]; dP50 % -65 [-73.6, -51.0]; dP95 % -30 [-47.0, -5.3]
- routed:gpt-6-luna:low@0.98: dQ pp +6.4 [+2.2, +10.8]; dCost % -62 [-67.4, -56.0]; dP50 % -74 [-79.9, -59.8]; dP95 % -30 [-49.0, -5.3]
- routed:per_type@1.00: dQ pp +1.9 [-2.2, +6.4]; dCost % -88 [-89.8, -85.4]; dP50 % -83 [-87.4, -72.5]; dP95 % -49 [-70.0, -39.9]
- routed:gpt-6-luna:low@0.94: dQ pp +5.3 [+1.1, +10.0]; dCost % -79 [-83.9, -74.7]; dP50 % -77 [-82.2, -64.9]; dP95 % -30 [-67.3, -5.3]
- routed:gpt-6-luna:low@0.96: dQ pp +6.1 [+1.9, +10.6]; dCost % -72 [-77.2, -67.1]; dP50 % -76 [-81.1, -62.5]; dP95 % -30 [-51.9, -5.3]
- routed:gpt-6-luna:medium@0.94: dQ pp +5.6 [+1.1, +10.0]; dCost % -76 [-80.9, -71.2]; dP50 % -69 [-75.5, -54.8]; dP95 % -30 [-47.7, -5.3]
- routed:gpt-6-luna:low@0.88: dQ pp +4.7 [+0.3, +9.7]; dCost % -89 [-92.7, -85.8]; dP50 % -78 [-82.8, -65.3]; dP95 % -67 [-78.8, -5.8]
- routed:gpt-6-luna:low@0.86: dQ pp +4.4 [+0.0, +9.2]; dCost % -93 [-95.2, -89.5]; dP50 % -78 [-82.8, -65.3]; dP95 % -69 [-79.3, -20.6]
- routed:gpt-6-luna:none@0.90: dQ pp +4.2 [-0.3, +8.9]; dCost % -86 [-89.4, -81.5]; dP50 % -80 [-84.8, -71.0]; dP95 % -41 [-77.8, -5.8]
- routed:gpt-6-luna:none@0.92: dQ pp +3.9 [-0.6, +8.6]; dCost % -83 [-87.2, -78.7]; dP50 % -80 [-84.8, -71.0]; dP95 % -40 [-73.7, -5.4]
- routed:gpt-6-luna:low@0.84: dQ pp +3.9 [-0.6, +8.9]; dCost % -94 [-96.3, -90.9]; dP50 % -78 [-82.8, -65.3]; dP95 % -70 [-80.2, -45.0]
- always:gpt-6-luna:low: dQ pp +3.3 [-1.4, +8.3]; dCost % -99 [-99.3, -99.2]; dP50 % -78 [-83.1, -66.0]; dP95 % -73 [-82.4, -65.6]
- routed:gpt-6-luna:none@0.88: dQ pp +3.6 [-0.8, +8.3]; dCost % -91 [-93.7, -87.4]; dP50 % -82 [-85.7, -71.7]; dP95 % -67 [-81.4, -5.8]
- routed:gpt-6-luna:none@0.86: dQ pp +2.5 [-2.2, +7.2]; dCost % -92 [-95.0, -88.9]; dP50 % -82 [-85.7, -71.7]; dP95 % -67 [-81.4, -5.8]
- routed:gpt-6-luna:none@0.84: dQ pp +2.2 [-2.5, +6.9]; dCost % -95 [-97.3, -92.7]; dP50 % -82 [-85.8, -72.2]; dP95 % -73 [-82.8, -6.0]
- routed:gpt-5.6-luna:low@0.94: dQ pp +1.9 [-2.5, +6.4]; dCost % -89 [-91.8, -85.1]; dP50 % -82 [-85.8, -72.2]; dP95 % -53 [-83.7, -5.8]
- always:gpt-6-luna:none: dQ pp +1.9 [-2.8, +6.7]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]
- always:gpt-5.6-luna:low: dQ pp +1.4 [-3.1, +5.8]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.80: dQ pp +1.4 [-3.1, +5.8]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.82: dQ pp +1.4 [-3.1, +5.8]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.84: dQ pp +1.4 [-3.1, +5.8]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.86: dQ pp +1.4 [-3.1, +5.8]; dCost % -98 [-98.1, -96.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.88: dQ pp +1.4 [-3.1, +5.8]; dCost % -97 [-97.8, -95.5]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:per_type@0.82: dQ pp -0.6 [-5.3, +4.2]; dCost % -99 [-99.5, -99.4]; dP50 % -86 [-89.3, -77.2]; dP95 % -79 [-86.4, -71.8]
- routed:per_type@0.84: dQ pp +0.0 [-4.7, +4.7]; dCost % -99 [-99.4, -99.3]; dP50 % -86 [-89.2, -77.2]; dP95 % -80 [-88.8, -73.6]
- routed:per_type@0.86: dQ pp +0.3 [-4.2, +5.3]; dCost % -99 [-99.3, -99.2]; dP50 % -86 [-89.5, -77.6]; dP95 % -80 [-88.0, -73.6]
- always:gpt-5.6-luna:none: dQ pp +0.6 [-3.9, +5.0]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.80: dQ pp +0.6 [-3.9, +5.0]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.82: dQ pp +0.6 [-3.9, +5.0]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.84: dQ pp +0.6 [-3.9, +5.0]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.86: dQ pp +0.6 [-3.9, +5.0]; dCost % -98 [-98.5, -97.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- routed:per_type@0.80: dQ pp -1.7 [-6.4, +3.3]; dCost % -99 [-99.5, -99.4]; dP50 % -86 [-89.5, -77.2]; dP95 % -79 [-86.4, -71.8]
- always:nova-micro:none: dQ pp -20.0 [-26.4, -13.9]; dCost % -100 [-99.9, -99.8]; dP50 % -89 [-91.8, -83.4]; dP95 % -93 [-94.4, -89.8]

Recommended (frozen with the curve): **always:gpt-6-luna:none** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick None

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell, 5 runner processes in parallel; global./us. inference profiles may serve from other regions. Warm-up calls excluded. Cascade latency excludes the learning-judge call (lower bound). p50/p95 only.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
