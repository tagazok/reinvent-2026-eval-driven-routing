# COM322 stage demo (CLI)

A projector-friendly terminal demo of eval-driven routing.

## Configurations

One entry point, `routing-demo` (run it as `./demo/run <subcommand>`; `./demo/run --help` prints this map). Each configuration also has a launcher script that calls `./demo/run`.

| # | Configuration | Cost | Needs | Command | Launcher |
|---|---|---|---|---|---|
| 1 | Web UI, Recorded answers | $0 | Python 3.10+ or uv. No AWS, no Decider, no torch | `./demo/run web` | `./demo/launch-web.sh` |
| 2 | Web UI, Live Bedrock | paid, only after you arm it in the browser (cap up to $25) | uv, AWS credentials with Bedrock access. Optional: the local Decider, for live classification | `./demo/run web --app` (or `web --live`) | `./demo/app` |
| 3 | Stage demo, offline replay | $0 | uv. No AWS, no Decider | `./demo/run stage act2 --offline` | `./demo/launch-stage-offline.sh` (`launch-offline.sh` is the old name) |
| 4 | Stage demo, live | paid (act2 about $0.17) | uv, AWS credentials, the Decider running | `./demo/run stage act2 --yes` (or `act1`) | `./demo/launch-stage-live.sh --yes` |
| 5 | Decider server | $0 | the model from `setup` (about 4.5 GB) | `./demo/run decider start\|stop\|status` | `./demo/decider.sh` |
| 6 | Router replay CLI | $0 | Python 3.10+ or uv | `./demo/run run`, `./demo/run list` | none |
| 7 | Setup and preflight | paid, cents (setup under $0.01, preflight about $0.17) | uv, AWS CLI and credentials | `./demo/run setup`, `./demo/run preflight [--rebench]` | `./demo/setup.sh`, `./demo/preflight.sh` |
| - | What can run here | $0, read-only | nothing | `./demo/run doctor [--aws]` | none |

Environments. `web`, `stage`, `run` and `list` run in `uv run --no-project --python ">=3.10"` with `boto3 1.40`, `httpx 0.28` and `rich 14` (the versions pinned in `pyproject.toml`); no torch and nothing is installed into the project. Recorded replay imports none of the three; the stage module imports all three. `doctor` uses the standard library only (plus `boto3` with `--aws`, which makes one free STS call). `decider`, `setup` and `preflight` are dispatched from the standard library and the scripts then call `uv run` themselves: that is the only place the full project (`strands-decider`, torch) is used.

Paid commands print a one-line cost warning. `stage` without `--offline` refuses unless you pass `--yes`. `web --live` arms nothing: you arm it in the browser with a session spend cap, and the ledger budget in `demo/config.json` still applies.

### Startup choices for the web UI

`./demo/launch-web.sh` and `routing-demo web` ask four questions when stdin is a terminal and you gave no flags (`./demo/app` asks only the last two, see below): data source (Recorded or Live), classification (recorded Decider labels or the live local Decider; if the Decider is not running and is installed it offers to start it, if it is not installed it falls back to recorded labels after you confirm), router version (static, v1, v2, v3; v4 is listed as unavailable), and the version parameter (v3: the dial position L50 to L86, listed with its pooled accuracy and cost; v1 and v2: their frozen tier map, shown but not selectable, because changing it would be a different router). The answers become the URL hash the page opens with, and everything stays changeable in the page. Flags skip the questions: `--mode recorded|live`, `--decider recorded|live`, `--version static|v1|v2|v3`, `--point L50..L86`, `--mapping frozen`, `--source gold|judge`, `--yes` (defaults for the rest), `--no-prompt`. A non-terminal stdin never prompts. Launching Live mode does not arm it.

`./demo/app` is the live web app. It always starts the local Decider when it is installed and not running (`--no-decider` skips that), never asks about the Decider (the page has the per-run switch, default ON when the Decider is up, disabled with the reason when it is not or not installed), and asks only for version and parameter (flags or `--yes` skip those). `launch-web.sh`, `app` and `routing-demo web` print one line per step with a status (`ok`, `run`, `wait`, `skip`, `warn`, `FAIL`): Python and uv, environment, AWS check (Live only; one free STS call, account suffix or the reason), the Decider (the command run, the wait, the port, ready or failed), the chosen configuration, data verification, the server URL and how its API is protected, the cost reminder (arming and the cap happen in the browser) and how to stop.

