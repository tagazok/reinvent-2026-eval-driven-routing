# Pricing used for cost numbers (Amazon Bedrock, on-demand, us-east-1)

Retrieved **2026-10-31** (Europe/Rome). USD per 1M tokens, standard (non-batch, non-cached) on-demand, short context.
Every price lives in `config.json` with a `price_source` / `_price_note`; this file is the human-readable copy.
Model choice (Opus 5.5 strong, Nova Micro cheap for every type) is **Luca's decision of 2026-10-31 15:21**.

| role | config key | Bedrock model ID | input | output | pricing row used | source |
|---|---|---|---|---|---|---|
| cheap tier (all types) | `models.small` | `us.amazon.nova-micro-v1:0` | 0.035 | 0.14 | US (cross-Region `us.` profile) | [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) → Amazon Nova |
| strong tier | `models.large` | `us.anthropic.claude-opus-5-5` | 4.40 | 22.00 | Geo / In-region (`us.` profile) | [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) → Anthropic; [model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html) defers to the pricing page |
| final-vote judge (reference-based) | `judge` | `global.openai.gpt-5.6-sol` | 4.00 | 20.00 | **Global** cross-Region inference | [model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-56-sol.html) (linked from the pricing page) |
| learning judge (router signal, label-free) — **proposed, pending Luca** | `learning_judge` | `mistral.ministral-3-14b-instruct` | 0.20 | 0.20 | on-demand Standard, in-region | AWS Price List API, service `AmazonBedrock`, us-east-1, usage types `USE1-Ministral-3-14b-Instruct-input-tokens` / `-output-tokens` ($0.0002 per 1K each); same rows as the [pricing page](https://aws.amazon.com/bedrock/pricing/) → Mistral AI |

Notes
- How the numbers were read: the pricing page renders prices client-side from AWS's public price files
  (`b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/{bedrockfoundationmodels,bedrock}/USD/current/*.json`, region
  "US East (N. Virginia)"); the page's own section headings tell the Global and Geo/In-region tables apart.
- Opus 5.5 via the **global.** profile would be $4.00 / $20.00. We use `us.` (Luca's ID), so $4.40 / $22.00.
- Judge: the Geo/In-region rate is $4.40 / $22.00; we call the **global.** ID, so $4.00 / $20.00.
  **This is a promotional rate**: AWS What's New, 2026-08-21
  ([link](https://aws.amazon.com/about-aws/whats-new/2026/08/bedrock-openai-gpt-56-sol-reduced-pricing/)), says it is
  "available at least through November 21, 2026". `config.json judge.price_valid_at_least_until = 2026-11-21`;
  `models.judge_price()` prints a warning after that date. Re-check the price before any run after 21 Nov.
- Nova Micro was already in config at this price. It was re-verified against the same price file, unchanged.
- `models.medium` (Claude Haiku 4.5) is legacy: it is used only by the live50 stage demo, and its price was not re-verified.

## Guards (no invented numbers)
- `models.model_price(tier)` / `models.judge_price()` raise `SystemExit("... refused ...")` when `in`/`out` is `null`.
  They are called by `ask()`, `judge()`, `benchmark.py` (`require_prices` at start-up, so before any call) and every
  estimator. A placeholder price therefore blocks paid runs *and* cost estimates. Tested in `tests/test_dynamic_router.py`.
- AWS profile: `config.json aws_profile = "hero-main"` (Luca, 2026-10-31; us-east-1).
  `DEMO_AWS_PROFILE` overrides the profile name. The account id is not in the repo.
  `preflight.sh` checks the caller, and fails the account comparison only when `DEMO_AWS_ACCOUNT_ID` is set.

## Assumptions behind estimates (not measured; replace after the first paid run)
- Judge output ≈ 400 tokens per verdict (`judge.est_output_tokens`), cap 1,200 (`judge.max_output_tokens`). The judge
  cost per call is dominated by output: ~$0.008 output + ~$0.002 input ≈ **$0.01 per verdict**.
- Opus 5.5 has adaptive thinking always on. Thinking tokens bill as output, so estimates add
  `est_output_tokens_extra = 300` per answer. `temperature: null` (omitted) and `max_tokens: 2000` are an **engineering
  proposal, not verified and not a Luca decision**. Check them with one call in preflight before the run.
- Worst cases (every answer at its `max_tokens` cap) are printed by `benchmark.py --estimate`.

## Real-run estimate (new design, 2026-10-31 17:30 Rome; `uv run python -m routing_demo.harness.estimates.estimate_plan`, no calls)
Design (DECISIONS.md 18–20): the learning judge (Ministral 3 14B) is the router's signal; GPT-5.6 Sol gives the final
vote on every benchmark answer, and the per-type agreement check reuses those verdicts (no extra Sol calls). The
learning judge scores every dev and held-out answer once, which costs cents. That cache feeds the agreement gate,
tuning, the 5% random sample, filter on/off and the stress test. All sequential runs replay the caches: 0 new calls.

| step | calls | typical $ | worst $ |
|---|---|---|---|
| 0 smoke: 1 Opus 5.5 call + 1 learning-judge call | 2 | 0.01 | 0.05 |
| 1 GPT-5.6 Sol vs CUAD annotations (`judge_agreement.py`, 50 items × 2) | 100 | 1.29 | 2.89 |
| 2 dev benchmark: 720 answers (Nova Micro + Opus 5.5) + 720 Sol final votes | 1,440 | 11.25 | 35.20 |
| 3 learning judge on all 720 dev answers | 720 | 0.07 | 0.24 |
| 4 held-out benchmark: 2,700 answers + 2,700 Sol final votes | 5,400 | 42.26 | 132.07 |
| 5 learning judge on all 2,700 held-out answers | 2,700 | 0.26 | 0.89 |
| 6 sequential runs (stream / shift / stress × dev / held-out, filter on/off, tuning, static T) | 0 | 0.00 | 0.00 |
| **total** | 10,362 | **55.14** | 171.33 |

Typical total $55.14 is within Luca's ~$65 stop, so the run proceeds. The worst case assumes every output hits its cap.
Two guards stop the run before it can cross the budget:
- `models.check_budget()` refuses any paid call once `data/spend_ledger.jsonl` (the real cost of every call, from
  token usage) plus the next step would exceed $65.
- After the dev benchmark, the held-out estimate is recomputed from the measured dev token counts and is
  started only if spent + projected ≤ $65.

### Actual spend (2026-10-31, `data/spend_ledger.jsonl`)
| step | estimate $ | actual $ |
|---|---|---|
| smoke | 0.01 | 0.002 |
| Sol vs CUAD | 1.29 | 0.36 |
| dev benchmark | 11.25 | 5.61 |
| learning judge dev | 0.07 | 0.06 |
| held-out benchmark | 42.26 | 20.96 (re-estimated from dev tokens before the start: 22.14) |
| learning judge held-out | 0.26 | 0.22 |
| replays | 0 | 0 |
| **total** | **55.14** | **27.23** |

Measured per verdict on held-out: GPT-5.6 Sol $0.00265, Ministral 3 14B $0.000083 (~1/32).

### Prepared, not run: prompt-fix v2 dev pass (`prompt_fix.py estimate`, 2026-10-31 22:40)
Cross-family check judge (proposed): **DeepSeek V3.2** `deepseek.v3.2`, $0.62 in / $1.85 out per 1M tokens. Source:
AWS Price List API, AmazonBedrock us-east-1, usage types `USE1-deepseek.v3.2-input-tokens` / `-output-tokens`
($0.00062 / $0.00185 per 1K), retrieved 2026-10-31. Its output tokens are not measured: the estimate assumes 66 (Sol's
measured mean on the same answers), with 1,200 as the worst case.

| step | calls | typical $ | worst $ |
|---|---|---|---|
| candidates (Nova Micro + Opus 5.5, prompt v2) | 406 | 2.17 | 9.05 |
| GPT-5.6 Sol final vote | 406 | 3.88 | 10.37 |
| Ministral 3 14B learning judge | 406 | 0.04 | 0.12 |
| DeepSeek V3.2 cross-family sample | 100 | 0.03 | 0.32 |
| **total** | | **6.11** | **19.86** |

Typical takes the larger of two figures: the formula estimate, and what the same 406 answers cost with today's prompts
($1.55 candidates, $0.97 Sol, $0.02 learning judge). The Sol formula assumes 400 output tokens, but the dev run measured
66, so the typical total is conservative (about $2.56 on recorded costs). If the pass is run, spend goes from $27.23 to
about $33.3 typical, or $47.1 worst case, both under the $65 budget.

## Small candidates (PROPOSED, not run; `config.json small_candidates`, retrieved 2026-10-31)
USD per 1M tokens, on-demand Standard, short context. Price List API values are USD per 1K tokens (AmazonBedrock) or
per 1M tokens (AmazonBedrockFoundationModels, Marketplace) and are converted here. Anything not found there is marked.

| model | invoke id | input | output | access on hero-main | source |
|---|---|---|---|---|---|
| Amazon Nova Lite | `us.amazon.nova-lite-v1:0` | 0.06 | 0.24 | invocable | Price List API, USE1-NovaLite-input-tokens / -output-tokens |
| Amazon Nova 2 Lite | `us.amazon.nova-2-lite-v1:0` | 0.33 | 2.75 | invocable | Price List API, USE1-Nova2.0Lite-input-tokens / -output-tokens (geo 'us.' profile; global profile: -cross-region-global 0.30 / 2.50) |
| Ministral 3 3B | `mistral.ministral-3-3b-instruct` | 0.10 | 0.10 | invocable | Price List API, USE1-Ministral-3-3b-Instruct-input-tokens / -output-tokens |
| Ministral 3 8B | `mistral.ministral-3-8b-instruct` | 0.15 | 0.15 | invocable | Price List API, USE1-Ministral-3-8b-Instruct-input-tokens / -output-tokens |
| Ministral 3 14B (today's learning judge) | `mistral.ministral-3-14b-instruct` | 0.20 | 0.20 | invocable | Price List API, USE1-Ministral-3-14b-Instruct-input-tokens / -output-tokens |
| Magistral Small 1.2 (2509) | `mistral.magistral-small-2509` | 0.50 | 1.50 | invocable | Price List API, USE1-Magistral-Small-2509-input-tokens / -output-tokens |
| Llama 3.1 8B Instruct | `us.meta.llama3-1-8b-instruct-v1:0` | 0.22 | 0.22 | invocable | Price List API, USE1-Llama3-1-8B-input-tokens / -output-tokens |
| Llama 4 Scout 17B | `us.meta.llama4-scout-17b-instruct-v1:0` | 0.17 | 0.66 | invocable | Price List API, USE1-Llama4-Scout-17B-input-tokens / -output-tokens |
| Gemma 3 4B IT | `google.gemma-3-4b-it` | 0.04 | 0.08 | invocable | Price List API, USE1-Gemma-3-4B-IT-input-tokens / -output-tokens |
| Gemma 3 12B IT | `google.gemma-3-12b-it` | 0.09 | 0.29 | invocable | Price List API, USE1-Gemma-3-12B-IT-input-tokens / -output-tokens |
| Gemma 3 27B IT | `google.gemma-3-27b-it` | 0.23 | 0.38 | invocable | Price List API, USE1-Gemma-3-27B-IT-input-tokens / -output-tokens |
| Qwen3 32B | `qwen.qwen3-32b-v1:0` | 0.15 | 0.60 | invocable | Price List API, USE1-Qwen3-32B-input-tokens / -output-tokens |
| Qwen3 Next 80B A3B | `qwen.qwen3-next-80b-a3b` | 0.14 | 1.20 | invocable | AWS Price List API, AmazonBedrock us-east-1: no bedrock-runtime on-demand Standard usage type found; the bedrock-mantle Standard usage types USE1-qwen.qwen3-next-80b-a3b-instruct-mantle-input-tokens-standard / -output-tokens-standard (0.00014 / 0.0012 per 1K) are used as a LABELLED PROXY |
| gpt-oss-20b | `openai.gpt-oss-20b-1:0` | 0.07 | 0.30 | invocable | Price List API, USE1-gpt-oss-20b-input-tokens / -output-tokens |
| gpt-oss-120b | `openai.gpt-oss-120b-1:0` | 0.15 | 0.60 | invocable | Price List API, USE1-gpt-oss-120b-input-tokens / -output-tokens |
| DeepSeek V3.2 (today's cross-family checker) | `deepseek.v3.2` | 0.62 | 1.85 | invocable | Price List API, USE1-deepseek.v3.2-input-tokens / -output-tokens |
| GLM 4.7 Flash | `zai.glm-4.7-flash` | 0.07 | 0.40 | invocable | Price List API, USE1-zai.glm-4.7-flash-input-tokens / -output-tokens |
| Claude Haiku 4.5 | `global.anthropic.claude-haiku-4-5-20251001-v1:0` | 1.00 | 5.00 | needs access | Price List API (Marketplace), USE1-MP:USE1_InputTokenCount_Global-Units / USE1_OutputTokenCount_Global-Units (geo 'us.': 1.10 / 5.50) |
| Claude Haiku 5.5 | `global.anthropic.claude-haiku-5-5` | 0.10 | 0.50 | needs access | Price List API (Marketplace), USE1-MP:USE1_input_tokens_global_standard-Units / USE1_output_tokens_global_standard-Units (geo: 0.11 / 0.55) |
| GPT-5.6 Luna | `global.openai.gpt-5.6-luna` | 0.20 | 1.20 | needs access | AWS Bedrock model card 'GPT-5.6 Luna' -> Pricing, Global CRIS, short context, Standard: $0.20 in / $1.20 out per 1M (Geo/In-Region 0.22 / 1.32); matches OpenAI list price (developers.openai.com/api/docs/models/gpt-5.6-luna). Not found in the Price List API dump |
| GPT-6 Luna | `global.openai.gpt-6-luna` | 0.10 | 0.50 | needs access | AWS Bedrock model card 'GPT-6 Luna' -> Pricing, Global CRIS, short context, Standard: $0.10 in / $0.50 out per 1M (US Geo 0.11 / 0.55) |

Notes
- GPT-5.6 Luna and GPT-6 Luna are not in the Price List API dump; their prices come from the Pricing tables on the AWS
  model cards (`model-card-openai-gpt-56-luna.html`, `model-card-openai-gpt-6-luna.html`). The GPT-5.6 Luna price matches
  OpenAI's list price ($0.20 / $1.20).
- Qwen3 Next 80B A3B: no bedrock-runtime Standard usage type was found. The bedrock-mantle Standard price is a **labelled
  proxy** (`price_is_proxy: true`).
- Haiku 5.5's Marketplace usage types read $0.10 / $0.50 per 1M (global) and $0.11 / $0.55 (geo). Re-check the console
  price when the agreement is accepted.
- Reasoning / thinking tokens bill as output tokens. Their count is not measured: `reasoning_tokens_assumption` in config
  is an ASSUMPTION. `candidates.py matrix` prints the slope (+$ per +1k reasoning tokens per call) and the worst case at
  the max_tokens cap. Matrix: `data/estimate.small_candidates.md`; summary in DISCUSSION.md §10.

## Generic-prompt matrix: medium / large answerers (retrieved 2026-10-31 22:55–23:00 Rome; ESTIMATE use only)

| model | Bedrock id used | input / output per 1M | source | access on hero-main |
|---|---|---|---|---|
| Claude Sonnet 5.5 | `global.anthropic.claude-sonnet-5-5` | $2.00 / $10.00 (geo `us.`: $2.20 / $11.00) | AWS Price List API, AmazonBedrockFoundationModels, "Claude Sonnet 5.5 (Amazon Bedrock Edition)", usage types USE1-MP:USE1_input/output_tokens_global_standard | agreement NOT_AVAILABLE (offer-5fu2rhus3byrs) |
| GPT-5.6 Terra | `global.openai.gpt-5.6-terra` | $2.00 / $12.00 (Geo / In-Region: $2.20 / $13.20), short context ≤272K | AWS model card `model-card-openai-gpt-56-terra.html` | agreement NOT_AVAILABLE (offer-3dvyrx3okd4lq) |
| GPT-5.6 Sol (as answerer) | `global.openai.gpt-5.6-sol` | $4.00 / $20.00 (promotional, at least through 2026-11-21) | AWS model card (same as the judge row) | available |
| Claude Opus 5.5 | `us.anthropic.claude-opus-5-5` | $4.40 / $22.00 | as above | available |

Reasoning-token lengths per level are ASSUMPTIONS (`config.json generic_matrix.reasoning_tokens_assumption`). Per-cell costs are in `data/estimate.generic_matrix.md`.

### Generic-prompt matrix: confirmed rates and actual spend (2026-11-01 00:45 Rome)

The agreements for GPT-5.6 Luna, GPT-6 Luna, Claude Haiku 4.5, Claude Sonnet 5.5 and GPT-5.6 Terra were accepted on 2026-10-31 23:03 (Luca's approval, 23:02). The matrix used the rates in the tables above, unchanged:

| Model | Profile | $ per 1M in / out |
|---|---|---|
| Luna 5.6 | global | 0.20 / 1.20 |
| Luna 6 | global | 0.10 / 0.50 |
| Haiku 4.5 | global | 1 / 5 |
| Sonnet 5.5 | global | 2 / 10 |
| Terra 5.6 | global | 2 / 12 |
| Opus 5.5 | us. | 4.40 / 22 |
| Sol | global | 4 / 20 |
| Nova Micro | — | 0.035 / 0.14 |

No new price was looked up. The ledger computes cost from these rates and the token counts Bedrock returns.

**Actual spend** (`data/spend_ledger.jsonl`), $60.7 in total:
- Matrix: $54.20.
  - Sol $30.63 (most of it as the reference judge);
  - Opus $11.28;
  - Sonnet $4.21;
  - Terra $2.91;
  - Haiku $2.03;
  - DeepSeek $1.89;
  - Ministral $0.78;
  - Luna 5.6 $0.33;
  - Luna 6 $0.14;
  - Nova $0.01.
- Clean latency pass: $6.51.

The ledger stands at $88.12 of the $200 cap.

