# Event-router what-ifs on DEV (offline replay, $0)

> DEV only, in-sample: configurations are chosen and scored on the same 360 dev items, so these numbers are optimistic. Not slide material until confirmed once on held-out with everything frozen.

## What-if table (dev stream, 360 requests; quality = GPT-5.6 Sol pass rate; cost = candidate + learning judge)

| config | quality | run $ | judge $ | cheap share | faq q / $ | extraction q / $ | reasoning q / $ | out_of_scope q / $ |
|---|---|---|---|---|---|---|---|---|
| always Nova Micro | 54.2% | 0.006 | 0.0000 | 100.0% | 83.1% / 0.001 | 52.5% / 0.003 | 30.1% / 0.001 | 53.3% / 0.001 |
| always Opus 5.5 | 83.3% | 3.582 | 0.0000 | 0.0% | 87.0% / 0.939 | 82.5% / 1.097 | 98.8% / 0.348 | 70.8% / 1.198 |
| static T=0.95 | 83.3% | 3.544 | 0.0000 | 1.4% | 87.0% / 0.939 | 82.5% / 1.097 | 98.8% / 0.348 | 70.8% / 1.160 |
| dynamic, gate on (=a: learning only on reasoning), filter OFF | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| dynamic, gate on, filter ON | 70.3% | 3.281 | 0.0025 | 20.6% | 87.0% / 0.939 | 82.5% / 1.097 | 42.2% / 0.085 | 70.8% / 1.160 |
| dynamic, gate OFF (learning on all 4 types), filter OFF | 58.1% | 0.986 | 0.0036 | 76.4% | 85.7% / 0.482 | 56.2% / 0.128 | 36.1% / 0.057 | 56.7% / 0.319 |
| (c) cap 0.70 step 0.05 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (c) cap 0.70 step 0.10 | 69.4% | 3.260 | 0.0005 | 22.2% | 87.0% / 0.939 | 82.5% / 1.097 | 38.6% / 0.064 | 70.8% / 1.160 |
| (c) cap 0.80 step 0.05 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (c) cap 0.80 step 0.10 | 69.4% | 3.260 | 0.0005 | 22.2% | 87.0% / 0.939 | 82.5% / 1.097 | 38.6% / 0.064 | 70.8% / 1.160 |
| (c) cap 0.90 step 0.05 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (c) cap 0.90 step 0.10 | 69.4% | 3.260 | 0.0005 | 22.2% | 87.0% / 0.939 | 82.5% / 1.097 | 38.6% / 0.064 | 70.8% / 1.160 |
| (c) cap 0.95 step 0.05 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (c) cap 0.95 step 0.10 | 69.4% | 3.260 | 0.0005 | 22.2% | 87.0% / 0.939 | 82.5% / 1.097 | 38.6% / 0.064 | 70.8% / 1.160 |
| (c) cap 0.70 FAST (step 0.10, cooldown 1, min 5, judge 30%) | 70.0% | 3.279 | 0.0011 | 20.6% | 87.0% / 0.939 | 82.5% / 1.097 | 41.0% / 0.083 | 70.8% / 1.160 |
| (c) cap 0.95 FAST (step 0.10, cooldown 1, min 5, judge 30%) | 78.3% | 3.455 | 0.0012 | 7.8% | 87.0% / 0.939 | 82.5% / 1.097 | 77.1% / 0.259 | 70.8% / 1.160 |
| (d) floor 1.00 x Opus(LJ) per type, cap 0.70 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (d) floor 1.00 x Opus(LJ) per type, cap 0.95 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (d) floor 0.95 x Opus(LJ) per type, cap 0.70 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| (d) floor 0.95 x Opus(LJ) per type, cap 0.95 | 68.9% | 3.253 | 0.0005 | 22.8% | 87.0% / 0.939 | 82.5% / 1.097 | 36.1% / 0.057 | 70.8% / 1.160 |
| cascade on reasoning only (gated), others static | 82.2% | 3.491 | 0.0031 | 6.4% | 87.0% / 0.939 | 82.5% / 1.097 | 94.0% / 0.295 | 70.8% / 1.160 |
| cascade on all 4 types (gate OFF) | 71.4% | 0.864 | 0.0242 | 70.3% | 81.8% / 0.133 | 58.8% / 0.322 | 94.0% / 0.295 | 57.5% / 0.114 |

Per-type columns are grouped by the Decider's predicted type (what the router sees).

## Candidate policies per type (dev; each policy applied to every type)

