# Dynamic router (cost vs quality, minimum-quality floor): design and harness

Status: real run done on 2026-10-31 (Bedrock, hero-main). Results, spend and the per-type agreement are in
[`../DISCUSSION.md`](../docs/notebook/DISCUSSION.md) §8. `--backend replay` replays the cached real answers ($0). `--backend mock`
output is still a simulation: it is stamped "SIMULATED" and gitignored. Tuned parameters (dev):
`data/dynamic_params.dev_calib_v1.json`.

**Learning signal (DECISIONS.md 18–19):**
- `learning_judge.py` runs a second small judge from another family. It sees question and answer, never the reference.
  Proposed, pending Luca: Ministral 3 14B on Bedrock, configurable as `config.json learning_judge`, with
  `backend: openai_compat` for a local model on the Mac.
- GPT-5.6 Sol is the final vote only.
- `learning_judge.py agreement` measures the small judge vs Sol and vs label gold per type. A type below
  `agreement_gate.min_agreement` (0.85) on DEV is routed by the static rule inside the dynamic strategies (`--no-gate`
  turns this off, for sensitivity runs).
- The Decider-uncertainty filter (decision 19) was DROPPED on Luca's instruction (2026-10-31 23:10 Rome): no `dynamic_filter` strategy, no `filter` config block; judging is a uniform `judge_rate` sample plus explored answers (DISCUSSION.md §13).
- Spend guard: `models.check_budget` / `data/spend_ledger.jsonl`. `estimate_plan.py` gives the whole-run estimate.

