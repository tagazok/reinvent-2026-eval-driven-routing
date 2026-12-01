# Walkthrough: reproducing the results

This guide shows how to check and reproduce the two headline experiments in this repo:

- **Plan D**: the held-out run on `heldout_v2` (1,350 items) with three arms: routed (Sonnet 5.5, plus Opus 5.5 for uncertain extraction), always-Opus 5.5 and always-Sonnet 5.5. Everything is judged by Opus 5.5. The frozen router config is `201743fe…f024c27`, from commit `312db42`. See `DECISIONS.md` (decisions 37 and 38) and `DISCUSSION.md` (2026-11-04).
- **ARC**: AI2 ARC Easy and Challenge, with 40 dev items and 300 held-out items. The arms are routed v2 (Luna or Opus), always-Luna (GPT-6 Luna), always-Opus 5.5 and always-Sonnet 5.5. Scoring is exact match, with no judge. The frozen router config is `7440637c…7511`. See `RESULTS-arc.md` and `DATASETS-arc.md`.

There are two paths:

1. **$0, no AWS.** Run the tests, check the frozen config hashes, rebuild the datasets, recompute every results table from the committed run records, and regenerate the boards.
2. **Paid.** Re-collect the model answers on Amazon Bedrock. This costs about $2.5 for ARC and about $58 for plan D, against a $75.9 high estimate.

Unless a step says otherwise, run every command from `demo/`.

---

## 1. Prerequisites

| What | Details |
|---|---|
| Python | 3.12 (`demo/.python-version`; `requires-python >= 3.12`) |
| uv | https://docs.astral.sh/uv/ (all commands use `uv run`) |
| Optional dependency groups (`demo/pyproject.toml`) | `data` = `pyarrow` (dataset builds and the ARC rebuild test), `dev` = `pytest`, `plot` = `matplotlib` |
| Boards only | Google Chrome plus `fontTools` (see `make_drawings.py`) |
| Paid runs only | AWS CLI v2, SSO profile **`hero-main`**, region **`us-east-1`** (`demo/config.json` `aws_profile` / `region`; override the profile with `DEMO_AWS_PROFILE`, and set `DEMO_AWS_ACCOUNT_ID` if preflight should require one account) |

Install:

```bash
cd demo
uv sync --group data --group dev
```

**Bedrock model access (paid runs only).** Enable these in the Bedrock console under *Model access* in `hero-main`, us-east-1. The IDs come from `demo/config.json`.

| Role | Model | Bedrock ID |
|---|---|---|
| Cheap tier (plan D, ARC baseline) | Claude Sonnet 5.5 | `global.anthropic.claude-sonnet-5-5` |
| Strong tier and Opus judge (plan D) | Claude Opus 5.5 | `us.anthropic.claude-opus-5-5` |
| Cheap tier (ARC v2) | GPT-6 Luna | `global.openai.gpt-6-luna` |
| Cascade design only (not run) | Claude Haiku 5.5 / Haiku 4.5 | `global.anthropic.claude-haiku-5-5` / `anthropic.claude-haiku-4-5-20251001-v1:0` |
| Cascade checker, cross-family check (not run) | DeepSeek V3.2 | `deepseek.v3.2` |

The plan D and ARC results need only Sonnet 5.5, Opus 5.5 and GPT-6 Luna. Haiku and DeepSeek are used only by the cascade design in `docs/DESIGN-eval-driven-cascade.md`, which has never been run on Bedrock.

Log in before any paid step:

```bash
aws sso login --profile hero-main
aws sts get-caller-identity --profile hero-main --region us-east-1   # confirm this is the account you expect; preflight requires it only when DEMO_AWS_ACCOUNT_ID is set
```

---

## 2. The $0 path (no AWS call)

### 2.1 Rebuild the datasets (byte-identical check)

The datasets are downloaded from Hugging Face at pinned commits and checked against pinned sha256 hashes. No model is called.

```bash
uv run --group data python data/build_heldout.py --check           # heldout_v1 + dev_calib_v1
uv run --group data python data/build_heldout.py --fresh --check   # heldout_v2 (plan D held-out)
uv run --group data python data/build_datasets_v2.py --check       # datasets v2
```

