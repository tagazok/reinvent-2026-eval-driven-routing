# Superseded: ARC routed arm under the plan D Decider criteria (v1)

**Status: stopped and superseded on 2026-11-16. Not analysed. Kept only so the record is honest.**

These files are the routed-arm output of the ARC run under the FROZEN plan D Decider criteria
(`router.CRITERIA_DYNAMIC`, frozen hash `201743fe3dfe…f024c27`). Those criteria describe a
customer-support assistant (faq / extraction / reasoning / out_of_scope). On ARC science questions the
Decider labelled almost everything `out_of_scope`:

| set | Decider decisions | labels | routed answers saved |
|---|---|---|---|
| dev_arc | 40 | out_of_scope 38, reasoning 2 | 40 / 40 (all Sonnet) |
| heldout_arc | 300 | out_of_scope 287, reasoning 13 | **25 / 300** (all Sonnet), run stopped |

Luca stopped the routed run (2026-11-16, ~14:00 Europe/Rome) and decided to derive the Decider categories
automatically from the evaluation set ("update decider categories with a prior automated evaluation of
our evaluation set", then "Ok, let's try"). See `DATASETS-arc.md`, amendment 2026-11-16, and
`demo/derive_criteria.py`.

- `dev_arc/routed.json`: 40 routed dev answers, old criteria. Superseded.
- `heldout_arc/routed.json`: 25 of 300 routed held-out answers, old criteria. **Discarded, not analysed.**
  The held-out routed arm is re-run once, in full, under the v2 criteria.
- `router_decisions.dynamic.{dev_arc,heldout_arc}.json`: Decider decisions with the old criteria
  (computed on Luca's Mac, $0).

Spend is real and stays in `data/spend_ledger.jsonl`: `arc.dev_arc.routed` $0.0834 and
`arc.heldout_arc.routed` $0.1041 (the held-out figure includes the 10 discarded warmup calls and
in-flight answers that finished after the last checkpoint save, so it is higher than the sum of the
25 saved records, $0.0495). Ledger after the stop: $228.33 of $500.
