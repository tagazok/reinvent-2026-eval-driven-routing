# Demo runbook — "Eval-Driven LLM Routing" chalk talk (Part 7, 0:40–0:47)

Status 2026-10-15 16:05: everything built and tested end to end on an M1 Pro — Act 1, Act 2 with Strands Decider routing, offline replay, backup screenshot.

All commands below run from the `demo/` directory of this repo, except the laptop launch, which finds that directory itself.

## Run on your laptop

macOS, zsh, from a fresh clone. This is the offline replay. It does not call AWS.

```bash
git clone https://github.com/aletheia/reinvent-2026-eval-driven-routing.git
cd reinvent-2026-eval-driven-routing
./demo/launch-stage-offline.sh   # launch-offline.sh still works and calls it
```

From any current directory, the same script:

```bash
"$HOME/reinvent-2026-eval-driven-routing/demo/launch-stage-offline.sh"
```

If `uv` is not installed, the script prints this and exits:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Open a new terminal, then run the launch script again. The first run downloads Python and a small environment (boto3, httpx, rich; no torch). Expect exit 0 after about a minute and a table titled `OFFLINE REPLAY of run recorded 2026-10-27 08:11`.

Paid rehearsal (`./preflight.sh`, `./launch-stage-live.sh --yes`, `demo.py act2` without `--offline`) needs AWS credentials for the profile name in `config.json` (`hero-main`, or `DEMO_AWS_PROFILE`). Set `DEMO_AWS_ACCOUNT_ID` to make preflight require that account. The id is not stored in the repo.

## What the demo shows

| Act | Shows | Live? |
|---|---|---|
| 1 — the router decides | Strands Decider (local, 2B) classifies 3 requests; the ambiguous one falls back UP to the large model | Live, local (no Wi-Fi needed) |
| 2 — all-Large vs routed | Same 50 demo requests (synthetic; also used for the benchmark and calibration, so NOT held out), two lanes side by side: cost, p50/p95 latency (router time included), routing mix | Cost + latency live on Bedrock; pass rate **cached** |

Models (config.json): Small = Nova Micro (with its own tuned prompt) · Medium = Claude Haiku 4.5 · Large = Claude Sonnet 4.5 · Judge = GPT-5.6 sol (different family).
Policy (from our benchmark): FAQ → Micro, Extraction → Haiku, Reasoning → Sonnet (pinned), low confidence → Sonnet.

> Branch `feat/dynamic-router` note (2026-10-31): Luca decided Opus 5.5 = strong tier and Nova Micro = cheap tier for the
> held-out evaluation (see `PRICING.md`, `../DECISIONS.md`, `../DISCUSSION.md`). `config.json` `models.large` is now Opus 5.5, so a
> live run of this stage demo would call Opus; the recorded numbers and lines below are from the Sonnet/Haiku setup and are
> unchanged. Whether the stage demo moves to Opus is an open question for Luca.

## 0. The short version: three scripts

| When | Run | What it does |
|---|---|---|
| Once per laptop | `./setup.sh` | Python env, Decider model download, AWS + Bedrock access check, price check (section 1 below) |
| Before each rehearsal and before the talk | `./preflight.sh` | Credentials, prices (auto-fixed), starts and warms Decider, dry-runs Act 1 + Act 2, records the offline backup and the backup image (section 2). Add `--rebench` / `--recalibrate` only if data, prompts or models changed |
| Router server by hand | `./decider.sh start` · `stop` · `status` | Runs Decider in the background on 127.0.0.1 only, so no extra terminal tab is needed. Stop it after the talk |

Both scripts stop at the first failing step with a red message saying what to fix. The details below are what they automate.

## 1. One-time setup (on the demo laptop)

