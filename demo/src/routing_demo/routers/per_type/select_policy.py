"""Policy-per-type selection with stratified k-fold cross-validation on DEV (zero model calls; refuses held-out).

The one reusable selection procedure. Run it now on the recorded dev answers, and again after any paid dev pass
(e.g. prompt-fix v2: --source v2). Only the version written with --freeze goes to held-out, exactly once.

Rule (same as whatif.composite): for each Decider type, the cheapest candidate policy whose dev quality on that type
is >= REL x always-Opus quality on that type. Judge-dependent policies (dynamic*, cascade) only on types whose
learning judge passed the 85% agreement gate.

Procedure:
  1. per-item outcomes: every candidate policy is replayed once over the full seeded dev stream (event_router.run);
     per request we keep (routed type, Sol verdict of the served answer, running cost = answers + learning judge).
     Static / always / cascade outcomes are per-item deterministic; dynamic ones carry state learned over the whole
     stream (small leakage, stated in the output; dynamic is never picked on today's data).
  2. stratified k-fold (default 5 folds x 5 repeats, stratified by routed type, fixed seed): select on k-1 folds,
     score the held-out fold. Mean +- sd and range of quality and cost (scaled to 360 requests) for the composite,
     static T 0.95 and always Opus; how often each type's pick is chosen.
  3. paired bootstrap CIs (items resampled, fixed seed) on the composite - static difference in quality and cost,
     both in-sample (full-dev pick) and out-of-fold (each item served by the pick made without its fold).

  uv run python -m routing_demo.routers.per_type.select_policy cv                       # recorded dev answers
  uv run python -m routing_demo.routers.per_type.select_policy cv --source v2           # after prompt_fix.py run (paid) -- same procedure
  uv run python -m routing_demo.routers.per_type.select_policy cv --source v2 --freeze  # writes data/policy.frozen.<source>.json for held-out

Joint model selection (Tech-e-lla, accepted): the cheap model + reasoning level and the small judge are chosen
TOGETHER with the per-type policy inside each training fold (select_joint; --scope global = one arm for every type,
the default; per_type = arm chosen per type). Arms = the recorded Nova Micro + Ministral pipeline plus one per complete
candidate dev pass in data/candidates/ (arms_from_disk). Reports mean +- sd, bootstrap CIs vs static and vs always
Opus, and how often each model / level / judge / policy pick wins across folds. --freeze writes the full-dev joint
pick; load_frozen() refuses any frozen file not produced by this procedure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
import subprocess
import time
from collections import Counter, defaultdict

from routing_demo.core import evalsets
from routing_demo.routers.per_type import event_router as er
from routing_demo.routers.per_type import whatif

TYPES = er.TYPES
K, REPEATS, SEED, BOOT = 5, 5, 20261031, 10000
OUT = {s: evalsets.DATA_DIR / f"select_policy.dev.{s}.json" for s in ("recorded", "v2")}
OUT_MD = {s: evalsets.DATA_DIR / f"select_policy.dev.{s}.md" for s in ("recorded", "v2")}
FROZEN = {s: evalsets.DATA_DIR / f"policy.frozen.{s}.json" for s in ("recorded", "v2")}
JUDGE_DEP = ("dynamic", "cascade")


def context(source: str = "recorded", set_name: str = "dev"):
    if set_name != "dev":
        raise SystemExit("refused: policy selection runs on the DEV set only (held-out is used once, frozen)")
    stream, dec, rec, p0, st, agr = er.dev_context("dev")
    if source == "v2":
        from routing_demo.routers.per_type import prompt_fix
        b, l = prompt_fix.merged()
        rec = er.Recorded("dev", bench=b, lj=l)
    elif source != "recorded":
        raise SystemExit(f"unknown source {source}")
    return stream, dec, rec, p0, st, agr


def candidates(p0) -> dict:
    from dataclasses import replace
    off = p0
    return {"always_small": ("always_small", None), "always_large": ("always_large", None),
            "static": ("static", None),
            **{f"static:{t}": (f"static:{t}", None) for t in whatif.STATIC_GRID if t != 0.95},
            "dynamic(cap .70)": ("dynamic", off), "dynamic(cap .95)": ("dynamic", replace(off, t_max=0.95)),
            "dynamic(cap .95, fast)": ("dynamic", replace(off, t_max=0.95, step=0.10, cooldown=1, min_samples=5,
                                                          judge_rate=0.3)),
            "cascade": ("cascade", None)}


def per_item(c, latency: bool = False):
    """-> ({policy: {rid: (pass 0/1, running cost)}}, {rid: routed type}). One full-stream replay per policy, $0.
    latency=True adds a third dict {policy: {rid: (served latency ms, warm-up flag)}}: served latency = sum of the
    answer calls on the request path (cheap + strong for an escalated cascade; the learning-judge call on a cascade
    path is NOT included, so cascade latency is a lower bound); warm-up = any of those answers is flagged "warmup"."""
    stream, dec, rec, p0, st, agr = c
    out, typ, lat = {}, {}, {}
    for name, (pol, params) in candidates(p0).items():
        log = er.run(stream, dec, rec, params or p0, st, {k: pol for k in TYPES}, None)
        d: dict[str, list] = defaultdict(lambda: [0, 0.0])
        lt: dict[str, list] = defaultdict(lambda: [0.0, False])
        for e in log.events:
            k = e["event"]
            if k == "RequestRouted":
                typ[e["request_id"]] = e["type"]
            elif k == "AnswerProduced":
                d[e["request_id"]][1] += e["cost_usd"]
                if latency:
                    x = lt[e["request_id"]]
                    x[0] += e["latency_ms"]
                    x[1] = x[1] or bool(rec.answer(e["request_id"], e["tier"]).get("warmup"))
            elif k == "JudgmentRecorded" and e["judge"] == "learning":
                d[e["request_id"]][1] += e["cost_usd"]
            elif k == "JudgmentRecorded" and e["judge"] == "final":
                d[e["request_id"]][0] = int(e["verdict"])
        out[name] = {r: tuple(v) for r, v in d.items()}
        if latency:
            lat[name] = {r: tuple(v) for r, v in lt.items()}
    return (out, typ, lat) if latency else (out, typ)


def select(items: dict, typ: dict, ids, rel: float, gate: dict) -> dict:
    """Per type: cheapest policy with quality >= rel x always_large quality on these ids."""
    by_t = defaultdict(list)
    for r in ids:
        by_t[typ[r]].append(r)
    choice = {}
    for k in TYPES:
        rs = by_t.get(k, [])
        if not rs:
            choice[k] = "always_large"
            continue
        q = {n: sum(v[r][0] for r in rs) / len(rs) for n, v in items.items()}
        cost = {n: sum(v[r][1] for r in rs) for n, v in items.items()}
        target = rel * q["always_large"]
        ok = [n for n in items if q[n] >= target - 1e-12 and (gate.get(k) or not n.startswith(JUDGE_DEP))]
        choice[k] = min(ok, key=lambda n: (cost[n], -q[n], n))
    return choice


def score(items: dict, typ: dict, choice: dict, ids) -> tuple[float, float, list]:
    """(quality, cost per 360 requests, per-item [(pass, cost)]) of a policy-per-type on ids."""
    per = [items[choice[typ[r]]][r] for r in ids]
    n = len(per)
    return sum(p for p, _ in per) / n, sum(c for _, c in per) * 360 / n, per


def folds(ids: list, typ: dict, k: int, seed: int) -> list[list]:
    """Stratified by routed type: shuffle within type, deal round-robin."""
    rnd = random.Random(seed)
    out = [[] for _ in range(k)]
    i = 0
    for t in TYPES:
        g = sorted(r for r in ids if typ[r] == t)
        rnd.shuffle(g)
        for r in g:
            out[i % k].append(r)
            i += 1
    return out


def boot_ci(a: list, b: list, n: int = BOOT, seed: int = SEED) -> dict:
    """Paired bootstrap over items of mean(a) - mean(b); a, b are per-item values in the same order."""
    rnd = random.Random(seed)
    m = len(a)
    diffs = []
    for _ in range(n):
        s = [rnd.randrange(m) for _ in range(m)]
        diffs.append(sum(a[i] - b[i] for i in s) / m)
    diffs.sort()
    point = sum(x - y for x, y in zip(a, b)) / m
    return {"diff": point, "lo95": diffs[int(0.025 * n)], "hi95": diffs[int(0.975 * n) - 1],
            "p_le_0": sum(d <= 0 for d in diffs) / n}


def ms(xs):
    return {"mean": statistics.mean(xs), "sd": statistics.pstdev(xs), "min": min(xs), "max": max(xs)}


# ------------------------------------------------------------------ arms: cheap model x reasoning level x small judge
def arm(name: str, cheap: str, judge: str, items: dict, gate: dict, note: str = "") -> dict:
    """One candidate configuration. cheap / judge are "<key>:<reasoning level>"; items = per_item()[0] for it."""
    return {"name": name, "cheap": cheap, "judge": judge, "items": items, "gate": gate, "note": note}


def gate_from(bench: dict, lj: dict, judge_id: str, cross: dict | None = None) -> dict:
    """Per Decider type: the 85% gate for this judge on these answers (min(vs Sol, vs DeepSeek) in Sol's family)."""
    from routing_demo.harness import candidates
    done = {k: {"type": e["type"], "pass": e["pass"], "sol_pass": bool(bench[k]["pass"])}
            for k, e in lj.items() if k in bench}
    a = candidates.judge_agreement(done, cross, judge_id)
    return {t: bool(a.get(t, {}).get("gate")) for t in TYPES}


BASE_CHEAP, BASE_JUDGE = "nova-micro:none", "ministral-3-14b:none"


def arms_from_disk(c, run_dir=None) -> tuple[list[dict], dict, list[str]]:
    """-> (arms, routed types, notes). Arm 0 = the recorded Nova Micro + Ministral pipeline. Then one arm per complete
    candidate dev pass in data/candidates/ (candidates.py run, PAID, only after Luca's OK):
      <key>.<level>.answerer.dev.json  -> that cheap model + Ministral (its LJ verdicts come with the pass)
      <key>.<level>.judge.dev.json     -> Nova Micro + that small judge (grades the 720 recorded answers)
    A cheap candidate x a candidate judge needs that judge's verdicts on that model's answers: not produced, skipped."""
    from routing_demo.harness import candidates
    from routing_demo.core.models import CONFIG
    stream, dec, rec, p0, st, agr = c
    run_dir = run_dir or candidates.RUN_DIR
    items, typ = per_item(c)
    out = [arm(f"{BASE_CHEAP}+{BASE_JUDGE}", BASE_CHEAP, BASE_JUDGE, items, whatif.gate_ok(agr), "recorded")]
    notes = []
    ids = [r["id"] for r in stream]
    cs = candidates.cands()
    cross_p = run_dir / candidates.CROSS_CACHE.name
    cross = json.loads(cross_p.read_text()) if cross_p.exists() else None
    for p in sorted(run_dir.glob("*.dev.json")) if run_dir.exists() else []:
        parts = p.name[: -len(".dev.json")].rsplit(".", 2)        # <key>.<level>.<role>; keys may contain dots
        if len(parts) != 3 or parts[2] not in ("answerer", "judge"):
            continue
        key, level, role = parts
        if key not in cs:
            notes.append(f"{p.name}: unknown candidate, skipped")
            continue
        m, d = cs[key], json.loads(p.read_text())
        bench, lj = dict(rec.bench), dict(rec.lj)
        if role == "answerer":
            miss = [r for r in ids if r not in d]
            if miss:
                notes.append(f"{p.name}: {len(miss)} of {len(ids)} dev items missing, skipped (needs a full pass)")
                continue
            for r in ids:
                e = d[r]
                bench[f"{r}:small"] = {**bench[f"{r}:small"], "text": e["text"], "cost_usd": e["cost_usd"],
                                       "pass": bool(e["pass"]), "latency_ms": e.get("latency_ms", 0.0),
                                       "output_tokens": e.get("out", 0), "input_tokens": e.get("in", 0)}
                lj[f"{r}:small"] = {"pass": bool(e["lj_pass"]), "cost_usd": e["lj_cost_usd"], "type": e["pred"]}
            cheap, judge, jid = f"{key}:{level}", BASE_JUDGE, CONFIG["learning_judge"]["id"]
        else:
            keys = [f"{r}:{t}" for r in ids for t in ("small", "large")]
            miss = [k for k in keys if k not in d]
            if miss:
                notes.append(f"{p.name}: {len(miss)} of {len(keys)} answers missing, skipped (needs a full pass)")
                continue
            for k in keys:
                lj[k] = {"pass": bool(d[k]["pass"]), "cost_usd": d[k]["cost_usd"], "type": d[k]["type"]}
            cheap, judge, jid = BASE_CHEAP, f"{key}:{level}", m["id"]
        r2 = er.Recorded("dev", bench=bench, lj=lj)
        r2.lj_id = jid
        if role == "answerer":
            r2.model_id = {**r2.model_id, "small": m["id"]}
        its, _ = per_item((stream, dec, r2, p0, st, agr))
        g = gate_from(bench, lj, jid, cross if role == "judge" else None)
        out.append(arm(f"{cheap}+{judge}", cheap, judge, its, g, p.name))
    return out, typ, notes


def select_joint(arms: list[dict], typ: dict, ids, rel: float, scope: str = "global") -> dict:
    """Joint pick on `ids`: {type: (arm name, policy)}.
    global: one (cheap model, level, judge) arm for the whole deployment; per arm the per-type rule (cheapest policy
            with quality >= rel x always-Opus, judge-dependent only where that arm's judge passes the gate); keep the
            arm whose composite is cheapest on ids (ties: higher quality, then name).
    per_type: each type independently takes the cheapest (arm, policy) meeting the same floor and gate."""
    if scope == "global":
        best = None
        for a in arms:
            ch = select(a["items"], typ, ids, rel, a["gate"])
            q, cst, _ = score(a["items"], typ, ch, ids)
            key = (round(cst, 12), -q, a["name"])
            if best is None or key < best[0]:
                best = (key, {t: (a["name"], ch[t]) for t in TYPES})
        return best[1]
    if scope != "per_type":
        raise ValueError(scope)
    by_t = defaultdict(list)
    for r in ids:
        by_t[typ[r]].append(r)
    big = arms[0]["items"]["always_large"]
    pick = {}
    for t in TYPES:
        rs = by_t.get(t, [])
        if not rs:
            pick[t] = (arms[0]["name"], "always_large")
            continue
        target = rel * sum(big[r][0] for r in rs) / len(rs)
        opts = []
        for a in arms:
            for n, v in a["items"].items():
                if n.startswith(JUDGE_DEP) and not a["gate"].get(t):
                    continue
                q = sum(v[r][0] for r in rs) / len(rs)
                if q >= target - 1e-12:
                    opts.append((round(sum(v[r][1] for r in rs), 12), -q, a["name"], n))
        _, _, an, n = min(opts)
        pick[t] = (an, n)
    return pick


def score_joint(arms: list[dict], typ: dict, pick: dict, ids) -> tuple[float, float, list]:
    by = {a["name"]: a for a in arms}
    per = [by[pick[typ[r]][0]]["items"][pick[typ[r]][1]][r] for r in ids]
    n = len(per)
    return sum(p for p, _ in per) / n, sum(c for _, c in per) * 360 / n, per


def _split(spec: str) -> tuple[str, str]:
    k, _, lv = spec.rpartition(":")
    return k, lv


def cv_joint(arms: list[dict], typ: dict, ids: list, rel: float = whatif.RECOMMENDED_REL, k: int = K,
             repeats: int = REPEATS, seed: int = SEED, scope: str = "global", boot: int = BOOT) -> dict:
    """Stratified k x repeats CV of the JOINT selection (arm + per-type policy chosen inside each training fold, scored
    on the left-out fold). Baselines: static T 0.95 and always Opus on arm 0 (the recorded production pipeline)."""
    base = arms[0]
    fixed = {"static": {t: (base["name"], "static") for t in TYPES},
             "always_opus": {t: (base["name"], "always_large") for t in TYPES}}
    full = select_joint(arms, typ, ids, rel, scope)
    used = sorted({a for a, _ in full.values()})
    res = {"procedure": "select_policy.cv_joint", "rel": rel, "k": k, "repeats": repeats, "seed": seed, "scope": scope,
           "arms": [{"name": a["name"], "cheap": a["cheap"], "judge": a["judge"], "gate": a["gate"], "source": a["note"]}
                    for a in arms],
           "gate": base["gate"],
           "full_dev_pick": {"arm": used[0] if len(used) == 1 else None,
                             "by_type": {t: {"arm": a, "policy": p} for t, (a, p) in full.items()}},
           "policy_by_type": {t: p for t, (_, p) in full.items()}}
    q_in, c_in, per_in = score_joint(arms, typ, full, ids)
    per_fx = {n: score_joint(arms, typ, ch, ids)[2] for n, ch in fixed.items()}

    def cis(a, b):
        return {"quality": boot_ci([p for p, _ in a], [p for p, _ in b], boot, seed),
                "cost": boot_ci([x * 360 for _, x in a], [x * 360 for _, x in b], boot, seed)}
    res["in_sample"] = {"quality": q_in, "cost": c_in, "vs_static": cis(per_in, per_fx["static"]),
                        "vs_always_opus": cis(per_in, per_fx["always_opus"])}
    res["in_sample"]["vs_static_quality"] = res["in_sample"]["vs_static"]["quality"]
    res["in_sample"]["vs_static_cost"] = res["in_sample"]["vs_static"]["cost"]
    rows = {n: {"q": [], "c": []} for n in ("composite", "static", "always_opus")}
    picks = {t: Counter() for t in TYPES}
    wins = {w: Counter() for w in ("arm", "cheap_model", "cheap_level", "judge", "combo")}
    diffs = {n: {"q": [], "c": []} for n in fixed}
    oof = {n: [] for n in ("composite", *fixed)}
    by = {a["name"]: a for a in arms}
    for rep in range(repeats):
        for test in folds(ids, typ, k, seed + rep):
            ts = set(test)
            train = [r for r in ids if r not in ts]
            ch = select_joint(arms, typ, train, rel, scope)
            for t in TYPES:
                picks[t][ch[t][1] if len(arms) == 1 else f"{ch[t][0]} | {ch[t][1]}"] += 1
            for an in sorted({a for a, _ in ch.values()}):
                ck, cl = _split(by[an]["cheap"])
                wins["arm"][an] += 1
                wins["cheap_model"][ck] += 1
                wins["cheap_level"][f"{ck}:{cl}"] += 1
                wins["judge"][by[an]["judge"]] += 1
            wins["combo"]["; ".join(f"{t}={a if len(arms) > 1 else ''}{'|' if len(arms) > 1 else ''}{p}"
                                    for t, (a, p) in ch.items())] += 1
            sc = {"composite": score_joint(arms, typ, ch, test)}
            for n, fch in fixed.items():
                sc[n] = score_joint(arms, typ, fch, test)
            for n, (q, cst, _) in sc.items():
                rows[n]["q"].append(q)
                rows[n]["c"].append(cst)
            for n in fixed:
                diffs[n]["q"].append(sc["composite"][0] - sc[n][0])
                diffs[n]["c"].append(sc["composite"][1] - sc[n][1])
            if rep == 0:
                for n in oof:
                    oof[n] += sc[n][2]
    nf = k * repeats
    res["folds"] = {n: {"quality": ms(v["q"]), "cost_per_360": ms(v["c"])} for n, v in rows.items()}
    for n in fixed:
        res[f"fold_diff_vs_{n}"] = {"quality": ms(diffs[n]["q"]), "cost_per_360": ms(diffs[n]["c"]),
                                    "folds_composite_cheaper": sum(x < 0 for x in diffs[n]["c"]), "n_folds": nf}
    res["pick_stability"] = {t: {p: n / nf for p, n in picks[t].most_common()} for t in TYPES}
    res["wins"] = {w: {x: n / nf for x, n in v.most_common()} for w, v in wins.items()}
    o = oof["composite"]
    res["oof"] = {"quality": sum(p for p, _ in o) / len(o), "cost": sum(x for _, x in o),
                  "static_quality": sum(p for p, _ in oof["static"]) / len(o),
                  "static_cost": sum(x for _, x in oof["static"]),
                  "opus_quality": sum(p for p, _ in oof["always_opus"]) / len(o),
                  "opus_cost": sum(x for _, x in oof["always_opus"]),
                  "vs_static": cis(o, oof["static"]), "vs_always_opus": cis(o, oof["always_opus"])}
    res["oof"]["vs_static_quality"] = res["oof"]["vs_static"]["quality"]
    res["oof"]["vs_static_cost"] = res["oof"]["vs_static"]["cost"]
    res["caveats"] = [
        "DEV only. Held-out has not been opened; the frozen pick goes there once.",
        "Dynamic policies' per-item outcomes come from one full-stream replay (controller state learned on all dev "
        "items): a small leakage. Static, always and cascade outcomes are per item and leak-free.",
        "The 85% agreement gate is measured on all dev items (not re-measured per fold); for a judge in Sol's family "
        "it is min(agreement vs Sol, agreement vs DeepSeek V3.2).",
        "Cost is the running cost (candidate answers + learning judge), scaled to 360 requests; the Sol final vote is "
        "harness-only and not counted.",
        "Quality is Sol's verdict; for an OpenAI-family cheap answerer Sol grades its own family (DeepSeek verdicts "
        "are stored with the pass for a cross-check, not used in the score).",
    ]
    return res


def cv(c, rel: float = whatif.RECOMMENDED_REL, k: int = K, repeats: int = REPEATS, seed: int = SEED,
       items=None, arms=None, scope: str = "global") -> dict:
    """CV on the recorded pipeline (arm 0) plus any candidate arms given (arms_from_disk)."""
    stream = c[0]
    if arms is None:
        items, typ = items or per_item(c)
        arms = [arm(f"{BASE_CHEAP}+{BASE_JUDGE}", BASE_CHEAP, BASE_JUDGE, items, whatif.gate_ok(c[5]), "recorded")]
    else:
        arms, typ = arms
    return cv_joint(arms, typ, [r["id"] for r in stream], rel, k, repeats, seed, scope)


def md(res: dict, source: str) -> str:
    f = res["folds"]
    L = [f"## Policy per type: {res['k']}-fold x {res['repeats']} stratified CV on dev (source: {source}, $0)", "",
         f"Rule: cheapest policy per Decider type with quality >= {res['rel']:.2f} x always-Opus on that type; "
         "judge-dependent policies only where the agreement gate passes "
         f"({', '.join(t for t, g in res['gate'].items() if g) or 'none'}).", "",
         "| policy | quality, held-out folds (mean +- sd, range) | cost per 360 requests (mean +- sd, range) |",
         "|---|---|---|"]
    for n in ("composite", "static", "always_opus"):
        q, c = f[n]["quality"], f[n]["cost_per_360"]
        L.append(f"| {n} | {q['mean']:.1%} +- {q['sd']:.1%} ({q['min']:.1%}-{q['max']:.1%}) | "
                 f"${c['mean']:.3f} +- {c['sd']:.3f} ({c['min']:.3f}-{c['max']:.3f}) |")
    d = res["fold_diff_vs_static"]
    if len(res.get("arms", [])) > 1 or res.get("wins"):
        L += ["", f"Arms (cheap model:level + small judge), scope {res.get('scope')}: "
              + "; ".join(f"{x['name']} (gate open: {', '.join(t for t, g in x['gate'].items() if g) or 'none'})"
                          for x in res["arms"]), "", f"Wins across the {res['fold_diff_vs_static']['n_folds']} fold "
              "selections:", ""]
        for w in ("cheap_model", "cheap_level", "judge", "combo"):
            L.append(f"- {w}: " + ", ".join(f"{x} {v:.0%}" for x, v in list(res["wins"][w].items())[:6]))
    L += ["", f"Composite - static per fold: quality {d['quality']['mean']:+.1%} +- {d['quality']['sd']:.1%}; cost "
          f"${d['cost_per_360']['mean']:+.3f} +- {d['cost_per_360']['sd']:.3f} per 360; composite cheaper in "
          f"{d['folds_composite_cheaper']}/{d['n_folds']} folds.", "", "Pick stability (share of the "
          f"{d['n_folds']} fold selections):", ""]
    for t, v in res["pick_stability"].items():
        L.append(f"- {t}: " + ", ".join(f"{p} {s:.0%}" for p, s in v.items()))
    i, o = res["in_sample"], res["oof"]

    def ci(x, money=False):
        f_ = (lambda v: f"${v:+.3f}") if money else (lambda v: f"{v:+.1%}")
        return f"{f_(x['diff'])} [95% CI {f_(x['lo95'])}, {f_(x['hi95'])}]"
    L += ["", "Paired bootstrap (10,000 resamples of items), composite - static:", "",
          f"- in-sample (full-dev pick): quality {ci(i['vs_static_quality'])}; cost per 360 "
          f"{ci(i['vs_static_cost'], True)}",
          f"- out-of-fold (repeat 0, each item served by the pick made without its fold): quality "
          f"{ci(o['vs_static_quality'])}; cost per 360 {ci(o['vs_static_cost'], True)}", "",
          "Composite - always Opus:", "",
          f"- in-sample: quality {ci(i['vs_always_opus']['quality'])}; cost per 360 "
          f"{ci(i['vs_always_opus']['cost'], True)}",
          f"- out-of-fold: quality {ci(o['vs_always_opus']['quality'])}; cost per 360 "
          f"{ci(o['vs_always_opus']['cost'], True)}",
          f"- per fold: composite cheaper than always Opus in {res['fold_diff_vs_always_opus']['folds_composite_cheaper']}"
          f"/{res['fold_diff_vs_always_opus']['n_folds']} folds; quality "
          f"{res['fold_diff_vs_always_opus']['quality']['mean']:+.1%} +- {res['fold_diff_vs_always_opus']['quality']['sd']:.1%}", "",
          f"Full-dev pick (frozen with --freeze): arm {res['full_dev_pick']['arm']}; policy {res['policy_by_type']}", "", *[f"- {c}" for c in res["caveats"]], ""]
    return "\n".join(L)


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=evalsets.DATA_DIR).stdout.strip()
    except Exception:
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["cv"])
    ap.add_argument("--set", default="dev")
    ap.add_argument("--source", default="recorded", choices=["recorded", "v2"])
    ap.add_argument("--rel", type=float, default=whatif.RECOMMENDED_REL)
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--repeats", type=int, default=REPEATS)
    ap.add_argument("--scope", default="global", choices=["global", "per_type"],
                    help="global: one cheap model+level+judge for all types; per_type: chosen per type")
    ap.add_argument("--freeze", action="store_true", help="write data/policy.frozen.<source>.json for the one held-out run")
    a = ap.parse_args()
    c = context(a.source, a.set)
    arms, typ, notes = arms_from_disk(c)
    for n in notes:
        print("note:", n)
    res = cv(c, a.rel, a.k, a.repeats, arms=(arms, typ), scope=a.scope)
    res["arm_notes"] = notes
    OUT[a.source].write_text(json.dumps(res, indent=1) + "\n")
    OUT_MD[a.source].write_text(md(res, a.source))
    print(OUT_MD[a.source].read_text())
    if a.freeze:
        FROZEN[a.source].write_text(json.dumps(frozen_record(res, c, arms, a.source), indent=1) + "\n")
        print(f"frozen -> {FROZEN[a.source]}")


