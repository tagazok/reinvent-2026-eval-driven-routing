"""Sequential evaluation harness: always-small vs always-large vs static router vs dynamic router, same stream.

Models (Luca's decision, 2026-10-31): cheap tier = Nova Micro for every request type, strong tier = Claude
Opus 5.5 (config.json models.small / models.large, dynamic_router.cheap_tier / strong_tier).

  always_small   cheap_tier[predicted type] for every request (= always Nova Micro)
  always_large   strong tier for every request (= always Opus 5.5)
  static         cheap tier if Decider confidence >= T (dev threshold file, else config 0.45), else strong
  dynamic        dynamic_router.DynamicRouter: per-type T_k learned online from the LEARNING JUDGE (learning_judge.py,
                 Ministral 3 14B, label-free), uniform judge_rate sample
  (the Decider-uncertainty filter strategy of DECISIONS.md 19 was dropped, Luca 2026-10-31 23:10 Rome)
Agreement gate (DECISIONS.md 18): replay runs load data/agreement.dev.json; a type below 85% agreement with
GPT-5.6 Sol on DEV is routed by the static rule inside the dynamic strategies (`--no-gate` to ignore).

Every strategy sees the SAME requests in the SAME fixed order (seeded permutation) and decides before any
feedback for that request exists. Final scoring uses the reference-based verdicts (benchmark.<set>.json); the
dynamic router learns ONLY from the label-free judge (models.LABEL_FREE_RUBRIC) and gets (predicted type,
confidence) to decide and (type, tier, verdict) as feedback, never an item.

COST ACCOUNTING (all USD, config.json prices)
  candidate  Bedrock calls that answer the request
  judge      judge calls the strategy needs AT RUN TIME (dynamic: sampled + explored responses; others: 0)
  running    candidate + judge (per step, cumulative)
  setup      one-off DEV cost (config dynamic_router.setup_cost): static = dev benchmark (candidate + reference
             judge) used to validate the policy and calibrate T; dynamic = the same dev benchmark + label-free
             judge calls made while tuning; always_* = 0
  total      shown two ways: setup as a fixed offset (setup + running) and amortised (running + setup*step/N)

Scenarios: stream (whole set, seeded order) · shift (Banking77 FAQ -> GSM8K burst -> Banking77 FAQ) ·
           stress (Banking77 FAQ -> burst of GSM8K items the Decider classifies CONFIDENTLY (conf >= STRESS_CONF_MIN
           = 0.80, so they go to Nova Micro) and that Nova Micro gets WRONG per the
           final vote -> Banking77 FAQ). The labels/final vote only pick the scenario's items (harness side).
Backends:  mock (deterministic SIMULATION, no network) · replay (cached answers + reference verdicts from
           benchmark.<set>.json; label-free verdicts cached in data/judge_free.<set>.json, fetched from the
           judge only with --allow-calls, PAID).

  uv run python -m routing_demo.routers.per_type.simulate --backend mock --scenario stream --set heldout   # dry run, no calls
  uv run python -m routing_demo.routers.per_type.simulate --backend mock --scenario shift  --set heldout
  uv run python -m routing_demo.routers.per_type.simulate --estimate --set heldout                         # calls + cost of a real run
  uv run python -m routing_demo.routers.per_type.simulate tune --backend mock                              # tradeoff table, DEV only
  uv run python -m routing_demo.routers.per_type.simulate decide --set dev|heldout                         # Decider decisions (Mac, free)
  uv run python -m routing_demo.routers.per_type.simulate tune --backend replay --allow-calls              # real tuning (judge, PAID)
  uv run python -m routing_demo.routers.per_type.simulate --backend replay --scenario stream --set heldout --allow-calls
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import random
import statistics
from dataclasses import dataclass, replace

from routing_demo.core import evalsets
from routing_demo.routers.per_type.dynamic_router import DynamicRouter, Params

SIM_DIR = evalsets.DATA_DIR / "sim"
TYPES = ["faq", "extraction", "reasoning", "out_of_scope"]
DYN_DECISIONS = {k: evalsets.DATA_DIR / f"router_decisions.dynamic.{k}.json" for k in ("dev", "heldout")}
JUDGE_FREE = {k: evalsets.DATA_DIR / f"judge_free.{k}.json" for k in ("dev", "heldout")}
TUNED = evalsets.DATA_DIR / "dynamic_params.dev_calib_v1.json"
STRATEGIES = ("always_small", "always_large", "static", "dynamic")
DYNAMIC = ("dynamic",)
STRESS_CONF_MIN = 0.80   # stress scenario: 'confident' Decider decisions (was the dropped filter's uncertain_below)
STATIC_T_FILE = evalsets.DATA_DIR / "threshold.static4.dev.json"   # simulate.py calibrate-static (dev only)
OUT_TOK = {"faq": 70, "out_of_scope": 70, "extraction": 120, "reasoning": 300, "ambiguous": 60}


def _u(*parts) -> float:
    """Deterministic uniform [0,1) from a key (mock backend only)."""
    h = hashlib.sha256(":".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


@dataclass
class Resp:
    text: str
    cost: float
    latency_ms: float
    key: str            # opaque cache key, never shown to the router


def est_candidate_cost(item: dict, tier: str) -> float:
    """Estimated cost of one candidate call (chars/4 in + system prompt; slice output tokens + model extra)."""
    from routing_demo.core.models import CONFIG, model_price
    pin, pout = model_price(tier)
    out = OUT_TOK.get(item["slice"], 150) + CONFIG["models"][tier].get("est_output_tokens_extra", 0)
    return ((len(item["prompt"]) / 4 + 90) * pin + out * pout) / 1e6


def est_reference_judge_cost(item: dict) -> float:
    from routing_demo.core.models import judge_cost_estimate
    ref = len(str(item["expected"])) if item.get("expected") is not None else 0
    return judge_cost_estimate(len(item["prompt"]), OUT_TOK.get(item["slice"], 150) * 4,
                               item.get("rubric") or item["slice"], ref)


def est_free_judge_cost(prompt: str, answer_chars: int, type_: str) -> float:
    """Estimated cost of one LEARNING-judge call (learning_judge.py; config learning_judge prices)."""
    from routing_demo.routers.per_type import learning_judge
    return learning_judge.est_cost(len(prompt), answer_chars, type_)


# ------------------------------------------------------------------ backends
class MockBackend:
    """SIMULATION. Pass probabilities per (source, tier) are made up (plausible, not measured). Tests/dry runs only."""
    P = {"banking77": {"small": 0.86, "large": 0.96}, "clinc150": {"small": 0.80, "large": 0.94},
         "gsm8k": {"small": 0.55, "large": 0.96}, "cuad": {"small": 0.45, "large": 0.90},
         "synthetic": {"small": 0.60, "large": 0.95}}
    LAT = {"small": 700, "medium": 2300, "large": 5200}
    JUDGE_FLIP = 0.05  # label-free judge disagrees with the final verdict 5% of the time
    kind = "mock"

    def __init__(self, seed: int):
        self.seed = seed
        self.judge_calls = 0
        self.judged: set[str] = set()

    def _pass(self, item, tier) -> bool:
        return _u(self.seed, "pass", item["id"], tier) < self.P[item["source"]].get(tier, 0.9)

    def respond(self, item, tier) -> Resp:
        lat = self.LAT[tier] * (0.6 + _u(self.seed, "lat", item["id"], tier))
        # the "answer text" carries the simulated quality, as a real answer carries its real quality
        return Resp(f"<mock answer pass={self._pass(item, tier)}>", est_candidate_cost(item, tier), lat,
                    f"{item['id']}:{tier}")

    def final_pass(self, item, tier) -> bool:   # harness only (labels)
        return self._pass(item, tier)

    def judge_free(self, prompt: str, resp: Resp, type_: str) -> tuple[bool, float]:
        """Label-free judge: sees request, answer, predicted type. Mock: reads the answer, flips 5%."""
        self.judge_calls += 1
        self.judged.add(f"{resp.key}:{type_}")
        truth = "pass=True" in resp.text
        v = truth if _u(self.seed, "judge", resp.key) >= self.JUDGE_FLIP else not truth
        tier = resp.key.rsplit(":", 1)[1]
        return v, est_free_judge_cost(prompt, (OUT_TOK["faq"] + (200 if tier == "large" else 0)) * 4, type_)


class ReplayBackend:
    kind = "replay"

    def __init__(self, set_name: str, allow_calls: bool):
        from routing_demo.routers.per_type import learning_judge
        self.bench = json.loads(evalsets.BENCHMARK_OUT[set_name].read_text())
        self.jf_path = learning_judge.LJ_OUT[set_name]
        self.jf = json.loads(self.jf_path.read_text()) if self.jf_path.exists() else {}
        self.allow = allow_calls
        self.judge_calls = 0
        self.judged: set[str] = set()

    def respond(self, item, tier) -> Resp:
        b = self.bench.get(f"{item['id']}:{tier}")
        if b is None:
            raise SystemExit(f"no cached answer for {item['id']}:{tier}; run benchmark.py --set <set> first")
        return Resp(b["text"], b["cost_usd"], b["latency_ms"], f"{item['id']}:{tier}")

    def final_pass(self, item, tier) -> bool:
        return bool(self.bench[f"{item['id']}:{tier}"]["pass"])

    def judge_free(self, prompt: str, resp: Resp, type_: str) -> tuple[bool, float]:
        """Learning-judge verdict for (request, tier), cached by learning_judge.py run (keyed id:tier; it judged with
        the Decider's predicted type, the same type_ the router passes here)."""
        k = resp.key
        self.judged.add(k)
        e = self.jf.get(k)
        if e is None or e.get("type") != type_:
            if not self.allow:
                raise SystemExit(f"learning-judge verdict {k} ({type_}) not cached; run learning_judge.py run "
                                 "--set <set> or re-run with --allow-calls (PAID)")
            from routing_demo.routers.per_type import learning_judge
            e = {**learning_judge.judge(prompt, resp.text, type_), "type": type_}
            self.jf[k] = e
            self.judge_calls += 1
            self.jf_path.write_text(json.dumps(self.jf, indent=0))
        # the strategy is billed for every judgement it asks for, cached or not; unparseable verdict = fail
        return bool(e["pass"]), float(e.get("cost_usd") or est_free_judge_cost(prompt, len(resp.text), type_))


# ------------------------------------------------------------------ router decisions
def mock_decisions(rows: list[dict], seed: int) -> dict[str, dict]:
    """SIMULATED router (mock backend only): uses the label to fake a noisy classifier. Real runs use the Decider."""
    true_type = {"banking77": "faq", "clinc150": "out_of_scope", "gsm8k": "reasoning", "cuad": "extraction",
                 "synthetic": "extraction"}
    acc = {"banking77": 0.93, "clinc150": 0.6, "gsm8k": 0.9, "cuad": 0.95, "synthetic": 0.95}
    out = {}
    for r in rows:
        t = true_type.get(r["source"], r["slice"])
        right = _u(seed, "racc", r["id"]) < acc.get(r["source"], 0.9)
        pred = t if right else TYPES[int(_u(seed, "rwrong", r["id"]) * 4)]
        conf = 0.55 + 0.45 * _u(seed, "rconf", r["id"]) if right else 0.25 + 0.4 * _u(seed, "rconf", r["id"])
        out[r["id"]] = {"pred": pred, "conf": round(conf, 4), "latency_ms": 280.0}
    return out


def decider_decisions(set_name: str, rows: list[dict]) -> dict[str, dict]:
    """Run the local Decider with the 4-type question, cached. Free (local), needs the Decider server."""
    path = DYN_DECISIONS[set_name]
    cache = json.loads(path.read_text()) if path.exists() else {}
    todo = [r for r in rows if r["id"] not in cache]
    if todo:
        import httpx
        from routing_demo.core.router import CRITERIA_DYNAMIC, classify
        with httpx.Client(timeout=60) as http:
            classify("warm-up request", http, CRITERIA_DYNAMIC)
            for i, r in enumerate(todo, 1):
                d = classify(r["prompt"], http, CRITERIA_DYNAMIC)
                cache[r["id"]] = {"pred": d.slice, "conf": d.confidence, "probs": d.probs,
                                  "latency_ms": round(d.latency_ms, 1)}
                if i % 25 == 0:
                    path.write_text(json.dumps(cache, indent=0))
                    print(f"{i}/{len(todo)}", flush=True)
        path.write_text(json.dumps(cache, indent=0))
    return cache


# ------------------------------------------------------------------ scenarios
def order(rows: list[dict], scenario: str, seed: int) -> list[dict]:
    rng = random.Random(f"{seed}:order:{scenario}")
    if scenario == "stream":
        rows = sorted(rows, key=lambda r: r["id"])
        rng.shuffle(rows)
        return rows
    if scenario == "shift":
        faq = sorted((r for r in rows if r["source"] == "banking77"), key=lambda r: r["id"])
        gsm = sorted((r for r in rows if r["source"] == "gsm8k"), key=lambda r: r["id"])
        rng.shuffle(faq)
        rng.shuffle(gsm)
        half = len(faq) // 2
        burst = gsm[: max(1, len(gsm) // 2)]
        return faq[:half] + burst + faq[half:]
    raise SystemExit(f"unknown scenario {scenario}")


def stress_order(rows: list[dict], decisions: dict, backend, seed: int, conf_min: float, cheap: str = "small",
                 max_burst: int | None = None) -> tuple[list[dict], dict]:
    """Banking77 half -> burst of 'confident errors' -> Banking77 half. Burst = GSM8K items with Decider confidence
    >= conf_min (routed to the cheap tier at any T <= t_max) whose cheap-tier
    answer FAILS the final vote. Harness-side selection; the router never sees why an item is in the burst."""
    rng = random.Random(f"{seed}:order:stress")
    faq = sorted((r for r in rows if r["source"] == "banking77"), key=lambda r: r["id"])
    gsm = sorted((r for r in rows if r["source"] == "gsm8k"), key=lambda r: r["id"])
    rng.shuffle(faq)
    rng.shuffle(gsm)
    conf = [r for r in gsm if decisions[r["id"]]["conf"] >= conf_min]
    hard = [r for r in conf if not backend.final_pass(r, cheap)]
    burst = hard[:max_burst] if max_burst else hard
    half = len(faq) // 2
    info = {"gsm8k": len(gsm), "confident": len(conf), "confident_and_wrong_on_cheap": len(hard), "burst": len(burst),
            "burst_pred_types": {t: sum(decisions[r["id"]]["pred"] == t for r in burst) for t in TYPES},
            "conf_min": conf_min}
    return faq[:half] + burst + faq[half:], info


# ------------------------------------------------------------------ strategies
def static_tier(pred: str, conf: float, t: float, cheap: dict, strong: str) -> str:
    """demo.route rule on the eval models: confident -> the type's cheap tier; below T or unknown type -> strong."""
    return cheap.get(pred, strong) if conf >= t else strong


def run(rows: list[dict], decisions: dict, backend, params: Params, static_t: float,
        strategies=STRATEGIES, setup: dict | None = None) -> tuple[list[dict], dict]:
    setup = setup or {}
    n = len(rows)
    log: list[dict] = []
    summary: dict = {}
    for strat in strategies:
        dyn = None
        if strat in DYNAMIC:
            dyn = DynamicRouter(params, random.Random(f"{params.seed}:dynamic"))
        fixed = setup.get(strat, {}).get("total", 0.0)
        pending: list[tuple[int, str, str, bool, float]] = []
        cand = jcost = 0.0
        npass = 0
        tiers: dict[str, int] = {}
        judged = explored = 0
        first_move: dict[str, int] = {}
        for step, item in enumerate(rows, 1):
            d = decisions[item["id"]]
            pred, conf = d["pred"], d["conf"]          # router features: the only per-request input to routing
            router_ms = 0.0
            dec = None
            if strat == "always_small":
                tier = params.cheap_tier.get(pred, params.strong_tier) if pred in params.cheap_tier else \
                    next(iter(params.cheap_tier.values()))
            elif strat == "always_large":
                tier = params.strong_tier
            elif strat == "static":
                tier, router_ms = static_tier(pred, conf, static_t, params.cheap_tier, params.strong_tier), d.get("latency_ms", 0.0)
            else:
                dec = dyn.decide(pred, conf)
                tier, router_ms = dec.tier, d.get("latency_ms", 0.0)
            resp = backend.respond(item, tier)
            ok = backend.final_pass(item, tier)        # labels: final scoring only, never fed back
            step_judge = 0.0
            if dec is not None:
                explored += dec.explored
                if dec.judge:
                    judged += 1
                    verdict, step_judge = backend.judge_free(item["prompt"], resp, dec.type)
                    pending.append((step + params.feedback_delay, dec.type, tier, verdict, dec.weight))
                still = []
                before = dict(dyn.t)
                for due, ty, ti, v, w in pending:
                    if due <= step:
                        dyn.feedback(ty, ti, v, w)     # after the decision for this step was made
                    else:
                        still.append((due, ty, ti, v, w))
                pending = still
                for k in dyn.t:
                    if dyn.t[k] != before[k] and k not in first_move:
                        first_move[k] = step
            cand += resp.cost
            jcost += step_judge
            npass += ok
            tiers[tier] = tiers.get(tier, 0) + 1
            running = cand + jcost
            row = {"strategy": strat, "step": step, "id": item["id"], "source": item["source"], "slice": item["slice"],
                   "cluster": item["cluster"], "pred": pred, "conf": round(conf, 4), "tier": tier,
                   "explored": int(bool(dec and dec.explored)), "judged": int(bool(dec and dec.judge)),
                   "pass": int(ok), "cost_candidate": resp.cost, "cost_judge": step_judge,
                   "latency_ms": round(resp.latency_ms + router_ms, 1),
                   "cum_candidate": cand, "cum_judge": jcost, "cum_running": running, "setup": fixed,
                   "cum_total_offset": fixed + running, "cum_total_amortised": running + fixed * step / n,
                   "cum_quality": npass / step}
            for k in TYPES:
                row[f"T_{k}"] = dyn.t[k] if dyn else (static_t if strat == "static" else "")
            log.append(row)
        lat = [r["latency_ms"] for r in log if r["strategy"] == strat]
        summary[strat] = {"n": n, "quality": npass / n, "cost_candidate": cand, "cost_judge": jcost,
                          "cost_running": cand + jcost, "setup": setup.get(strat, {"total": 0.0}),
                          "cost_total_with_setup": fixed + cand + jcost,
                          "cost_per_request_amortised": (fixed + cand + jcost) / n,
                          "tiers": tiers, "p50_ms": statistics.median(lat), "judged": judged, "explored": explored,
                          "judged_quality": ({k: dyn.quality(k) for k in dyn.t} if dyn else None),
                          "first_move_step": (min(first_move.values()) if first_move else None) if dyn else None,
                          "first_move_by_type": first_move if dyn else None,
                          "final_T": dict(dyn.t) if dyn else None, "T_moves": len(dyn.moves) if dyn else None}
    return log, summary


def write_csv(log: list[dict], path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)


def load_params(use_tuned: bool, **over) -> Params:
    p = Params.from_config(**over)
    if use_tuned and TUNED.exists():
        tuned = json.loads(TUNED.read_text())["params"]
        # recorded before the uncertainty filter was dropped (DECISIONS.md 19). Every strategy overrode this flag
        # (dynamic -> OFF), so ignoring it reproduces all recorded 'dynamic' results exactly.
        tuned.pop("filter_enabled", None)
        p = replace(p, **tuned)
    return p


def static_threshold() -> float:
    """Static router T: simulate.py calibrate-static (dev, 4-type Decider question) > calibrate.py file > config."""
    from routing_demo.core.models import CONFIG
    if STATIC_T_FILE.exists():
        return json.loads(STATIC_T_FILE.read_text())["threshold"]
    if evalsets.THRESHOLD_FILE.exists():
        return json.loads(evalsets.THRESHOLD_FILE.read_text())["threshold"]
    return CONFIG["policy"]["confidence_threshold"]


def get_decisions(backend_kind: str, set_name: str, rows, seed: int):
    if backend_kind == "mock":
        return mock_decisions(rows, seed)
    path = DYN_DECISIONS[set_name]
    if not path.exists():
        raise SystemExit(f"{path.name} missing: run `uv run python -m routing_demo.routers.per_type.simulate decide --set {set_name}` (local Decider)")
    return json.loads(path.read_text())


def make_backend(kind: str, set_name: str, seed: int, allow_calls: bool = False):
    return MockBackend(seed) if kind == "mock" else ReplayBackend(set_name, allow_calls)


# ------------------------------------------------------------------ setup (one-off dev) costs
def dev_benchmark_cost(kind: str) -> dict:
    """Cost of the dev benchmark on eval_tiers (candidate + reference judge). Replay: recorded where available."""
    from routing_demo.core.models import CONFIG
    tiers = CONFIG.get("eval_tiers", ["small", "large"])
    rows = evalsets.load("dev")
    bench = {}
    if kind == "replay" and evalsets.BENCHMARK_OUT["dev"].exists():
        bench = json.loads(evalsets.BENCHMARK_OUT["dev"].read_text())
    cand = judge = 0.0
    measured = 0
    for r in rows:
        for t in tiers:
            b = bench.get(f"{r['id']}:{t}")
            cand += b["cost_usd"] if b else est_candidate_cost(r, t)
            judge += b["judge_cost_usd"] if b and b.get("judge_cost_usd") is not None else est_reference_judge_cost(r)
            measured += bool(b)
    return {"candidate": cand, "judge": judge, "calls": len(rows) * len(tiers), "recorded_share": measured / (len(rows) * len(tiers))}


def setup_costs(kind: str) -> dict:
    """Per strategy: one-off dev costs. Labels in the dict say what each number is."""
    from routing_demo.core.models import CONFIG
    if not CONFIG["dynamic_router"].get("setup_cost", {}).get("include", True):
        return {}
    dev = dev_benchmark_cost(kind)
    bench_total = dev["candidate"] + dev["judge"]
    tune_cost, tune_src = 0.0, "tuning not run (no dynamic_params file): 0"
    from routing_demo.routers.per_type import learning_judge
    ljp = learning_judge.LJ_OUT["dev"]
    if kind == "replay" and ljp.exists():
        # real run: the learning judge scored every dev answer once (agreement gate + tuning reuse the cache)
        tune_cost = sum(v.get("cost_usd") or 0 for v in json.loads(ljp.read_text()).values())
        tune_src = f"{ljp.name}: learning-judge pass over all dev answers (agreement + tuning)"
    elif TUNED.exists():
        t = json.loads(TUNED.read_text())
        tune_cost, tune_src = t.get("tuning_judge_cost_usd", 0.0), f"{TUNED.name} ({t.get('backend')})"
    elif (SIM_DIR / "tune.dev.mock.json").exists() and kind == "mock":
        tune_cost = json.loads((SIM_DIR / "tune.dev.mock.json").read_text())["tuning_judge_cost_usd"]
        tune_src = "SIMULATED tune.dev.mock.json"
    base = {"dev_benchmark_candidate": dev["candidate"], "dev_benchmark_judge": dev["judge"],
            "dev_benchmark_calls": dev["calls"], "dev_benchmark_recorded_share": dev["recorded_share"]}
    dyn = {**base, "tuning_label_free_judge": tune_cost, "tuning_source": tune_src, "total": bench_total + tune_cost}
    return {"static": {**base, "threshold_calibration": 0.0, "total": bench_total}, "dynamic": dyn}


def calibrate_static(args) -> dict:
    """Static router T on DEV (replay): cheapest T in a grid whose dev quality (final vote) >= floor; no t_max clamp
    (the static router never had one). Writes data/threshold.static4.dev.json. Refuses held-out."""
    if args.set != "dev":
        raise SystemExit("refused: the static threshold is calibrated on the dev set only")
    p = Params.from_config(seed=args.seed)
    rows = evalsets.load("dev")
    dec = get_decisions(args.backend, "dev", rows, args.seed)
    be = make_backend(args.backend, "dev", args.seed)
    grid = [round(0.30 + 0.05 * i, 2) for i in range(14)] + [1.01]
    res = []
    for t in grid:
        _, sm = run(rows, dec, be, p, t, ("static",))
        res.append({"T": t, "quality": sm["static"]["quality"], "cost": sm["static"]["cost_running"],
                    "cheap_share": sm["static"]["tiers"].get(p.cheap_tier["faq"], 0) / len(rows)})
    ok = [r for r in res if r["quality"] >= p.floor and r["T"] <= 1.0]
    best = min(ok, key=lambda r: r["cost"]) if ok else max((r for r in res if r["T"] <= 1.0), key=lambda r: r["quality"])
    print(f"static T on DEV ({args.backend}); floor {p.floor:.0%}")
    for r in res:
        print(f"  T={r['T']:.2f}  quality {r['quality']:.1%}  cost ${r['cost']:.4f}  cheap share {r['cheap_share']:.0%}"
              + ("  <- chosen" if r is best else ""))
    rec = {"threshold": best["T"], "feasible": bool(ok), "floor": p.floor, "set": "dev", "backend": args.backend,
           "grid": res, "note": "simulate.py calibrate-static: min dev cost s.t. dev final-vote quality >= floor; "
                                "if none, highest-quality T < 1"}
    if args.backend == "replay":
        STATIC_T_FILE.write_text(json.dumps(rec, indent=1) + "\n")
        print(f"written {STATIC_T_FILE.name}")
    return rec


def apply_gate(p: Params, static_t: float, use_gate: bool) -> tuple[Params, dict]:
    """DECISIONS.md 18: types whose learning judge agrees < min_agreement with Sol on DEV -> static rule."""
    from routing_demo.routers.per_type import learning_judge
    if not use_gate or not learning_judge.AGREE_OUT["dev"].exists():
        return p, {}
    g = learning_judge.gate("dev")
    return replace(p, static_types={t: static_t for t, ok in g.items() if not ok}), g


# ------------------------------------------------------------------ tuning (dev only)
GRID = {"judge_rate": [0.1, 0.2, 0.3], "window_min": [(10, 5), (10, 10), (20, 5), (20, 10), (20, 15), (30, 5), (30, 10), (30, 15)],
        "step": [0.02, 0.05], "t0": [0.40, 0.45, 0.55]}


def burst_reaction(rows_shift: list[dict], log: list[dict]) -> int | None:
    """Requests from the start of the GSM8K burst until T_reasoning first rises (None = never during the run)."""
    start = next(i for i, r in enumerate(rows_shift, 1) if r["source"] == "gsm8k")
    t0 = log[start - 1]["T_reasoning"] if start > 1 else None
    for r in log[start - 1:]:
        if t0 is not None and r["T_reasoning"] > t0:
            return r["step"] - start
    return None


def burst_report(stream: list[dict], log: list[dict], info: dict) -> dict:
    """Stress burst: for the burst's dominant predicted type, T at burst start, max T during the burst, steps from the
    burst start to the first rise (None = never), judged burst items, and the burst's cheap-tier share."""
    start = next(i for i, r in enumerate(stream) if r["source"] == "gsm8k")
    end = start + info["burst"]
    typ = max(info["burst_pred_types"], key=info["burst_pred_types"].get)
    t0 = log[start - 1][f"T_{typ}"] if start else log[0][f"T_{typ}"]
    rise = next((r["step"] - (start + 1) for r in log[start:end] if r[f"T_{typ}"] > t0), None)
    br = log[start:end]
    return {"type": typ, "T_start": t0, "T_max_in_burst": max(r[f"T_{typ}"] for r in br), "steps_to_first_rise": rise,
            "judged_in_burst": sum(r["judged"] for r in br), "cheap_share_in_burst":
            sum(r["tier"] != "large" for r in br) / len(br), "burst_quality": sum(r["pass"] for r in br) / len(br),
            "T_end": log[-1][f"T_{typ}"]}


def tune(args) -> dict:
    if args.set != "dev":
        raise SystemExit("refused: dynamic-router parameters may only be tuned on the dev set")
    from routing_demo.core.models import require_prices
    base = Params.from_config(seed=args.seed)
    require_prices(set(base.cheap_tier.values()) | {base.strong_tier})
    base, gate = apply_gate(base, static_threshold(), args.backend == "replay" and not getattr(args, "no_gate", False))
    if gate:
        print(f"agreement gate (dev): {gate}")
    rows = evalsets.load("dev")
    decisions = get_decisions(args.backend, "dev", rows, args.seed)
    stream, shift = order(rows, "stream", args.seed), order(rows, "shift", args.seed)
    results, judged_keys, judged_cost = [], {}, 0.0
    for jr, (window, min_s), step, t0 in itertools.product(*GRID.values()):
        p = replace(base, judge_rate=jr, window=window, min_samples=min_s, step=step,
                    t_init={k: t0 for k in base.types})
        strat = ("dynamic",)
        be = make_backend(args.backend, "dev", args.seed, getattr(args, "allow_calls", False))
        log, s = run(stream, decisions, be, p, static_threshold(), strat)
        for r in log:
            if r["judged"]:
                judged_keys[f"{r['id']}:{r['tier']}:{r['pred']}"] = r["cost_judge"]
        be2 = make_backend(args.backend, "dev", args.seed, getattr(args, "allow_calls", False))
        log2, _ = run(shift, decisions, be2, p, static_threshold(), strat)
        for r in log2:
            if r["judged"]:
                judged_keys[f"{r['id']}:{r['tier']}:{r['pred']}"] = r["cost_judge"]
        d = s[strat[0]]
        jq = [v for v in d["judged_quality"].values() if v is not None]
        results.append({"judge_rate": jr, "window": window, "min_samples": min_s, "step": step, "t0": t0,
                        "total_cost": d["cost_running"], "candidate_cost": d["cost_candidate"],
                        "judge_cost": d["cost_judge"], "quality": d["quality"],
                        "judged_quality_min": min(jq) if jq else None, "judged": d["judged"],
                        "first_move": d["first_move_step"], "burst_reaction": burst_reaction(shift, log2)})
    judged_cost = sum(judged_keys.values())  # distinct label-free calls the whole grid needs (replay caches them)
    ok = [r for r in results if r["quality"] >= base.floor]
    best = min(ok, key=lambda r: r["total_cost"]) if ok else max(results, key=lambda r: r["quality"])
    print_tradeoff(results, base.floor, args.backend)
    _, bs = run(stream, decisions, make_backend(args.backend, "dev", args.seed, getattr(args, "allow_calls", False)),
                base, static_threshold(), ("always_small", "always_large", "static"))
    print("reference lines on the same dev stream: " + " · ".join(
        f"{k} ${v['cost_running']:.4f} {v['quality']:.1%}" for k, v in bs.items()))
    print(f"\nobjective: min TOTAL running cost (candidate + judge) s.t. reference-judged quality >= floor {base.floor:.0%}")
    print(f"{len(ok)}/{len(results)} configurations meet the floor; "
          + ("chosen: " if ok else "NONE meets the floor; highest-quality fallback: ") + json.dumps(best))
    print(f"distinct label-free judge calls for the whole grid: {len(judged_keys)} (~${judged_cost:.2f})")
    params = {"judge_rate": best["judge_rate"], "window": best["window"],
              "min_samples": best["min_samples"], "step": best["step"], "t_init": {k: best["t0"] for k in base.types}}
    record = {"tuned_on": "dev", "backend": args.backend, "floor": base.floor, "feasible": bool(ok),
              "objective": "min total running cost (candidate + judge) s.t. reference-judged dev quality >= floor",
              "params": params, "best": best, "tuning_label_free_judge_calls": len(judged_keys),
              "tuning_judge_cost_usd": judged_cost, "grid": results}
    SIM_DIR.mkdir(parents=True, exist_ok=True)
    with open(SIM_DIR / f"tune.dev.{args.backend}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    (SIM_DIR / f"tune.dev.{args.backend}.json").write_text(json.dumps(record, indent=1) + "\n")
    if args.backend == "mock":
        print(f"mock backend: SIMULATED. {TUNED.name} NOT written; table in data/sim/tune.dev.mock.csv")
    else:
        TUNED.write_text(json.dumps(record, indent=1) + "\n")
        print(f"written {TUNED.name}")
    return record


def print_tradeoff(results: list[dict], floor: float, kind: str) -> None:
    tag = "SIMULATED (mock backend) — not results" if kind == "mock" else "replay of dev benchmark"
    print(f"\nTRADEOFF on DEV, {tag}. One row per judge_rate x (window, min_samples); best step/t0 for that pair "
          f"(min total cost among configs meeting the floor, else max quality).")
    print(f"{'judge':>5} {'win':>4} {'min':>4} {'step':>5} {'t0':>5} {'cand $':>8} {'judge $':>8} {'total $':>8} "
          f"{'quality':>8} {'judged':>7} {'1st move':>8} {'burst→move':>10}")
    keyf = lambda r: (r["judge_rate"], r["window"], r["min_samples"])
    for key in sorted({keyf(r) for r in results}):
        grp = [r for r in results if keyf(r) == key]
        ok = [r for r in grp if r["quality"] >= floor]
        b = min(ok, key=lambda r: r["total_cost"]) if ok else max(grp, key=lambda r: r["quality"])
        fm = "-" if b["first_move"] is None else b["first_move"]
        br = "none" if b["burst_reaction"] is None else b["burst_reaction"]
        jr = f"{b['judge_rate']:.1f}"
        print(f"{jr:>5} {b['window']:>4} {b['min_samples']:>4} {b['step']:>5.2f} {b['t0']:>5.2f} "
              f"{b['candidate_cost']:>8.4f} {b['judge_cost']:>8.4f} {b['total_cost']:>8.4f} {b['quality']:>8.1%}"
              f"{'' if ok else '*':1} {b['judged']:>6} {fm!s:>8} {br!s:>10}")
    print("* = no configuration in this row meets the floor (highest quality shown). '1st move' = request # of the "
          "first T_k change on the dev stream; 'burst→move' = requests after the GSM8K burst starts (dev shift "
          "scenario) until T_reasoning rises.")


# ------------------------------------------------------------------ estimate
def estimate(args) -> None:
    p = load_params(True, seed=args.seed)
    from routing_demo.core.models import require_prices
    require_prices(set(p.cheap_tier.values()) | {p.strong_tier})
    rows = evalsets.load(args.set)
    log, summ = run(order(rows, "stream", args.seed), mock_decisions(rows, args.seed), MockBackend(args.seed), p,
                    static_threshold(), setup=setup_costs("mock"))
    pairs = {(r["id"], r["tier"]) for r in log}
    by_id = {r["id"]: r for r in rows}
    cold_cand = sum(est_candidate_cost(by_id[i], t) for i, t in pairs)
    cold_ref = sum(est_reference_judge_cost(by_id[i]) for i, t in pairs)
    d = summ["dynamic"]
    n = len(rows)
    print(f"set={args.set}, {n} requests, {len(STRATEGIES)} strategies, one full sequential pass each "
          f"(router + tier mix from a MOCK run; prices from config.json)")
    print(f"  router: {n} local Decider calls (cached once, reused by static + dynamic; free, Mac mps)")
    print(f"  served responses: {len(STRATEGIES) * n} ({len(pairs)} distinct request x tier pairs, <= {2 * n})")
    print(f"  dynamic router's label-free judge calls: ~{d['judged']} (judge_rate {p.judge_rate:.0%} + "
          f"{d['explored']} explored) ~${d['cost_judge']:.2f}")
    print("  per-strategy cost of the run itself (candidate + run-time judge), if every answer were paid fresh:")
    for s, v in summ.items():
        print(f"    {s:<13} candidate ${v['cost_candidate']:.2f} + judge ${v['cost_judge']:.2f} = ${v['cost_running']:.2f}"
              f"   + setup ${v['setup']['total']:.2f} = ${v['cost_total_with_setup']:.2f}")
    print(f"  REPLAY (benchmark.{args.set} complete): 0 candidate calls, 0 reference-judge calls, "
          f"~{d['judged']} label-free judge calls ~${d['cost_judge']:.2f}")
    print(f"  COLD (no benchmark yet): {len(pairs)} candidate calls ~${cold_cand:.2f} + {len(pairs)} reference judge "
          f"calls ~${cold_ref:.2f} + ~{d['judged']} label-free judge ~${d['cost_judge']:.2f} "
          f"= ~${cold_cand + cold_ref + d['cost_judge']:.2f}")
    print(f"  traffic-shift scenario: 0 extra candidate calls (subset of {args.set}); its label-free judge calls are "
          f"cached when the same (request, tier, type) was judged in the stream run")
    print("  judge output tokens are an assumption (config judge.est_output_tokens); Opus thinking tokens too "
          "(models.large.est_output_tokens_extra). Worst cases: benchmark.py --estimate.")


def main() -> None:
    from routing_demo.core.models import CONFIG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="run", choices=["run", "tune", "decide", "calibrate-static"])
    ap.add_argument("--set", choices=["dev", "heldout"])
    ap.add_argument("--scenario", choices=["stream", "shift", "stress"], default="stream")
    ap.add_argument("--no-gate", action="store_true", help="ignore the per-type agreement gate (DECISIONS.md 18)")
    ap.add_argument("--backend", choices=["mock", "replay"], default="mock")
    ap.add_argument("--allow-calls", action="store_true", help="replay: fetch missing label-free verdicts (PAID judge)")
    ap.add_argument("--static-t", type=float, help="static router threshold (default: dev threshold file, else config 0.45)")
    ap.add_argument("--no-tuned", action="store_true", help="ignore data/dynamic_params.dev_calib_v1.json")
    ap.add_argument("--no-setup", action="store_true", help="do not add one-off dev setup costs")
    ap.add_argument("--seed", type=int, default=CONFIG["dynamic_router"]["seed"])
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--t-max", type=float, help="sensitivity only: override the dynamic clamp t_max (default config 0.70)")
    ap.add_argument("--tag", default="", help="suffix for the output files (e.g. nogate, tmax095)")
    a = ap.parse_args()
    a.set = a.set or ("dev" if a.cmd == "tune" else "heldout")
    if a.cmd == "tune":
        tune(a)
        return
    if a.cmd == "calibrate-static":
        calibrate_static(a)
        return
    if a.cmd == "decide":
        decider_decisions(a.set, evalsets.load(a.set))
        return
    if a.estimate:
        return estimate(a)
    from routing_demo.core.models import require_prices
    params = load_params(not a.no_tuned, seed=a.seed)
    if a.t_max is not None:
        params = replace(params, t_max=a.t_max)
    require_prices(set(params.cheap_tier.values()) | {params.strong_tier})
    rows = evalsets.load(a.set)
    decisions = get_decisions(a.backend, a.set, rows, a.seed)
    backend = make_backend(a.backend, a.set, a.seed, a.allow_calls)
    st = a.static_t if a.static_t is not None else static_threshold()
    params, gate = apply_gate(params, st, a.backend == "replay" and not a.no_gate)
    stress = None
    if a.scenario == "stress":
        stream, stress = stress_order(rows, decisions, backend, a.seed, STRESS_CONF_MIN,
                                      next(iter(params.cheap_tier.values())))
        print(f"stress burst: {json.dumps(stress)}")
    else:
        stream = order(rows, a.scenario, a.seed)
    setup = {} if a.no_setup else setup_costs(a.backend)
    log, summary = run(stream, decisions, backend, params, st, setup=setup)
    if stress:
        for strat in DYNAMIC:
            summary[strat]["burst"] = burst_report(stream, [r for r in log if r["strategy"] == strat], stress)
    stem = f"{a.scenario}.{a.set}.{a.backend}" + (f".{a.tag}" if a.tag else "")
    write_csv(log, SIM_DIR / f"{stem}.csv")
    (SIM_DIR / f"{stem}.summary.json").write_text(json.dumps({"static_T": st, "gate": gate, "stress": stress,
                                                               "params": params.__dict__, "summary": summary},
                                                              indent=1, default=str))
    if gate:
        print(f"agreement gate (dev): {gate}  (False = static rule inside the dynamic strategies)")
    tag = "SIMULATED (mock backend)" if a.backend == "mock" else "replay of cached benchmark answers"
    print(f"{stem}: {len(stream)} requests · {tag} · static T = {st}")
    print(f"{'strategy':<13}{'cand $':>9}{'judge $':>9}{'run $':>9}{'setup $':>9}{'total $':>9}{'$/req am.':>10}"
          f"{'quality':>9}{'p50 s':>7}  tiers")
    for s, v in summary.items():
        print(f"{s:<13}{v['cost_candidate']:>9.4f}{v['cost_judge']:>9.4f}{v['cost_running']:>9.4f}"
              f"{v['setup']['total']:>9.4f}{v['cost_total_with_setup']:>9.4f}{v['cost_per_request_amortised']:>10.5f}"
              f"{v['quality']:>9.1%}{v['p50_ms']/1000:>7.2f}  {v['tiers']}")
        if v["final_T"]:
            print(f"{'':<13}judged {v['judged']} explored {v['explored']} first move @{v['first_move_step']} "
                  f"final T {v['final_T']}")
        if v.get("burst"):
            print(f"{'':<13}burst: {json.dumps(v['burst'])}")
    print(f"-> {SIM_DIR / (stem + '.csv')}  (plot: uv run --group plot python -m routing_demo.reports.plot_curves {stem})")


if __name__ == "__main__":
    main()
