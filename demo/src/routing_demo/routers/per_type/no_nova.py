"""Nova Micro removed from routing (Luca, 2026-11-01 08:32 Rome). $0: recomputed from the cached dev answers
(26 cells x 360) and the cached Sol + Opus 5.5 verdicts. DEV ONLY; no held-out file is opened.

Routing uses the real classifier (the Decider's predicted type, data/router_decisions.dynamic.dev.json via
generic_matrix.arms_generic), so the 42 faq items it labels out_of_scope go to the out_of_scope model.

Fixed configs (type -> one cell, no learning judge on the path; Ministral gate closed, DISCUSSION.md §13):
  old_per_type_0.92_nova  faq Sonnet low, extraction Sonnet high, reasoning Luna 6 none, OOS Nova Micro (frozen pick)
  a_per_type_luna_oos     faq Sonnet low, extraction Sonnet high, reasoning Luna 6 none, OOS Luna 6 none
  b_luna_ext_sonnet       Luna 6 none everywhere, extraction Sonnet high
  c_luna_faq_ext_sonnet   Luna 6 none everywhere, faq + extraction Sonnet at the best level per type (in-sample)
  d_always_luna6_none     always Luna 6 none
  e_always_sonnet_best    always Sonnet 5.5 at the best overall level (in-sample)
  f_<sel>_<rule>          per type, a cell from {Luna 6 none/low/medium/high, Sonnet low/medium/high} selected on the
                          rule <rule> (Opus only / both-pass): sel=cheap -> cheapest cell with type quality >= always-Opus
                          on that type (else highest quality); sel=best -> highest type quality (ties: cheaper).
                          In-sample selection; nested CV (5 folds x 5 repeats, stratified by routed type) reported.
Every config is scored under 4 verdict rules: sol, opus, sol_and_opus, sol_or_opus (plus the frozen "final" basis).
Quality 95% CI: percentile bootstrap over items; dQ pp CI: paired bootstrap vs always-Opus medium (same resample).
Latency p50 / p95 from the clean latency pass (80 measured dev items per cell), as in frontier.py.

  uv run python -m routing_demo.routers.per_type.no_nova     # writes data/generic/no_nova.dev.{json,md}
"""
from __future__ import annotations

import json
import random

from routing_demo.routers.per_type import frontier as fr
from routing_demo.harness import generic_matrix as gm
from routing_demo.routers.per_type import select_policy as sp

RULES = ("sol", "opus", "sol_and_opus", "sol_or_opus", "final")
SHOWN = ("sol", "opus", "sol_and_opus", "sol_or_opus")
LUNA = [("gpt-6-luna", lv) for lv in ("none", "low", "medium", "high")]
SONNET = [("sonnet-5.5", lv) for lv in ("low", "medium", "high")]
POOL = LUNA + SONNET
OPUS = ("opus-5.5", "medium")
NOVA = ("nova-micro", "none")
L6 = ("gpt-6-luna", "none")
BOOT = 2000


def cname(c) -> str:
    return f"{c[0]}:{c[1]}"


def load(rule: str):
    """-> (always {cell: {rid: (pass, cost, lat, warm)}}, typ {rid: predicted type}, ids) under one verdict rule."""
    gm.VERDICT = rule
    try:
        complete, missing = gm.complete_cells()
        need = set(POOL) | {OPUS, NOVA}
        if not need <= set(complete):
            raise SystemExit(f"incomplete cells under {rule}: {missing}")
        always, typ, _, ids = fr.outcomes({c: complete[c] for c in need})
    finally:
        gm.VERDICT = "final"
    return {tuple(n.split(":")[1:]): v for n, v in always.items()}, typ, ids


def compose(always: dict, mapping: dict, typ: dict, ids) -> dict:
    return {r: always[mapping[typ[r]]][r] for r in ids}


def type_q(always, c, typ, ids, t):
    xs = [r for r in ids if typ[r] == t]
    return sum(always[c][r][0] for r in xs) / len(xs), sum(always[c][r][1] for r in xs)


def select(always, typ, ids, how: str) -> dict:
    out = {}
    for t in sp.TYPES:
        qo, _ = type_q(always, OPUS, typ, ids, t)
        st = {c: type_q(always, c, typ, ids, t) for c in POOL}
        if how == "cheap":
            ok = [c for c in POOL if st[c][0] >= qo - 1e-12]
            out[t] = min(ok, key=lambda c: (st[c][1], -st[c][0])) if ok else max(POOL, key=lambda c: (st[c][0], -st[c][1]))
        else:
            out[t] = max(POOL, key=lambda c: (st[c][0], -st[c][1]))
    return out