def inputs_sha(c, arms) -> str:
    h = hashlib.sha256(json.dumps(c[2].bench, sort_keys=True).encode() + json.dumps(c[2].lj, sort_keys=True).encode())
    for x in arms[1:]:
        h.update(x["source"].encode() if "source" in x else x["note"].encode())
        h.update(json.dumps(x["items"], sort_keys=True).encode())
    return h.hexdigest()


def frozen_record(res: dict, c, arms: list[dict], source: str) -> dict:
    """The ONLY input the single held-out run may use: written from cv_joint's full-dev joint pick."""
    if res.get("procedure") != "select_policy.cv_joint":
        raise SystemExit("refused: the frozen config must come from select_policy.cv_joint")
    by = {x["name"]: x for x in arms}
    bt = res["full_dev_pick"]["by_type"]
    return {"frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "git_sha": git_sha(), "source": source,
            "procedure": res["procedure"], "scope": res["scope"], "rel": res["rel"],
            "arm": res["full_dev_pick"]["arm"],
            "by_type": {t: {**v, "cheap": by[v["arm"]]["cheap"], "judge": by[v["arm"]]["judge"]} for t, v in bt.items()},
            "policy_by_type": res["policy_by_type"], "dev_inputs_sha256": inputs_sha(c, arms),
            "cv_summary": {"folds": res["folds"], "pick_stability": res["pick_stability"], "wins": res["wins"],
                           "oof": {k: res["oof"][k] for k in ("vs_static", "vs_always_opus")}},
            "_rule": "Selected on dev only (joint cheap model + level + judge + per-type policy, stratified CV). "
                     "Use this file unchanged for the single held-out run."}


def load_frozen(source: str = "recorded") -> dict:
    """For the held-out runner: refuses a frozen file not produced by the joint CV procedure."""
    p = FROZEN[source]
    if not p.exists():
        raise SystemExit(f"refused: no {p.name}; run `select_policy.py cv --source {source} --freeze` on dev first")
    f = json.loads(p.read_text())
    if f.get("procedure") != "select_policy.cv_joint" or "by_type" not in f:
        raise SystemExit(f"refused: {p.name} was not written by the joint CV procedure; re-freeze")
    return f


if __name__ == "__main__":
    main()
