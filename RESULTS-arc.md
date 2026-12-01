# ARC results (AI2 ARC Easy + Challenge, 16 Nov 2026)

Source of truth: `demo/data/arc/heldout_arc/result.arc_v2.json` (written by `arc_run.py analyse --criteria v2 --set heldout_arc`) and the per-item records in `demo/data/arc/{dev_arc,heldout_arc}/`. Pre-registration and amendments: [DATASETS-arc.md](docs/datasets/DATASETS-arc.md) (sections 6 and 6b). Scoring: multiple-choice exact match on the 'Final answer: <letter>' line, no judge.

Router: ARC v2 frozen config `7440637c548cc57adcc03950f20b14dabb82d13188140612def54b18fe977511` (criteria derived from dev only; cheap tier GPT-6 Luna none, strong tier Opus 5.5 medium; rule: Luna unless Opus beat Luna on the category's dev items by more than one; no confidence cutoff). Plan D frozen config `201743fe…f024c27` untouched.

## Held-out (300 items: 150 Easy, 150 Challenge, official test split, run once)

| arm | correct | accuracy | Wilson 95% CI | answers USD | USD / answer | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| routed v2 (Luna / Opus) | 292/300 | 97.33% | 94.83–98.64% | $0.0094 | $0.000031 | 548 | 960 |
| always-Luna (GPT-6 Luna, none) | 292/300 | 97.33% | 94.83–98.64% | $0.0094 | $0.000031 | 559 | 1077 |
| always-Opus 5.5 medium | 299/300 | 99.67% | 98.14–99.94% | $1.2527 | $0.004176 | 2155 | 3262 |
| always-Sonnet 5.5 medium (extra baseline) | 300/300 | 100.00% | 98.74–100.00% | $0.5239 | $0.001746 | 1519 | 2277 |

Paired bootstrap (2,000 resamples, 95% CI):

| comparison | Δ accuracy (pp) | CI | Δ answer cost | CI | Δ p50 latency | CI |
|---|---|---|---|---|---|---|
| routed vs opus | -2.33 | [-4.33, -0.67] | -99.25% | [-99.28, -99.22]% | -74.6% | [-75.8, -73.8]% |
| routed vs luna | +0.00 | [-1.67, +1.67] | -0.01% | [-1.46, +1.51]% | -2.0% | [-5.8, +0.9]% |
| routed vs sonnet | -2.67 | [-4.67, -1.00] | -98.21% | [-98.26, -98.16]% | -63.9% | [-65.4, -62.7]% |
| luna vs opus | -2.33 | [-4.33, -0.67] | -99.25% | [-99.28, -99.22]% | -74.1% | [-75.3, -73.0]% |
| sonnet vs opus | +0.33 | [+0.00, +1.00] | -58.18% | [-59.70, -56.62]% | -29.5% | [-32.8, -27.1]% |

Routing split (Decider v2 label → tier) and accuracy per label:

| label | items | tier | routed correct | always-Luna correct | always-Opus correct |
|---|---|---|---|---|---|
| calculation_inference | 5 | Luna | 5 | 5 | 5 |
| concept_application | 147 | Luna | 139 | 140 | 147 |
| elimination_reasoning | 12 | Luna | 12 | 12 | 12 |
| factual_recall | 136 | Luna | 136 | 135 | 135 |

Share to Luna: 300/300; to Opus: 0/300. No answer hit max_tokens in any arm.

By subset (accuracy): ARC-Easy: routed 98.00%, luna 97.33%, opus 100.00%, sonnet 100.00%; ARC-Challenge: routed 96.67%, luna 97.33%, opus 99.33%, sonnet 100.00%

## Dev (40 items: 20 Easy, 20 Challenge)

| arm | correct | answers USD |
|---|---|---|
| routed v2 | 39/40 | $0.0013 |
| always-Luna | 39/40 | $0.0013 |
| always-Opus | 40/40 | $0.1592 |
| always-Sonnet | 39/40 | $0.0694 |

## What it means

- On the dev evidence no v2 category cleared the 'Opus better by more than one item' margin, so the frozen router sends every request to Luna. Routed v2 is, in practice, a second always-Luna run: same accuracy, same cost.
- Luna is about 99% cheaper and ~74% faster (p50) than always-Opus, and loses 2.3 pp of accuracy on held-out; the CI excludes zero.
- All 8 routed misses are in `concept_application`, where always-Opus got 147/147. The dev set had no Luna miss in that category (16/16), so the dev-only rule could not see it. This is a held-out observation and must not be used to re-tune the ARC router.
- ARC is near the ceiling for the strong models (Sonnet 300/300, Opus 299/300), so routing on ARC can only trade accuracy for cost.

## Spend (ledger `demo/data/spend_ledger.jsonl`)

| step | USD |
|---|---|
| arc.dev_arc.sonnet | 0.0855 |
| arc.dev_arc.opus | 0.1958 |
| arc.heldout_arc.sonnet | 0.5403 |
| arc.heldout_arc.opus | 1.2895 |
| arc.dev_arc.routed | 0.0834 |
| arc.heldout_arc.routed | 0.1041 |
| arc.derive_criteria.v2 | 0.0128 |
| arc.dev_arc.luna | 0.0016 |
| arc.heldout_arc.luna | 0.0097 |
| arc.dev_arc.routed.v2 | 0.0016 |
| arc.heldout_arc.routed.v2 | 0.0097 |
| **total ARC (since 16 Nov, ledger start $226.03)** | **2.3341** |

Ledger now $299.16 of $700 (exact sum of `demo/data/spend_ledger.jsonl`: 299.16380401). After the ARC run on 16 Nov 2026 the ledger stood at $228.36. `arc.dev_arc.routed` / `arc.heldout_arc.routed` are the superseded v1-criteria routed run (see `demo/data/arc/superseded_criteria_v1/`).