| policy | faq q / $ / cheap | extraction q / $ / cheap | reasoning q / $ / cheap | out_of_scope q / $ / cheap |
|---|---|---|---|---|
| always_small | 83.1% / 0.001 / 100.0% | 52.5% / 0.003 / 100.0% | 30.1% / 0.001 / 100.0% | 53.3% / 0.001 / 100.0% |
| always_large | 87.0% / 0.939 / 0.0% | 82.5% / 1.097 / 0.0% | 98.8% / 0.348 / 0.0% | 70.8% / 1.198 / 0.0% |
| static:0.5 | 85.7% / 0.442 / 54.5% | 55.0% / 0.043 / 95.0% | 32.5% / 0.046 / 96.4% | 55.8% / 0.272 / 80.0% |
| static:0.7 | 88.3% / 0.663 / 31.2% | 56.2% / 0.177 / 83.8% | 42.2% / 0.085 / 81.9% | 57.5% / 0.477 / 65.0% |
| static:0.8 | 88.3% / 0.795 / 16.9% | 63.7% / 0.444 / 61.3% | 83.1% / 0.256 / 27.7% | 60.8% / 0.607 / 54.2% |
| static:0.9 | 87.0% / 0.939 / 0.0% | 77.5% / 0.965 / 12.5% | 98.8% / 0.348 / 0.0% | 62.5% / 0.849 / 34.2% |
| static:0.95 | 87.0% / 0.939 / 0.0% | 82.5% / 1.097 / 0.0% | 98.8% / 0.348 / 0.0% | 70.8% / 1.160 / 4.2% |
| dynamic(cap .70) | 85.7% / 0.482 / 49.4% | 56.2% / 0.128 / 86.2% | 36.1% / 0.057 / 92.8% | 56.7% / 0.319 / 75.8% |
| dynamic(cap .95) | 85.7% / 0.482 / 49.4% | 56.2% / 0.128 / 86.2% | 36.1% / 0.057 / 92.8% | 56.7% / 0.319 / 75.8% |
| dynamic(cap .95, fast) | 85.7% / 0.408 / 57.1% | 68.8% / 0.719 / 36.2% | 77.1% / 0.259 / 27.7% | 60.0% / 0.545 / 58.3% |
| cascade | 81.8% / 0.133 / 87.0% | 58.8% / 0.322 / 73.8% | 94.0% / 0.295 / 21.7% | 57.5% / 0.114 / 90.8% |

(static grid 0.30-0.95 in steps of 0.05 is in whatif.dev.json; the table shows a subset.)

## Policy per type (composite): cheapest policy per type with quality >= REL x always-Opus on that type

| REL | gate | faq | extraction | reasoning | out_of_scope | composite quality | composite run $ |
|---|---|---|---|---|---|---|---|
| 1.00 | on | static:0.65 (88.3%) | always_large (82.5%) | static:0.85 (98.8%) | static:0.95 (70.8%) | 83.6% | 3.165 |
| 0.98 | on | static:0.45 (85.7%) | always_large (82.5%) | static:0.85 (98.8%) | static:0.95 (70.8%) | 83.1% | 2.935 |
| 0.95 | on | always_small (83.1%) | always_large (82.5%) | cascade (94.0%) | static:0.95 (70.8%) | 81.4% | 2.553 |
| 1.00 | off | static:0.65 (88.3%) | always_large (82.5%) | static:0.85 (98.8%) | static:0.95 (70.8%) | 83.6% | 3.165 |
| 0.98 | off | static:0.45 (85.7%) | always_large (82.5%) | static:0.85 (98.8%) | static:0.95 (70.8%) | 83.1% | 2.935 |
| 0.95 | off | always_small (83.1%) | always_large (82.5%) | cascade (94.0%) | static:0.95 (70.8%) | 81.4% | 2.553 |

Reference: static 83.3% / $3.544; always Opus 83.3% / $3.582.

## Decider confusion matrix (dev; rows = true dataset type, columns = predicted)

| true \ pred | faq | extraction | reasoning | out_of_scope |
|---|---|---|---|---|
| faq | 76 | 0 | 2 | 42 |
| extraction | 0 | 80 | 0 | 0 |
| reasoning | 0 | 0 | 80 | 0 |
| out_of_scope | 1 | 0 | 1 | 78 |

Misclassified: 46/360. Recommended composite routed by Decider type: 83.6% / $3.165; by true type (oracle): 82.8% / $3.027. Misclassified items served at 89.1% (1 on Nova Micro; Opus on the same items 87.0%).

## Decider confidence calibration (dev)

| conf bin | n | mean conf | type accuracy | Nova Micro pass |
|---|---|---|---|---|
| [0.0,0.5) | 66 | 0.34 | 62.1% | 75.8% |
| [0.5,0.6) | 19 | 0.55 | 68.4% | 68.4% |
| [0.6,0.7) | 38 | 0.65 | 81.6% | 57.9% |
| [0.7,0.8) | 87 | 0.76 | 94.3% | 40.2% |
| [0.8,0.9) | 99 | 0.85 | 97.0% | 51.5% |
| [0.9,1.0) | 51 | 0.93 | 100.0% | 47.1% |

ECE (confidence vs type correctness): 0.165

| true type | n | type acc | mean conf | Nova pass | AUC conf -> Nova pass | conf >= 0.8 | of which Nova fails |
|---|---|---|---|---|---|---|---|
| faq | 120 | 63.3% | 0.52 | 80.0% | 0.55 | 14 | 1 |
| extraction | 80 | 100.0% | 0.79 | 52.5% | 0.48 | 49 | 25 |
| reasoning | 80 | 100.0% | 0.76 | 30.0% | 0.59 | 23 | 13 |
| out_of_scope | 80 | 97.5% | 0.85 | 41.2% | 0.56 | 64 | 36 |