## Web UI (router versions static, v1, v2, v3; recorded $0, or live Bedrock)

A browser version of the same replay, with the reasoning written next to each step. Recorded mode is read-only and calls no model. Live mode calls Amazon Bedrock and costs real money. The router version is a parameter: pick one, and every number, step and live action below follows it.

```bash
./demo/launch-web.sh              # opens http://127.0.0.1:8780 (recorded, $0)
./demo/launch-web.sh --port 9000 --no-open
./demo/app                        # live app: starts the Decider if installed, opens the page in Live mode, unarmed
```

It needs `uv` or Python 3.10+. The launcher installs `boto3` and `httpx` into a throwaway environment for Live mode; nothing is added to the project. The server binds to `127.0.0.1`. At startup it recomputes every version from the per-request records and checks it against the committed result files (see "Versions and what is verified"); if one disagrees, it refuses to start.

**Tabs and URL.** `Router` is the walk-through of one version. `Compare versions` puts all versions on one accuracy-versus-cost chart and one table, for the pooled result or any one dataset, with the v3 curve for gold or judge tuning. The state lives in the URL hash (`#tab=compare&router=v2&source=gold&point=L70&ds=clinc&cmpds=pooled`), so a refresh or a shared link restores it. The tab bar is a real `tablist` (arrow keys move between tabs); clicking a chart point, a legend entry or a table row opens that version on the Router tab. Compare numbers come from recorded data in both modes.

### Status of each version

Same text as the "Status of this version" panel in the web UI (it is served from `web/versions.py`, `STATUS`).

**Static**

- What it is: One fixed model per dataset, chosen on dev data only. No category, no Decider.
- What is frozen: The model per dataset, in data/live/static.frozen.json (hash-checked) when present.
- Where its numbers come from: Computed here from the cached always-arm answers. No committed result file exists for it, so it is marked computed.
- What you can select: Nothing: there is no parameter.
- What a live run does: A live run sends the request to the fixed model on Bedrock. Nothing is classified, so the Decider switch does not apply.
- Status: A baseline for comparison, not a candidate router.

**v1**

- What it is: The first category router. Criteria were derived from 40 dev prompts per dataset. The Decider sorts a request into a category and a tier map sends each category to Luna or to Opus.
- What is frozen: Per dataset, before the held-out read: the criteria file (data/criteria.<ds>.json, ARC criteria.arc.v2.json), the tier map per category (always_small = Luna, always_large = Opus, with its dev counts) and the router hash in data/frozen_router.<ds>.json (ARC frozen_router.arc.v2.json). A category outside the map goes to Opus.
- Where its numbers come from: Committed held-out results from a real routed run: data/<ds>/heldout_<ds>.result.json, from the answers that run produced (routed.json). The page recomputes them and checks them against those files at startup.
- What you can select: The tier map is not selectable: it is frozen per category and dataset, and changing it would be a different router.
- What a live run does: A live run classifies the request with the local Decider using v1's own criteria file, applies the frozen tier map to that label, and runs the chosen model on Bedrock. The recorded and the live label are shown side by side; with the Decider switch off, it uses the recorded label.
- Status: Superseded by v3. BENCHMARK.md names v3 the current router and keeps v1 alongside, unchanged; the README headline results are v3. It is here for comparison.

**v2**

- What it is: The second category router. Criteria v3 were derived from 150 dev items per dataset together with each item's dev outcome. The same Luna-or-Opus tier map as v1, with a margin rule (Opus only if it beats Luna on a category by more than max(1, 5% of the category)).
- What is frozen: Per dataset, before the Decider labelled any held-out item: the criteria file (data/criteria.<ds>.v3.r<round>.json, shared with v3), the tier map per category and the router hash in data/frozen_router.<ds>.router_v2.json.
- Where its numbers come from: A replay of the frozen rule over the cached always-Luna and always-Opus held-out answers (no new held-out call), checked by router_replay.check_v2 against data/<ds>/heldout_<ds>.result.v2.json. It is not a separate live run.
- What you can select: The tier map is not selectable: it is frozen per category and dataset, and changing it would be a different router.
- What a live run does: A live run classifies the request with the local Decider using the v3 criteria file (the one v2 was frozen with), applies the frozen tier map to that label, and runs the chosen model on Bedrock. The recorded and the live label are shown side by side; with the Decider switch off, it uses the recorded label.
- Status: Superseded by v3. BENCHMARK.md names v3 the current router and keeps v2 alongside, unchanged; the README headline results are v3. It is here for comparison.

