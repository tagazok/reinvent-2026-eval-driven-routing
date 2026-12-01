# demo/: code, data and tests

Everything that runs the experiments, replays them and shows them on stage. The measured records are in `data/`; the code is one Python package, `routing_demo`, under `src/`.

## Project layout

```text
demo/
  pyproject.toml, uv.lock     project metadata, dependency groups, the `routing-demo` console script
  config.json                 model ids, prices, budget, prompts (read through routing_demo.core.models)
  data/                       recorded runs, frozen routers, criteria, ledger. Code reads it, never rewrites a frozen file
  vendor/                     vendored third-party checkers (IFEval, DROP)
  artifacts/                  recorded terminal output of the stage demo
  tests/                      pytest; imports the package, no sys.path edits
  run                         the one bootstrap: picks the lightest environment, then runs `routing-demo <subcommand>`
  *.sh                        launchers per configuration: launch-web.sh, app (the live web app), launch-stage-offline.sh (launch-offline.sh is the old name), launch-stage-live.sh; scripts: decider.sh, setup.sh, preflight.sh, live_all.sh
  *.md                        DEMO, RUNBOOK, DATASETS, DYNAMIC_ROUTER, PRICING, LIVE-RUNS
  src/routing_demo/
    paths.py                  the one place that resolves DEMO_ROOT, DATA_DIR, CONFIG_PATH ... from __file__, never from cwd
    cli.py                    `routing-demo`: the one CLI (web, stage, decider, setup, preflight, doctor, run, list); launcher.py holds the delegation and `doctor`
    core/                     Bedrock client, pricing, budget and spend ledger (models); request sets (evalsets);
                              Decider client (router); local scorers; bootstrap and sizing statistics
    routers/
      per_type/               generation 0: four request types, per-type static policies, dynamic and event-driven routers
      v1/                     40 dev items per dataset, criteria from prompts only (ARC + 8 datasets)
      v2/                     150 dev items per dataset, criteria from dev outcomes
      v3/                     Decider as judge, lambda rule over Luna / Sonnet / Opus
      router_replay.py        $0 replay of the frozen v2 and v3 routers over cached held-out answers
      live_routers.py, live_cascade.py   which model answers each item in the live runs
    harness/                  eval runners and collectors (generic matrix, dataset runs, held-out plans, judges, live runs)
      estimates/              $0 cost estimates
    reports/                  BENCHMARK.md, docs/benchmark/ and data/summary/ generators; plots
    stage/                    the Act 1 / Act 2 stage demo and its backup slide
    tools/                    price check against the AWS price list, re-pricing of saved runs
    web/                      the local web UI (server.py, versions.py, live.py, static/)
    decider_bundle/           standalone scripts copied into the bundles that run on the Decider machine
```

`core` imports nothing else from the package. `harness` and `routers` use `core` and, in places, each other (the v1/v2/v3 runners use `harness`; `harness` reads the per-type simulator). `reports`, `stage`, `web` and `cli` sit on top.

## Router generations

| Package | What it is | Dataset scope | Frozen artefacts in `data/` |
|---|---|---|---|
| `routers/per_type` | Before the dataset routers: Decider types (faq, extraction, reasoning, out_of_scope), policy-per-type chosen by cross-validation, dynamic router with a sampled judge. Design in `DYNAMIC_ROUTER.md` | 360-item dev set, plan D held-out (1,350) | `generic/`, `benchmark.*.json` |
| `routers/v1` | Criteria derived from 40 dev prompts per dataset, cheap tier or Opus | ARC and 8 datasets | `frozen_router.<ds>.json`, `criteria.<ds>.json` |
| `routers/v2` | 150 dev items, criteria v3 derived from dev outcomes. `docs/routers/ROUTER-V2.md` | nine datasets | `frozen_router.<ds>.router_v2.json`, `criteria.<ds>.v3.r*.json` |
| `routers/v3` | Decider as judge, lambda rule over three models. `docs/routers/ROUTER-V3.md` | nine datasets (2,697 items) | `frozen_router.<ds>.router_v3.json`, `judge_rubric.v3.json` |
| `routers/live_routers.py` (static) | One fixed model per dataset from `data/live/static.frozen.json`; no category. Shown in the web UI as Static, computed (no committed held-out result) | nine datasets | `data/live/static.frozen.json` |
| `routers/live_cascade.py` (v4 in the web UI) | Cascade: Luna answers first, a check decides whether to escalate to Sonnet and then Opus, per item at run time. Not a frozen-policy router; no recorded held-out results yet (`LIVE-RUNS.md`) | none recorded | `data/live/cascade/` |

## Running things

Run from `demo/`. The package is installed into the project environment (editable), so `uv run` finds it.

```bash
./run --help                                                  # map of the configurations (free/paid, what each needs)
./run doctor                                                  # what can run on this machine, read-only, $0
./run web                                                     # web UI, recorded $0 (./run web --live is paid once armed in the browser)
./run stage act2 --offline                                    # stage replay, $0
./run decider start                                           # local Decider (setup.sh downloads the model once)

uv sync --frozen
uv run routing-demo run                                       # router v3 replay, $0
uv run python -m routing_demo.stage.demo act2 --offline       # the Act 2 replay, $0
uv run python -m routing_demo.routers.v3.ds_v3 sweep          # any module with a main(): python -m routing_demo.<package>.<module>
./launch-web.sh                                               # web UI, recorded mode $0
uv run pytest -q tests
```

Without installing anything: `PYTHONPATH=src python -m routing_demo.<package>.<module>`. `launch-web.sh` does this and needs only Python 3.10+ in recorded mode.

The configuration matrix (cost, what each needs, command, launcher) is the first section of `DEMO.md`. `./run` uses `uv run --no-project` with boto3, httpx and rich for `web`, `stage`, `run` and `list`, so those do not install torch; only `decider.sh`, `setup.sh` and `preflight.sh` use the full project environment.

Anything that says `--confirm-paid` or `collect` calls Amazon Bedrock and spends money. See `RUNBOOK.md` and `LIVE-RUNS.md`.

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

## Where the old top-level scripts went

`python cli.py` is `routing-demo`. `python demo.py` is `python -m routing_demo.stage.demo`. For the rest, the module name is unchanged and only its package is new, for example `ds_v2.py` is `routing_demo.routers.v2.ds_v2` and `generic_matrix.py` is `routing_demo.harness.generic_matrix`. The module list per package is the tree above; `ls src/routing_demo/<package>` shows the files.
