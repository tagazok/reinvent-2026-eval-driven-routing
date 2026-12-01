"""Pre-talk benchmark: run every request on all 3 tiers, judge every answer, cache it.

This is Step 4 of the talk ("benchmark candidates").
Output: data/benchmark.json for the 50 live-demo requests, data/benchmark.<set>.json for the others
         (per request x tier: answer, tokens, latency, cost, judge verdict)
         + a per-slice pass-rate table with 95% one-sided Wilson lower bounds.

Run:  uv run python -m routing_demo.harness.benchmark                    (live50: the 50 stage requests; skips cached entries)
      uv run python -m routing_demo.harness.benchmark --set dev          (dev/calibration set, TRAIN splits: tune here)
      uv run python -m routing_demo.harness.benchmark --set heldout      (held-out, TEST splits: run ONCE, with prompts/rubric/T frozen)
      uv run python -m routing_demo.harness.benchmark --set heldout --estimate   (print call counts and a cost estimate, no calls)
Sets are defined in evalsets.py.
"""
from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo import paths
from routing_demo.core import evalsets
from routing_demo.core.models import CONFIG, ask, judge

ROOT = paths.DEMO_ROOT
OUT = evalsets.BENCHMARK_OUT["live50"]  # re-pointed in main() from --set
TIERS = list(CONFIG["models"])  # live50 (stage demo): every configured tier


def tiers_for(set_name: str) -> list[str]:
    """Held-out / dev: config eval_tiers (Luca 2026-10-31: Nova Micro + Opus 5.5). live50: all tiers."""
    return TIERS if set_name == "live50" else list(CONFIG.get("eval_tiers", TIERS))


def wilson_lower(passes: int, n: int, z: float = 1.645) -> float:
    if n == 0:
        return 0.0
    p = passes / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def run_one(row: dict, tier: str) -> dict:
    a = ask(tier, row["prompt"], row.get("domain"))
    v = judge(row["prompt"], a.text, row["slice"], row.get("expected"), row.get("rubric"))
    return {"id": row["id"], "tier": tier, "slice": row["slice"], "text": a.text,
            "input_tokens": a.input_tokens, "output_tokens": a.output_tokens,
            "latency_ms": round(a.latency_ms, 1), "cost_usd": a.cost_usd,
            "pass": v["pass"], "reason": v["reason"],
            **{k: v[k] for k in ("judge_input_tokens", "judge_output_tokens", "judge_cost_usd") if k in v}}


def rejudge(cache: dict, rows: dict) -> None:
    """Re-score cached answers with the current rubric (no new candidate calls)."""
    from routing_demo.core.models import RUBRIC_VERSION
    keys = [k for k, v in cache.items() if v.get("rubric") != RUBRIC_VERSION]
    print(f"re-judging {len(keys)} answers with rubric {RUBRIC_VERSION}")
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(judge, rows[cache[k]["id"]]["prompt"], cache[k]["text"], cache[k]["slice"],
                            rows[cache[k]["id"]].get("expected"), rows[cache[k]["id"]].get("rubric")): k for k in keys}
        for i, f in enumerate(as_completed(futs), 1):
            k = futs[f]
            try:
                v = f.result()
                cache[k].update({"pass": v["pass"], "reason": v["reason"], "rubric": RUBRIC_VERSION,
                                 **{x: v[x] for x in ("judge_input_tokens", "judge_output_tokens", "judge_cost_usd") if x in v}})
            except Exception as e:
                print(k, "ERROR", e)
            if i % 20 == 0:
                OUT.write_text(json.dumps(cache, indent=1))
                print(f"{i}/{len(keys)}", flush=True)
    OUT.write_text(json.dumps(cache, indent=1))


def report(cache: dict) -> None:
    print("\nslice        tier    pass/n   rate   LCB95(one-sided)")
    for s in evalsets.ALL_SLICES:
        for t in TIERS:
            items = [v for v in cache.values() if v["slice"] == s and v["tier"] == t]
            k = sum(v["pass"] for v in items)
            n = len(items)
            if n:
                print(f"{s:<12} {t:<7} {k:>2}/{n:<4} {k/n:6.0%}   {wilson_lower(k, n):.0%}")
    print("(Wilson bounds treat items as independent; for clustered CIs run: uv run python -m routing_demo.core.bootstrap --set <set> --tier <tier>)")


def estimate(rows: list[dict], cache: dict) -> None:
    """Call counts + a rough cost estimate (chars/4 tokens in; output tokens from the live50 benchmark per slice)."""
    todo = [(r, t) for r in rows for t in TIERS if f"{r['id']}:{t}" not in cache]
    print(candidate_and_judge_estimate(todo))