**v3**

- What it is: The Decider labels the request and a lambda rule over Luna, Sonnet and Opus picks one model per category. Lambda is the most you would pay, in dollars per 1,000 answers, for one more accuracy point.
- What is frozen: Per dataset, before any v3 held-out read: the rule for each dial position (L50 to L86) and tuning source (gold or judge), in data/frozen_router.<ds>.router_v3.json, with its hash. It uses the v3 criteria file.
- Where its numbers come from: A replay over the cached Luna, Sonnet and Opus held-out answers, read once, checked by router_replay.check_v3 against data/<ds>/heldout_<ds>.result.v3.json for every dataset, source and point.
- What you can select: The dial position (L50 to L86) and the tuning source. Each position is a separate frozen rule.
- What a live run does: A live run classifies the request with the local Decider using the v3 criteria file, applies the frozen rule for the chosen dial position, and runs the chosen model on Bedrock. The recorded and the live label are shown side by side.
- Status: The current router and the one behind the headline results in the README and BENCHMARK.md.

**v4 (cascade)**

- What it is: A cascade: Luna answers first and a check decides whether to escalate to Sonnet, then Opus.
- What is frozen: Nothing: it has no frozen held-out run.
- Where its numbers come from: None recorded. It needs paid tuning (see demo/LIVE-RUNS.md).
- What you can select: Not selectable.
- What a live run does: Not available.
- Status: Listed so the gap is visible; not part of the results.

**Versions and what is verified.**

| Version | What it is | Held-out answers used | Checked at startup against |
|---|---|---|---|
| Static | One fixed model per dataset, from the frozen config (`data/live/static.frozen.json` if present and hash-valid, else `freeze_static(write=False)`). No category, no Decider. With the current frozen file it is Opus for every dataset, so its numbers equal always-Opus | cached always-arm answers | no committed held-out file. Marked "computed". The code asserts that its numbers equal the committed always-model arm it points at, and that the mix sums to n |
| v1 | Criteria from 40 dev prompts per dataset; frozen tier map per category, Luna or Opus (category outside the policy: Opus) | the recorded v1 routed run (`routed.json`, ARC `routed.arc_v2.json`), which really happened | `heldout_<ds>.result.json` (ARC `heldout_arc.result.arc_v2.json`): accuracy, cost, n, mix, p50, Wilson interval; each recorded cell must also match the frozen policy |
| v2 | 150 dev items per dataset, criteria v3 derived from dev outcomes; same Luna-or-Opus tier map | cached always-arm answers, $0 | `router_replay.check_v2` against `heldout_<ds>.result.v2.json`, plus stored p50 and Wilson interval |
| v3 | Decider as judge, lambda rule over Luna, Sonnet and Opus; five dial points L50 to L86, tuned on gold labels or on the judge | cached always-arm answers, $0 | `router_replay.check_v3` against `heldout_<ds>.result.v3.json` for every dataset, source and point |
| v4 (cascade) | Luna answers first, a check decides whether to escalate to Sonnet and then Opus. Shown disabled: no recorded held-out run, it needs paid tuning (see `LIVE-RUNS.md`) | none | not applicable |

Every version is evaluated on the same held-out items (`router_replay.heldout_ids`; BigCodeBench has 297 scorable items, so 2,697 in all). Pooled accuracy is the mean of the nine per-dataset accuracies and pooled cost is the sum, exactly as for v3. The v1 numbers can differ slightly from what the same policy would give on the cached always-arm answers, because the recorded routed run is a separate sample.

API (all GET, whitelisted, `400` on bad input): `/api/versions` (registry and availability), `/api/compare?source=gold|judge` (baselines, static, v1, v2 and the v3 curve, per dataset and pooled), `/api/items?ds=<ds>&router=static|v1|v2|v3` (`source` and `point` are required for v3 and ignored for the others; `router` defaults to v3). `v4` returns `400`. The live POST endpoints accept `router` (default v3) with all guards unchanged.