The first two print `reproducible: files match` and the third prints `check: OK (byte-identical)`. Run these before the tests: they fill the `data/.cache/` folder (not in git), which two tests in `test_datasets_v2_subset.py` need.

### 2.2 Tests

```bash
uv run --group data pytest -q
```

Expected result: `162 passed, 1 skipped`. All tests run offline. Tests that touch the ledger point `DEMO_SPEND_LEDGER` at a temporary file. Don't set `DEMO_OFFLINE` here, because some tests check the refusal messages that `DEMO_OFFLINE` changes.

### 2.3 Check the frozen router configs

```bash
uv run python -m routing_demo.harness.heldout_headline verify          # plan D
# OK: frozen router config reproduced, sha256 201743fe3dfe43685adf3836bdb5bbf81bc2abb421031736c803787f3f024c27
uv run python -m routing_demo.routers.v1.arc_run verify --criteria v2     # ARC v2
# OK: criteria v2 re-parse from the saved raw response, sha256 ab1a3ef0…6e04a
# OK: v2 frozen router config reproduced, sha256 7440637c548cc57adcc03950f20b14dabb82d13188140612def54b18fe977511
uv run python -m routing_demo.routers.v1.derive_criteria verify           # same v2 check, from the derivation side
```

`verify` rebuilds each config from code and from committed inputs, then refuses if the hash differs.

### 2.4 Recompute the results from the committed run records

Every paid answer is committed together with its tokens, cost, latency and verdict:

| Experiment | Per-item records | Router decisions | Result file written by `analyse` |
|---|---|---|---|
| Plan D | `demo/data/generic/heldout_v2/{routed,opus,sonnet}.json` (+ `runs.jsonl`) | `demo/data/router_decisions.dynamic.heldout_v2.json` | `demo/data/generic/heldout_v2.headline.result.json` |
| ARC held-out | `demo/data/arc/heldout_arc/{luna,opus,sonnet,routed.arc_v2}.json` | `demo/data/router_decisions.arc_v2.heldout_arc.json` | `demo/data/arc/heldout_arc/result.arc_v2.json` (also `demo/data/arc/heldout_arc.result.arc_v2.json`) |
| ARC dev | `demo/data/arc/dev_arc/{luna,opus,sonnet,routed.arc_v2}.json` | `demo/data/router_decisions.arc_v2.dev_arc.json` | `demo/data/arc/dev_arc/result.arc_v2.json` (not committed) |
| Spend | `demo/data/spend_ledger.jsonl` (one line per paid call) | | |

```bash
uv run python -m routing_demo.harness.heldout_headline analyse                      # plan D tables, paired bootstrap CIs
uv run python -m routing_demo.routers.v1.arc_run analyse --criteria v2 --set heldout_arc
uv run python -m routing_demo.routers.v1.arc_run analyse --criteria v2 --set dev_arc
git status --short    # the committed result files come back byte-identical
```

`analyse` only reads the records. It never builds a Bedrock client. The bootstrap is seeded, so rerunning `analyse` on the committed records gives the committed numbers exactly.

Other $0 commands: `arc_run.py plan`, `arc_run.py estimate [--criteria v2 | --arm luna]`, `arc_run.py dry-run` (builds every request and scores the gold answers, with zero Bedrock calls), `heldout_headline.py plan` (call counts per arm: routed = 1,096 Sonnet + 254 Opus) and `python -m routing_demo.harness.estimates.cascade_estimate` (the cascade projection). The estimate and dry-run commands rewrite `data/estimate.*` and `data/arc/dry_run.json`. Only the ledger line changes, so restore them with `git checkout -- data/` if you like.

### 2.5 Regenerate the boards

From the repo root:

```bash
uv run --no-project --with fonttools python make_drawings.py          # all boards
uv run --no-project --with fonttools python make_drawings.py b4 b9    # just some
```

