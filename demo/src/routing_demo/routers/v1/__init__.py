"""Router v1: 40 dev items per dataset, Decider criteria derived from the dev prompts only, then frozen.

Datasets: ARC (arc_run, derive_criteria) and SQuAD 2.0, IFEval, BigCodeBench, MMLU-Pro, BBH, DROP, CLINC150,
Banking77 (ds_run, ds_criteria). Cheap tier or Opus per category. Frozen artefacts: data/frozen_router.<ds>.json,
data/criteria.<ds>.json, held-out results data/<ds>/heldout_<ds>.result.json."""
