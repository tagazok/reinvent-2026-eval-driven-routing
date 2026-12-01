"""Cost estimate of the whole real run (Luca's OK 2026-10-31 17:20; stop at ~$65). No calls.

  uv run python -m routing_demo.harness.estimates.estimate_plan            # breakdown per step, typical and worst case, vs budget and spend so far

Steps (in order): smoke calls (1 Opus 5.5, 1 learning judge) -> GPT-5.6 Sol vs CUAD agreement (judge_agreement.py)
-> dev benchmark (Nova Micro + Opus 5.5, Sol final vote) -> learning judge on every dev answer (agreement gate,
tuning) -> held-out benchmark -> learning judge on every held-out answer -> sequential runs (stream / shift /
stress, filter on/off, tuning, static calibration): replay only, 0 new calls.
"""
from __future__ import annotations

import json

from routing_demo.core import evalsets
from routing_demo.routers.per_type import learning_judge
from routing_demo.core.models import CONFIG, budget_usd, judge_cost_estimate, model_price, spent_usd

OUT_TOK = {"faq": 70, "out_of_scope": 70, "extraction": 120, "reasoning": 300, "ambiguous": 60}


def lj_pass(rows: list[dict], tiers: list[str]) -> tuple[int, float, float]:
    """Learning-judge calls over every (row, tier) answer: typical (est answer length) and worst (answer at cap)."""
    n = typ = worst = 0.0
    pin, pout = learning_judge.price()
    for r in rows:
        for t in tiers:
            n += 1
            typ += learning_judge.est_cost(len(r["prompt"]), OUT_TOK.get(r["slice"], 150) * 4, r["slice"])
            cap = CONFIG["models"][t].get("max_tokens", CONFIG["max_tokens"])
            worst += learning_judge.est_cost(len(r["prompt"]), cap * 4, r["slice"]) + \
                (CONFIG["learning_judge"]["max_tokens"] - CONFIG["learning_judge"].get("est_output_tokens", 30)) * pout / 1e6
    return int(n), typ, worst


def bench(rows, tiers) -> tuple[int, float, float, float, float]:
    n, c, j, cm, jm = bench_todo([(r, t) for r in rows for t in tiers])
    return n, c, j, cm, jm


def bench_todo(todo, scale: dict | None = None) -> tuple[int, float, float, float, float]:
    """(row, tier) answers + Sol final votes. `scale` {tier: measured/estimated output-token ratio} re-scales the
    candidate output estimate with what the dev run measured."""
    from routing_demo.core.models import judge_cost_estimate as jce
    c = cm = j = jm = 0.0
    for r, t in todo:
        if True:
            m = CONFIG["models"][t]
            pin, pout = model_price(t)
            o = OUT_TOK.get(r["slice"], 150)
            tin = len(r["prompt"]) / 4 + 90
            c += (tin * pin + (o + m.get("est_output_tokens_extra", 0)) * (scale or {}).get(t, 1.0) * pout) / 1e6
            cm += (tin * pin + m.get("max_tokens", CONFIG["max_tokens"]) * pout) / 1e6
            ref = len(str(r.get("expected") or "")) if r.get("expected") is not None else 0
            a = (len(r["prompt"]), o * 4, r.get("rubric") or r["slice"], ref)
            j += jce(*a)
            jm += jce(*a, output_tokens=CONFIG["judge"].get("max_output_tokens", 1200))
    return len(todo), c, j, cm, jm


def main() -> None:
    tiers = CONFIG["eval_tiers"]
    dev, held = evalsets.load("dev"), evalsets.load("heldout")
    lines = []
    pin, pout = model_price("large")
    opus_smoke = (200 * pin + (300 + CONFIG["models"]["large"].get("est_output_tokens_extra", 0)) * pout) / 1e6
    opus_smoke_w = (200 * pin + CONFIG["models"]["large"]["max_tokens"] * pout) / 1e6
    lines.append(("0 smoke: 1 Opus 5.5 call + 1 learning-judge call", 2, opus_smoke + 0.0003, opus_smoke_w + 0.001))
    cuad = [r for r in dev if r["source"] == "cuad"][:50]
    sj = sum(judge_cost_estimate(len(r["prompt"]), len(str(r["expected"])), "extraction_cuad", len(str(r["expected"])))
             for r in cuad) * 2
    sjw = sum(judge_cost_estimate(len(r["prompt"]), len(str(r["expected"])), "extraction_cuad", len(str(r["expected"])),
                                  output_tokens=CONFIG["judge"].get("max_output_tokens", 1200)) for r in cuad) * 2
    lines.append(("1 GPT-5.6 Sol vs CUAD annotations (judge_agreement.py, 50 items x 2)", 100, sj, sjw))
    n, c, j, cm, jm = bench(dev, tiers)
    lines.append((f"2 dev benchmark: {n} answers (Nova Micro + Opus 5.5) + {n} Sol final votes", 2 * n, c + j, cm + jm))
    n2, t2, w2 = lj_pass(dev, tiers)
    lines.append((f"3 learning judge ({CONFIG['learning_judge']['id']}) on all {n2} dev answers", n2, t2, w2))
    n, c, j, cm, jm = bench(held, tiers)
    lines.append((f"4 held-out benchmark: {n} answers + {n} Sol final votes", 2 * n, c + j, cm + jm))
    n3, t3, w3 = lj_pass(held, tiers)
    lines.append((f"5 learning judge on all {n3} held-out answers", n3, t3, w3))
    lines.append(("6 sequential runs: stream/shift/stress x dev/held-out, filter on/off, tune grid, static T "
                  "(replay of 2-5)", 0, 0.0, 0.0))
    tt = sum(l[2] for l in lines)
    tw = sum(l[3] for l in lines)
    print(f"{'step':<100}{'calls':>7}{'typical $':>11}{'worst $':>10}")
    for name, calls, t, w in lines:
        print(f"{name:<100}{calls:>7}{t:>11.2f}{w:>10.2f}")
    print(f"{'TOTAL':<100}{sum(l[1] for l in lines):>7}{tt:>11.2f}{tw:>10.2f}")
    print(f"budget ${budget_usd():.2f} · spent so far (data/spend_ledger.jsonl) ${spent_usd():.2f} · "
          f"typical {'WITHIN' if tt <= budget_usd() else 'ABOVE'} budget")
    print("worst case = every answer and every judge output at its max_tokens cap; the budget stop "
          "(models.check_budget) halts the run before any call that would cross the budget.")
    json.dump({"steps": [dict(zip(("step", "calls", "typical_usd", "worst_usd"), l)) for l in lines],
               "typical_usd": tt, "worst_usd": tw, "budget_usd": budget_usd()},
              open(evalsets.DATA_DIR / "estimate_plan.json", "w"), indent=1)


if __name__ == "__main__":
    main()
