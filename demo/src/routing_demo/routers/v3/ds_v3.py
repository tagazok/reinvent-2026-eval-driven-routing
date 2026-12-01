"""Router v3 (ROUTER-V3.md): λ rule (cost per accuracy point) over Luna / Sonnet / Opus per v2 category, $0.

    uv run python -m routing_demo.routers.v3.ds_v3 sweep      # dev tradeoff curve (gold + judge sources), CV, chosen λ -> data/summary/v3_dev.*
    uv run python -m routing_demo.routers.v3.ds_v3 freeze     # frozen_router.<ds>.router_v3.json for the 5 pre-registered λ, both sources
    uv run python -m routing_demo.routers.v3.ds_v3 heldout    # ONCE: routed_v3 per λ from cached held-out answers + paired stats
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import time
from collections import Counter

from routing_demo.harness import ds_common as C
from routing_demo.routers.v2 import ds_v2 as V
from routing_demo.harness import heldout_headline as hh

DATA = V.DATA
ARMS = ("luna", "sonnet", "opus")
CELL = {"luna": C.LUNA, "sonnet": C.SONNET, "opus": C.STRONG}
PRICE_ORDER = ("luna", "sonnet", "opus")      # cheapest first (measured dev cost confirms on every dataset)
GRID = [10 ** (-3 + k * 0.1) for k in range(61)] + [math.inf]   # USD per 1,000 answers per accuracy point
TARGETS = {"L50": 0.50, "L60": 0.60, "L70": 0.70, "L80": 0.80, "L86": 0.86}
MIN_CAT = 5
SOURCES = ("gold", "judge")


def v2_round(ds):
    return V.load_frozen(ds)["router"]["criteria_round"]


def dev_data(ds):
    s = V.dev_set(ds)
    dec = V.load(V.dec_path(ds, v2_round(ds), "dev"))
    ans = {a: V.load(V.arm_path(ds, s, a)) for a in ARMS}
    j = V.load(V.arm_path(ds, s, "judge_v3"))
    ids = V.scorable(ds, s, dec)
    return ids, dec, ans, j


def gain(ds, ids, ans, j, src):
    """per item: {model: (dq points vs Luna, extra cost USD vs Luna)}"""
    out = {}
    for i in ids:
        e = {"luna": (0.0, 0.0)}
        for m in ("sonnet", "opus"):
            dc = ans[m][i]["cost_usd"] - ans["luna"][i]["cost_usd"]
            if src == "gold":
                dq = 100.0 * (int(bool(ans[m][i]["pass"])) - int(bool(ans["luna"][i]["pass"])))
            else:
                dq = -100.0 * j[i]["pair"][f"luna-{m}"]["cheap_margin"] / 2
            e[m] = (dq, dc)
        out[i] = e
    return out


def pick(items, g, lam):
    best, bu = "luna", 0.0
    for m in PRICE_ORDER[1:]:
        dq = st.mean(g[i][m][0] for i in items)
        dc = st.mean(g[i][m][1] for i in items)
        u = dq - 1e-9 * dc if math.isinf(lam) else dq - 1000.0 * dc / lam   # λ = inf: best quality, ties -> cheaper
        if u > bu + 1e-12:
            best, bu = m, u
    return best


def fit(ids, dec, g, lam, cats):
    ds_choice = pick(ids, g, lam)
    pol = {}
    for c in cats:
        it = [i for i in ids if dec[i]["pred"] == c]
        pol[c] = pick(it, g, lam) if len(it) >= MIN_CAT else ds_choice
    return pol, ds_choice


def evaluate(ids, dec, ans, pol):
    m = [pol.get(dec[i]["pred"], "opus") for i in ids]
    q = sum(bool(ans[x][i]["pass"]) for x, i in zip(m, ids))
    cost = sum(ans[x][i]["cost_usd"] for x, i in zip(m, ids))
    return q, cost, Counter(m)


def cats_of(ds):
    return list(V.load_frozen(ds)["router"]["policy_by_predicted_type"])


def sweep():
    res = {"grid": GRID, "datasets": {}, "pooled": {}}
    D = {ds: dev_data(ds) for ds in V.DS}
    for src in SOURCES:
        curve = []
        for lam in GRID:
            tq = tn = tc = tco = 0
            per = {}
            for ds, (ids, dec, ans, j) in D.items():
                g = gain(ds, ids, ans, j, src)
                pol, _ = fit(ids, dec, g, lam, cats_of(ds))
                q, c, mix = evaluate(ids, dec, ans, pol)
                co = sum(ans["opus"][i]["cost_usd"] for i in ids)
                per[ds] = {"acc": q / len(ids), "cost": c, "opus_cost": co, "mix": dict(mix)}
                tq += q / len(ids)
                tn += 1
                tc += c
                tco += co
            curve.append({"lam": lam, "mean_acc": tq / tn, "cost_frac_of_opus": tc / tco, "per": per})
        res["pooled"][src] = curve
    # chosen λ (gold source only, ROUTER-V3.md step 7)
    chosen = {}
    for name, t in TARGETS.items():
        lam = next((p["lam"] for p in res["pooled"]["gold"] if p["cost_frac_of_opus"] >= t), math.inf)
        chosen[name] = lam
    res["chosen"] = {k: (None if math.isinf(v) else v) for k, v in chosen.items()}
    # CV (5-fold x 10, stratified by category) at the chosen λ
    cv = {}
    for src in SOURCES:
        for name, lam in chosen.items():
            ins_q = ins_n = cv_q = cv_n = 0
            stab_hit = stab_n = 0
            ins_c = cv_c = 0.0
            for ds, (ids, dec, ans, j) in D.items():
                g = gain(ds, ids, ans, j, src)
                cats = cats_of(ds)
                full, _ = fit(ids, dec, g, lam, cats)
                q, c, _ = evaluate(ids, dec, ans, full)
                ins_q += q
                ins_n += len(ids)
                ins_c += c
                for rep in range(10):
                    rnd = random.Random(f"v3cv:{ds}:{rep}")
                    fold = {}
                    for cat in cats + ["__none__"]:
                        it = [i for i in ids if dec[i]["pred"] == cat]
                        rnd.shuffle(it)
                        for k, i in enumerate(it):
                            fold[i] = k % 5
                    for f in range(5):
                        tr = [i for i in ids if fold[i] != f]
                        te = [i for i in ids if fold[i] == f]
                        pol, _ = fit(tr, dec, g, lam, cats)
                        q, c, _ = evaluate(te, dec, ans, pol)
                        cv_q += q
                        cv_n += len(te)
                        cv_c += c
                        for cat in cats:
                            stab_n += 1
                            stab_hit += pol[cat] == full[cat]
            cv[f"{src}.{name}"] = {"insample_acc": ins_q / ins_n, "cv_acc": cv_q / cv_n,
                                   "insample_cost": ins_c, "cv_cost_per_rep": cv_c / 10,
                                   "category_choice_stability": stab_hit / stab_n}
    res["cv"] = cv
    V.save(DATA / "summary" / "v3_dev.json", res)
    print(json.dumps(res["chosen"]))
    for k, v in cv.items():
        print(k, {a: round(b, 4) for a, b in v.items()})
    for src in SOURCES:
        print(src, [(round(p["lam"], 3), round(p["mean_acc"], 4), round(p["cost_frac_of_opus"], 3))
                    for p in res["pooled"][src][::6]])


def freeze():
    dv = V.load(DATA / "summary" / "v3_dev.json")
    lams = {k: (math.inf if v is None else v) for k, v in dv["chosen"].items()}
    for ds in V.DS:
        p = DATA / f"frozen_router.{ds}.router_v3.json"
        if p.exists():
            raise SystemExit(f"refused: {p.name} exists")
        ids, dec, ans, j = dev_data(ds)
        cats = cats_of(ds)
        routers, evidence = {}, {}
        for src in SOURCES:
            g = gain(ds, ids, ans, j, src)
            routers[src] = {}
            for name, lam in lams.items():
                pol, dsc = fit(ids, dec, g, lam, cats)
                routers[src][name] = {"policy": pol, "dataset_level_choice": dsc}
            evidence[src] = {c: {"n": len([i for i in ids if dec[i]["pred"] == c]),
                                 **{f"dq_{m}": (st.mean(g[i][m][0] for i in ids if dec[i]["pred"] == c)
                                                if any(dec[i]["pred"] == c for i in ids) else None) for m in ("sonnet", "opus")},
                                 **{f"dc_{m}_usd": (st.mean(g[i][m][1] for i in ids if dec[i]["pred"] == c)
                                                    if any(dec[i]["pred"] == c for i in ids) else None) for m in ("sonnet", "opus")}}
                             for c in cats}
        cfg = {"dataset": ds, "categories_from": f"v2 frozen criteria round {v2_round(ds)}",
               "v2_router_sha256": V.load_frozen(ds)["router_config_sha256"],
               "lambda_usd_per_1000_answers_per_point": {k: (None if math.isinf(v) else v) for k, v in lams.items()},
               "rule": "argmax_m dq_m - 1000*dc_m/lambda; Luna (0,0); ties -> cheaper; <5 dev items -> dataset-level choice; label outside policy -> opus",
               "cells": {m: CELL[m] for m in ARMS}, "routers": routers, "dev_evidence": evidence,
               "judge_rubric_sha256": V.load(DATA / "judge_rubric.v3.json")["rubric_sha256"],
               "dev_records_sha256": {a: C.sha(V.arm_path(ds, V.dev_set(ds), a).read_bytes()) for a in ARMS + ("judge_v3",)},
               "heldout_used": False, "pre_registration": "ROUTER-V3.md"}
        out = {"_label": f"FROZEN {V.LABEL[ds]} router v3 (λ rule over Luna/Sonnet/Opus), before any v3 held-out read.",
               "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "router_config_sha256": hh.config_hash(cfg),
               "router": cfg}
        V.save(p, out)
        print(ds, out["router_config_sha256"][:12], {k: dict(Counter(v["policy"].values())) for k, v in routers["gold"].items()})


def wilson(q, n, z=1.96):
    return V.wilson(q, n, z)


def heldout(boot=2000):
    from routing_demo.routers.per_type import frontier as fr
    allres = {}
    for ds in V.DS:
        fz = V.load(DATA / f"frozen_router.{ds}.router_v3.json")
        if hh.config_hash(fz["router"]) != fz["router_config_sha256"]:
            raise SystemExit("frozen v3 edited")
        s = V.ho_set(ds)
        outp = DATA / ds / f"{s}.result.v3.json"
        if outp.exists():
            raise SystemExit(f"refused: {outp.name} exists; held-out runs once")
        dec = V.load(V.dec_path(ds, v2_round(ds), "heldout"))
        ans = {a: V.load(V.arm_path(ds, s, a)) for a in ARMS}
        ids = V.scorable(ds, s, [r["id"] for r in V.rows(s)])
        per = {a: {i: (int(bool(ans[a][i]["pass"])), ans[a][i]["cost_usd"], ans[a][i]["latency_ms"], False) for i in ids}
               for a in ARMS}
        v2r = V.load(DATA / ds / f"{s}.result.v2.json")
        res = {"dataset": ds, "n": len(ids), "router_v3_sha256": fz["router_config_sha256"], "points": {},
               "arms": {a: {"pass_rate": fr.metrics(per[a], ids)["quality"],
                            "answers_usd": sum(per[a][i][1] for i in ids),
                            "p50_ms": fr.metrics(per[a], ids)["p50_ms"], "p95_ms": fr.metrics(per[a], ids)["p95_ms"]}
                        for a in ARMS},
               "v1": v2r["arms"]["routed_v1"], "v2": v2r["arms"]["routed_v2"],
               "v1_paired": {k: v2r["paired"][f"routed_v1_vs_{k}"] for k in ARMS},
               "v2_paired": {k: v2r["paired"][f"routed_v2_vs_{k}"] for k in ARMS}}
        for src in SOURCES:
            for name, r in fz["router"]["routers"][src].items():
                pol = r["policy"]
                choice = {i: pol.get(dec[i]["pred"], "opus") for i in ids}
                pr = {i: per[choice[i]][i] for i in ids}
                mt = fr.metrics(pr, ids)
                e = {"pass_rate": mt["quality"], "wilson95": wilson(mt["quality"], len(ids)),
                     "answers_usd": sum(x[1] for x in pr.values()), "p50_ms": mt["p50_ms"], "p95_ms": mt["p95_ms"],
                     "mix": dict(Counter(choice.values())), "paired": {}}
                for ref in ARMS:
                    e["paired"][ref] = {**fr.rel_to(mt, fr.metrics(per[ref], ids)), "ci95": fr.boot_point(pr, per[ref], ids, boot)}
                res["points"][f"{src}.{name}"] = e
        V.save(outp, res)
        allres[ds] = res
        g = res["points"]
        print(ds, " ".join(f"{k}:{100*v['pass_rate']:.1f}/{v['paired']['opus']['dcost_pct']:+.0f}%" for k, v in g.items() if k.startswith("gold")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sweep", "freeze", "heldout"])
    a = ap.parse_args()
    {"sweep": sweep, "freeze": freeze, "heldout": heldout}[a.cmd]()


if __name__ == "__main__":
    main()