1. Install `uv` (https://docs.astral.sh/uv/). Then: `uv sync`
2. AWS: a dedicated demo account with a budget alarm. Set `aws_profile` and `region` in `config.json`. Check model access with
   `uv run python -m routing_demo.core.models` (prints one Nova Micro answer + its judge verdict).
3. Prices (verified 2026-10-27 with the official AWS Price List API): re-check right before the talk with
   `aws pricing get-products --region us-east-1 --service-code AmazonBedrockFoundationModels --filters Type=TERM_MATCH,Field=regionCode,Value=us-east-1`
   (Anthropic) and `--service-code AmazonBedrock` (Nova), then update `in`/`out` and `price_date` in `config.json`.
   The price must match the inference profile prefix in the model `id`: Anthropic `global.` = Global rate, `us.` = Regional rate (+10%).
   After a price change, rescale saved runs with `uv run python -m routing_demo.tools.reprice OLD_IN OLD_OUT TIER` and regenerate the image with `uv run python -m routing_demo.stage.snapshot`.
4. Decider model (~4.5 GB base + adapters). If the download stalls, disable Xet:
   `HF_HUB_DISABLE_XET=1 .venv/bin/hf download Qwen/Qwen3.5-2B-Base`
   `HF_HUB_DISABLE_XET=1 .venv/bin/hf download StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`

## 2. Before each rehearsal / before the talk (≈ 15 min)

| Step | Command | Expect |
|---|---|---|
| Start Decider | `uv run strands-decider serve StrandsAgents/strands-decider-2B-qwen3.5-v1-2610 --host 127.0.0.1 --port 8765 --device mps` — in its **own terminal tab, left open for the whole talk** (Ctrl+C stops it) | "Application startup complete". The line "`causal_conv1d_fn` is falling back to its reference PyTorch implementation" is a harmless warning: that package is NVIDIA-only, and all our latency numbers were measured with the fallback. If `demo.py` says the server is not running, this tab was closed or stopped. |
| Smoke test router | `uv run python -m routing_demo.core.router "What are your opening hours on Sunday?"` | a slice + confidence + latency |
| Benchmark (only if data/prompts/models changed) | `uv run python -m routing_demo.harness.benchmark` then `uv run python -m routing_demo.harness.benchmark --report` | per-slice pass rates |
| Calibrate threshold | `uv run python -m routing_demo.harness.calibrate` | writes `confidence_threshold` into config.json (today: **T = 0.45**) |
| Full dry run | `uv run python -m routing_demo.stage.demo act1` and `uv run python -m routing_demo.stage.demo act2` | Act 2 records `data/recorded_run.json` (your offline backup) |
| Screen | Terminal font ≥ 24 pt, light theme, Do Not Disturb, window ~110 columns | table readable from the back row |

Keep `data/recorded_run.json` from the last good rehearsal: it is the offline backup (a failed run does NOT overwrite it). Regenerate the backup image with `uv run python -m routing_demo.stage.snapshot` → `data/act2-final.png`.

**Decider gotchas (measured on M1 Pro):** the first call after starting the server takes ~6.5 s (warm-up!), then ~290 ms median (291 ms in the recorded Act 2 run, `recorded_run.json`; p95 ≈ 413 ms). The local server crashes if it gets concurrent requests, so `demo.py` sends router calls one at a time; don't run two demo commands at once.

## 3. On stage — step by step with the talk track

**Handoff (end of Part 6), B:** "Enough drawing. Let's run it." B pre-warms Decider while A talks:
`uv run python -m routing_demo.core.router warm-up` (first call is slower).

### Act 1 (~1.5 min) — `uv run python -m routing_demo.stage.demo act1`

🎤 A, before Enter: "Three requests. Watch where each one goes, and how sure the router is."

| Request | Measured (rehearsal) | Say |
|---|---|---|
| Opening hours on Sunday | faq, confidence 0.98 → Nova Micro (~430 ms) | "Easy FAQ, confident, goes to the cheapest model." |
| 40-day-old laptop vs EU guarantee | reasoning, confidence 0.80 → Sonnet | "Policy interpretation: big model." |
| "hmm the thing from last week" | extraction?, confidence 0.30 < 0.45 → fallback to Sonnet | "It still picks a slice, but it's not sure, so we fall back *up*. And T isn't a guess: we picked it from labelled data." |

### Act 2 (~3 min) — `uv run python -m routing_demo.stage.demo act2`

🎤 A, before Enter (the room guess, 30 s): "Same 50 synthetic requests, twice. Left: everything to Sonnet. Right: the policy on the board. Guess: how much cheaper? How much faster?"

While it runs (~1–2 min), A narrates:
- "Cost first." (point at the Δ column)
- "Median latency: most requests are easy, and Nova Micro answers in well under a second."
- "But look at p95: it barely moves, or even goes up. Hard requests still go to Sonnet — and the router adds its own time. That's by design: we only cut cost where it's safe."
- "Routing mix: 29 to Micro, 12 to Haiku, 9 to Sonnet, of which 3 were fallbacks. One was an FAQ the router wasn't sure about. Falling back cost us a little money, not quality."
- If asked about the router: "It classified all 48 clear requests correctly on this set, at about 290 ms each on this laptop. We picked the threshold, 0.45, from labelled data so neither ambiguous request got through, with a margin."

🎤 B, honesty (say all three):
1. "Cost and latency are live. The pass-rate line is *cached*: judged before the talk on these same requests."
2. "These are 50 synthetic requests on public prices. Not a production claim."
3. "And 50 is far too few to *prove* a floor: on 30 FAQ requests, 93% has a lower bound of 82%. In production you'd use a few hundred per slice, exactly as on the board."

🎤 A, close: "To get *your* number, run this on 500 requests from your own logs. It's in the repo."

### The extra story you can tell (from our real benchmark)
With the same generic prompt as the other models, Nova Micro passed only **13/30 FAQ** (it stated store policies as certain, added JSON nobody asked for, and once said it was "an AI built by Amazon"). With **its own tuned prompt** it passed **28/30**. That is "a candidate is a model *plus its prompt*" in one sentence.
Also: our first judge rubric was too strict (it failed an IBAN for having its spaces removed). Spot-checking the judge's failures caught it — "validate your judge" in practice.

## 4. If something breaks

| Problem | Do |
|---|---|
| Wi-Fi / Bedrock down or slow | `uv run python -m routing_demo.stage.demo act2 --offline` (replays the last recorded run, same timing). Say: "This is a replay of our rehearsal run." |
| Decider server down | Act 2 still works: `uv run python -m routing_demo.stage.demo act2 --router labels`. Say: "Routing on known labels — the table on the board." Skip Act 1. |
| Everything down | Show the screenshot of the final table from rehearsal. |
| Throttling errors | Lower concurrency: `--workers 2`. |

## 5. Real numbers (rehearsal 2026-10-15 16:05, Strands Decider 2B routing on M1 Pro, Bedrock us-east-1)

![Act 2 final table](data/act2-final.png)

| | All → Sonnet 4.5 | Routed (Decider) | Δ |
|---|---|---|---|
| Cost (50 requests) | $0.1192 | $0.0438 | −63% |
| p50 latency | 3.68 s | 1.04 s (incl. 291 ms router) | −72% |
| p95 latency | 8.25 s | 7.69 s | −7% |
| Pass rate (cached) | 90% | 88% | |
| Routing | — | Micro 29 · Haiku 12 · Sonnet 9 (3 fallbacks) | |

Router: 48/48 clear requests correct; T = 0.45; the 2 ambiguous requests had confidence 0.30 and 0.23. Router latency counts the model call, not time waiting for the local server.

### Earlier run with label routing (no router), for comparison

| | All → Sonnet 4.5 | Routed | Δ |
|---|---|---|---|
| Cost (50 requests) | $0.1185 | $0.0410 | −65% |
| p50 latency | 4.05 s | 0.79 s | −81% |
| p95 latency | 7.51 s | 8.10 s | +8% (hard requests still on Sonnet) |
| Pass rate (cached) | 90% | 88% | |

Saving is lower than the board example (79%) because our 6 reasoning requests generate long, expensive Sonnet answers: the mix and the token counts drive the result, which is the point of the talk. Decider routing costs ~2 points of saving vs label routing (−63% vs −65%): router latency plus one extra cautious fallback.
