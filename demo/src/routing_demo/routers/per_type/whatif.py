"""Offline counterfactuals for the event-driven router on DEV (zero model calls; refuses held-out).

Every run is event_router.run over the recorded dev answers (Nova Micro + Opus 5.5 for all 360 items), recorded
learning-judge verdicts (Ministral 3 14B) and recorded GPT-5.6 Sol final votes. Same seeded stream order as
simulate.py. CAVEAT printed with every table: policies are chosen AND scored on the same 360 dev items (in-sample).
Held-out is used once, later, with everything frozen.

  uv run python -m routing_demo.routers.per_type.whatif all          # what-if table, policy per type, composite, cascade, confusion, calibration
                                       # -> data/whatif.dev.json + data/whatif.dev.md
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import replace

from routing_demo.core import evalsets
from routing_demo.routers.per_type import event_router as er
from routing_demo.routers.per_type.events import EventLog

OUT_JSON = evalsets.DATA_DIR / "whatif.dev.json"
OUT_MD = evalsets.DATA_DIR / "whatif.dev.md"
TYPES = er.TYPES
STATIC_GRID = [round(0.30 + 0.05 * i, 2) for i in range(14)]      # 0.30 .. 0.95
REL = (1.00, 0.98, 0.95)                                            # per-type floor = REL x Opus dev quality
RECOMMENDED_REL = 1.00   # no per-type quality loss vs always-Opus on dev (in-sample)
CAVEAT = ("DEV only, in-sample: configurations are chosen and scored on the same 360 dev items, so these numbers "
          "are optimistic. Not slide material until confirmed once on held-out with everything frozen.")


def ctx():
    return er.dev_context("dev")


def go(c, policy, params=None, agreement="dev", type_source="pred", log_name=None, rec=None):
    stream, dec, rec0, p0, st, agr = c
    pol = policy if isinstance(policy, dict) else {k: policy for k in TYPES}
    log = EventLog(er.EVENTS_DIR / f"{log_name}.jsonl" if log_name else None, run=log_name or "")
    log = er.run(stream, dec, rec or rec0, params or p0, st, pol, agr if agreement == "dev" else None, log,
                 type_source=type_source)
    return er.summarize(log), er.summarize(log, stream, by="slice"), log


def row(name, s, note=""):
    a = s["ALL"]
    r = {"config": name, "quality": a["quality"], "cost_running": a["cost_running"], "cost_judge": a["cost_judge"],
         "cheap_share": a["cheap_share"], "judged": a["judged"], "escalated": a["escalated"], "T_moves": a["T_moves"],
         "final_T": a["final_T"], "note": note}
    for k in TYPES:
        t = s.get(k)
        r[f"q_{k}"] = t["quality"] if t else None
        r[f"c_{k}"] = t["cost_running"] if t else None
    return r


def opus_lj_pass(rec, decisions) -> dict[str, float]:
    """Opus 5.5 pass rate per Decider type as the LEARNING JUDGE sees it (the controller's units)."""
    n, p = Counter(), Counter()
    for k, v in rec.lj.items():
        rid, tier = k.rsplit(":", 1)
        if tier == "large":
            t = decisions[rid]["pred"]
            n[t] += 1
            p[t] += bool(v["pass"])
    return {t: p[t] / n[t] for t in n}


def whatifs(c) -> list[dict]:
    stream, dec, rec, p0, st, agr = c
    off = p0
    rows = []
    add = lambda name, pol, params=None, note="", **kw: rows.append(row(name, go(c, pol, params, **kw)[0], note))
    add("always Nova Micro", "always_small")
    add("always Opus 5.5", "always_large")
    add(f"static T={st}", "static", note="DISCUSSION §8 static")
    add("dynamic, gate on (=a: learning only on reasoning)", "dynamic", off, "§8 'dynamic' (sanity)")
    add("dynamic, gate OFF (learning on all 4 types)", "dynamic", off, "contrast for (a)", agreement=None)
    for cap in (0.70, 0.80, 0.90, 0.95):
        for step in (0.05, 0.10):
            add(f"(c) cap {cap:.2f} step {step:.2f}", "dynamic", replace(off, t_max=cap, step=step))
    fast = replace(off, step=0.10, cooldown=1, min_samples=5, judge_rate=0.3)
    for cap in (0.70, 0.95):
        add(f"(c) cap {cap:.2f} FAST (step 0.10, cooldown 1, min 5, judge 30%)", "dynamic", replace(fast, t_max=cap))
    olj = opus_lj_pass(rec, dec)
    for rel in (1.00, 0.95):
        fl = {k: round(rel * olj[k], 4) for k in TYPES}
        for cap in (0.70, 0.95):
            add(f"(d) floor {rel:.2f} x Opus(LJ) per type, cap {cap:.2f}", "dynamic",
                replace(off, floor_by_type=fl, t_max=cap), f"floors {fl}")
    add("cascade on reasoning only (gated), others static", {**{k: "static" for k in TYPES}, "reasoning": "cascade"})
    add("cascade on all 4 types (gate OFF)", "cascade", agreement=None, note="ignores the 85% gate")
    return rows


def per_type_candidates(c) -> dict:
    """quality / cost per Decider type for every candidate policy (each run applies one policy to all types)."""
    stream, dec, rec, p0, st, agr = c
    off = p0
    cands = {"always_small": ("always_small", None, None), "always_large": ("always_large", None, None),
             **{f"static:{t}": (f"static:{t}", None, None) for t in STATIC_GRID},
             "dynamic(cap .70)": ("dynamic", off, None), "dynamic(cap .95)": ("dynamic", replace(off, t_max=0.95), None),
             "dynamic(cap .95, fast)": ("dynamic", replace(off, t_max=0.95, step=0.10, cooldown=1, min_samples=5,
                                                          judge_rate=0.3), None),
             "cascade": ("cascade", None, None)}
    out = {}
    for name, (pol, params, _) in cands.items():
        s = go(c, pol, params, agreement=None)[0]     # gate applied at selection time (below), not here
        out[name] = {k: {"n": s[k]["n"], "quality": s[k]["quality"], "cost": s[k]["cost_running"],
                         "cheap_share": s[k]["cheap_share"]} for k in TYPES if k in s}
    return out


def gate_ok(agr, judge_id: str | None = None) -> dict[str, bool]:
    """Per type: the 85% gate (learning_judge.gate_ok: min(vs Sol, vs DeepSeek) for a judge in Sol's family)."""
    from routing_demo.routers.per_type import learning_judge
    return {k: learning_judge.gate_ok(agr.get(k), judge_id) for k in TYPES}


def composite(c, cands: dict, rel: float, gated: bool = True) -> dict:
    """Policy per type: cheapest candidate whose dev quality on that type >= rel x always-Opus quality on that type.
    gated: judge-dependent policies (dynamic*, cascade) only where the learning judge passed the 85% gate."""
    stream, dec, rec, p0, st, agr = c
    ok = gate_ok(agr)
    choice = {}
    for k in TYPES:
        target = rel * cands["always_large"][k]["quality"]
        elig = {n: v[k] for n, v in cands.items() if k in v and
                (not gated or ok[k] or not (n.startswith("dynamic") or n == "cascade"))}
        meet = {n: v for n, v in elig.items() if v["quality"] >= target - 1e-12}
        n = min(meet, key=lambda x: (meet[x]["cost"], -meet[x]["quality"]))
        choice[k] = {"policy": n, "target": target, **meet[n]}
    return choice


def policy_map(choice: dict, p0, st) -> tuple[dict, object]:
    """Composite -> (policy_by_type, params). One dynamic variant per composite (they share one controller config)."""
    pol, params = {}, p0
    for k, v in choice.items():
        n = v["policy"]
        if n.startswith("dynamic"):
            pol[k] = "dynamic"
            if "cap .95" in n:
                params = replace(params, t_max=0.95)
            if "fast" in n:
                params = replace(params, step=0.10, cooldown=1, min_samples=5, judge_rate=0.3)
        else:
            pol[k] = n
    return pol, params


def confusion(c) -> dict:
    stream, dec, *_ = c
    m = Counter((r["slice"], dec[r["id"]]["pred"]) for r in stream)
    return {s: {p: m[(s, p)] for p in TYPES} for s in TYPES}


def calibration(c) -> dict:
    """Decider confidence vs (a) type correctness and (b) Nova Micro success (Sol), on dev."""
    stream, dec, rec, *_ = c
    bins = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
    out = {"type_correct": [], "nova_pass": [], "by_slice": {}}
    ece_n = 0
    ece = 0.0
    for lo, hi in zip(bins, bins[1:]):
        it = [r for r in stream if lo <= dec[r["id"]]["conf"] < hi]
        if not it:
            continue
        acc = sum(dec[r["id"]]["pred"] == r["slice"] for r in it) / len(it)
        mc = sum(dec[r["id"]]["conf"] for r in it) / len(it)
        nova = sum(rec.final(r["id"], "small") for r in it) / len(it)
        ece += len(it) * abs(acc - mc)
        ece_n += len(it)
        out["type_correct"].append({"bin": f"[{lo:.1f},{min(hi, 1):.1f})", "n": len(it), "mean_conf": mc, "type_acc": acc})
        out["nova_pass"].append({"bin": f"[{lo:.1f},{min(hi, 1):.1f})", "n": len(it), "mean_conf": mc, "nova_pass": nova})
    out["ece_type"] = ece / ece_n

    def auc(pos, neg):
        if not pos or not neg:
            return None
        return sum((p > q) + 0.5 * (p == q) for p in pos for q in neg) / (len(pos) * len(neg))
    for s in TYPES:
        it = [r for r in stream if r["slice"] == s]
        pos = [dec[r["id"]]["conf"] for r in it if rec.final(r["id"], "small")]
        neg = [dec[r["id"]]["conf"] for r in it if not rec.final(r["id"], "small")]
        hi = [r for r in it if dec[r["id"]]["conf"] >= 0.8]
        out["by_slice"][s] = {"n": len(it), "type_acc": sum(dec[r["id"]]["pred"] == s for r in it) / len(it),
                              "mean_conf": sum(dec[r["id"]]["conf"] for r in it) / len(it),
                              "nova_pass": len(pos) / len(it), "auc_conf_vs_nova_pass": auc(pos, neg),
                              "conf_ge_0.8": len(hi),
                              "conf_ge_0.8_nova_fail": sum(not rec.final(r["id"], "small") for r in hi)}
    return out


def misclass_impact(c, pol: dict, params) -> dict:
    """Composite routed by the Decider's type vs by the TRUE type (oracle, same confidences); cost of confusion."""
    stream, dec, rec, p0, st, agr = c
    pred = go(c, pol, params)
    rec_loose = er.Recorded("dev", strict_type=False)   # oracle: cached verdicts were judged with the predicted type
    orac = go(c, pol, params, type_source="slice", rec=rec_loose)
    wrong = [r["id"] for r in stream if dec[r["id"]]["pred"] != r["slice"]]
    served = {e["request_id"]: e for e in pred[2].events if e["event"] == "JudgmentRecorded" and e["judge"] == "final"}
    return {"decider": {"quality": pred[0]["ALL"]["quality"], "cost": pred[0]["ALL"]["cost_running"]},
            "oracle_type": {"quality": orac[0]["ALL"]["quality"], "cost": orac[0]["ALL"]["cost_running"]},
            "misclassified": len(wrong),
            "misclassified_quality_served": sum(served[i]["verdict"] for i in wrong) / len(wrong) if wrong else None,
            "misclassified_on_nova": sum(served[i]["tier"] == "small" for i in wrong),
            "misclassified_opus_quality": sum(rec.final(i, "large") for i in wrong) / len(wrong) if wrong else None,
            "by_slice_decider": {k: v["quality"] for k, v in pred[1].items() if k != "ALL"},
            "by_slice_oracle": {k: v["quality"] for k, v in orac[1].items() if k != "ALL"},
            "note": "oracle = policy picked by the true dataset type; learning-judge verdicts reused from the "
                    "predicted-type rubric (only judge-dependent policies on misclassified items are affected)"}


# ------------------------------------------------------------------ report
def pct(x):
    return "n/a" if x is None else f"{x:.1%}"


def md(res: dict) -> str:
    L = ["# Event-router what-ifs on DEV (offline replay, $0)\n", f"> {CAVEAT}\n",
         "## What-if table (dev stream, 360 requests; quality = GPT-5.6 Sol pass rate; cost = candidate + learning judge)\n",
         "| config | quality | run $ | judge $ | cheap share | faq q / $ | extraction q / $ | reasoning q / $ | out_of_scope q / $ |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in res["whatifs"]:
        cells = " | ".join(f"{pct(r[f'q_{k}'])} / {r[f'c_{k}']:.3f}" for k in TYPES)
        L.append(f"| {r['config']} | {pct(r['quality'])} | {r['cost_running']:.3f} | {r['cost_judge']:.4f} | "
                 f"{pct(r['cheap_share'])} | {cells} |")
    L += ["\nPer-type columns are grouped by the Decider's predicted type (what the router sees).\n",
          "## Candidate policies per type (dev; each policy applied to every type)\n",
          "| policy | " + " | ".join(f"{k} q / $ / cheap" for k in TYPES) + " |", "|---|" + "---|" * len(TYPES)]
    for n, v in res["per_type"].items():
        if n.startswith("static:") and n not in ("static:0.5", "static:0.7", "static:0.8", "static:0.9", "static:0.95"):
            continue
        L.append(f"| {n} | " + " | ".join(f"{pct(v[k]['quality'])} / {v[k]['cost']:.3f} / {pct(v[k]['cheap_share'])}"
                                           for k in TYPES) + " |")
    L.append("\n(static grid 0.30-0.95 in steps of 0.05 is in whatif.dev.json; the table shows a subset.)\n")
    L += ["## Policy per type (composite): cheapest policy per type with quality >= REL x always-Opus on that type\n",
          "| REL | gate | faq | extraction | reasoning | out_of_scope | composite quality | composite run $ |",
          "|---|---|---|---|---|---|---|---|"]
    for c in res["composites"]:
        L.append(f"| {c['rel']:.2f} | {'on' if c['gated'] else 'off'} | " +
                 " | ".join(f"{c['choice'][k]['policy']} ({pct(c['choice'][k]['quality'])})" for k in TYPES) +
                 f" | {pct(c['quality'])} | {c['cost']:.3f} |")
    L.append(f"\nReference: static {pct(res['static']['quality'])} / ${res['static']['cost_running']:.3f}; "
             f"always Opus {pct(res['opus']['quality'])} / ${res['opus']['cost_running']:.3f}.\n")
    L += ["## Decider confusion matrix (dev; rows = true dataset type, columns = predicted)\n",
          "| true \\ pred | " + " | ".join(TYPES) + " |", "|---|" + "---|" * 4]
    for s, v in res["confusion"].items():
        L.append(f"| {s} | " + " | ".join(str(v[p]) for p in TYPES) + " |")
    mi = res["misclass"]
    L.append(f"\nMisclassified: {mi['misclassified']}/360. Recommended composite routed by Decider type: "
             f"{pct(mi['decider']['quality'])} / ${mi['decider']['cost']:.3f}; by true type (oracle): "
             f"{pct(mi['oracle_type']['quality'])} / ${mi['oracle_type']['cost']:.3f}. Misclassified items served at "
             f"{pct(mi['misclassified_quality_served'])} ({mi['misclassified_on_nova']} on Nova Micro; Opus on the same "
             f"items {pct(mi['misclassified_opus_quality'])}).\n")
    cal = res["calibration"]
    L += ["## Decider confidence calibration (dev)\n", "| conf bin | n | mean conf | type accuracy | Nova Micro pass |",
          "|---|---|---|---|---|"]
    for a, b in zip(cal["type_correct"], cal["nova_pass"]):
        L.append(f"| {a['bin']} | {a['n']} | {a['mean_conf']:.2f} | {pct(a['type_acc'])} | {pct(b['nova_pass'])} |")
    L.append(f"\nECE (confidence vs type correctness): {cal['ece_type']:.3f}\n")
    L += ["| true type | n | type acc | mean conf | Nova pass | AUC conf -> Nova pass | conf >= 0.8 | of which Nova fails |",
          "|---|---|---|---|---|---|---|---|"]
    for s, v in cal["by_slice"].items():
        auc = "n/a" if v["auc_conf_vs_nova_pass"] is None else f"{v['auc_conf_vs_nova_pass']:.2f}"
        L.append(f"| {s} | {v['n']} | {pct(v['type_acc'])} | {v['mean_conf']:.2f} | {pct(v['nova_pass'])} | {auc} | "
                 f"{v['conf_ge_0.8']} | {v['conf_ge_0.8_nova_fail']} |")
    return "\n".join(L) + "\n"


def run_all() -> dict:
    c = ctx()
    stream, dec, rec, p0, st, agr = c
    res = {"caveat": CAVEAT, "coverage": er.coverage("dev")}
    res["whatifs"] = whatifs(c)
    res["static"] = next(r for r in res["whatifs"] if r["config"].startswith("static"))
    res["opus"] = next(r for r in res["whatifs"] if r["config"] == "always Opus 5.5")
    res["per_type"] = per_type_candidates(c)
    res["composites"] = []
    for gated in (True, False):
        for rel in REL:
            ch = composite(c, res["per_type"], rel, gated)
            pol, params = policy_map(ch, p0, st)
            name = f"composite.rel{int(rel * 100)}.{'gated' if gated else 'ungated'}"
            s = go(c, pol, params, agreement="dev" if gated else None,
                   log_name=f"dev.stream.{name}" if (gated and rel == RECOMMENDED_REL) else None)[0]
            res["composites"].append({"rel": rel, "gated": gated, "choice": ch, "policy_by_type": pol,
                                      "params_override": {"t_max": params.t_max, "step": params.step,
                                                          "cooldown": params.cooldown, "judge_rate": params.judge_rate},
                                      "quality": s["ALL"]["quality"], "cost": s["ALL"]["cost_running"],
                                      "per_type": {k: {"q": s[k]["quality"], "c": s[k]["cost_running"]} for k in TYPES}})
    res["confusion"] = confusion(c)
    res["calibration"] = calibration(c)
    rec_c = next(x for x in res["composites"] if x["gated"] and x["rel"] == RECOMMENDED_REL)
    res["recommended"] = {"rel": RECOMMENDED_REL, "policy_by_type": rec_c["policy_by_type"], "quality": rec_c["quality"], "cost": rec_c["cost"]}
    pol, params = policy_map(rec_c["choice"], p0, st)
    res["misclass"] = misclass_impact(c, pol, params)
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str) + "\n")
    OUT_MD.write_text(md(res))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["all"])
    ap.add_argument("--set", default="dev")
    a = ap.parse_args()
    if a.set != "dev":
        raise SystemExit("refused: what-ifs run on the DEV set only (held-out is used once, frozen)")
    run_all()
    print(OUT_MD.read_text())


if __name__ == "__main__":
    main()
