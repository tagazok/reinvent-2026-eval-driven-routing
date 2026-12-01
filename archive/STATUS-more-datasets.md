# More datasets: run status (16 Nov 2026, ~16:45 Europe/Rome)

Paths below are from the repo root, where this note lived. The finished table is `../RESULTS-more-datasets.md`.

Pre-registrations: DATASETS-{squad,ifeval,bigcodebench,mmlupro,bbh,drop,hotpotqa,intents}.md, each committed before
any answer of that dataset. Results: `demo/data/<ds>/heldout_<ds>.result.json` (`ds_run.py analyse`).

## Routed done (frozen routers bfa56b9, committed before any routed answer)

| dataset | Luna | Opus | Sonnet | routed | routed vs Opus | to Opus | dataset spend |
|---|---|---|---|---|---|---|---|
| SQuAD 2.0 (300) | 67.0% | 88.0% | 77.0% | 80.7% (75.8–84.7) | −7.3 pp (−11.3, −3.7), cost −40% | 169/300 | $3.70 |
| IFEval (300) | 85.0% | 94.0% | 87.7% | 88.0% (83.8–91.2) | −6.0 pp (−9.7, −2.3), cost −72% | 99/300 | $13.21 (cap $25) |
| BigCodeBench (297 scorable) | 49.2% | 92.9% | 66.7% | 88.9% (84.8–92.0) | −4.0 pp (−7.4, −0.7), cost −13% | 251/297 | $16.41 (cap $25) |

## Batch 2: all done (routers frozen in b7d1b9b); see ../RESULTS-more-datasets.md

MMLU-Pro, BBH, DROP, CLINC150, Banking77: dev + held-out always-arms done (each projected ≤ $10 from measured dev
cost). HotpotQA: dev only, STOPPED (projects $11.81 > $10). GPQA skipped (gated). Bundles: `bundles/<ds>_decider.tgz` under the repo root.