**Live classification of a held-out item.** In Live mode, next to the live button, three per-run selectors (router version, version parameter, and the switch "Classify with the local Decider (live)") choose how the request is routed. The version and parameter selectors are the same state as the global ones: changing one changes the other and keeps the current request. With the switch ON (default when the Decider is up; OFF and disabled, with the reason, when it is down; always off for static), the server classifies the full held-out prompt with the local Decider now, using the criteria file of the selected version (v1: `criteria.<ds>.json`, ARC `criteria.arc.v2.json`; v2 and v3: `criteria.<ds>.v3.r<round>.json`), routes with that version's frozen rule, and runs the chosen model. OFF uses the recorded label, as before. The result shows the recorded and the live label side by side (category, confidence, Decider latency, model it routes to), whether they agree, and, if they do not, that the live run used the live label while the recorded numbers elsewhere on the page use the recorded one. A header line gives the effective configuration, for example `v3 / L80 / live Decider / Opus-Sonnet-Luna`. The free "Preview routing" step shows the live label, the chosen model and the worst-case cost before any paid call. The POST body carries `live_decider` (a JSON boolean; anything else is `400`; static ignores it). If the Decider is on but fails, or answers with a category outside the version's policy, the server returns `409` and runs nothing: it never falls back to the recorded label when you asked for the live one.

**Data source switch (top of the page).**

- **Recorded · $0** (default). Every number and answer is read from committed files. No network, no AWS account. Only `GET` requests are served.
- **Live Bedrock · paid.** Calls Amazon Bedrock with the same model, request shape and system prompt as the recorded runs. Nothing is called until you arm it: you set a session cap in USD (maximum 25), check the AWS login (a free STS call that shows only the last four digits of the account), tick the confirmation box and press Arm. Each call is refused before it is sent if its worst-case cost would push the session past the cap or the repo's budget in `config.json`; real cost comes from the response's token usage and is appended to `data/spend_ledger.jsonl`. Autoplay and "Preview routing" never call a model. Switching back to Recorded disarms.
- Live results are single fresh samples. The text can differ from the recording, so the page shows recorded and live side by side (correct, cost, latency, tokens). Live answers to held-out items are scored locally but are **not** written to any result file; only the ledger changes.
- **Route your own request** (section 6): paste text, pick the closest dataset router, let the local Decider classify it (needs `demo/decider.sh` running; otherwise choose the category by hand), preview the routing for free, then run live. The selected version applies: v1 classifies against its own criteria file, v2 and v3 against the v3 criteria, static does not classify, and the category list is that version's policy. Custom requests have no reference answer, so they are not scored.

Live mode runs on any machine with Bedrock access. Type your AWS profile name in the live panel (the page suggests the profiles found in your AWS config); leave it empty to use boto3's default credential chain (`AWS_PROFILE`, `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`, SSO default, instance or container role). Without input, the profile is `DEMO_AWS_PROFILE`, then `config.json aws_profile` if it exists locally, else the default chain. `DEMO_AWS_REGION` overrides the region in `config.json` (the three models need access there). `DEMO_AWS_ACCOUNT_ID`, if set, must match the signed-in account. The same rules apply to `setup.sh`, `preflight.sh` and every script that calls Bedrock. The POST endpoints are protected by a per-process token embedded in the page, a Host and Origin check, a JSON content type and a body-size limit, so another website open in your browser cannot trigger a paid call.

On the Router tab, a version selector comes first (static, v1, v2, v3; v4 is disabled with its reason). The page then has seven parts, each re-rendered for the selected version:

1. **The idea.** Plain definitions of held-out, frozen router, category, λ, and gold versus judge.
2. **The three models.** Always-Luna, always-Sonnet and always-Opus over all 2,697 requests.
3. **The dial** (v3) or **the operating point** (static, v1, v2: one frozen point, no dial or gold/judge choice). For v3, five frozen operating points (L50 to L86), gold or judge-tuned. Shows accuracy and cost against Opus and Sonnet, the routing mix, and an accuracy-versus-cost chart.
4. **Per dataset.** The same dial for each of the nine datasets, with Wilson 95% intervals. Click a row to replay it.
5. **Watch it route.** One request at a time: its category, the rule's score for each model (v3), the category's frozen policy with its dev evidence (v1, v2) or the fixed model (static), the recorded answer from the chosen model, and what Opus did. Filters jump to the requests where routing saved money, or lost a point. When all requests of a dataset have been shown, the page checks its totals against the table.
6. **Route your own request.** Free routing preview and, in Live mode, a paid run.
7. **Read with care.** The limits of the evidence.

