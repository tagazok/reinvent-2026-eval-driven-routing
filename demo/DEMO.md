# COM322 stage demo (CLI)

A projector-friendly terminal demo of eval-driven routing. Built with `rich`, it is 120 columns wide and uses no tiny Unicode art.

**Default mode is REPLAY.** It costs $0, works offline and is deterministic (fixed seed). It reads only DEV data:
- the dev set;
- the router's cached predictions (`data/router_decisions.dynamic.dev.json`, from the local Decider classifier);
- the cached dev answers of each model cell;
- the cached Sol and Opus 5.5 verdicts.

Held-out files are never opened.

## Before the talk (once)

```bash
cd demo
uv sync
uv run python cli.py list                 # the configs
uv run python -m pytest -q tests/test_cli.py
```

## On stage

```bash
cd demo
# 1. The new routing (Nova removed, out-of-scope -> GPT-6 Luna): 12 requests, paced at 1.5 s each
uv run python cli.py run --config no-nova --speed 1.5

# 2. The old frozen per-type@0.92 with Nova Micro, same requests (same seed) for a side-by-side
uv run python cli.py run --config old-nova --speed 1.5

# 2b. The headline route (frontier recommended under the Opus judge): routed Sonnet 5.5 medium @0.98.
#     faq, reasoning, out_of_scope -> Sonnet 5.5 medium; extraction -> Sonnet 5.5 medium if the Decider
#     confidence >= 0.90, else Opus 5.5 medium (static:0.9). 0.98 is the per-type quality target (>= 98% of
#     always-Opus on dev), not a confidence threshold. Adds a panel quoting data/generic/frontier.dev.opus_only.json.
uv run python cli.py run --config headline --rule opus --speed 1.5

# 3. The reference: always Opus 5.5 medium
uv run python cli.py run --config always-opus --speed 1.0

# Whole dev set, no pacing (the summary then equals no_nova.py's numbers)
uv run python cli.py run --config no-nova --limit 360 --speed 0
```

From the repo root, the same commands work as `uv run --project demo python -m demo.cli run --config no-nova`.

## What it shows

**Per-request feed.** Each request shows:
- its dataset type;
- the router-predicted type and the router's confidence, with MISROUTED flagged in yellow;
- the chosen model;
- the request and a snippet of the answer;
- the Sol and Opus verdicts (PASS / FAIL), plus both one-line reasons when the two judges disagree;
- cost and latency.

**Progress bar.** It shows the running pass count and spend. With `--speed`, it also names the phase: routing, answering, judging.

**Result panel.** The config against always-Opus on the same requests:
- quality under the four verdict rules (Sol only, Opus only, Sol AND Opus, Sol OR Opus), each with a 95% CI;
- the delta in pp, with a paired-bootstrap CI;
- cost per 360 requests and % savings;
- p50/p95 latency of those requests.

**Full-dev reference table.** All 360 dev requests, with latency from the clean pass, taken from `data/generic/no_nova.dev.json`.

**Headline figures** (only `--config headline`). The full-dev point quoted from `data/generic/frontier.dev.opus_only.json`, not recomputed: out-of-fold quality delta vs always-Opus with its 95% CI, cost, and p50/p95 from the clean latency pass. With `--limit 360` the replay's own Opus-only quality and cost equal that file (and its Sol-only quality equals `frontier.dev.json`); its latency differs because the replay uses each answer's recorded latency, not the clean pass.

**Chart.** Cost vs quality bars per config. The quality axis runs from 50% to 85% and is labelled on screen.

## Flags

**Run options**

| Flag | Effect |
|---|---|
| `--config NAME` | One of: `old-nova`, `no-nova` (default), `luna-ext-sonnet`, `luna-faq-ext-sonnet`, `always-luna`, `always-sonnet`, `best-mix-opus`, `always-opus`, `headline` (routed Sonnet 5.5 medium @0.98) |
| `--limit N` | Number of requests (default 12, stratified by type; 360 = the whole dev set) |
| `--seed S` | Seed for the request sample (default 20261101) |
| `--speed SEC` | Stage pacing per request (0 = as fast as possible) |
| `--rule` | Verdict rule highlighted in the progress bar and chart: `sol`, `opus`, `sol_and_opus` (default), `sol_or_opus` |
| `--no-color` | Plain-text fallback |
| `--export artifacts/STEM` | Writes `STEM.svg`, `STEM.html` and an asciinema v2 `STEM.cast` |

**Live mode (PAID, not used in rehearsals)**

| Flag | Effect |
|---|---|
| `--live` | Real Bedrock calls through the AWS profile in `config.json` (hero-main). The chosen model answers, then Sol and Opus judge. It routes on the cached router predictions. |
| `--confirm-paid` | Required for `--live`. |
| `--max-spend USD` | Required for `--live`. |

How live mode protects the budget:
- Without both `--confirm-paid` and `--max-spend`, `--live` refuses.
- Every call is written to `data/spend_ledger.jsonl`.
- Before each request, the run hard-stops if that request's worst-case cost would exceed `--max-spend` or the ledger budget.
- Nobody has run `--live` yet. It needs Luca's OK and a spend figure.

## Recorded output

- `artifacts/demo_no_nova.{svg,html,cast,png}`
- `artifacts/demo_old_nova.{svg,html,cast}`

These were produced by `--limit 12 --speed 0.6 --export ...` in replay mode at $0. Replay the cast with `asciinema play artifacts/demo_no_nova.cast`.

## Caveats to say out loud

- **Small samples.** The 12-request numbers have wide CIs. The authoritative figures are in the full-dev table, and those are still dev, in-sample; held-out has not been run.
- **Recorded latency.** Replayed latency is the latency recorded for each answer. The full-dev p50/p95 come from the clean latency pass.