This writes the talk boards to `board/*.svg` and `board/*.png`, and the earlier d1–d8 drawings, except d7b, to `archive/board/`. Every text and line is checked for overlap and clipping before saving, and the script raises an error if any check fails. Talk order: b1–b6, d7b (judge), then bm-models, bv1-router, bv2-router, bv3-router, then b8–b10, plus `board-plan`. Drawing 6 is the three held-out task sets (SQuAD 2.0, IFEval, BigCodeBench) at the router v3 gold points.

### 2.6 Router v3, the nine datasets, and the benchmark page ($0)

Router v3 is not the sealed `heldout_v3` set in `DATASETS-v2.md`. It reads cached Luna, Sonnet, and Opus answers. That read added $0. Sources: `ROUTER-V3.md`, `demo/data/frozen_router.<ds>.router_v3.json`, `demo/data/<ds>/heldout_<ds>.result.v3.json`, `demo/src/routing_demo/reports/router_v3_report.py`, `BENCHMARK.md`.

The three task sets on board 6, plus the other six on the same page:

| Dataset | Held-out records | Result |
|---|---|---|
| SQuAD 2.0 | `demo/data/squad/` | `demo/data/squad/heldout_squad.result.v3.json` |
| IFEval | `demo/data/ifeval/` | `demo/data/ifeval/heldout_ifeval.result.v3.json` |
| BigCodeBench | `demo/data/bcb/` (n = 297) | `demo/data/bcb/heldout_bcb.result.v3.json` |
| MMLU-Pro, BBH, DROP, CLINC150, Banking77, ARC | `demo/data/<ds>/` | `demo/data/<ds>/heldout_<ds>.result.v3.json` |

Gold L50 on the benchmark page (`BENCHMARK.md`): SQuAD 87.7%, vs Opus +0.3 pp (0.0, +1.0), cost saved +0.8%. IFEval 90.0%, +4.0 pp (+1.0, +7.3), cost saved +61.4%. BigCodeBench 86.9%, +6.1 pp (+3.4, +9.1), cost saved +18.2%.

```bash
cd demo
uv run routing-demo run             # demo default: router v3, gold L50 and L80, from cached answers; $0
uv run routing-demo run --router v2 # same replay on the frozen v2 tier map
uv run python -m routing_demo.reports.router_v3_report    # rewrites BENCHMARK.md's v3 section from the result files; $0
uv run python -m routing_demo.reports.benchmark_html      # writes docs/benchmark/index.html; $0
```

`benchmark_html.py` does not call Bedrock.

---

## 3. The paid path (Bedrock)

### 3.1 Guards: budget, ledger, step caps

- **Ledger:** every paid call appends its real cost, taken from the response's token usage, to `demo/data/spend_ledger.jsonl`. After the ARC run on 16 Nov 2026 it stood at **$228.36**. The current file sums to **$299.16** (exact 299.16380401). `models.spend_by()` sums it by step.
- **Global budget cap:** `config.json` `budget_usd` = **$700** (Luca, 2026-11-29 09:19 PT: "move the 300 cap and set it to 700"; there is no $300 cap, so this is the cumulative ledger cap), or the `DEMO_BUDGET_USD` env var. `models.check_budget()` refuses any call that would push the ledger past the cap. Change the cap only with Luca's OK. The router v2/v3 job used `DEMO_BUDGET_USD=535.13` on top of the then-current $500 cap; that job ceiling is unchanged.
- **Per-step cap:** every `collect` needs `--cap-usd N` and stops when that arm's spend passes N. Plan D also refuses if the arm's *high estimate* is above `--cap-usd`. A pre-flight also refuses if ledger + high estimate + $3 margin would pass the global cap.
- **ARC cap:** `arc_run.py` `ARC_SPEND_CAP = $10`. `arc_spent_usd()` sums ledger lines whose step name starts with `arc.`. It does not subtract `$226.0299` from the whole ledger, so later non-ARC calls do not count as ARC spend. The ARC steps in `RESULTS-arc.md` total **$2.3341**, measured when the ledger was $228.36.
- **Separate ledger:** `DEMO_SPEND_LEDGER=/path/to/ledger.jsonl` points the ledger somewhere else. On a fresh, empty ledger the ARC lines sum to $0, so the $10 guard is the cap for new ARC calls. `--cap-usd` and `DEMO_BUDGET_USD` still apply.
- **Held-out guard:** held-out collection needs `--confirm LUCA-AUTHORISED-HELDOUT-ONCE`, and ARC also needs `--heldout-authorised`. The held-out sets are run **once**. Don't tune anything on them.
- **Kill switch:** `DEMO_OFFLINE=1` makes `arc_run.py collect` refuse.

