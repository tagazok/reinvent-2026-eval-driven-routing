## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: Sol OR Opus passes (SENSITIVITY, not frozen). Latency source: clean.

Reference always-Opus 5.5 medium: quality 76.1%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:gpt-6-luna:none@1.00 | 84.2% | +8.1 | +10.6 | $2.245 | -41 | -59 | -26 | ** QC | +9.5 | -42 | 80% |
| routed:gpt-6-luna:low@1.00 | 83.9% | +7.8 | +10.2 | $2.036 | -47 | -69 | -26 | ** QC | +9.5 | -48 | 100% |
| routed:gpt-6-luna:low@0.98 | 83.3% | +7.2 | +9.5 | $1.863 | -51 | -71 | -30 | ** QC | +8.8 | -52 | 100% |
| routed:gpt-6-luna:low@0.96 | 82.8% | +6.7 | +8.8 | $1.792 | -53 | -73 | -30 | ** QC | +7.7 | -56 | 100% |
| routed:gpt-6-luna:medium@0.98 | 82.8% | +6.7 | +8.8 | $1.918 | -50 | -63 | -26 |  | +6.9 | -59 | 80% |
| routed:gpt-5.6-luna:high@0.98 | 82.5% | +6.4 | +8.4 | $1.900 | -50 | -63 | -30 |  | +6.9 | -54 | 60% |
| routed:gpt-6-luna:medium@0.96 | 82.2% | +6.1 | +8.0 | $1.405 | -63 | -64 | -30 | ** QC | +6.2 | -70 | 20% |
| routed:gpt-5.6-luna:high@0.96 | 81.9% | +5.8 | +7.7 | $1.549 | -59 | -67 | -37 | ** | +5.5 | -64 | 60% |
| routed:gpt-6-luna:none@0.94 | 81.7% | +5.6 | +7.3 | $1.656 | -57 | -78 | -30 | ** | +5.8 | -58 | 80% |
| routed:per_type@1.00 | 81.4% | +5.3 | +6.9 | $1.196 | -69 | -80 | -49 | ** QC | +5.5 | -72 | 80% |
| routed:gpt-6-luna:low@0.94 | 81.4% | +5.3 | +6.9 | $1.413 | -63 | -75 | -30 |  | +6.2 | -63 | 80% |
| routed:gpt-6-luna:medium@0.90 | 81.1% | +5.0 | +6.6 | $0.911 | -76 | -69 | -30 | ** QC | +4.7 | -78 | 0% |
| routed:gpt-6-luna:medium@0.92 | 81.1% | +5.0 | +6.6 | $0.911 | -76 | -69 | -30 | ** QC | +5.1 | -77 | 80% |
| routed:gpt-6-luna:medium@0.94 | 81.1% | +5.0 | +6.6 | $0.911 | -76 | -69 | -30 | ** QC | +6.2 | -74 | 100% |
| routed:gpt-6-luna:low@0.92 | 80.8% | +4.7 | +6.2 | $1.127 | -70 | -75 | -30 | ** | +6.2 | -71 | 100% |
| routed:gpt-6-luna:low@0.90 | 80.6% | +4.4 | +5.8 | $0.703 | -82 | -77 | -30 | ** QC | +5.8 | -79 | 80% |
| routed:gpt-5.6-luna:high@0.94 | 80.6% | +4.4 | +5.8 | $1.090 | -71 | -71 | -41 | ** | +5.5 | -69 | 60% |
| routed:per_type@0.98 | 80.3% | +4.2 | +5.5 | $0.723 | -81 | -80 | -48 | ** | +2.6 | -84 | 100% |
| routed:per_type@0.96 | 80.0% | +3.9 | +5.1 | $0.657 | -83 | -81 | -49 | ** QC | +1.5 | -88 | 60% |
| routed:gpt-6-luna:low@0.88 | 79.7% | +3.6 | +4.7 | $0.618 | -84 | -77 | -40 | ** QC | +5.5 | -82 | 60% |
| routed:gpt-6-luna:low@0.86 | 79.4% | +3.3 | +4.4 | $0.516 | -86 | -78 | -46 | ** QC | +4.0 | -87 | 40% |
| always:sonnet-5.5:high | 79.4% | +3.3 | +4.4 | $1.563 | -59 | -38 | -25 |  | +4.4 | -59 | 0% |
| routed:gpt-5.6-luna:none@0.96 | 79.4% | +3.3 | +4.4 | $1.607 | -58 | -81 | -30 | ** | +2.6 | -63 | 20% |
| routed:gpt-6-luna:low@0.84 | 79.2% | +3.1 | +4.0 | $0.394 | -90 | -78 | -67 | ** QC | +3.6 | -90 | 60% |
| routed:gpt-6-luna:none@0.88 | 79.2% | +3.1 | +4.0 | $0.614 | -84 | -80 | -40 | ** | +4.0 | -83 | 60% |
| routed:gpt-6-luna:low@0.82 | 78.9% | +2.8 | +3.6 | $0.328 | -91 | -78 | -67 | ** QC | +3.3 | -92 | 80% |
| routed:per_type@0.94 | 78.9% | +2.8 | +3.6 | $0.369 | -90 | -84 | -48 | ** | -0.4 | -95 | 20% |
| always:sonnet-5.5:low | 78.6% | +2.5 | +3.3 | $1.310 | -66 | -54 | -40 |  | +3.3 | -66 | 0% |
| always:gpt-6-luna:low | 78.3% | +2.2 | +2.9 | $0.029 | -99 | -78 | -73 | ** QC | +2.9 | -99 | 100% |
| routed:gpt-6-luna:low@0.80 | 78.3% | +2.2 | +2.9 | $0.029 | -99 | -78 | -73 | ** QC | +2.9 | -98 | 0% |
| routed:gpt-6-luna:none@0.86 | 78.3% | +2.2 | +2.9 | $0.389 | -90 | -82 | -67 | ** | +3.6 | -88 | 80% |
| always:gpt-5.6-terra:low | 78.3% | +2.2 | +2.9 | $0.726 | -81 | -74 | -67 |  | +2.9 | -81 | 0% |
| always:sonnet-5.5:medium | 78.3% | +2.2 | +2.9 | $1.322 | -65 | -57 | -34 |  | +2.9 | -65 | 0% |
| always:gpt-5.6-luna:high | 78.1% | +1.9 | +2.6 | $0.109 | -97 | -74 | -66 |  | +2.6 | -97 | 0% |
| routed:gpt-6-luna:none@0.84 | 78.1% | +1.9 | +2.6 | $0.323 | -92 | -82 | -67 | ** | +1.8 | -92 | 100% |
| always:gpt-5.6-terra:high | 78.1% | +1.9 | +2.6 | $0.837 | -78 | -72 | -63 |  | +2.6 | -78 | 0% |
| routed:gpt-5.6-luna:none@0.94 | 78.1% | +1.9 | +2.6 | $1.210 | -68 | -82 | -38 |  | +1.5 | -72 | 100% |
| routed:gpt-5.6-luna:none@0.92 | 77.8% | +1.7 | +2.2 | $1.059 | -72 | -83 | -41 |  | +0.4 | -79 | 60% |
| routed:gpt-6-luna:none@0.80 | 77.5% | +1.4 | +1.8 | $0.201 | -95 | -82 | -78 | ** | +1.1 | -97 | 40% |
| routed:gpt-6-luna:none@0.82 | 77.5% | +1.4 | +1.8 | $0.201 | -95 | -82 | -78 | ** | +1.5 | -94 | 100% |
| always:opus-5.5:high | 77.5% | +1.4 | +1.8 | $4.085 | +7 | -5 | +4 |  | +1.8 | +7 | 0% |
| always:opus-5.5:low | 77.2% | +1.1 | +1.5 | $3.372 | -12 | -31 | -15 |  | +1.5 | -12 | 0% |
| always:gpt-6-luna:none | 76.9% | +0.8 | +1.1 | $0.024 | -99 | -82 | -79 | ** QC | +1.1 | -99 | 100% |
| routed:per_type@0.92 | 76.9% | +0.8 | +1.1 | $0.148 | -96 | -84 | -70 | ** | -2.2 | -96 | 0% |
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
| routed:per_type@0.88 | 75.0% | -1.1 | -1.5 | $0.027 | -99 | -86 | -80 | ** | -3.3 | -98 | 20% |
| always:gpt-6-luna:medium | 75.0% | -1.1 | -1.5 | $0.040 | -99 | -73 | -63 |  | -1.5 | -99 | 0% |
| always:gpt-5.6-sol:high | 75.0% | -1.1 | -1.5 | $1.625 | -57 | -66 | -47 |  | -1.5 | -57 | 0% |
| routed:per_type@0.82 | 74.4% | -1.7 | -2.2 | $0.026 | -99 | -86 | -80 | ** | -2.6 | -99 | 100% |
| routed:per_type@0.84 | 74.4% | -1.7 | -2.2 | $0.026 | -99 | -86 | -80 | ** | -2.2 | -99 | 80% |
| routed:per_type@0.86 | 74.4% | -1.7 | -2.2 | $0.026 | -99 | -86 | -80 | ** | -1.8 | -99 | 80% |
| always:gpt-5.6-luna:medium | 74.2% | -1.9 | -2.6 | $0.087 | -98 | -77 | -75 |  | -2.6 | -98 | 0% |
| always:gpt-5.6-sol:none | 74.2% | -1.9 | -2.6 | $1.156 | -70 | -76 | -75 |  | -2.6 | -70 | 0% |
| always:gpt-5.6-sol:low | 74.2% | -1.9 | -2.6 | $1.400 | -63 | -69 | -68 |  | -2.6 | -63 | 0% |
| always:gpt-5.6-sol:medium | 73.6% | -2.5 | -3.3 | $1.522 | -60 | -67 | -62 |  | -3.3 | -60 | 0% |
| routed:per_type@0.80 | 73.3% | -2.8 | -3.6 | $0.020 | -99 | -86 | -79 | ** QC | -4.4 | -99 | 100% |
| always:gpt-6-luna:high | 73.1% | -3.1 | -4.0 | $0.044 | -99 | -70 | -62 |  | -4.0 | -99 | 0% |
| always:haiku-4.5:off | 65.6% | -10.6 | -13.9 | $0.389 | -90 | -69 | -73 |  | -13.9 | -90 | 0% |
| always:haiku-4.5:budget_1024 | 64.2% | -11.9 | -15.7 | $0.768 | -80 | -40 | -30 |  | -15.7 | -80 | 0% |
| always:haiku-4.5:budget_4096 | 64.2% | -11.9 | -15.7 | $0.874 | -77 | -42 | -27 |  | -15.7 | -77 | 0% |
| always:nova-micro:none | 54.7% | -21.4 | -28.1 | $0.006 | -100 | -89 | -93 | ** QC | -28.1 | -100 | 100% |

