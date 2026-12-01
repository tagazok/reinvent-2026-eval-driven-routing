# Router v2: dev-only evidence at freeze time (150 dev items per dataset; no held-out read)

| dataset | final round | categories -> Opus | dev Luna | dev Opus | dev routed (fit, optimistic) | dev share to Opus | Luna-fail/Opus-pass caught | checks failed in final round |
|---|---|---|---|---|---|---|---|---|
| arc | r2 | 0/5 | 98.7% | 99.3% | 98.7% | 0% | 0/2 | none |
| squad | r2 | 3/4 | 70.7% | 88.0% | 87.3% | 95% | 28/30 | (a) one category holds 73% of dev items |
| ifeval | r1 | 4/5 | 80.0% | 95.3% | 94.7% | 91% | 23/24 | none |
| bcb | r1 | 5/5 | 51.7% | 93.2% | 93.2% | 100% | 61/61 | none |
| mmlupro | r1 | 3/5 | 75.3% | 96.0% | 96.0% | 82% | 31/33 | none |
| bbh | r1 | 4/5 | 72.7% | 97.3% | 96.7% | 95% | 38/39 | none |
| drop | r1 | 5/5 | 56.7% | 86.7% | 86.7% | 100% | 46/46 | none |
| clinc | r1 | 3/5 | 86.0% | 96.0% | 94.0% | 33% | 12/15 | none |
| banking77 | r1 | 4/5 | 75.3% | 86.0% | 85.3% | 91% | 18/19 | none |
