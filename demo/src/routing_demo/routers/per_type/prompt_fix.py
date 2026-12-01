"""Prompt fixes v2 (config prompt_variants.v2, PROPOSED): GSM8K final numeric answer + explicit out-of-scope refusal.

PREPARED, NOT RUN. One paid DEV pass re-answers every dev request whose Decider-PREDICTED type is covered by the
variant (reasoning, out_of_scope: the prompt is picked by the router's type, so misclassified requests get it too),
on both tiers, then GPT-5.6 Sol (final vote) and Ministral 3 14B (learning judge) score the new answers, and
DeepSeek V3.2 (config cross_family_check) gives a cross-family second verdict on a seeded sample.
Held-out is never touched (refused).

  uv run python -m routing_demo.routers.per_type.prompt_fix estimate                         # no calls: answers, judges, typical + worst cost
  DEMO_STEP=prompt_fix.v2.dev uv run python -m routing_demo.routers.per_type.prompt_fix run --confirm-paid    # PAID (needs Luca's OK)
  uv run python -m routing_demo.routers.per_type.prompt_fix replay                           # no calls: event-router what-ifs with v2 answers

Outputs: data/benchmark.dev_calib_v1.v2.json, data/learning_judge.dev.v2.json, data/cross_check.dev.v2.json.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.core import evalsets
from routing_demo.core.models import CONFIG

VARIANT = "v2"
TIERS = ("small", "large")
BENCH_V2 = evalsets.DATA_DIR / f"benchmark.dev_calib_v1.{VARIANT}.json"
LJ_V2 = evalsets.DATA_DIR / f"learning_judge.dev.{VARIANT}.json"
CROSS_V2 = evalsets.DATA_DIR / f"cross_check.dev.{VARIANT}.json"


def plan(set_name: str = "dev") -> tuple[list[tuple[dict, str, str]], dict]:
    """[(row, tier, predicted type)] for every request whose predicted type the variant covers."""
    from routing_demo.routers.per_type import simulate
    if set_name != "dev":
        raise SystemExit("refused: prompt variants are selected on the DEV set only (held-out is used once, frozen)")
    rows = evalsets.load("dev")
    dec = json.loads(simulate.DYN_DECISIONS["dev"].read_text())
    types = CONFIG["prompt_variants"][VARIANT]["types"]
    todo = [(r, t, dec[r["id"]]["pred"]) for r in rows if dec[r["id"]]["pred"] in types for t in TIERS]
    return todo, dec


def families() -> dict:
    """Candidates sharing a family with the final judge -> mandatory cross-family sample (Tech-e-lla's rule)."""
    jf = CONFIG["judge"].get("family")
    return {t: CONFIG["models"][t].get("family") for t in TIERS} | {"final_judge": jf,
            "same_family_as_final_judge": [t for t in TIERS if CONFIG["models"][t].get("family") == jf]}


def cross_sample(keys: list[str], n: int, seed: int = 20261031) -> list[str]:
    """Seeded sample: every answer from a candidate sharing the final judge's family, plus n calibration answers."""
    same = set(families()["same_family_as_final_judge"])
    must = [k for k in keys if k.rsplit(":", 1)[1] in same]
    rest = sorted(k for k in keys if k not in must)
    random.Random(seed).shuffle(rest)
    return must + rest[:n]


def estimate(n_cross: int | None = None) -> dict:
    """Typical = max(recorded cost of the same (item, tier) answers with today's prompts, formula estimate);
    worst = every call at its max_tokens cap. Prices from config.json."""
    from routing_demo.routers.per_type import learning_judge
    from routing_demo.harness.estimates.estimate_plan import bench_todo
    from routing_demo.core.models import spent_usd, budget_usd
    todo, _ = plan()
    bench = json.loads(evalsets.BENCHMARK_OUT["dev"].read_text())
    lj = json.loads(learning_judge.LJ_OUT["dev"].read_text())
    keys = [f"{r['id']}:{t}" for r, t, _ in todo]
    rec_c = sum(float(bench[k]["cost_usd"]) for k in keys)
    rec_j = sum(float(bench[k]["judge_cost_usd"]) for k in keys)
    rec_l = sum(float(lj[k]["cost_usd"]) for k in keys)
    _, f_c, f_j, w_c, w_j = bench_todo([(r, t) for r, t, _ in todo])
    pin, pout = learning_judge.price()
    lcfg = CONFIG["learning_judge"]
    f_l = sum(learning_judge.est_cost(len(r["prompt"]), 300 * 4, ty) for r, _, ty in todo)
    w_l = sum(learning_judge.est_cost(len(r["prompt"]), CONFIG["models"][t].get("max_tokens", CONFIG["max_tokens"]) * 4, ty)
              + (lcfg["max_tokens"] - lcfg.get("est_output_tokens", 30)) * pout / 1e6 for r, t, ty in todo)
    xc = CONFIG["cross_family_check"]
    n_cross = xc["calibration_sample"] if n_cross is None else n_cross
    xs = cross_sample(keys, n_cross)
    jin = statistics.mean(float(bench[k]["judge_input_tokens"]) for k in keys)
    # input grows with a longer answer: worst case adds the candidate's max_tokens to the judge input
    x_typ = sum((float(bench[k]["judge_input_tokens"]) * xc["in"] + xc["est_output_tokens"] * xc["out"]) / 1e6 for k in xs)
    x_w = sum(((float(bench[k]["judge_input_tokens"]) + CONFIG["models"][k.rsplit(':', 1)[1]].get("max_tokens", CONFIG["max_tokens"]))
               * xc["in"] + xc["max_tokens"] * xc["out"]) / 1e6 for k in xs)
    typ = {"candidates": max(rec_c, f_c), "final_judge_sol": max(rec_j, f_j), "learning_judge": max(rec_l, f_l),
           "cross_family_check": x_typ}
    worst = {"candidates": w_c, "final_judge_sol": w_j, "learning_judge": w_l, "cross_family_check": x_w}
    res = {"answers": len(todo), "items": len({r["id"] for r, _, _ in todo}),
           "by_pred_type": {t: sum(1 for _, _, ty in todo if ty == t) // len(TIERS) for t in CONFIG["prompt_variants"][VARIANT]["types"]},
           "by_true_slice": {s: sum(1 for r, _, _ in todo if r["slice"] == s) // len(TIERS) for s in evalsets.ALL_SLICES
                             if any(r["slice"] == s for r, _, _ in todo)},
           "cross_family_sample": len(xs), "families": families(),
           "recorded_same_answers": {"candidates": rec_c, "final_judge_sol": rec_j, "learning_judge": rec_l},
           "formula": {"candidates": f_c, "final_judge_sol": f_j, "learning_judge": f_l},
           "typical": typ, "typical_total": sum(typ.values()), "worst": worst, "worst_total": sum(worst.values()),
           "mean_sol_judge_input_tokens": jin, "spent_so_far": spent_usd(), "budget": budget_usd()}
    res["fits_budget_typical"] = res["spent_so_far"] + res["typical_total"] <= res["budget"]
    res["fits_budget_worst"] = res["spent_so_far"] + res["worst_total"] <= res["budget"]
    return res


def run(confirm: bool, workers: int, n_cross: int | None) -> None:
    from routing_demo.routers.per_type import learning_judge
    from routing_demo.core.models import ask, check_budget, judge
    if not confirm:
        raise SystemExit("refused: PAID pass. Re-run with --confirm-paid only after Luca's explicit OK.")
    est = estimate(n_cross)
    check_budget(est["typical_total"], f"prompt-fix v2 dev pass ({est['answers']} answers)")
    os.environ.setdefault("DEMO_STEP", f"prompt_fix.{VARIANT}.dev")
    todo, _ = plan()
    bench = json.loads(BENCH_V2.read_text()) if BENCH_V2.exists() else {}
    ljc = json.loads(LJ_V2.read_text()) if LJ_V2.exists() else {}

    def one(r, t, ty):
        a = ask(t, r["prompt"], r.get("domain"), ty, VARIANT)
        v = judge(r["prompt"], a.text, r["slice"], r.get("expected"), r.get("rubric"))
        l = learning_judge.judge(r["prompt"], a.text, ty)
        return ({"id": r["id"], "tier": t, "slice": r["slice"], "pred": ty, "variant": VARIANT, "text": a.text,
                 "input_tokens": a.input_tokens, "output_tokens": a.output_tokens, "latency_ms": round(a.latency_ms, 1),
                 "cost_usd": a.cost_usd, "pass": v["pass"], "reason": v["reason"],
                 **{k: v[k] for k in ("judge_input_tokens", "judge_output_tokens", "judge_cost_usd") if k in v}},
                {**l, "type": ty})
    work = [(r, t, ty) for r, t, ty in todo if f"{r['id']}:{t}" not in bench]
    print(f"prompt-fix {VARIANT}: {len(work)} answers to run ({len(bench)} cached); typical ~${est['typical_total']:.2f}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(one, *w): w for w in work}
        for i, f in enumerate(as_completed(futs), 1):
            r, t, _ = futs[f]
            k = f"{r['id']}:{t}"
            try:
                bench[k], ljc[k] = f.result()
            except SystemExit as e:
                for g in futs:
                    g.cancel()
                BENCH_V2.write_text(json.dumps(bench, indent=1))
                LJ_V2.write_text(json.dumps(ljc, indent=0))
                print(f"STOP: {e}")
                raise
            except Exception as e:
                print(k, "ERROR", e)
            if i % 20 == 0:
                BENCH_V2.write_text(json.dumps(bench, indent=1))
                LJ_V2.write_text(json.dumps(ljc, indent=0))
                print(f"{i}/{len(work)}", flush=True)
    BENCH_V2.write_text(json.dumps(bench, indent=1))
    LJ_V2.write_text(json.dumps(ljc, indent=0))
    # cross-family second verdict (same reference-based prompt as Sol), on the seeded sample
    xc = CONFIG["cross_family_check"]
    cross = json.loads(CROSS_V2.read_text()) if CROSS_V2.exists() else {}
    rows = {r["id"]: r for r in evalsets.load("dev")}
    for k in cross_sample(sorted(bench), xc["calibration_sample"] if n_cross is None else n_cross):
        if k in cross:
            continue
        r, e = rows[k.rsplit(":", 1)[0]], bench[k]
        v = judge(r["prompt"], e["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
        cross[k] = {**v, "judge": xc["id"], "sol_pass": e["pass"]}
        CROSS_V2.write_text(json.dumps(cross, indent=1))
    n = len(cross)
    agree = sum(bool(v["pass"]) == bool(v["sol_pass"]) for v in cross.values())
    print(f"cross-family check ({xc['id']}) vs Sol: {agree}/{n} agree")


def merged() -> tuple[dict, dict]:
    """Recorded dev answers with the v2 answers overlaid (only the re-run keys change)."""
    from routing_demo.routers.per_type import learning_judge
    if not BENCH_V2.exists():
        raise SystemExit(f"{BENCH_V2.name} missing: the paid v2 dev pass has not been run")
    b = json.loads(evalsets.BENCHMARK_OUT["dev"].read_text()) | json.loads(BENCH_V2.read_text())
    l = json.loads(learning_judge.LJ_OUT["dev"].read_text()) | json.loads(LJ_V2.read_text())
    return b, l


def replay() -> None:
    """After the paid pass: the event-router strategies and the policy-per-type composite with v2 answers ($0)."""
    from routing_demo.routers.per_type import event_router as er
    from routing_demo.routers.per_type import whatif
    b, l = merged()
    stream, dec, _, p0, st, agr = er.dev_context("dev")
    c = (stream, dec, er.Recorded("dev", bench=b, lj=l), p0, st, agr)
    print("NOTE: the 85% gate still uses the agreement measured on the OLD answers; re-measure on v2 answers before "
          "trusting a gate change.")
    for name, pol in [("always_small", "always_small"), ("always_large", "always_large"), ("static", "static"),
                      ("cascade reasoning", {**{k: "static" for k in er.TYPES}, "reasoning": "cascade"})]:
        s = whatif.go(c, pol)[0]["ALL"]
        print(f"{name:<20} quality {s['quality']:.1%}  run ${s['cost_running']:.3f}")
    cands = whatif.per_type_candidates(c)
    ch = whatif.composite(c, cands, whatif.RECOMMENDED_REL)
    pol, params = whatif.policy_map(ch, p0, st)
    s = whatif.go(c, pol, params)[0]["ALL"]
    print(f"composite (REL {whatif.RECOMMENDED_REL}) {pol}: quality {s['quality']:.1%}  run ${s['cost_running']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["estimate", "run", "replay"])
    ap.add_argument("--set", default="dev")
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--cross-n", type=int, help="cross-family calibration sample (default config 100)")
    a = ap.parse_args()
    if a.set != "dev":
        raise SystemExit("refused: dev only")
    if a.cmd == "estimate":
        e = estimate(a.cross_n)
        print(json.dumps(e, indent=1))
        (evalsets.DATA_DIR / f"estimate.prompt_fix.{VARIANT}.json").write_text(json.dumps(e, indent=1) + "\n")
    elif a.cmd == "run":
        run(a.confirm_paid, a.workers, a.cross_n)
    else:
        replay()


if __name__ == "__main__":
    main()