For v3, the rule scores shown in step 2 are the rule itself: accuracy points gained over Luna on dev, minus extra cost converted at λ. The tests check that the highest score is the model the policy chose for all 440 category and dial combinations.

## Default: router v3 ($0)

`cli.py run` with no `--config` replays **router v3** (the λ dial in `ds_v3.py` and `data/frozen_router.<ds>.router_v3.json`). The default operating points are gold **L50** and **L80**. It reads cached held-out Luna, Sonnet, and Opus answers and the frozen policies. It does not call Bedrock.

```bash
cd demo
uv run routing-demo run                         # router v3, gold L50 and L80
uv run routing-demo run --router v2             # frozen router v2 tier map, still selectable
uv run routing-demo run --point L50             # one v3 point
uv run routing-demo run --source judge --point L80
```

Each row is checked against `data/<ds>/heldout_<ds>.result.v3.json` (or the v2 result file when `--router v2`). The printout is one row per dataset and operating point: accuracy, always-Opus accuracy, cost saved versus always-Opus, and the routing split (Luna / Sonnet / Opus).

## Earlier per-type configs

Built with `rich`, 120 columns wide. **Replay mode costs $0.** It reads only DEV data:
- the dev set;
- the router's cached predictions (`data/router_decisions.dynamic.dev.json`, from the local Decider classifier);
- the cached dev answers of each model cell;
- the cached Sol and Opus 5.5 verdicts.

Held-out files are never opened.

## Before the talk (once)

```bash
cd demo
uv sync
uv run routing-demo list                 # the configs
uv run python -m pytest -q tests/test_cli.py
```

## On stage

```bash
cd demo
# Default: router v3 λ dial, gold L50 and L80, every held-out item, $0
uv run routing-demo run

# Router v2 on the same cached answers, if you want the previous tier map
uv run routing-demo run --router v2

# Earlier per-type stage configs (still replay, still $0)
# 1. The new routing (Nova removed, out-of-scope -> GPT-6 Luna): 12 requests, paced at 1.5 s each
uv run routing-demo run --config no-nova --speed 1.5

# 2. The old frozen per-type@0.92 with Nova Micro, same requests (same seed) for a side-by-side
uv run routing-demo run --config old-nova --speed 1.5

# 2b. The headline route (frontier recommended under the Opus judge): routed Sonnet 5.5 medium @0.98.
#     faq, reasoning, out_of_scope -> Sonnet 5.5 medium; extraction -> Sonnet 5.5 medium if the Decider
#     confidence >= 0.90, else Opus 5.5 medium (static:0.9). 0.98 is the per-type quality target (>= 98% of
#     always-Opus on dev), not a confidence threshold. Adds a panel quoting data/generic/frontier.dev.opus_only.json.
uv run routing-demo run --config headline --rule opus --speed 1.5

# 3. The reference: always Opus 5.5 medium
uv run routing-demo run --config always-opus --speed 1.0

# Whole dev set, no pacing (the summary then equals no_nova.py's numbers)
uv run routing-demo run --config no-nova --limit 360 --speed 0
```

From the repo root, the same commands work as `uv run --project demo routing-demo run --config no-nova`.

## What `--config` shows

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
| `--router` | `v3` (default when omitted) or `v2`. Not combined with `--config`. |
| `--point` | v3 operating points, comma-separated. Default `L50,L80`. Also `L60`, `L70`, `L86`. |
| `--source` | v3 quality source: `gold` (default) or `judge`. |
| `--config NAME` | Earlier per-type demo. One of: `old-nova`, `no-nova`, `luna-ext-sonnet`, `luna-faq-ext-sonnet`, `always-luna`, `always-sonnet`, `best-mix-opus`, `always-opus`, `headline` (routed Sonnet 5.5 medium @0.98). Omit it to run router v3. |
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
- `../archive/demo/artifacts/demo_old_nova.{svg,html,cast}` (the Nova-inclusive recording; `demo_no_nova` replaced it)

These were produced by `--limit 12 --speed 0.6 --export ...` in replay mode at $0. Replay the cast with `asciinema play artifacts/demo_no_nova.cast`.

## Caveats to say out loud

- **Small samples.** The 12-request numbers have wide CIs. The authoritative figures are in the full-dev table, and those are still dev, in-sample; held-out has not been run.
- **Recorded latency.** Replayed latency is the latency recorded for each answer. The full-dev p50/p95 come from the clean latency pass.