**`collect` resumes and never pays twice.** Items already in an arm's record file are skipped. To actually re-collect, work in a fresh clone and move the committed record out of the way first, for example, from `demo/`, `mv data/arc/heldout_arc/opus.json ../arc_heldout_opus.orig.json` (the copy sits next to the clone), then compare afterwards. Each arm also makes 10 warm-up calls on dev items, which are discarded but paid.

### 3.2 ARC (about $2.5 projected, $2.33 actual)

The router stays the committed frozen v2 config (`7440637c…`). Use the committed v2 decisions. Don't re-derive or re-freeze: `freeze` refuses to overwrite a frozen file, and new criteria would give a different router.

```bash
cd demo
uv run python -m routing_demo.routers.v1.arc_run verify --criteria v2
uv run python -m routing_demo.routers.v1.arc_run estimate                  # 3-arm projection: low $2.11 / expected $2.63 / high $4.53
uv run python -m routing_demo.routers.v1.arc_run estimate --arm luna       # always-Luna: expected $0.015
uv run python -m routing_demo.routers.v1.arc_run estimate --criteria v2    # routed v2: expected $0.011 (high $1.84 if all went to Opus)
uv run python -m routing_demo.routers.v1.arc_run dry-run                   # $0 sanity check

# dev (40 items)
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm sonnet --confirm-paid --cap-usd 0.5
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm opus   --confirm-paid --cap-usd 0.5
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm luna   --confirm-paid --cap-usd 0.1
uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm routed --criteria v2 --confirm-paid --cap-usd 0.1

# held-out (300 items, once)
H="--set heldout_arc --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE"
uv run python -m routing_demo.routers.v1.arc_run collect $H --arm sonnet --cap-usd 1.5
uv run python -m routing_demo.routers.v1.arc_run collect $H --arm opus   --cap-usd 2.5
uv run python -m routing_demo.routers.v1.arc_run collect $H --arm luna   --cap-usd 0.1
uv run python -m routing_demo.routers.v1.arc_run collect $H --arm routed --criteria v2 --cap-usd 0.1

uv run python -m routing_demo.routers.v1.arc_run analyse --criteria v2 --set dev_arc
uv run python -m routing_demo.routers.v1.arc_run analyse --criteria v2 --set heldout_arc
```

The `--cap-usd` values above are about twice the measured spend per arm (see the table below). Actual spend per step, from the ledger: dev Sonnet $0.086, Opus $0.196, Luna $0.002, routed v2 $0.002; held-out Sonnet $0.540, Opus $1.290, Luna $0.010, routed v2 $0.010.

*Optional, full re-derivation (not needed to reproduce the numbers):* `derive_criteria.py derive --confirm-paid` (one Sonnet call, $0.0128, cap $0.50) → `bundle` → run the local Strands Decider on a Mac (about 4.5 GB model, `setup.sh`) → `split --decisions <file>` → `freeze`. This creates a **new** router with its own hash. It's a different experiment, not a reproduction.

### 3.3 Plan D held-out (about $58 typical, $75.9 high, $57.92 actual)

The router is the frozen `data/generic/heldout_v2.headline.frozen.json` (`201743fe…`). The routed arm uses the committed Decider decisions, so no local Decider is needed.

