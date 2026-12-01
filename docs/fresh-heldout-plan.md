# Fresh held-out sample (heldout_v2) — PREPARED, NOT RUN

Status: **PREPARED, NOT RUN. No spend.** Needs Luca's approval before any paid call. `config.json` and
`DECISIONS.md` are unchanged; no configuration is frozen by this note.

## Why

`demo/data/heldout_v1.jsonl` (1,350 items, seed 20261202) was evaluated once on 31 Oct 2026, and configurations
were chosen afterwards. It is no longer a clean held-out set. `heldout_v2` is a fresh sample of the same shape drawn
only from test-split items that have never been used.

## The sample

Built by the existing builder, with a new mode: `uv run --group data python demo/data/build_heldout.py --fresh`
(`--fresh --check` rebuilds it in memory and compares byte for byte). Output: `demo/data/heldout_v2.jsonl` and
`demo/data/heldout_v2.manifest.json`. v1, dev and live50 are read and never rewritten (a test checks their sha256
against the v1 manifest).

- **Seed `20261102`** (`FRESH_SEED`, the date it was prepared; fixed before any v2 result exists). RNG stream per
  source: `f"{seed}:{source}:test:fresh"`.
- Same pinned Hugging Face revisions and sha256 as v1, **test splits only**. Same stratification as v1.

| Source → slice | v1 | v2 (asked → got) | Unused test pool after exclusions | Stratification (same as v1) |
|---|---|---|---|---|
| Banking77 → faq | 450 | 450 → **450** | 2,625 | 77 intents × 5–6 |
| CLINC150 `plus` oos → out_of_scope | 300 | 300 → **300** | 700 | random |
| GSM8K `main` → reasoning | 300 | 300 → **300** | 1,019 | by # steps 100 / 83 / 66 / 51 |
| CUAD → extraction | 300 | 300 → **300** | 3,882 QA rows (1,004 with a clause) before the excerpt-overlap filter | 240 with clause / 60 without, 41 categories, ≤ 5 per contract (82 contracts) |
| **Total** | 1,350 | **1,350**, no shortfall | | 759 clusters |

IDs are `ho2-<src>-NNNN`, `set = "heldout_v2"`, `split = "test"`. The set is registered in `demo/src/routing_demo/core/evalsets.py` as
`heldout_v2` (with its own `benchmark.heldout_v2.json` / `router_decisions.heldout_v2.json` outputs, not created).

## What is excluded and how it is checked

Excluded from the pool before sampling: every heldout_v1 item **by source id and by normalized text**, every dev
and live50 text. For CUAD, also any excerpt whose character span **overlaps a v1 excerpt of the same contract**
(positive rows whose window would overlap are dropped; no-clause rows draw their random window only among the
positions that avoid every v1 excerpt), so no contract text shown in v1 is shown again.

Overlap check (builder at build time, and `demo/tests/test_fresh_heldout.py` on every test run). All **0**:

| Check | Result |
|---|---|
| v2 × heldout_v1, source id | 0 |
| v2 × heldout_v1, normalized text | 0 |
| v2 × heldout_v1, CUAD excerpt span overlap | 0 |
| v2 × dev, source id | 0 |
| v2 × dev, normalized text | 0 |
| v2 × dev, CUAD contracts | 0 |
| v2 × live50, normalized text | 0 |
| v2 internal duplicates (text / source id) | 0 / 0 |
| v2 rows not from a test split | 0 |

Normalized text = lowercase, alphanumerics only, single spaces (`build_heldout.norm`).

Caveat: CUAD's test split has only 102 contracts and v1 already used 97 of them, so **77 of v2's 82 CUAD contracts
also appeared in v1**, with a different clause category (different QA id) and a non-overlapping excerpt. Strict
contract-level disjointness would leave only 5 contracts (at most ~25 items under the per-contract cap), so it is not
used. The GSM8K contamination caveat in `demo/DATASETS.md` still applies.

## Cost estimate for one run ($0, no API calls)

`uv run python -m routing_demo.harness.heldout_plan estimate-fresh` → `demo/data/generic/heldout_v2.estimate.json`.

Config: **`routed:sonnet-5.5:medium@0.98`** (RESULTS.md §5 out-of-fold, Opus-only rule; pick from
`demo/data/generic/frontier.dev.no_nova.opus_only.json`): Sonnet 5.5 medium for faq / reasoning / out_of_scope
(`always_small`), extraction via the Sonnet + Ministral-3-14B cascade `static:0.9` with Opus 5.5 medium as the strong
tier (87.5% of dev extraction items escalated). Decider classification: local, **$0**.

Method: for each slice, the **dev measured mean cost per item** × the v2 slice count. Answers = `cost_usd` of the
recorded dev cells as replayed by `frontier.pick_items` (incl. the Ministral learning-judge call and the Opus
escalations; reproduces the dev $1.905 / 360). Sol verdicts = `judge_cost_usd` in
`demo/data/generic/{sonnet-5.5,opus-5.5}.medium.dev.json`; Opus 5.5 verdicts = `judge_cost_usd` in
`demo/data/generic/opus_judge/{sonnet-5.5,opus-5.5}.medium.json`, for whichever model served the answer. Dev
routing (incl. the Decider's measured misroutes) is carried over per slice. +10 discarded warm-up dev answers per
answering cell. **High = typical × 1.3** (the convention in `heldout_plan.estimate`).

Ledger (`demo/data/spend_ledger.jsonl`, via `models.spent_usd()`): **$156.05 spent of the $200 cap → $43.95 left.**
`heldout_plan.collect()` refuses unless `ledger + high + $3 margin ≤ cap`, i.e. high ≤ **$40.95**.

| Answers | Judging | Answers $ | Judging $ | Typical $ | High $ | Fits $43.95? |
|---|---|---|---|---|---|---|
| routed only | Opus only | 7.18 | 10.50 | **17.69** | 22.99 | ✅ yes (with guard) |
| routed only | Sol only | 7.18 | 4.07 | **11.26** | 14.63 | ✅ yes (with guard) |
| routed only | Sol + Opus | 7.18 | 14.58 | **21.76** | 28.29 | ✅ yes (with guard) |
| routed + always-Opus medium baseline | Opus only | 21.58 | 21.29 | **42.88** | 55.74 | ⚠️ typical only; fails the guard |
| routed + always-Opus medium baseline | Sol only | 21.58 | 8.37 | **29.95** | 38.93 | ✅ yes (with guard) |
| routed + always-Opus medium baseline | Sol + Opus | 21.58 | 29.66 | **51.24** | 66.62 | ❌ no |

Components (typical, 1,350 items): routed answers $7.15, Opus-medium baseline answers $14.29, Sol verdicts
$4.07 (routed) / $4.30 (baseline), Opus verdicts $10.50 (routed) / $10.79 (baseline), warm-ups $0.04 / $0.11.

Notes:
- The comparison "routed vs always-Opus" on v2 needs the baseline answers. Without them, only the routed quality
  is measured on v2 (the baseline would come from dev / v1).
- Not counted: in the routed + baseline runs, ~262 escalated extraction items are answered by the same model as the
  baseline; reusing those baseline answers and verdicts would save roughly $3–7, but it changes the cascade's
  procedure and needs a decision first.
- Possible cheaper option that fits: judge the baseline with one judge only (e.g. Sol) and the routed answers with
  both; not tabulated, pick a row above first.

## Not done (needs Luca)

- No model call, no Decider call on v2, no benchmark run, no `collect`. No change to `config.json` or `DECISIONS.md`.
- Choosing the configuration, the judging option and whether to include the baseline.
