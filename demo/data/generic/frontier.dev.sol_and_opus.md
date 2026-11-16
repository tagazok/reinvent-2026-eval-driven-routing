## Quality / cost / latency vs always-Opus (dev, generic prompt)

Verdict: Sol AND Opus must both pass (SENSITIVITY, not frozen). Latency source: clean.

Reference always-Opus 5.5 medium: quality 68.6%, $3.811 per 360, p50 4.2 s, p95 9.3 s. dX % = relative change vs that reference; dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.

| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| routed:sonnet-5.5:medium@1.00 | 70.0% | +1.4 | +2.0 | $2.154 | -43 | -24 | -30 | ** QC | +1.2 | -44 | 40% |
| routed:sonnet-5.5:medium@0.94 | 69.4% | +0.8 | +1.2 | $1.905 | -50 | -30 | -34 | ** QC | -0.8 | -59 | 0% |
| routed:sonnet-5.5:medium@0.96 | 69.4% | +0.8 | +1.2 | $1.905 | -50 | -30 | -34 | ** QC | +0.4 | -52 | 60% |
| routed:sonnet-5.5:medium@0.98 | 69.4% | +0.8 | +1.2 | $1.905 | -50 | -30 | -34 | ** QC | +1.2 | -50 | 80% |
| routed:per_type@1.00 | 69.2% | +0.6 | +0.8 | $0.941 | -75 | -81 | -34 | ** QC | -6.1 | -80 | 100% |
| routed:gpt-5.6-terra:high@0.98 | 68.9% | +0.3 | +0.4 | $2.473 | -35 | -52 | -1 |  | -0.8 | -36 | 60% |
| routed:sonnet-5.5:low@0.94 | 68.6% | +0.0 | +0.0 | $1.892 | -50 | -33 | -37 | ** | -1.6 | -56 | 40% |
| routed:sonnet-5.5:low@0.96 | 68.6% | +0.0 | +0.0 | $1.892 | -50 | -33 | -37 | ** | -1.2 | -52 | 100% |
| routed:sonnet-5.5:low@0.98 | 68.6% | +0.0 | +0.0 | $1.892 | -50 | -33 | -37 | ** | +0.0 | -50 | 40% |
| always:opus-5.5:medium | 68.6% | +0.0 | +0.0 | $3.811 | +0 | +0 | +0 |  | +0.0 | +0 | 0% |
| routed:per_type@0.98 | 68.3% | -0.3 | -0.4 | $0.886 | -77 | -74 | -34 | ** QC | -5.3 | -82 | 100% |
| always:sonnet-5.5:high | 68.3% | -0.3 | -0.4 | $1.563 | -59 | -38 | -25 |  | -0.4 | -59 | 60% |
| routed:sonnet-5.5:high@0.80 | 68.3% | -0.3 | -0.4 | $1.563 | -59 | -38 | -25 |  | -0.4 | -59 | 60% |
| routed:nova-micro:none@0.98 | 68.3% | -0.3 | -0.4 | $2.481 | -35 | -59 | -16 |  | -2.4 | -35 | 80% |
| routed:per_type@0.96 | 67.8% | -0.8 | -1.2 | $0.618 | -84 | -69 | -47 | ** QC | -4.9 | -83 | 80% |
| always:sonnet-5.5:medium | 67.8% | -0.8 | -1.2 | $1.322 | -65 | -57 | -34 |  | -1.2 | -65 | 100% |
| routed:sonnet-5.5:medium@0.80 | 67.8% | -0.8 | -1.2 | $1.322 | -65 | -57 | -34 |  | -1.2 | -65 | 100% |
| always:opus-5.5:high | 67.8% | -0.8 | -1.2 | $4.085 | +7 | -5 | +4 |  | -1.2 | +7 | 0% |
| routed:gpt-5.6-terra:high@0.94 | 67.5% | -1.1 | -1.6 | $1.905 | -50 | -69 | -14 |  | -2.4 | -48 | 100% |
| always:opus-5.5:low | 67.5% | -1.1 | -1.6 | $3.372 | -12 | -31 | -15 |  | -1.6 | -12 | 0% |
| routed:per_type@0.94 | 67.2% | -1.4 | -2.0 | $0.573 | -85 | -80 | -41 | ** QC | -8.1 | -85 | 60% |
| always:sonnet-5.5:low | 66.9% | -1.7 | -2.4 | $1.310 | -66 | -54 | -40 |  | -2.4 | -66 | 80% |
| routed:sonnet-5.5:low@0.80 | 66.9% | -1.7 | -2.4 | $1.310 | -66 | -54 | -40 |  | -2.4 | -66 | 80% |
| routed:gpt-5.6-terra:high@0.90 | 66.7% | -1.9 | -2.8 | $1.414 | -63 | -72 | -20 |  | -2.8 | -61 | 60% |
| routed:gpt-6-luna:low@0.94 | 66.4% | -2.2 | -3.2 | $1.376 | -64 | -76 | -16 |  | -3.6 | -60 | 60% |
| routed:gpt-5.6-luna:low@0.94 | 65.8% | -2.8 | -4.0 | $1.213 | -68 | -81 | -16 |  | -4.9 | -70 | 100% |
| routed:gpt-5.6-luna:low@0.92 | 65.6% | -3.1 | -4.5 | $1.086 | -71 | -81 | -18 |  | -5.7 | -76 | 80% |
| routed:gpt-5.6-luna:none@0.94 | 65.3% | -3.3 | -4.9 | $1.450 | -62 | -83 | -16 | ** | -5.7 | -63 | 60% |
| routed:gpt-5.6-luna:low@0.90 | 65.0% | -3.6 | -5.3 | $0.985 | -74 | -81 | -18 |  | -6.9 | -78 | 80% |
| routed:gpt-5.6-terra:high@0.80 | 65.0% | -3.6 | -5.3 | $1.119 | -71 | -72 | -22 |  | -5.7 | -72 | 60% |
| routed:gpt-5.6-luna:none@0.92 | 64.7% | -3.9 | -5.7 | $1.056 | -72 | -85 | -16 | ** | -6.9 | -75 | 80% |
| routed:per_type@0.92 | 64.4% | -4.2 | -6.1 | $0.433 | -89 | -85 | -40 | ** QC | -10.1 | -90 | 20% |
| routed:gpt-5.6-luna:low@0.86 | 64.2% | -4.4 | -6.5 | $0.575 | -85 | -82 | -20 |  | -7.3 | -84 | 80% |
| always:gpt-5.6-terra:high | 64.2% | -4.4 | -6.5 | $0.837 | -78 | -72 | -63 | ** | -6.5 | -78 | 100% |
| routed:gpt-5.6-luna:none@0.90 | 64.2% | -4.4 | -6.5 | $0.935 | -75 | -85 | -16 | ** | -6.9 | -78 | 60% |
| routed:gpt-5.6-terra:none@0.86 | 64.2% | -4.4 | -6.5 | $1.046 | -73 | -80 | -22 |  | -8.5 | -76 | 60% |
| routed:per_type@0.90 | 63.9% | -4.7 | -6.9 | $0.283 | -93 | -85 | -70 | ** QC | -10.1 | -92 | 0% |
| routed:gpt-5.6-luna:low@0.84 | 63.6% | -5.0 | -7.3 | $0.509 | -87 | -82 | -20 |  | -9.3 | -92 | 60% |
| routed:per_type@0.86 | 63.3% | -5.3 | -7.7 | $0.242 | -94 | -75 | -74 | ** QC | -10.5 | -95 | 0% |
| routed:per_type@0.88 | 63.3% | -5.3 | -7.7 | $0.242 | -94 | -75 | -74 | ** QC | -9.3 | -93 | 40% |
| routed:gpt-5.6-luna:low@0.82 | 63.3% | -5.3 | -7.7 | $0.388 | -90 | -82 | -40 |  | -9.3 | -94 | 60% |
| routed:gpt-5.6-luna:none@0.88 | 63.3% | -5.3 | -7.7 | $0.787 | -79 | -85 | -18 | ** | -8.5 | -82 | 60% |
| always:gpt-5.6-terra:medium | 63.1% | -5.6 | -8.1 | $0.754 | -80 | -72 | -68 |  | -8.1 | -80 | 100% |
| routed:gpt-5.6-terra:medium@0.80 | 63.1% | -5.6 | -8.1 | $0.754 | -80 | -72 | -68 |  | -8.1 | -80 | 100% |
| routed:per_type@0.84 | 62.8% | -5.8 | -8.5 | $0.197 | -95 | -85 | -77 | ** QC | -11.7 | -96 | 0% |
| routed:gpt-5.6-luna:none@0.84 | 62.8% | -5.8 | -8.5 | $0.375 | -90 | -85 | -40 | ** | -9.3 | -93 | 60% |
| routed:gpt-5.6-luna:none@0.86 | 62.8% | -5.8 | -8.5 | $0.375 | -90 | -85 | -40 | ** | -9.3 | -86 | 60% |
| always:gpt-5.6-terra:low | 62.8% | -5.8 | -8.5 | $0.726 | -81 | -74 | -67 |  | -8.5 | -81 | 60% |
| always:gpt-5.6-terra:none | 62.5% | -6.1 | -8.9 | $0.588 | -85 | -81 | -77 | ** | -8.9 | -85 | 40% |
| routed:gpt-5.6-luna:none@0.82 | 62.2% | -6.4 | -9.3 | $0.200 | -95 | -85 | -85 | ** | -10.1 | -97 | 60% |
| always:gpt-5.6-luna:low | 61.9% | -6.7 | -9.7 | $0.074 | -98 | -82 | -82 | ** QC | -9.7 | -98 | 100% |
| routed:gpt-5.6-luna:low@0.80 | 61.9% | -6.7 | -9.7 | $0.074 | -98 | -82 | -82 | ** QC | -9.3 | -95 | 100% |
| routed:per_type@0.82 | 61.9% | -6.7 | -9.7 | $0.104 | -97 | -86 | -78 | ** | -12.1 | -98 | 0% |
| always:gpt-5.6-luna:high | 61.9% | -6.7 | -9.7 | $0.109 | -97 | -74 | -66 |  | -9.7 | -97 | 0% |
| always:gpt-5.6-sol:none | 61.9% | -6.7 | -9.7 | $1.156 | -70 | -76 | -75 |  | -9.7 | -70 | 0% |
| routed:per_type@0.80 | 61.7% | -6.9 | -10.1 | $0.041 | -99 | -82 | -80 | ** QC | -13.4 | -99 | 80% |
| always:gpt-5.6-luna:none | 61.7% | -6.9 | -10.1 | $0.061 | -98 | -85 | -86 | ** | -10.1 | -98 | 100% |
| routed:gpt-5.6-luna:none@0.80 | 61.7% | -6.9 | -10.1 | $0.061 | -98 | -85 | -86 | ** | -10.1 | -97 | 60% |
| always:gpt-6-luna:low | 60.3% | -8.3 | -12.1 | $0.029 | -99 | -78 | -73 | ** QC | -12.1 | -99 | 100% |
| always:gpt-5.6-sol:low | 60.3% | -8.3 | -12.1 | $1.400 | -63 | -69 | -68 |  | -12.1 | -63 | 0% |
| always:gpt-5.6-luna:medium | 60.0% | -8.6 | -12.6 | $0.087 | -98 | -77 | -75 |  | -12.6 | -98 | 0% |
| always:gpt-5.6-sol:high | 59.4% | -9.2 | -13.4 | $1.625 | -57 | -66 | -47 |  | -13.4 | -57 | 0% |
| always:gpt-6-luna:none | 59.2% | -9.4 | -13.8 | $0.024 | -99 | -82 | -79 | ** QC | -13.8 | -99 | 100% |
| always:gpt-5.6-sol:medium | 59.2% | -9.4 | -13.8 | $1.522 | -60 | -67 | -62 |  | -13.8 | -60 | 0% |
| always:gpt-6-luna:high | 57.5% | -11.1 | -16.2 | $0.044 | -99 | -70 | -62 |  | -16.2 | -99 | 0% |
| always:gpt-6-luna:medium | 57.2% | -11.4 | -16.6 | $0.040 | -99 | -73 | -63 |  | -16.6 | -99 | 0% |
| always:haiku-4.5:budget_1024 | 54.4% | -14.2 | -20.6 | $0.768 | -80 | -40 | -30 |  | -20.6 | -80 | 0% |
| always:haiku-4.5:off | 53.3% | -15.3 | -22.3 | $0.389 | -90 | -69 | -73 |  | -22.3 | -90 | 0% |
| always:haiku-4.5:budget_4096 | 52.2% | -16.4 | -23.9 | $0.874 | -77 | -42 | -27 |  | -23.9 | -77 | 0% |
| always:nova-micro:none | 33.6% | -35.0 | -51.0 | $0.006 | -100 | -89 | -93 | ** QC | -51.0 | -100 | 100% |

