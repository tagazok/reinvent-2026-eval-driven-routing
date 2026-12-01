# Live held-out runs (paid) — runbook

One fresh Amazon Bedrock answer per held-out item, for every router version, on the nine datasets (2,697 items per
version). Everything is recorded under `demo/data/live/<run>/` so the demo can replay it offline at $0.

**Go-ahead:** Luca, 2026-11-30 13:38 PT: full held-out, one run per router version, $150 cap; **raised to $250 at 15:02 PT**
to include the online feedback loops (`cascade_online`, `v3_online`).
If the runner stops on the cap, ask Luca before raising it.

## What runs

| order | router | what decides the model | recorded estimate* |
|---|---|---|---:|
| 0 | cascade tuning + checker rating | three candidate checkers (DeepSeek V3.2, Qwen3 235B A22B 2507, Qwen3-Next 80B A3B) check the cached **dev150** Luna and Sonnet answers; each is rated (AUROC, wrong answers caught, right answers escalated, $/check, p50) and τ1/τ2 picked per checker; the pre-registered rule selects one checker (`data/live/cascade/checker_rating.json`), frozen in `data/live/cascade.frozen.json` | ≈ $3–4 (cap $10) |
| 0b | two judges, mixed set | GPT-5.6 Sol judges the 1,350 × 3 recorded mixed-set answers (same prompt and rubric as the recorded Opus verdicts): agreement, κ, both-pass, disagreements to escalate (`rejudge report`) | ≈ $11 |
| 1 | `static` | every request to Opus (`data/live/static.frozen.json`): the static rule you can set without seeing the traffic | $26.50 |
| 2 | `v1` | frozen v1 tier map (40 dev items, Luna or Opus) | $13.12 |
| 3 | `v2` | frozen v2 policy (150 dev items, Luna or Opus) | $22.84 |
| 4 | `v3_L50` | frozen v3 λ policy, gold, L50 (Luna / Sonnet / Opus) | $14.93 |
| 5 | `v3_L80` | frozen v3 λ policy, gold, L80 | $22.91 |
| 6 | `cascade` | Luna → check → Sonnet → check → Opus, upward only (`docs/DESIGN-eval-driven-cascade.md`) | $2.35–39.82 |

\* From `live_plan.py` ($0): the measured cost of the same model on the same items in the recorded runs. Worst case
for everything ≈ $140. Routing for v1–v3 uses the recorded Decider labels of the frozen runs (local and free), so
the live part is the answer, its cost and its latency.

## Prerequisites (once)

- `uv` on PATH, and the repo on branch `feat/web-ui-live-mode` or later, with `demo/live_*.py`.
- An AWS profile with Bedrock **model access in us-east-1** to:
  - `global.openai.gpt-6-luna` (GPT-6 Luna, effort none)
  - `global.anthropic.claude-sonnet-5-5` (Sonnet 5.5, medium)
  - `us.anthropic.claude-opus-5-5` (Opus 5.5, medium)
  - `deepseek.v3.2` (DeepSeek V3.2, cascade check only)
  - `qwen.qwen3-235b-a22b-2507-v1:0` and `qwen.qwen3-next-80b-a3b` (Qwen, checker rating only; skip them with
    `tune-cascade --checkers deepseek` if access is missing). Check their price in the console: the code uses
    $0.22/$0.88 and $0.15/$1.20 per 1M tokens.
- Select it with `DEMO_AWS_PROFILE=<profile>` (or `AWS_PROFILE`, or `aws sso login --profile <profile>` first).
  The runner makes one free STS call before any paid call and refuses if it fails.
- **BigCodeBench scoring** runs model code only inside bubblewrap, so it needs **Linux** with `bwrap` and
  `BCB_PYTHON=$PWD/data/.cache/bcb-env/bin/python` (`./setup_bcb_env.sh` once). On a Mac the answers are still
  recorded (paid once) with `pass: null`; score them later on Linux with `live_run.py rescore` ($0). Routing never
  needs the score, so nothing has to be rerun.

## Run

```bash
cd demo
uv run python -m routing_demo.harness.live_plan                         # $0: the table above, written to data/live/plan.json
DEMO_AWS_PROFILE=<profile> ./live_all.sh           # PAID: tuning, then the six versions, then summary
```