def candidate_and_judge_estimate(todo: list[tuple[dict, str]], judged: bool = True) -> str:
    """Estimate for (row, tier) candidate calls (+ one reference judge call each). Typical and worst case."""
    from routing_demo.core.models import judge_cost_estimate, model_price
    sys_tok = 90
    out_tok = {"faq": 70, "out_of_scope": 70, "extraction": 120, "reasoning": 300, "ambiguous": 60}
    tot = cmax = jt = jmax = 0.0
    for r, t in todo:
        m = CONFIG["models"][t]
        pin, pout = model_price(t)
        o = out_tok.get(r["slice"], 150)
        tin = len(r["prompt"]) / 4 + sys_tok
        tot += (tin * pin + (o + m.get("est_output_tokens_extra", 0)) * pout) / 1e6
        cmax += (tin * pin + m.get("max_tokens", CONFIG["max_tokens"]) * pout) / 1e6
        if judged:
            ref = len(str(r.get("expected") or "")) if r.get("expected") is not None else 0
            args = (len(r["prompt"]), o * 4, r.get("rubric") or r["slice"], ref)
            jt += judge_cost_estimate(*args)
            jmax += judge_cost_estimate(*args, output_tokens=CONFIG["judge"].get("max_output_tokens", 1200))
    nj = len(todo) if judged else 0
    return (f"{len(todo)} candidate calls (Bedrock) + {nj} judge calls ({CONFIG['judge']['id']})\n"
            f"  typical: candidate ~${tot:.2f} + judge ~${jt:.2f} = ~${tot + jt:.2f}\n"
            f"  worst case (every call hits its max_tokens cap): candidate ${cmax:.2f} + judge ${jmax:.2f} = ${cmax + jmax:.2f}\n"
            f"  (config.json prices; output tokens assumed: see config judge.est_output_tokens, models.*.est_output_tokens_extra)")


def main() -> None:
    import sys
    global OUT
    from routing_demo.core.models import RUBRIC_VERSION
    set_name = sys.argv[sys.argv.index("--set") + 1] if "--set" in sys.argv else "live50"
    global TIERS
    rows = evalsets.load(set_name)
    OUT = evalsets.BENCHMARK_OUT[set_name]
    TIERS = tiers_for(set_name)
    from routing_demo.core.models import require_prices
    require_prices(TIERS)  # placeholder price -> refuse before any call or estimate
    print(f"set = {set_name} ({len(rows)} requests) -> {OUT.name}")
    cache = json.loads(OUT.read_text()) if OUT.exists() else {}
    if "--estimate" in sys.argv:
        estimate(rows, cache)
        return
    if "--rejudge" in sys.argv:
        rejudge(cache, {r["id"]: r for r in rows})
        report(cache)
        return
    if "--report" in sys.argv:
        report(cache)
        return
    todo = [(r, t) for r in rows for t in TIERS if f"{r['id']}:{t}" not in cache]
    print(f"{len(todo)} calls to run ({len(cache)} cached)", flush=True)
    if todo and set_name != "live50":
        # budget stop (Luca 2026-10-31: ~$65): refuse to START unless spent + typical estimate fits; per-call checks
        # in models.ask/judge stop it mid-run if the real cost runs ahead of the estimate
        from routing_demo.harness.estimates.estimate_plan import bench_todo
        from routing_demo.core.models import check_budget
        _, c, j, _, _ = bench_todo(todo)
        reserve = float(sys.argv[sys.argv.index("--reserve") + 1]) if "--reserve" in sys.argv else c + j
        check_budget(reserve, f"benchmark {set_name} ({len(todo)} answers)")
    import os
    os.environ.setdefault("DEMO_STEP", f"benchmark.{set_name}")
    with ThreadPoolExecutor(max_workers=int(os.environ.get("DEMO_WORKERS", "6"))) as pool:
        futs = {pool.submit(run_one, r, t): (r, t) for r, t in todo}
        for i, f in enumerate(as_completed(futs), 1):
            r, t = futs[f]
            try:
                res = f.result()
                res["rubric"] = RUBRIC_VERSION
                cache[f"{r['id']}:{t}"] = res
                print(f"[{i}/{len(todo)}] #{r['id']!s:>2} {t:<6} pass={res['pass']}", flush=True)
            except SystemExit as e:  # budget stop: save what we have, cancel the rest
                OUT.write_text(json.dumps(cache, indent=1))
                for g in futs:
                    g.cancel()
                print(f"STOP: {e}", flush=True)
                raise
            except Exception as e:  # keep going; re-run fills the gaps
                print(f"[{i}/{len(todo)}] #{r['id']!s:>2} {t:<6} ERROR {e}", flush=True)
            if i % 10 == 0:
                OUT.write_text(json.dumps(cache, indent=1))
    OUT.write_text(json.dumps(cache, indent=1))
    report(cache)


if __name__ == "__main__":
    main()