Frozen curve (60 points, OOF front share >= 50%, always-Opus always included), out-of-fold 95% CIs vs always-Opus:

- routed:sonnet-5.5:medium@0.96: dQ pp +0.3 [-1.9, +2.5]; dCost % -52 [-55.2, -48.0]; dP50 % -42 [-54.6, -20.8]; dP95 % -34 [-47.7, -21.4]
- routed:sonnet-5.5:medium@0.98: dQ pp +0.8 [-1.1, +2.8]; dCost % -50 [-53.6, -46.4]; dP50 % -30 [-48.3, -9.1]; dP95 % -34 [-47.7, -21.4]
- routed:per_type@1.00: dQ pp -4.2 [-8.1, -0.6]; dCost % -80 [-82.8, -76.3]; dP50 % -81 [-85.4, -69.3]; dP95 % -41 [-60.6, -19.4]
- routed:gpt-5.6-terra:high@0.98: dQ pp -0.6 [-3.1, +1.9]; dCost % -36 [-41.1, -32.0]; dP50 % -54 [-69.0, -33.4]; dP95 % -10 [-32.4, +0.0]
- routed:sonnet-5.5:low@0.96: dQ pp -0.8 [-3.3, +1.4]; dCost % -52 [-55.6, -48.6]; dP50 % -33 [-51.7, -12.4]; dP95 % -37 [-45.4, -24.6]
- routed:haiku-4.5:budget_4096@1.00: dQ pp -0.8 [-2.8, +1.4]; dCost % -34 [-38.9, -28.9]; dP50 % -38 [-50.4, -9.6]; dP95 % -16 [-42.0, +0.0]
- always:opus-5.5:medium: dQ pp +0.0 [+0.0, +0.0]; dCost % +0 [+0.0, +0.0]; dP50 % +0 [+0.0, +0.0]; dP95 % +0 [+0.0, +0.0]
- routed:per_type@0.98: dQ pp -3.6 [-7.5, +0.0]; dCost % -82 [-85.1, -79.1]; dP50 % -78 [-83.0, -65.8]; dP95 % -41 [-60.3, -19.4]
- always:sonnet-5.5:high: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.80: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.82: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.84: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.86: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.88: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:sonnet-5.5:high@0.90: dQ pp -0.3 [-3.1, +2.5]; dCost % -59 [-60.2, -57.8]; dP50 % -38 [-51.7, -17.6]; dP95 % -25 [-41.5, -12.8]
- routed:nova-micro:none@0.98: dQ pp -1.7 [-4.4, +1.1]; dCost % -35 [-40.1, -28.9]; dP50 % -60 [-69.3, -35.5]; dP95 % -16 [-35.6, +0.0]
- routed:per_type@0.96: dQ pp -3.3 [-7.2, +0.3]; dCost % -83 [-85.8, -79.3]; dP50 % -77 [-82.6, -62.6]; dP95 % -38 [-61.8, -12.2]
- always:sonnet-5.5:medium: dQ pp -0.8 [-3.6, +1.7]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.80: dQ pp -0.8 [-3.6, +1.7]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.82: dQ pp -0.8 [-3.6, +1.7]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.84: dQ pp -0.8 [-3.6, +1.7]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:sonnet-5.5:medium@0.86: dQ pp -0.8 [-3.6, +1.7]; dCost % -65 [-66.3, -64.3]; dP50 % -57 [-64.2, -34.5]; dP95 % -34 [-49.3, -21.4]
- routed:gpt-5.6-terra:high@0.94: dQ pp -1.7 [-4.4, +1.1]; dCost % -48 [-52.6, -43.5]; dP50 % -61 [-72.7, -38.4]; dP95 % -14 [-34.7, +0.0]
- routed:per_type@0.94: dQ pp -5.6 [-9.4, -1.4]; dCost % -85 [-88.3, -81.7]; dP50 % -79 [-84.5, -67.5]; dP95 % -41 [-68.3, -12.9]
- always:sonnet-5.5:low: dQ pp -1.7 [-4.4, +1.1]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.80: dQ pp -1.7 [-4.4, +1.1]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.82: dQ pp -1.7 [-4.4, +1.1]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.84: dQ pp -1.7 [-4.4, +1.1]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:sonnet-5.5:low@0.86: dQ pp -1.7 [-4.4, +1.1]; dCost % -66 [-66.6, -64.6]; dP50 % -54 [-61.3, -35.4]; dP95 % -40 [-47.4, -24.8]
- routed:gpt-5.6-terra:high@0.90: dQ pp -1.9 [-4.7, +0.8]; dCost % -61 [-64.7, -57.1]; dP50 % -71 [-76.3, -53.1]; dP95 % -18 [-47.9, -3.2]
- routed:gpt-6-luna:low@0.94: dQ pp -2.5 [-5.0, +0.0]; dCost % -60 [-66.0, -54.3]; dP50 % -76 [-81.4, -63.0]; dP95 % -14 [-35.6, +0.0]
- routed:gpt-5.6-luna:low@0.94: dQ pp -3.3 [-6.1, -0.6]; dCost % -70 [-74.8, -64.2]; dP50 % -81 [-85.0, -71.3]; dP95 % -18 [-46.9, -3.0]
- routed:gpt-5.6-luna:low@0.92: dQ pp -3.9 [-6.7, -0.8]; dCost % -76 [-80.6, -70.9]; dP50 % -81 [-85.3, -71.4]; dP95 % -20 [-53.5, -3.0]
- routed:gpt-5.6-luna:none@0.94: dQ pp -3.9 [-6.9, -0.8]; dCost % -63 [-68.1, -57.3]; dP50 % -83 [-87.0, -76.1]; dP95 % -16 [-41.5, -1.1]
- routed:gpt-5.6-luna:low@0.90: dQ pp -4.7 [-7.8, -1.7]; dCost % -78 [-82.7, -73.5]; dP50 % -81 [-85.6, -72.0]; dP95 % -20 [-76.8, -3.1]
- routed:gpt-5.6-terra:high@0.80: dQ pp -3.9 [-7.2, -0.6]; dCost % -72 [-75.0, -69.5]; dP50 % -72 [-77.1, -57.8]; dP95 % -44 [-72.4, -10.0]
- routed:gpt-5.6-luna:none@0.92: dQ pp -4.7 [-7.8, -1.7]; dCost % -75 [-79.5, -69.3]; dP50 % -85 [-87.9, -76.8]; dP95 % -16 [-44.3, -1.1]
- routed:gpt-5.6-luna:low@0.86: dQ pp -5.0 [-8.1, -1.9]; dCost % -84 [-88.0, -80.2]; dP50 % -82 [-85.8, -72.2]; dP95 % -20 [-81.8, -3.1]
- routed:gpt-5.6-luna:low@0.88: dQ pp -4.4 [-7.5, -1.4]; dCost % -82 [-85.6, -77.2]; dP50 % -81 [-85.6, -72.0]; dP95 % -20 [-76.8, -3.1]
- always:gpt-5.6-terra:high: dQ pp -4.4 [-7.8, -1.1]; dCost % -78 [-79.3, -76.8]; dP50 % -72 [-77.1, -57.8]; dP95 % -63 [-73.5, -40.2]
- routed:gpt-5.6-luna:none@0.90: dQ pp -4.7 [-7.8, -1.7]; dCost % -78 [-82.6, -73.4]; dP50 % -85 [-88.2, -77.2]; dP95 % -16 [-45.4, -1.1]
- routed:gpt-5.6-terra:none@0.86: dQ pp -5.8 [-9.4, -2.2]; dCost % -76 [-78.8, -72.4]; dP50 % -80 [-84.1, -70.0]; dP95 % -34 [-78.4, -8.5]
- routed:gpt-5.6-terra:none@0.88: dQ pp -5.3 [-8.9, -1.9]; dCost % -70 [-73.6, -65.6]; dP50 % -80 [-84.1, -70.0]; dP95 % -22 [-75.2, -5.9]
- routed:gpt-5.6-luna:low@0.84: dQ pp -6.4 [-9.7, -3.1]; dCost % -92 [-94.6, -89.2]; dP50 % -82 [-86.1, -72.6]; dP95 % -75 [-85.0, -9.0]
- routed:gpt-5.6-luna:low@0.82: dQ pp -6.4 [-9.7, -3.1]; dCost % -94 [-96.1, -91.7]; dP50 % -82 [-86.1, -72.6]; dP95 % -80 [-85.4, -12.3]
- routed:gpt-5.6-luna:none@0.88: dQ pp -5.8 [-9.2, -2.5]; dCost % -82 [-85.9, -77.3]; dP50 % -85 [-88.2, -77.2]; dP95 % -18 [-59.2, -3.0]
- always:gpt-5.6-terra:medium: dQ pp -5.6 [-8.9, -2.2]; dCost % -80 [-81.3, -79.1]; dP50 % -72 [-77.2, -59.4]; dP95 % -68 [-75.0, -61.3]
- routed:gpt-5.6-terra:medium@0.80: dQ pp -5.6 [-8.9, -2.2]; dCost % -80 [-81.3, -79.1]; dP50 % -72 [-77.2, -59.4]; dP95 % -68 [-75.0, -61.3]
- routed:gpt-5.6-luna:none@0.84: dQ pp -6.4 [-9.7, -3.1]; dCost % -93 [-95.3, -90.2]; dP50 % -85 [-88.5, -77.3]; dP95 % -80 [-88.5, -9.5]
- routed:gpt-5.6-luna:none@0.86: dQ pp -6.4 [-9.7, -3.1]; dCost % -86 [-90.1, -82.5]; dP50 % -85 [-88.5, -77.3]; dP95 % -20 [-85.0, -4.5]
- always:gpt-5.6-terra:low: dQ pp -5.8 [-9.2, -2.2]; dCost % -81 [-82.0, -79.8]; dP50 % -74 [-78.4, -60.0]; dP95 % -67 [-76.9, -60.0]
- routed:gpt-5.6-luna:none@0.82: dQ pp -6.9 [-10.6, -3.6]; dCost % -97 [-98.0, -94.8]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -81.8]
- always:gpt-5.6-luna:low: dQ pp -6.7 [-10.3, -3.3]; dCost % -98 [-98.2, -97.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -82 [-86.6, -77.8]
- routed:gpt-5.6-luna:low@0.80: dQ pp -6.4 [-9.7, -3.1]; dCost % -95 [-96.7, -92.9]; dP50 % -82 [-86.1, -72.6]; dP95 % -81 [-85.8, -22.0]
- routed:per_type@0.80: dQ pp -9.2 [-13.3, -5.3]; dCost % -99 [-99.2, -99.1]; dP50 % -84 [-87.9, -74.5]; dP95 % -75 [-84.2, -68.5]
- always:gpt-5.6-luna:none: dQ pp -6.9 [-10.6, -3.6]; dCost % -98 [-98.5, -98.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -83.6]
- routed:gpt-5.6-luna:none@0.80: dQ pp -6.9 [-10.6, -3.6]; dCost % -97 [-98.1, -95.3]; dP50 % -85 [-88.5, -77.3]; dP95 % -86 [-89.6, -81.8]
- always:gpt-6-luna:low: dQ pp -8.3 [-11.9, -4.7]; dCost % -99 [-99.3, -99.2]; dP50 % -78 [-83.1, -66.0]; dP95 % -73 [-82.4, -65.6]
- always:gpt-6-luna:none: dQ pp -9.4 [-13.3, -5.6]; dCost % -99 [-99.4, -99.3]; dP50 % -82 [-85.8, -72.2]; dP95 % -79 [-84.4, -73.5]
- always:nova-micro:none: dQ pp -35.0 [-40.8, -29.2]; dCost % -100 [-99.9, -99.8]; dP50 % -89 [-91.8, -83.4]; dP95 % -93 [-94.4, -89.8]

Recommended (frozen with the curve): **routed:sonnet-5.5:medium@0.96** (cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)); pick {'faq': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small'), 'extraction': ('sonnet-5.5:medium+ministral-3-14b:none', 'static:0.9'), 'reasoning': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small'), 'out_of_scope': ('sonnet-5.5:medium+ministral-3-14b:none', 'always_small')}

- DEV only; held-out not opened. The curve is selected here and frozen before held-out.
- rel only traces the curve; it is not a quality margin and no point is chosen by a margin.
- Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).
- Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.
- Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.
- The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity).
- Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, 10 warm-up calls discarded, 80 measured dev items (20 per slice, seeded); quality and cost use all 360 items.