```bash
cd demo
uv run python -m routing_demo.harness.heldout_headline verify
uv run python -m routing_demo.harness.heldout_headline plan
uv run python -m routing_demo.harness.heldout_headline smoke --confirm-paid      # a few paid dev calls (credentials + pricing), $0.04
C="--confirm LUCA-AUTHORISED-HELDOUT-ONCE"
uv run python -m routing_demo.harness.heldout_headline collect --arm routed $C --cap-usd 25    # est. typical $17.69 / high $22.99
uv run python -m routing_demo.harness.heldout_headline collect --arm opus   $C --cap-usd 35    # est. typical $25.19 / high $32.75
uv run python -m routing_demo.harness.heldout_headline collect --arm sonnet $C --cap-usd 22    # est. typical $15.51 / high $20.17
uv run python -m routing_demo.harness.heldout_headline analyse
```

Each arm collects its answers first and then the Opus 5.5 verdicts (6 workers). `--cap-usd` must be at least the arm's high estimate (in `data/generic/heldout_v2.headline.estimate.json`), or `collect` refuses. Actual spend: routed $17.46, Opus $24.85, Sonnet $15.60.

---

## 4. Expected outputs (numbers to compare against)

**Plan D, heldout_v2, 1,350 items, Opus 5.5 judge** (`data/generic/heldout_v2.headline.result.json`)

| Arm | Pass | Accuracy | Answers USD | Judge USD | p50 ms |
|---|---|---|---|---|---|
| routed (1,096 Sonnet + 254 Opus) | 1001 | 74.1% | $6.74 | $10.67 | 3236 |
| always-Opus 5.5 | 984 | 72.9% | $13.84 | $10.88 | 5053 |
| always-Sonnet 5.5 | 982 | 72.7% | $4.94 | $10.61 | 2713 |

Paired bootstrap: routed − Opus +1.26 pp [−0.15, +2.59] at −51% answer cost. Routed − Sonnet +1.41 pp [0.00, +2.89] at +36% answer cost.

**ARC held-out, 300 items, exact match** (`data/arc/heldout_arc/result.arc_v2.json`, summarised in `RESULTS-arc.md`)

| Arm | Correct | Accuracy | USD / answer | p50 ms |
|---|---|---|---|---|
| routed v2 (all routed to Luna) | 292/300 | 97.33% | $0.000031 | 548 |
| always-Luna | 292/300 | 97.33% | $0.000031 | 559 |
| always-Opus 5.5 | 299/300 | 99.67% | $0.004176 | 2155 |
| always-Sonnet 5.5 | 300/300 | 100.00% | $0.001746 | 1519 |

Routed − Opus: −2.33 pp [−4.33, −0.67], −99.25% answer cost, −74.6% p50 latency. On ARC dev, routed, Luna and Sonnet each got 39/40 and Opus got 40/40.

On the $0 path, these numbers should match **exactly**. On the paid path, expect them to be close but not identical (see below).

---

## 5. Caveats

- **LLM non-determinism.** A fresh paid run won't reproduce the per-item answers exactly. Opus 5.5 runs with adaptive thinking always on, so the temperature can't be set. Expect accuracy within the published Wilson / bootstrap intervals, not the same item-by-item results.
- **Judge variance (plan D).** The Opus 5.5 judge is itself an LLM. Re-judging the same answer can flip a verdict, so a rerun mixes answer variance with judge variance. ARC uses exact match and has no judge variance.
- **Latency** depends on the region, the time of day and cross-region inference routing. Compare medians and ratios, not exact milliseconds.
- **Pricing changes.** Costs use the prices in `config.json` (retrieved 2026-10-31; the GPT-5.6 Sol judge price is promotional until at least 2026-11-21). Run `uv run python -m routing_demo.tools.check_prices` before a paid run. A `null` price blocks every paid step.
- **Never re-tune on held-out.** The router rules were set on dev only and then frozen with a hash. The ARC finding that all 8 misses were `concept_application` was seen only on held-out and must not be used to change the ARC router. The held-out sets are run once, and `heldout_v3` (datasets v2) is still sealed.
- **ARC is near the ceiling** for the strong models. Router v2 routed − Opus is −2.33 pp [−4.33, −0.67] (`RESULTS-arc.md`). That is the held-out difference on that task.