Frozen curve (42 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:gpt-6-luna:none@1.00: dQ pp +7.2 [+3.6, +11.1]; dCost % -42 [-48.1, -36.4]; dP50 % -60 [-71.7, -37.1]; dP95 % -26 [-39.5, +0.0]
- routed:gpt-6-luna:low@1.00: dQ pp +7.2 [+3.6, +11.1]; dCost % -48 [-54.4, -42.5]; dP50 % -69 [-78.7, -52.6]; dP95 % -30 [-48.7, -5.3]
- routed:gpt-6-luna:low@0.98: dQ pp +6.7 [+2.5, +10.6]; dCost % -52 [-58.2, -46.4]; dP50 % -71 [-79.0, -55.0]; dP95 % -30 [-48.7, -5.3]
- routed:gpt-6-luna:low@0.96: dQ pp +5.8 [+1.7, +10.0]; dCost % -56 [-61.5, -50.0]; dP50 % -73 [-79.8, -58.1]; dP95 % -30 [-49.1, -5.3]
- routed:gpt-6-luna:medium@0.98: dQ pp +5.3 [+1.1, +9.4]; dCost % -59 [-64.8, -52.7]; dP50 % -64 [-71.7, -47.1]; dP95 % -30 [-46.7, -5.3]
- routed:gpt-5.6-luna:high@0.98: dQ pp +5.3 [+1.9, +8.9]; dCost % -54 [-59.5, -48.3]; dP50 % -65 [-74.5, -47.9]; dP95 % -33 [-50.5, -5.4]
- routed:gpt-5.6-luna:high@0.96: dQ pp +4.2 [+0.6, +8.1]; dCost % -64 [-69.6, -58.4]; dP50 % -69 [-77.0, -53.4]; dP95 % -38 [-58.3, -5.4]
- routed:gpt-6-luna:none@0.94: dQ pp +4.4 [+0.3, +8.6]; dCost % -58 [-64.2, -52.7]; dP50 % -78 [-83.4, -63.7]; dP95 % -30 [-50.5, -5.3]
- routed:per_type@1.00: dQ pp +4.2 [+0.3, +8.1]; dCost % -72 [-76.2, -68.4]; dP50 % -80 [-86.1, -63.5]; dP95 % -49 [-66.8, -40.3]
- routed:gpt-6-luna:low@0.94: dQ pp +4.7 [+0.6, +9.2]; dCost % -63 [-68.7, -57.0]; dP50 % -75 [-80.5, -61.1]; dP95 % -30 [-54.3, -5.3]
- routed:gpt-6-luna:medium@0.92: dQ pp +3.9 [-0.3, +8.3]; dCost % -77 [-82.0, -72.7]; dP50 % -70 [-75.8, -55.7]; dP95 % -30 [-49.6, -5.3]
- routed:gpt-6-luna:medium@0.94: dQ pp +4.7 [+0.6, +9.2]; dCost % -74 [-78.6, -68.6]; dP50 % -68 [-74.7, -53.6]; dP95 % -30 [-47.7, -5.3]
- routed:gpt-6-luna:low@0.92: dQ pp +4.7 [+0.6, +9.2]; dCost % -71 [-76.8, -65.8]; dP50 % -76 [-81.2, -62.2]; dP95 % -30 [-57.7, -5.3]
- routed:gpt-6-luna:low@0.90: dQ pp +4.4 [+0.3, +8.9]; dCost % -79 [-84.0, -74.5]; dP50 % -76 [-81.7, -63.1]; dP95 % -30 [-58.8, -5.3]
- routed:gpt-5.6-luna:high@0.94: dQ pp +4.2 [+0.6, +7.8]; dCost % -69 [-74.9, -64.0]; dP50 % -71 [-77.7, -55.1]; dP95 % -41 [-63.5, -5.8]
- routed:per_type@0.98: dQ pp +1.9 [-2.2, +6.1]; dCost % -84 [-86.8, -82.0]; dP50 % -80 [-85.6, -68.4]; dP95 % -47 [-70.0, -36.6]
- routed:per_type@0.96: dQ pp +1.1 [-3.3, +5.3]; dCost % -88 [-90.2, -84.9]; dP50 % -81 [-87.0, -70.1]; dP95 % -48 [-69.2, -39.0]
- routed:gpt-6-luna:low@0.88: dQ pp +4.2 [-0.3, +8.6]; dCost % -82 [-86.5, -77.9]; dP50 % -77 [-82.2, -64.9]; dP95 % -30 [-67.3, -5.3]
- routed:gpt-6-luna:low@0.84: dQ pp +2.8 [-1.7, +7.5]; dCost % -90 [-92.9, -86.1]; dP50 % -78 [-82.8, -65.3]; dP95 % -67 [-78.8, -5.8]
- routed:gpt-6-luna:none@0.88: dQ pp +3.1 [-1.4, +7.5]; dCost % -83 [-86.6, -77.9]; dP50 % -79 [-84.1, -69.5]; dP95 % -41 [-74.7, -5.8]
- routed:gpt-6-luna:low@0.82: dQ pp +2.5 [-1.9, +7.2]; dCost % -92 [-94.5, -88.5]; dP50 % -78 [-82.8, -65.3]; dP95 % -67 [-78.8, -5.8]
- always:gpt-6-luna:low: dQ pp +2.2 [-2.5, +7.2]; dCost % -99 [-99.3, -99.2]; dP50 % -78 [-83.1, -66.0]; dP95 % -73 [-82.4, -65.6]
- routed:gpt-6-luna:none@0.86: dQ pp +2.8 [-1.7, +7.2]; dCost % -88 [-91.3, -83.8]; dP50 % -81 [-85.2, -71.2]; dP95 % -41 [-79.4, -5.8]
- routed:gpt-6-luna:none@0.84: dQ pp +1.4 [-3.1, +6.1]; dCost % -92 [-95.0, -88.9]; dP50 % -82 [-85.7, -71.7]; dP95 % -67 [-81.4, -5.8]
- routed:gpt-5.6-luna:none@0.94: dQ pp +1.1 [-3.3, +5.0]; dCost % -72 [-76.9, -66.6]; dP50 % -83 [-86.6, -74.8]; dP95 % -41 [-64.2, -5.8]
- routed:gpt-5.6-luna:none@0.92: dQ pp +0.3 [-4.2, +4.4]; dCost % -79 [-83.2, -74.3]; dP50 % -83 [-87.0, -75.8]; dP95 % -41 [-80.5, -5.8]
- routed:gpt-6-luna:none@0.82: dQ pp +1.1 [-3.3, +5.8]; dCost % -94 [-96.3, -91.1]; dP50 % -82 [-85.8, -72.2]; dP95 % -73 [-82.8, -6.0]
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
- routed:per_type@0.82: dQ pp -1.9 [-6.7, +2.8]; dCost % -99 [-99.4, -99.3]; dP50 % -86 [-89.2, -77.2]; dP95 % -80 [-88.8, -73.6]
- routed:per_type@0.84: dQ pp -1.7 [-6.4, +3.1]; dCost % -99 [-99.4, -99.2]; dP50 % -86 [-89.4, -77.2]; dP95 % -80 [-86.6, -73.6]
- routed:per_type@0.86: dQ pp -1.4 [-6.1, +3.1]; dCost % -99 [-99.4, -99.2]; dP50 % -86 [-89.4, -77.2]; dP95 % -80 [-86.6, -73.6]
- routed:per_type@0.80: dQ pp -3.3 [-8.1, +1.4]; dCost % -99 [-99.5, -99.4]; dP50 % -86 [-89.5, -77.2]; dP95 % -79 [-86.4, -71.8]
- always:nova-micro:none: dQ pp -21.4 [-27.5, -15.3]; dCost % -100 [-99.9, -99.8]; dP50 % -89 [-91.8, -83.4]; dP95 % -93 [-94.4, -89.8]

Recommended (frozen with the curve): **always:gpt-6-luna:none** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick None

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
