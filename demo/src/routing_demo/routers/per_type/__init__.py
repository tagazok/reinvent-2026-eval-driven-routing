"""Generation 0, before the dataset routers: four request types (faq, extraction, reasoning, out_of_scope) from the
local Decider, per-type static policies chosen by cross-validation on the 360-item dev set (select_policy, frontier,
no_nova), and the dynamic / event-driven router with a sampled judge (dynamic_router, event_router, events,
learning_judge, simulate, whatif). Design: demo/DYNAMIC_ROUTER.md. Frozen artefacts: data/generic/, data/*.dev*.json."""
