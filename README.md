# Eval-Driven LLM Routing

Code, data and write-ups behind the AWS re:Invent 2026 chalk talk **COM322: Eval-Driven LLM Routing: Cut Costs Without Losing Accuracy** (Level 300, 60 minutes, Wednesday 2 December 2026). Speakers: Luca Bianchi and Olivier Leplus (AWS).

The repo answers one question: if you send each request to the cheapest model that is good enough, how much do you save, and how much accuracy do you give up? Every number was measured on public, pinned datasets with a routing rule that was frozen before the held-out set was read.

## What is in here

- **A method.** Answer a labelled dev set with every candidate model, tune a routing rule on dev only, freeze it with a hash, then score a held-out set once.
- **Three generations of the router.** v1 (40 dev items) and v2 (150 dev items) choose between a cheap model and Opus. v3 adds Sonnet and picks the model with a cost-per-accuracy-point rule, λ.
- **Nine public datasets.** ARC, SQuAD 2.0, IFEval, BigCodeBench, MMLU-Pro, BIG-Bench Hard, DROP, CLINC150 and Banking77, plus a mixed 1,350-item set used for plan D.
- **Cached model answers and judge verdicts.** Results recompute offline for $0. You only pay if you re-collect answers from Amazon Bedrock.
- **A stage demo** that replays a recorded run, and the board drawings and video used in the talk.

## Headline results

All figures are held-out, run once, from cached answers. Models: GPT-6 Luna (cheap tier), Claude Sonnet 5.5, Claude Opus 5.5. Full tables, confidence intervals and per-dataset breakdowns are in [`BENCHMARK.md`](BENCHMARK.md).

**Router v3 on nine datasets (2,697 items).** Accuracy is the unweighted mean of the nine pass rates. Cost is the summed answer cost.

| Policy | Accuracy | Answer cost | Points below Opus | Cost saved vs Opus |
|---|---:|---:|---:|---:|
| Always Luna | 73.9% | $0.19 | 19.2 | 99.3% |
| Always Sonnet | 86.3% | $8.81 | 6.8 | 66.8% |
| Always Opus | 93.1% | $26.50 | 0.0 | 0.0% |
| Routed, gold rule, λ = 1.0 (L50) | 90.3% | $14.93 | 2.8 | 43.7% |
| Routed, gold rule, λ = 5.0 (L80) | 92.5% | $22.91 | 0.6 | 13.5% |

The λ setting is a dial. A low value buys most of the saving and gives up a few points. A high value stays close to Opus. Routing is not free of trade-offs: L50 costs more than always-Sonnet and is 3.9 points more accurate. Whether that is worth it depends on your traffic.

**Plan D on a mixed held-out set (1,350 items, Opus 5.5 as judge).** Routed 74.1%, always-Opus 72.9%, always-Sonnet 72.7%. Routed minus Opus is +1.26 points (95% CI −0.15 to +2.59) at 51% lower answer cost. The interval includes zero, so read this as "no measurable loss", not as "better than Opus".

**Judges are the weak link.** Judge-only routing (no gold labels) is not headlined because judge-versus-gold agreement is rated POOR on SQuAD 2.0, IFEval, BigCodeBench and DROP. The audit is in `BENCHMARK.md` under "Judge versus ground truth".

## Reproduce

Two paths. The first needs no AWS account and costs nothing.

1. **Offline, $0.** Run the tests, check the frozen router hashes, rebuild the datasets from pinned Hugging Face revisions, and recompute every table from the committed run records.
2. **Paid.** Re-collect answers on Bedrock. [`WALKTHROUGH.md`](WALKTHROUGH.md) puts the cost at about $2.5 for ARC and about $58 for plan D.

Start with [`WALKTHROUGH.md`](WALKTHROUGH.md). It lists prerequisites, commands and expected outputs.

### Web UI

An interactive replay of the routers (static, v1, v2, v3; router version is a parameter), with explanations beside each step and a second tab that compares the versions on one accuracy-versus-cost chart. It has two data sources that you switch in the page. **Recorded** replays the committed run records: no model calls, no AWS credentials, $0. **Live** sends requests to Amazon Bedrock and costs real money, so it stays off until you arm it with a session spend cap.

```bash
./demo/launch-web.sh        # recorded, $0
./demo/app                  # live Bedrock app with the local Decider (paid once armed in the browser)
```

On a terminal, with no flags, the launcher asks four questions (data source, classification, router version, parameter); flags such as `--mode live --version v3 --point L80` skip them. It opens `http://127.0.0.1:8780`. Move the dial, switch between gold-tuned and judge-tuned rules, then step through real held-out requests and see why each one went to Luna, Sonnet or Opus. In Live mode you can re-run a request on Bedrock (optionally classifying it with the local Decider at that moment, with the recorded and live labels shown side by side), compare it with the recording, or route and run your own text. Live mode needs AWS credentials with Bedrock access to the three models: type your profile name in the page, set `DEMO_AWS_PROFILE`, or leave both empty to use your default AWS credentials; the repo's budget check and spend ledger still apply. Details are in [`demo/DEMO.md`](demo/DEMO.md).

