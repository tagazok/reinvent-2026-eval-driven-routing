"""The routers. One subpackage per generation, plus the code that replays or compares all of them.

    per_type/  before v1: four request types, static and dynamic (event-driven) policies, on the 360-item dev set
    v1/        40 dev items per dataset, criteria derived from prompts only; ARC + 8 datasets
    v2/        150 dev items per dataset, criteria derived from dev outcomes; same nine datasets
    v3/        lambda rule (cost per accuracy point) over Luna / Sonnet / Opus, Decider as judge; nine datasets

router_replay replays the frozen v2 / v3 routers at $0; live_routers and live_cascade pick the model per held-out
item for the live runs."""
