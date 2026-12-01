"""Router v3: the local Decider as a free judge of the 150 dev answers (ds_v3_judge), audited against ground truth,
then a lambda rule (cost per accuracy point) over Luna / Sonnet / Opus per v2 category (ds_v3). Lambda is the dial.

Pre-registration: docs/routers/ROUTER-V3.md. Frozen artefacts: data/frozen_router.<ds>.router_v3.json,
data/judge_rubric.v3.json, audit data/summary/judge_audit_v3.*, held-out results data/<ds>/heldout_<ds>.result.v3.json."""