def best_level(always, typ, ids, t=None):
    """Sonnet level with the highest quality (on type t, or overall); ties -> cheaper."""
    def q(c):
        xs = [r for r in ids if t is None or typ[r] == t]
        return (sum(always[c][r][0] for r in xs), -sum(always[c][r][1] for r in xs))
    return max(SONNET, key=q)


def configs(alw_by_rule: dict, typ: dict, ids) -> dict:
    """{name: {type: cell}}. Sonnet 'best level' choices for c/e are made under each SHOWN rule separately would make
    the config differ per rule; to keep one config per name they are chosen under the strict Opus-only rule and the
    choice is printed (in-sample)."""
    ao = alw_by_rule["opus"]
    sf, se = best_level(ao, typ, ids, "faq"), best_level(ao, typ, ids, "extraction")
    sb = best_level(ao, typ, ids)
    sh, sl = ("sonnet-5.5", "high"), ("sonnet-5.5", "low")
    T = sp.TYPES
    cf = {"old_per_type_0.92_nova": {"faq": sl, "extraction": sh, "reasoning": L6, "out_of_scope": NOVA},
          "a_per_type_luna_oos": {"faq": sl, "extraction": sh, "reasoning": L6, "out_of_scope": L6},
          "b_luna_ext_sonnet": {**{t: L6 for t in T}, "extraction": sh},
          "c_luna_faq_ext_sonnet": {**{t: L6 for t in T}, "faq": sf, "extraction": se},
          "d_always_luna6_none": {t: L6 for t in T},
          "e_always_sonnet_best": {t: sb for t in T},
          "always_opus_medium": {t: OPUS for t in T}}
    for rule in ("opus", "sol_and_opus"):
        for how in ("cheap", "best"):
            cf[f"f_{how}_{rule}"] = select(alw_by_rule[rule], typ, ids, how)
    return cf


def boot(per, ref, ids, n=BOOT, seed=sp.SEED):
    rnd = random.Random(seed)
    m = len(ids)
    q, d = [], []
    for _ in range(n):
        s = [ids[rnd.randrange(m)] for _ in range(m)]
        a = sum(per[r][0] for r in s) / m
        b = sum(ref[r][0] for r in s) / m
        q.append(a)
        d.append(100 * (a - b))
    q.sort(), d.sort()
    lo, hi = int(0.025 * n), int(0.975 * n) - 1
    return {"q_lo95": q[lo], "q_hi95": q[hi], "dq_pp_lo95": d[lo], "dq_pp_hi95": d[hi]}


def nested_cv(alw_by_rule, typ, ids, rule, how, k=sp.K, repeats=sp.REPEATS, seed=sp.SEED) -> dict:
    """Select the f-mix on the training folds under `rule`, score the left-out fold under every rule."""
    res = {r: [] for r in RULES}
    for rep in range(repeats):
        fs = sp.folds(ids, typ, k, seed + rep)
        oof = {r: {} for r in RULES}
        for i, test in enumerate(fs):
            train = [x for j, f in enumerate(fs) if j != i for x in f]
            mp = select(alw_by_rule[rule], typ, train, how)
            for r in RULES:
                oof[r].update(compose(alw_by_rule[r], mp, typ, test))
        for r in RULES:
            m = fr.metrics(oof[r], ids)
            o = fr.metrics(alw_by_rule[r][OPUS], ids)
            res[r].append({"quality": m["quality"], "cost": m["cost"], "dq_pp": 100 * (m["quality"] - o["quality"]),
                           "dcost_pct": 100 * (m["cost"] - o["cost"]) / o["cost"]})
    return {r: {k2: sum(x[k2] for x in v) / len(v) for k2 in v[0]} | {"dq_pp_min": min(x["dq_pp"] for x in v),
                                                                       "dq_pp_max": max(x["dq_pp"] for x in v)}
            for r, v in res.items()}