**Models (Luca's decision, 2026-10-31 15:21; not a proposal):** cheap tier = **Amazon Nova Micro** for every
request type; strong tier = **Claude Opus 5.5**; judge = GPT-5.6 sol. Prices and sources: `PRICING.md`.
AWS profile `hero-main`, us-east-1. Decisions: `../DECISIONS.md` 15–21; reasoning and real results: `../DISCUSSION.md`.

## Mechanism (`dynamic_router.py`)
1. Router features per request: the local Strands Decider answers a 4-type question (`router.CRITERIA_DYNAMIC`:
   faq / extraction / reasoning / out_of_scope). It gives a predicted type *k* and a confidence, never the dataset label.
2. Route to `cheap_tier[k]` (Nova Micro) if confidence ≥ T_k, else to `strong_tier` (Opus 5.5). Unknown type → strong.
3. Exploration: with probability `explore_rate` (5%) the request goes to the *other* tier (cheap↔strong). This keeps
   low-confidence traffic sampled on the cheap tier, so recovery can be detected.
4. Label-free judge on a sample: `judge_rate` (10%) of responses, plus every explored one (`judge_explored`).
   The judge sees the request, the answer and the predicted type (`models.LABEL_FREE_RUBRIC`, no reference block).
5. Controller per type: cheap-tier verdicts go into a sliding window (`window`). Once the window holds `min_samples`
   verdicts and `cooldown` new ones have arrived since the last move: if q < floor, T_k += step (more Opus); if
   q > floor + margin, T_k −= step. T_k is clamped to [0.30, 0.70]. Strong-tier verdicts never move T_k.
6. Latency/throttling fallback: config stub only (`latency_fallback.enabled`). Enabling it raises NotImplementedError.

Label leakage is blocked in code. `decide(type: str, confidence: float)` and `feedback(type, tier, verdict: bool)`
type-check their inputs (passing an item or dict raises), and the module imports no dataset code.
`test_poisoned_labels_do_not_change_routing` shows that poisoning slice/expected/rubric/domain/cluster gives an
identical tier and T_k trajectory. Labels are read only by the harness's final scoring.

## Config (`config.json` → `dynamic_router`)
| key | default | meaning |
|---|---|---|
| types | faq, extraction, reasoning, out_of_scope | predicted types, each with its own T_k |
| cheap_tier | small (Nova Micro) for all four | Luca 2026-10-31. Tier used when conf ≥ T_k |
| strong_tier | large (Opus 5.5) | Luca 2026-10-31 |
| t_init / t_min / t_max | 0.45 each / 0.30 / 0.70 | start value and clamp |
| step | 0.02 | size of one move |
| floor / margin | 0.90 / 0.03 | raise below the floor, lower above floor + margin (dead band in between) |
| window / min_samples / cooldown | 30 / 15 / 5 | judged cheap-tier verdicts per type |
| judge_rate / judge_explored | 0.10 / true | learning-signal sampling |
| explore_rate | 0.05 | fixed exploration |
| feedback_delay | 0 | verdict arrives N requests later (judge latency) |
| seed | 20261202 | one RNG for exploration and judge sampling; the order stream is seeded separately |
| setup_cost.include | true | add the one-off dev cost to static/dynamic (see below) |
| latency_fallback | enabled false, p95_budget_ms 8000 | stub |

## Strategies compared (same fixed, seeded order; decide before feedback)
| strategy | tiers | judge calls at run time | one-off setup cost (DEV) |
|---|---|---|---|
| always_small | always Nova Micro (= `cheap_tier[pred]`, the same map the routers use) | none | none |
| always_large | always Opus 5.5 | none | none |
| static | demo.route rule, T from `data/threshold.dev_calib_v1.json` (else 0.45; `--static-t`) | none | dev benchmark on eval_tiers (candidates + reference judge). T calibration itself is the local Decider: $0 |
| dynamic | controller above | sampled + explored label-free verdicts, **paid inside its curve** | same dev benchmark + label-free judge calls made by `tune` |

Since Nova Micro is the cheap tier for every type, the "always Nova Micro" extra line and always_small are the same thing.

## Cost accounting (`simulate.py`)
Per request: `cost_candidate` (the served answer) and `cost_judge` (run-time label-free judge; dynamic only).
The CSV keeps cumulative `cum_candidate`, `cum_judge`, `cum_running = candidate + judge`, and two totals:
- `cum_total_offset = setup + cum_running`: setup paid up front as a fixed offset (the curve starts at the setup cost);
- `cum_total_amortised = cum_running + setup · step / N`: setup spread over the N requests of the run.
Both reach `cost_total_with_setup` at the last request. The summary prints candidate, judge, running, setup,
total and amortised $/request per strategy. `--no-setup` drops the offset. Judge costs come from the judge's
reported usage when it is real (benchmark/replay), else from the estimator (`models.judge_cost_estimate`).
The reference-based judge used for *final scoring* is evaluation cost, not strategy cost. It is reported in `--estimate`.
`plot_curves.py` draws separate panels for candidate cost, judge cost, total cost (solid = offset, dashed = amortised),
quality and T_k. The traffic-shift burst is shaded.

## Tuning (`simulate.py tune`, DEV only; refuses held-out)
Objective: **minimise total running cost (candidate + judge) subject to reference-judged quality ≥ floor** on the
dev stream. If no config meets the floor, the tool reports the highest-quality one and says so. Grid: judge_rate
{0.1, 0.2, 0.3} × (window, min_samples) {(10,5), (10,10), (20,5), (20,10), (20,15), (30,5), (30,10), (30,15)} ×
step {0.02, 0.05} × t_init {0.40, 0.45, 0.55} = 144 configs. Each config also reports time-to-first-threshold-move
(request # of the first T_k change) and burst reaction (requests after the GSM8K burst starts in the dev shift
scenario until T_reasoning rises). It writes `data/sim/tune.dev.<backend>.{csv,json}`. Only `--backend replay`
writes `data/dynamic_params.dev_calib_v1.json`, which held-out runs then load (`--no-tuned` to ignore it).

### Trade-off table: **SIMULATED (mock backend, dev, 160 requests), not results**
```
judge  win  min  step    t0   cand $  judge $  total $  quality  judged 1st move burst→move
  0.1   10    5  0.05  0.55   0.7243   0.4318   1.1561    72.8%*     43       82       none
  0.1   10   10  0.02  0.40   0.3884   0.4318   0.8202    72.5%*     43      299       none
  0.1   20    5  0.05  0.55   0.7243   0.4318   1.1561    72.8%*     43       82       none
  0.1   20   10  0.02  0.40   0.3884   0.4318   0.8202    72.5%*     43      299       none
  0.1   20   15  0.02  0.40   0.3884   0.4318   0.8202    72.5%*     43        -       none
  0.1   30    5  0.05  0.55   0.7243   0.4318   1.1561    72.8%*     43       82       none
  0.1   30   10  0.02  0.40   0.3884   0.4318   0.8202    72.5%*     43      299       none
  0.1   30   15  0.02  0.40   0.3884   0.4318   0.8202    72.5%*     43        -       none
  0.2   10    5  0.05  0.55   1.0435   0.8269   1.8704    74.7%*     83       60       none
  0.2   10   10  0.02  0.55   0.6480   0.8237   1.4717    73.1%*     83      108       none
  0.2   20    5  0.05  0.55   1.0521   0.8269   1.8789    74.7%*     83       60       none
  0.2   20   10  0.02  0.55   0.6737   0.8237   1.4973    72.8%*     83      108       none
  0.2   20   15  0.02  0.40   0.3884   0.8213   1.2097    72.5%*     83      197       none
  0.2   30    5  0.05  0.55   1.0521   0.8269   1.8789    74.7%*     83       60       none
  0.2   30   10  0.02  0.55   0.6737   0.8237   1.4973    72.8%*     83      108       none
  0.2   30   15  0.02  0.40   0.3884   0.8213   1.2097    72.5%*     83      197       none
  0.3   10    5  0.05  0.55   1.0681   1.1568   2.2249    75.6%*    116       50         35
  0.3   10   10  0.05  0.55   0.9543   1.1544   2.1088    74.2%*    116      103       none
  0.3   20    5  0.05  0.55   1.1885   1.1592   2.3477    75.8%*    116       50         35
  0.3   20   10  0.05  0.55   0.9543   1.1544   2.1088    74.2%*    116      103       none
  0.3   20   15  0.02  0.55   0.6736   1.1480   1.8216    72.8%*    116      149       none
  0.3   30    5  0.05  0.55   1.1885   1.1592   2.3477    75.8%*    116       50         35
  0.3   30   10  0.05  0.55   0.9543   1.1544   2.1088    74.2%*    116      103       none
  0.3   30   15  0.02  0.55   0.6736   1.1480   1.8216    72.8%*    116      149       none
* = no configuration in this row meets the floor (highest quality shown). '1st move' = request # of the first T_k change on the dev stream; 'burst→move' = requests after the GSM8K burst starts (dev shift scenario) until T_reasoning rises.
reference lines on the same dev stream: always_small $0.0104 71.4% · always_large $3.8905 94.4% · static $0.2947 72.2%
```
What the simulation says about the *mechanism* (to be confirmed on real dev data, not slide material):
- Reaction time is set by judge_rate × min_samples. At judge_rate 0.1 the first move comes after 80–300 requests and a
  GSM8K burst never moves T_reasoning. At 0.3 with min 5, the first move comes at ~50 and the burst reaction at ~35 requests.
- Window size barely matters at this volume: per-type windows rarely fill past min_samples on 160 requests.
- The judge is not free. At ~$0.01 per verdict, judging 10% of the held-out stream (~194 verdicts, ~$1.92) costs ~50×
  all of Nova Micro's answers ($0.04) and more than the dynamic router's own candidate spend ($1.48). Judge cost is
  more than half of its running cost (SIMULATED held-out stream).
- In the mock, **no config reaches the 90% floor**, because the clamp t_max = 0.70 keeps most confident traffic on Nova
  Micro. This is the guard-rail working as designed, but it is a decision for Luca (raise t_max, set a per-type t_max,
  or say on stage that the floor is approached, not guaranteed). Confirmed by the real run: `../DISCUSSION.md` §8.

## Paid-run estimate (no calls made; `--estimate` scripts, prices from `PRICING.md`)
| step | calls | typical | worst case (max_tokens caps) |
|---|---|---|---|
| judge agreement (`judge_agreement.py`) | 100 judge | ~$1.26 | ~$2.86 |
| dev benchmark (`benchmark.py --set dev`) | 720 candidate + 720 judge | ~$3.90 + ~$7.35 = ~$11.25 | ~$35.20 |
| dev tuning label-free judge (`simulate.py tune --backend replay --allow-calls`) | ~195 judge (from the mock grid) | ~$1.91 | n/a |
| held-out benchmark (`benchmark.py --set heldout`) | 2,700 candidate + 2,700 judge | ~$14.62 + ~$27.64 = ~$42.26 | ~$132.07 |
| held-out sequential run, 4 strategies, replay | 0 candidate, ~194 label-free judge | ~$1.92 | n/a |
| **total** | | **~$58.6** | |
Without a held-out benchmark (cold), the sequential run would cost ~$44.18. Judge output tokens (~400) and Opus thinking
tokens (+300) are assumptions; replace them after the first paid calls.

## Event-driven router (DISCUSSION.md §9)
`events.py` (schema, append-only JSONL log, in-process bus) and `event_router.py` (the router as a projection: per-type
threshold consumers, gate consumer, policy per type: always_small | always_large | static[:T] | dynamic | cascade).
```bash
uv run python -m routing_demo.routers.per_type.event_router coverage --set dev     # recorded answers/verdicts complete? ($0)
uv run python -m routing_demo.routers.per_type.event_router replay --set dev       # sanity check vs simulate.py, writes data/events/dev.stream.*.jsonl
uv run python -m routing_demo.routers.per_type.whatif all                          # dev-only what-ifs, policy per type, cascade, confusion, calibration
uv run python -m routing_demo.routers.per_type.prompt_fix estimate                 # prompt v2 + cross-family check: cost, no calls
uv run python -m routing_demo.routers.per_type.prompt_fix run --confirm-paid       # PAID, needs Luca's OK
uv run python -m routing_demo.routers.per_type.prompt_fix replay                   # after the paid pass, $0
```

Policy selection and new small candidates (DISCUSSION.md §10):
```bash
uv run python -m routing_demo.routers.per_type.select_policy cv                       # stratified 5-fold x 5 CV + bootstrap on recorded dev, $0
uv run python -m routing_demo.routers.per_type.select_policy cv --source v2 --freeze  # after prompt_fix.py run: same procedure, writes data/policy.frozen.v2.json
uv run python -m routing_demo.harness.candidates matrix                      # model x reasoning level cost matrix, $0
uv run python -m routing_demo.harness.candidates run --role answerer --candidates gemma-3-12b:none,gpt-oss-20b:low --confirm-paid   # PAID, dev only
uv run python -m routing_demo.harness.candidates run --role judge --candidates gemma-3-4b:none,gpt-6-luna:none --confirm-paid       # PAID, dev only
uv run python -m routing_demo.routers.per_type.select_policy cv --scope per_type      # joint arm (cheap model:level + judge) chosen per type instead of globally
```
`candidates.py run` refuses without `--confirm-paid`, on any set other than dev, for models whose Bedrock agreement is not
accepted (checked in config and again on the free control plane), for unknown levels, and over budget. Answers and
verdicts go to `data/candidates/<key>.<level>.<role>.dev.json`; the spend goes to the ledger.

Same-family judges: an OpenAI-family judge (GPT-5.6 Luna, GPT-6 Luna, gpt-oss) also gets a DeepSeek V3.2 verdict on
every answer (cached in `data/candidates/cross.deepseek.dev.json`). Its per-type gate is
min(agreement vs Sol, agreement vs DeepSeek), written to `<key>.<level>.judge.dev.agreement.json`. The same rule holds
in the event pipeline: two `AgreementMeasured` events are needed, and `GateChanged` takes the minimum.

`select_policy.py cv` selects the arm (cheap model + reasoning level + small judge, discovered from complete candidate
passes in `data/candidates/`) jointly with the per-type policy inside each training fold. It reports wins per model,
level, judge and policy, and bootstrap CIs vs static and vs always Opus. `--freeze` writes the frozen held-out config
from that procedure, and `load_frozen()` refuses any other file.

## Commands
Real-run sequence (2026-10-31; each paid step checks the $65 budget against the ledger):
```bash
uv run python -m routing_demo.harness.estimates.estimate_plan                                   # whole-run estimate, no calls
uv run python -m routing_demo.harness.judge_agreement                                 # Sol vs CUAD annotations (paid)
uv run python -m routing_demo.harness.benchmark --set dev                             # paid; then --set heldout
uv run python -m routing_demo.routers.per_type.learning_judge run --set dev                    # paid (cents); needs router_decisions.dynamic.dev.json
uv run python -m routing_demo.routers.per_type.learning_judge agreement --set dev              # free; writes data/agreement.dev.json (gate)
uv run python -m routing_demo.routers.per_type.simulate calibrate-static --backend replay --set dev
uv run python -m routing_demo.routers.per_type.simulate tune --backend replay --set dev
uv run python -m routing_demo.routers.per_type.simulate --backend replay --set heldout --scenario stream|shift|stress [--no-gate] [--t-max 0.95 --tag x]
```
Decider decisions (`simulate.py decide`) need the Decider server. On 2026-10-31 it ran on Luca's Mac, in a
separate temp dir on port 8766.

```bash
cd demo
uv run --group dev pytest -q tests                               # unit tests, no calls
uv run python -m routing_demo.routers.per_type.simulate tune --backend mock                    # SIMULATED tradeoff table (dev)
uv run python -m routing_demo.routers.per_type.simulate --backend mock --scenario shift        # dry run (SIMULATED)
uv run python -m routing_demo.routers.per_type.simulate --estimate --set heldout               # call counts + cost incl. judge and setup
uv run python -m routing_demo.harness.benchmark --set heldout --estimate              # typical + worst case
./preflight.sh                                                   # profile hero-main, account check
uv run python -m routing_demo.routers.per_type.simulate decide --set dev && uv run python -m routing_demo.routers.per_type.simulate decide --set heldout   # Decider (Mac)
uv run python -m routing_demo.harness.benchmark --set dev && uv run python -m routing_demo.routers.per_type.simulate tune --backend replay --allow-calls
uv run python -m routing_demo.harness.benchmark --set heldout
uv run python -m routing_demo.routers.per_type.simulate --backend replay --scenario stream --set heldout --allow-calls
uv run python -m routing_demo.routers.per_type.simulate --backend replay --scenario shift  --set heldout --allow-calls
uv run --group plot python -m routing_demo.reports.plot_curves stream.heldout.replay
uv run --group plot python -m routing_demo.reports.plot_curves shift.heldout.replay
```