Progress, from another terminal ($0):

```bash
cd demo && uv run python -m routing_demo.harness.live_run status        # items recorded per router and dataset, run spend
tail -f data/live/heldout-2026-11-30/run.log
```

Stop and restart freely:

- Ctrl-C at any time, then run `./live_all.sh` again.
- A router version complete in the data folder is skipped at $0. A frozen cascade is not re-tuned.
- Inside a version, an item with a record is never paid for again. Failed calls go to `errors.jsonl` and are
  retried on the next start.
- Exit code **3** means the next item could pass the cap. The cap counts every recorded answer and check of the run,
  the cascade dev checks, and the worst case of calls in flight. Ask Luca, then `CAP=<new> ./live_all.sh`.
- Run one version only: `ROUTERS="v2" ./live_all.sh`. Fewer parallel calls on throttling: `WORKERS=3`.

## Feedback loops (cascade and v3)

**A. Offline loop ($0 here).** `uv run python -m routing_demo.harness.live_loop retune --router v3|cascade [--extra items.jsonl] --trigger "<why>"`
re-derives the v3 per-category λ policy (or the cascade's τ1/τ2) from the eval set (dev150 plus any extra labelled
items) and writes `data/live/loop/<router>.v<N>.frozen.json` with the parent hash, the eval-set hash and the trigger.
With dev150 alone it reproduces the frozen v3 policy exactly (tested). Held-out never enters the loop; a new version is
checked once on a sealed held-out set before it is deployed.

**B. Online loop (paid, on by default).** `./live_all.sh` runs two more routers after the six above (`ONLINE=0` skips them):

| router | starts from | what moves | signal |
|---|---|---|---|
| `cascade_online` | frozen τ1, τ2 | τ1 / τ2 per dataset, ±0.05 when the agreed pass rate of answers released at Luna / Sonnet leaves target ± 2 pp (target: dev always-Sonnet / always-Opus) | Opus 5.5 + GPT-5.6 Sol judge **every** final answer; agree → signal, disagree → no signal, logged for Astra / Fable or a human |
| `v3_online` | frozen v3 L50 policy | a category moves one tier up (never down) when its agreed pass rate over 30 signals falls > 10 pp below the dev pass rate of its model | same |

Policy changes happen between batches, in held-out order, and are written to `<router>/policy_events.jsonl`. Gold is
recorded for the report only; the loop never reads it. Judge cost is part of each record's `total_usd`.
`live_loop report` prints gold vs agreed-judge accuracy, answer vs judge cost, and every policy change.
Estimate: about $50–105 for both routers (answers + ~$13–20 of judging each), on top of the six versions.

## What gets written

```
demo/data/live/
  plan.json                     $0 estimate per router
  static.frozen.json            static router, frozen on dev150, hashed
  cascade.frozen.json           τ1, τ2, tiers, check model and prompt hash, frozen before any held-out cascade call
  cascade/dev_checks.jsonl      every dev check (paid), cascade/dev_grid.json the τ grid simulated on them
  heldout-2026-11-30/
    manifest.json               go-ahead, git head at start, cap history, layout, per-router start/end
    run.log                     console log
    <router>/<dataset>.jsonl    one line per held-out item: decision, final answer text, tokens, cost, latency,
                                score; cascade lines also hold the path with every answer and check
    errors.jsonl                failed calls (not recorded, retried on resume)
    summary.json, summary.md    `live_run.py summary`: pass rate (Wilson 95%), $, p50/p95, model mix, escalations,
                                and the recorded always-arm baselines on the same items
```

Every paid call is also appended to `demo/data/spend_ledger.jsonl` (step `live.<run>.<router>`), and the repo's
ledger budget guard (`config.json budget_usd`) stays on.

## Hand back

Commit `demo/data/live/` (it is data only; no credentials or account ids are written) on a branch and push, or send
the folder. The demo's recorded mode reads it as is; nothing needs to be rerun.

```bash
git checkout -b data/live-heldout-2026-11-30
git add demo/data/live demo/data/spend_ledger.jsonl
git commit -m "Live held-out run heldout-2026-11-30: six router versions, nine datasets"
git push -u origin data/live-heldout-2026-11-30
```