def run() -> dict:
    alw, typ, ids = {}, None, None
    for r in RULES:
        alw[r], typ, ids = load(r)
    cf = configs(alw, typ, ids)
    rows = {}
    for n, mp in cf.items():
        rows[n] = {"mapping": {t: cname(c) for t, c in mp.items()}, "rules": {}}
        for r in RULES:
            per = compose(alw[r], mp, typ, ids)
            ref = alw[r][OPUS]
            m, o = fr.metrics(per, ids), fr.metrics(ref, ids)
            rows[n]["rules"][r] = {**m, **fr.rel_to(m, o), **boot(per, ref, ids)}
    for n in [x for x in cf if x.startswith("f_")]:
        _, how, rule = n.split("_", 2)
        rows[n]["nested_cv"] = {"selected_on": rule, "how": how, **nested_cv(alw, typ, ids, rule, how)}
    cheapest = {}
    for r in RULES:
        ok = [n for n in rows if n != "always_opus_medium" and rows[n]["rules"][r]["dquality_pp"] >= -1e-9]
        cheapest[r] = min(ok, key=lambda n: rows[n]["rules"][r]["cost"]) if ok else None
    routed = {t: sum(1 for x in ids if typ[x] == t) for t in sp.TYPES}
    res = {"procedure": "no_nova.dev", "decision": "Luca 2026-11-01 08:32 Rome: Nova Micro removed from routing; OOS -> "
           "GPT-6 Luna none; Luna as low-cost small model, Sonnet evaluated in the mix", "n": len(ids),
           "routed_type_counts": routed, "latency_source": gm.latency_source(), "configs": rows,
           "cheapest_matching_opus_in_sample": cheapest,
           "caveats": ["DEV only, in-sample unless 'nested_cv'. Held-out not opened. $0 (cached answers and verdicts).",
                       "Sonnet 'best level' in c/e chosen in-sample under the Opus-only rule.",
                       "f_* mixes are selected in-sample; nested CV gives the out-of-fold view.",
                       "'final' = frozen basis (Sol; OpenAI answers Sol AND DeepSeek)."]}
    (gm.DIR / "no_nova.dev.json").write_text(json.dumps(res, indent=1) + "\n")
    (gm.DIR / "no_nova.dev.md").write_text(md(res))
    print(md(res))
    return res


def md(res: dict) -> str:
    L = ["## Nova Micro removed from routing: fixed configs x verdict rules (dev, n = 360, $0)", "",
         res["decision"] + ".", f"Routed type counts (real classifier): {res['routed_type_counts']}. "
         f"Latency source: {res['latency_source']}.", "",
         "| config | rule | quality [95% CI] | dQ pp vs Opus [95% CI] | $ / 360 | dCost % | p50 s | p95 s |",
         "|---|---|---|---|---|---|---|---|"]
    for n, row in res["configs"].items():
        for r in SHOWN:
            x = row["rules"][r]
            L.append(f"| {n} | {r} | {x['quality']:.1%} [{x['q_lo95']:.1%}, {x['q_hi95']:.1%}] | {x['dquality_pp']:+.1f} "
                     f"[{x['dq_pp_lo95']:+.1f}, {x['dq_pp_hi95']:+.1f}] | ${x['cost']:.3f} | {x['dcost_pct']:+.0f} | "
                     f"{x['p50_ms'] / 1000:.2f} | {x['p95_ms'] / 1000:.2f} |")
    L += ["", "Mappings:", ""] + [f"- {n}: {row['mapping']}" for n, row in res["configs"].items()]
    L += ["", "Nested CV of the f mixes (selected on training folds under the named rule; mean over 5 repeats, "
          "min..max dQ pp):", ""]
    for n, row in res["configs"].items():
        if "nested_cv" in row:
            cv = row["nested_cv"]
            L.append(f"- {n}: " + "; ".join(f"{r} OOF {cv[r]['quality']:.1%} dQ {cv[r]['dq_pp']:+.1f} pp "
                                            f"[{cv[r]['dq_pp_min']:+.1f}..{cv[r]['dq_pp_max']:+.1f}] dCost {cv[r]['dcost_pct']:+.0f}%"
                                            for r in SHOWN))
    L += ["", "Cheapest config matching always-Opus (in-sample point estimate) per rule: "
          + "; ".join(f"{r}: {v}" for r, v in res["cheapest_matching_opus_in_sample"].items()), ""]
    L += [f"- {c}" for c in res["caveats"]] + [""]
    return "\n".join(L)


if __name__ == "__main__":
    run()