### Run the stage demo

The demo replays a recorded 50-request run. It makes no model calls and reads no environment variables. You need [uv](https://docs.astral.sh/uv/) and network access on the first run so it can install Python 3.12 and the dependencies from `demo/uv.lock`.

```bash
git clone https://github.com/aletheia/reinvent-2026-eval-driven-routing.git
cd reinvent-2026-eval-driven-routing
./demo/launch-stage-offline.sh   # same as ./demo/launch-offline.sh
```

Expect it to exit 0 after about a minute. On the recorded run, all-large cost is $0.1196 against $0.0435 routed (64% lower), p50 latency 3.78 s against 0.90 s, and cached pass rate 90% against 88%. The recording routes between Nova Micro, Haiku and Opus and predates the Luna, Sonnet and Opus results above, which are the current ones.

A second offline CLI replays router v3: `./demo/run run`. All configurations (web recorded or live, stage offline or live, Decider, setup, preflight) go through one entry point, `./demo/run --help`; `./demo/run doctor` shows what can run on your machine. The matrix of cost and requirements is at the top of [`demo/DEMO.md`](demo/DEMO.md).

### Paid runs

Anything that says `--confirm-paid`, `collect`, `act2` without `--offline`, `./demo/app` (once armed) or `./demo/launch-stage-live.sh` calls Amazon Bedrock and spends money. The profile is `DEMO_AWS_PROFILE` if set, else the `aws_profile` in `demo/config.json` (`hero-main`) if it exists on your machine, else your default AWS credentials (`AWS_PROFILE`, access keys, SSO default or an instance role). Set `DEMO_AWS_PROFILE=default-chain` to force the default credentials. The region is `us-east-1`; `DEMO_AWS_REGION` overrides it. `DEMO_AWS_ACCOUNT_ID` is optional and makes `preflight.sh` check the account. No account id is stored in the repo. Check model access and prices in `demo/config.json` and `demo/PRICING.md` before you run anything.

## Repository map

| Path | Contents |
|---|---|
| [`BENCHMARK.md`](BENCHMARK.md) | Held-out record: router v3, with v1 and v2 alongside. Generated by `demo/src/routing_demo/reports/benchmark_report.py` and `demo/src/routing_demo/reports/router_v3_report.py` |
| [`RESULTS.md`](RESULTS.md), [`RESULTS-arc.md`](RESULTS-arc.md), [`RESULTS-more-datasets.md`](RESULTS-more-datasets.md) | Dev-set summary, the ARC held-out result, and the extra-dataset results |
| [`WALKTHROUGH.md`](WALKTHROUGH.md) | How to reproduce plan D, ARC and router v3 |
| `demo/` | Eval harness, routers, scorers, tests, the terminal stage demo and the web UI. Package layout in [`demo/README.md`](demo/README.md); the code is in `demo/src/routing_demo/`. Measured records are in `demo/data/` |
| `docs/` | Design notes, pre-registrations and the working log. Index in [`docs/README.md`](docs/README.md) |
| `docs/benchmark/` | Static HTML page and charts for the held-out results, written by `demo/src/routing_demo/reports/benchmark_html.py` |
| `talk/` | Speaker script and the talk narrative |
| `board/` | Whiteboard drawings (PNG and SVG) generated by `make_drawings.py` |
| `video/` | Narrated chalk-talk video. `build.py` and `tts.py` read `video/storyboard-v7.md`. Cached Polly audio lets a render run without AWS |
| `archive/` | Superseded outlines, scripts and drawings. Nothing was deleted. See `archive/README.md` |

## Method notes

- **Pinned data.** Datasets come from Hugging Face at fixed revisions and are checked against sha256 hashes. Dev rows come from train splits and held-out rows from test splits. Overlap between dev and held-out is checked at build time and in the tests (see [`demo/DATASETS.md`](demo/DATASETS.md)).
- **Frozen before reading.** Each router config is stored with its hash (`demo/data/frozen_router.*.json`) and committed before the held-out read. Pre-registrations are in [`docs/routers/`](docs/routers/) and [`docs/datasets/`](docs/datasets/).
- **One held-out read per router.** Tuning on held-out data invalidates the result, so each router version reads it once. The stage-demo CLI refuses held-out files outright.
- **Uncertainty is reported.** Pass rates carry Wilson 95% intervals. Differences use a paired bootstrap with 2,000 resamples.
- **Known limits.** GSM8K has been public since 2021, so its scores are probably optimistic. Judge quality varies by dataset. Prices and model availability change, so re-tune λ when they do.

## Licence

Code is MIT, Copyright 2026 Luca Bianchi. See [`LICENSE`](LICENSE). Dataset texts keep their original licences, listed in [`demo/DATASETS.md`](demo/DATASETS.md) and [`docs/datasets/`](docs/datasets/). The Kalam font in `board/fonts/` is under the SIL Open Font License.

## Development

Tests and lint run in CI (`.github/workflows/ci.yml`): `ruff` and `gitleaks` on the tree, and `pytest` under `demo/`. Commands are in [`AGENTS.md`](AGENTS.md).
