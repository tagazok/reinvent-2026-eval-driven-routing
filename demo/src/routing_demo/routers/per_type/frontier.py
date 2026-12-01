"""Quality / cost / latency frontier relative to always-Opus (DEV selection; held-out measurement prepared, NOT run).

Luca (2026-10-31 23:10 Rome): no fixed margin under Opus. Every configuration is a point
    (dquality %, dcost %, dlatency p50 %, dlatency p95 %) relative to always-Opus (opus-5.5:medium, generic prompt),
and the Pareto front is highlighted, so the talk can ask "is X% less quality OK for Y% less cost and latency".
Tech-e-lla (adopted): the set of configurations on the curve is selected on DEV and frozen BEFORE held-out; held-out
later measures the whole frozen curve once, with a confidence interval per point.

Configurations ($0, from the recorded dev cells of generic_matrix.py):
  always:<cell>            every request to one model + reasoning level (26 cells, Opus 5.5 medium included)
  routed:<arm>@rel         cheap tier = <arm> cell, strong tier = Opus 5.5 medium; per Decider type the cheapest
                           policy with dev quality >= rel x always-Opus on that type (select_policy.select). rel is
                           only a knob that traces the curve (config generic_matrix.frontier.rel_grid), not a margin.
  routed:per_type@rel      the same with the cheap arm chosen per type (select_policy.select_joint scope per_type).
Quality = final verdict (Sol; OpenAI-family answers Sol AND DeepSeek). Cost = running cost (answers + learning
judge), per 360 requests. Latency = served-answer wall clock, p50 / p95 only (never the mean), first N calls per cell
excluded as warm-up (generic_matrix.WARMUP_N); a cascade's learning-judge call is not on the latency path (lower bound).
dX % = 100 * (X - X_opus) / X_opus.

Pareto front: a point is dominated if another point is at least as good on all four axes (quality up; cost, p50,
p95 down) and strictly better on one. The 2-D quality/cost front is reported as well.

Nested CV (select_policy.folds, 5 folds x 5 repeats, stratified by routed type): each routed configuration is
selected on the training folds and scored on the left-out fold; per repeat the out-of-fold points and their front
are computed. front_share = share of repeats in which a configuration is on the out-of-fold 4-D front. The frozen
curve = every configuration with front_share >= frontier.front_stability_min, with its full-dev pick. The one
RECOMMENDED config (a default for the demo, not a margin; the talk shows the whole curve): the cheapest frozen-curve
point whose out-of-fold quality matches or beats always-Opus (dquality >= 0, point estimate); if none, the
frozen-curve point with the highest out-of-fold quality. 95% CIs are reported for every frozen point.

  uv run python -m routing_demo.routers.per_type.frontier dev            # writes data/generic/frontier.dev.{json,md}
  uv run python -m routing_demo.routers.per_type.frontier dev --freeze   # also data/generic/frontier.frozen.json (the curve for held-out)
  frontier.py heldout ...                  # prepared, refuses (Luca has not authorised the held-out run)
"""
from __future__ import annotations

import argparse
import json
import random
import time

from routing_demo.harness import generic_matrix as gm
from routing_demo.routers.per_type import select_policy as sp

DIR = gm.DIR
FR = gm.G.get("frontier", {})
REL_GRID = FR.get("rel_grid", [0.80, 0.85, 0.90, 0.95, 1.0])
STAB_MIN = FR.get("front_stability_min", 0.5)
REF_CELL = ("opus-5.5", "medium")
OPUS = "always:opus-5.5:medium"
AXES = ("quality", "cost", "p50_ms", "p95_ms")
BOOT = 2000


# ------------------------------------------------------------------ per-item outcomes
def outcomes(complete: dict) -> tuple[dict, dict, list, list]:
    """-> (configs {name: {"kind", ...}}, per-item {name: {rid: (pass, cost, lat_ms, warm)}}, arms, ids).
    Routed configs are not materialised here (they depend on the selection ids); see routed_items."""
    arms, typ, ctx = gm.arms_generic(complete, REF_CELL)
    ids = [r["id"] for r in ctx["stream"]]
    ms_ = gm.mods()
    always = {}
    for (key, lv), d in complete.items():
        fam = ms_[key]["family"]
        latv, warm = gm.apply_latency(key, lv, d)
        always[f"always:{key}:{lv}"] = {r: (int(gm.final_verdict(d[r], fam)), d[r]["cost_usd"], latv[r],
                                            r in warm) for r in ids}
    return always, typ, arms, ids


def arm_items(a: dict) -> dict:
    """{policy: {rid: (pass, cost, lat, warm)}} for one arm."""
    return {n: {r: (v[r][0], v[r][1], a["lat"][n][r][0], a["lat"][n][r][1]) for r in v} for n, v in a["items"].items()}


def pick_items(arms_full: list, pick: dict, typ: dict, ids) -> dict:
    """Per-item outcome of a joint pick {type: (arm name, policy)}."""
    by = {a["name"]: a for a in arms_full}
    return {r: by[pick[typ[r]][0]]["full"][pick[typ[r]][1]][r] for r in ids}


def select_rel(arms_full: list, typ: dict, ids, rel: float) -> dict:
    """{config name: joint pick} for every routed configuration at this rel, selected on ids."""
    out = {}
    for a in arms_full:
        ch = sp.select(a["items"], typ, ids, rel, a["gate"])
        out[f"routed:{a['cheap']}@{rel:.2f}"] = {t: (a["name"], ch[t]) for t in sp.TYPES}
    out[f"routed:per_type@{rel:.2f}"] = sp.select_joint(arms_full, typ, ids, rel, "per_type")
    return out


# ------------------------------------------------------------------ metrics / front
def metrics(per: dict, ids) -> dict:
    xs = [per[r] for r in ids]
    lat = [x[2] for x in xs if not x[3]]
    n = len(xs)
    return {"n": n, "quality": sum(x[0] for x in xs) / n, "cost": sum(x[1] for x in xs) * 360 / n,
            "p50_ms": gm.pct(lat, .5), "p95_ms": gm.pct(lat, .95), "n_latency": len(lat)}


def rel_to(m: dict, ref: dict) -> dict:
    return {"dquality_pct": 100 * (m["quality"] - ref["quality"]) / ref["quality"],
            "dquality_pp": 100 * (m["quality"] - ref["quality"]),
            "dcost_pct": 100 * (m["cost"] - ref["cost"]) / ref["cost"],
            "dp50_pct": 100 * (m["p50_ms"] - ref["p50_ms"]) / ref["p50_ms"],
            "dp95_pct": 100 * (m["p95_ms"] - ref["p95_ms"]) / ref["p95_ms"]}


def dominates(a: dict, b: dict, axes=AXES) -> bool:
    ge = all((a[k] >= b[k]) if k == "quality" else (a[k] <= b[k]) for k in axes)
    gt = any((a[k] > b[k]) if k == "quality" else (a[k] < b[k]) for k in axes)
    return ge and gt


def front(points: dict, axes=AXES) -> set:
    names = list(points)
    return {n for n in names if not any(dominates(points[o], points[n], axes) for o in names if o != n)}


def boot_point(per: dict, ref: dict, ids, n: int = BOOT, seed: int = sp.SEED) -> dict:
    """Paired bootstrap over items (same resample for the point and always-Opus): 95% CIs of dquality pp, dcost %,
    dp50 %, dp95 % (latency resamples drop warm-up items)."""
    rnd = random.Random(seed)
    m = len(ids)
    acc = {k: [] for k in ("dquality_pp", "dcost_pct", "dp50_pct", "dp95_pct")}
    for _ in range(n):
        s = [ids[rnd.randrange(m)] for _ in range(m)]
        a, b = metrics(per, s), metrics(ref, s)
        if not a["n_latency"] or not b["n_latency"]:
            continue
        d = rel_to(a, b)
        for k in acc:
            acc[k].append(d[k])
    out = {}
    for k, v in acc.items():
        v.sort()
        out[k] = {"lo95": v[int(0.025 * len(v))], "hi95": v[int(0.975 * len(v)) - 1]}
    return out


# ------------------------------------------------------------------ dev: in-sample + nested CV
def dev(freeze: bool = False, k: int = sp.K, repeats: int = sp.REPEATS, seed: int = sp.SEED, boot: int = BOOT,
        verdict: str = "final", exclude: tuple = ()) -> dict:
    """verdict="sol": SENSITIVITY view (Sol verdict for every answer, no DeepSeek AND-rule for OpenAI answers);
    written to frontier.dev.sol_only.*, never frozen.
    exclude: model keys dropped from the candidate set (e.g. ("nova-micro",), Luca 2026-11-01 08:32); output gets a
    ".no_<key>" suffix and is never written to frontier.frozen.json (the old frozen curve is kept for audit)."""
    if exclude and freeze:
        raise SystemExit("refused: a run with excluded models does not overwrite frontier.frozen.json (kept for audit)")
    if verdict not in ("final", "sol", "symmetric", "opus", "sol_and_opus", "sol_or_opus"):
        raise ValueError(verdict)
    if verdict != "final" and freeze:
        raise SystemExit("refused: the Sol-only / symmetric views are sensitivity checks and are never frozen")
    gm.VERDICT = verdict
    try:
        return _dev(freeze, k, repeats, seed, boot, _ex(exclude) + {"final": "", "sol": ".sol_only", "symmetric": ".symmetric", "opus": ".opus_only",
                                              "sol_and_opus": ".sol_and_opus", "sol_or_opus": ".sol_or_opus"}[verdict], exclude)
    finally:
        gm.VERDICT = "final"


def _ex(exclude) -> str:
    return "".join(f".no_{x.split('-')[0]}" for x in exclude)


def _dev(freeze, k, repeats, seed, boot, suffix, exclude=()) -> dict:
    complete, missing = gm.complete_cells()
    complete = {c: d for c, d in complete.items() if c[0] not in exclude}
    if REF_CELL not in complete:
        raise SystemExit("opus-5.5:medium dev cell incomplete; no reference")
    always, typ, arms, ids = outcomes(complete)
    for a in arms:
        a["full"] = arm_items(a)
    ref_items = always[OPUS]
    # in-sample: routed configs selected on all dev
    picks = {}
    for rel in REL_GRID:
        picks.update(select_rel(arms, typ, ids, rel))
    per_all = dict(always)
    per_all.update({n: pick_items(arms, p, typ, ids) for n, p in picks.items()})
    ref = metrics(ref_items, ids)
    pts = {n: metrics(v, ids) for n, v in per_all.items()}
    f4, f2 = front(pts), front(pts, ("quality", "cost"))
    # nested CV: out-of-fold per-item outcomes per repeat
    oof_share = {n: 0 for n in per_all}
    oof_pts_r0, oof_items_r0 = {}, {}
    for rep in range(repeats):
        fs = sp.folds(ids, typ, k, seed + rep)
        oof = {n: {} for n in per_all}
        for n in always:
            oof[n] = always[n]
        for i, test in enumerate(fs):
            train = [r for j, f in enumerate(fs) if j != i for r in f]
            fp = {}
            for rel in REL_GRID:
                fp.update(select_rel(arms, typ, train, rel))
            for n, p in fp.items():
                oof[n].update(pick_items(arms, p, typ, test))
        op = {n: metrics(v, ids) for n, v in oof.items()}
        for n in front(op):
            oof_share[n] += 1
        if rep == 0:
            oof_pts_r0, oof_items_r0 = op, oof
    oof_share = {n: v / repeats for n, v in oof_share.items()}
    oof_ref = oof_pts_r0[OPUS]
    rows = []
    for n in per_all:
        rows.append({"config": n, "pick": picks.get(n), **pts[n], **rel_to(pts[n], ref),
                     "on_front_4d": n in f4, "on_front_qc": n in f2, "oof_front_share": oof_share[n],
                     "oof": {**oof_pts_r0[n], **rel_to(oof_pts_r0[n], oof_ref)}})
    # dedupe routed configs with identical full-dev picks (keep the lowest rel name, list the others)
    sig = {}
    for r in rows:
        key = json.dumps(r["pick"], sort_keys=True) if r["pick"] else r["config"]
        sig.setdefault(key, []).append(r["config"])
    for r in rows:
        key = json.dumps(r["pick"], sort_keys=True) if r["pick"] else r["config"]
        r["same_full_dev_pick_as"] = [x for x in sig[key] if x != r["config"]]
    curve = sorted({r["config"] for r in rows if r["oof_front_share"] >= STAB_MIN} | {OPUS})
    for r in rows:
        if r["config"] in curve:
            r["ci95_oof_vs_opus"] = boot_point(oof_items_r0[r["config"]], oof_items_r0[OPUS], ids, boot, seed)
    cand = [r for r in rows if r["config"] in curve and r["config"] != OPUS and r["oof"]["dquality_pp"] >= -1e-9]
    if cand:
        rec = min(cand, key=lambda r: (r["oof"]["cost"], -r["oof"]["quality"], r["config"]))
        why = "cheapest frozen-curve point whose out-of-fold quality matches or beats always-Opus (point estimate)"
    else:
        rec = max((r for r in rows if r["config"] in curve), key=lambda r: r["oof"]["quality"])
        why = "no frozen-curve point is statistically level with always-Opus; highest out-of-fold quality"
    res = {"procedure": "frontier.dev", "reference": OPUS, "reference_metrics": ref, "rel_grid": REL_GRID,
           "k": k, "repeats": repeats, "seed": seed, "front_stability_min": STAB_MIN, "warmup_discard_per_cell":
           gm.WARMUP_N, "missing_cells": missing, "points": sorted(rows, key=lambda r: (-r["quality"], r["cost"])),
           "front_4d": sorted(f4), "front_qc": sorted(f2), "frozen_curve": curve,
           "recommended": {"config": rec["config"], "rule": why, "pick": rec["pick"]},
           "caveats": [
               "DEV only; held-out not opened. The curve is selected here and frozen before held-out.",
               "rel only traces the curve; it is not a quality margin and no point is chosen by a margin.",
               "Dynamic policies' per-item outcomes come from one full-stream replay (small leakage, as in select_policy).",
               "Latency: client-side wall clock, us-east-1 runtime endpoint, 6 workers per cell; global./us. "
               "inference profiles may serve from other regions (not reported per call). Warm-up calls excluded. "
               "Cascade latency would exclude the learning-judge call (lower bound). p50/p95 only, never the mean.",
               "Bootstrap CIs (2,000 paired resamples) are out-of-fold, repeat 0.",
               "The final verdict is asymmetric by design (lower-value rule): OpenAI-family answers (Luna, Terra, Sol) "
               "must pass Sol AND DeepSeek V3.2; Anthropic and Amazon answers are graded by Sol only. This lowers the "
               "OpenAI cells relative to the others; frontier.dev.sol_only.md shows the Sol-only view (sensitivity)."]}
    res["verdict"] = {"": "final (Sol; OpenAI answers Sol AND DeepSeek)", ".sol_only": "Sol only (SENSITIVITY, not frozen)",
                      ".symmetric": "symmetric: every answer must pass Sol AND DeepSeek (SENSITIVITY, not frozen)",
                      ".opus_only": "Opus 5.5 judge only (SENSITIVITY, not frozen)",
                      ".sol_and_opus": "Sol AND Opus must both pass (SENSITIVITY, not frozen)",
                      ".sol_or_opus": "Sol OR Opus passes (SENSITIVITY, not frozen)"}[suffix[len(_ex(exclude)):]]
    if exclude:
        res["excluded_models"] = list(exclude)
        res["verdict"] += f"; candidate set WITHOUT {', '.join(exclude)} (Luca 2026-11-01 08:32), never frozen"
    res["latency_source"] = gm.latency_source()
    if res["latency_source"] != "clean":
        res["caveats"].append("LATENCY FLAG: no complete clean latency pass; latencies come from the concurrent matrix "
                              "run (same 6 workers per cell, but 5-6 runner processes and judge calls in parallel).")
    else:
        res["caveats"].append("Latency from the clean pass (generic_matrix.py latency): one cell at a time, 6 workers, "
                              f"{gm.LAT_WARMUP} warm-up calls discarded, {4 * gm.LAT_PER_SLICE} measured dev items "
                              "(20 per slice, seeded); quality and cost use all 360 items.")
    (DIR / f"frontier.dev{suffix}.json").write_text(json.dumps(res, indent=1) + "\n")
    (DIR / f"frontier.dev{suffix}.md").write_text(md(res))
    if freeze:
        fz = {"frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "git_sha": sp.git_sha(), "procedure": "frontier.dev",
              "reference": OPUS, "system_prompt": gm.G["system_prompt"], "strong_tier": "opus-5.5:medium",
              "warmup_discard_per_cell": gm.WARMUP_N,
              "curve": {r["config"]: {"pick": r["pick"], "dev_in_sample": {a: r[a] for a in AXES},
                                      "dev_oof": {a: r["oof"][a] for a in AXES}, "oof_front_share": r["oof_front_share"]}
                        for r in rows if r["config"] in curve},
              "recommended": res["recommended"],
              "cells_needed_on_heldout": cells_needed({r["config"]: r["pick"] for r in rows if r["config"] in curve}, arms),
              "_rule": "Selected on dev only and frozen before held-out. Held-out measures every point of this curve "
                       "once (frontier.heldout), with a 95% CI per point; nothing is re-selected."}
        (DIR / "frontier.frozen.json").write_text(json.dumps(fz, indent=1) + "\n")
        res["frozen"] = str(DIR / "frontier.frozen.json")
    print((DIR / f"frontier.dev{suffix}.md").read_text())
    return res


def cells_needed(curve: dict, arms: list) -> list:
    by = {a["name"]: a["cheap"] for a in arms}
    out = {"opus-5.5:medium"}
    for n, p in curve.items():
        if n.startswith("always:"):
            out.add(n.split(":", 1)[1])
        elif p:
            out |= {by[a] for a, pol in p.values() if pol != "always_large"}
    return sorted(out)


def md(res: dict) -> str:
    r0 = res["reference_metrics"]
    L = ["## Quality / cost / latency vs always-Opus (dev, generic prompt)", "",
         f"Verdict: {res['verdict']}. Latency source: {res['latency_source']}.", "",
         f"Reference always-Opus 5.5 medium: quality {r0['quality']:.1%}, ${r0['cost']:.3f} per 360, p50 "
         f"{r0['p50_ms'] / 1000:.1f} s, p95 {r0['p95_ms'] / 1000:.1f} s. dX % = relative change vs that reference; "
         "dQ pp = absolute points. Latency p50/p95 only, warm-up excluded. ** = on the 4-D Pareto front (dev in-sample), "
         "QC = on the quality/cost front, OOF share = share of CV repeats on the out-of-fold front.", "",
         "| config | quality | dQ pp | dQ % | $ / 360 | dCost % | dP50 % | dP95 % | front | OOF dQ % | OOF dCost % | OOF share |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    shown = 0
    for r in res["points"]:
        if r["same_full_dev_pick_as"] and any(x < r["config"] for x in r["same_full_dev_pick_as"]) and not r["on_front_4d"]:
            continue
        if not (r["on_front_4d"] or r["on_front_qc"] or r["config"].startswith("always:") or r["config"] in res["frozen_curve"]):
            continue
        o = r["oof"]
        fl = ("**" if r["on_front_4d"] else "") + (" QC" if r["on_front_qc"] else "")
        L.append(f"| {r['config']} | {r['quality']:.1%} | {r['dquality_pp']:+.1f} | {r['dquality_pct']:+.1f} | "
                 f"${r['cost']:.3f} | {r['dcost_pct']:+.0f} | {r['dp50_pct']:+.0f} | {r['dp95_pct']:+.0f} | {fl} | "
                 f"{o['dquality_pct']:+.1f} | {o['dcost_pct']:+.0f} | {r['oof_front_share']:.0%} |")
        shown += 1
    L += ["", f"Frozen curve ({len(res['frozen_curve'])} points, OOF front share >= {res['front_stability_min']:.0%}, "
          "always-Opus always included), out-of-fold 95% CIs vs always-Opus:", ""]
    for r in res["points"]:
        if r["config"] in res["frozen_curve"]:
            c = r["ci95_oof_vs_opus"]
            f = lambda k: f"[{c[k]['lo95']:+.1f}, {c[k]['hi95']:+.1f}]"
            L.append(f"- {r['config']}: dQ pp {r['oof']['dquality_pp']:+.1f} {f('dquality_pp')}; dCost % "
                     f"{r['oof']['dcost_pct']:+.0f} {f('dcost_pct')}; dP50 % {r['oof']['dp50_pct']:+.0f} {f('dp50_pct')}; "
                     f"dP95 % {r['oof']['dp95_pct']:+.0f} {f('dp95_pct')}")
    L += ["", f"Recommended (frozen with the curve): **{res['recommended']['config']}** ({res['recommended']['rule']}); "
          f"pick {res['recommended']['pick']}", ""]
    if res["missing_cells"]:
        L += [f"Incomplete cells (excluded): {'; '.join(res['missing_cells'])}", ""]
    L += [*[f"- {c}" for c in res["caveats"]], ""]
    return "\n".join(L)


# ------------------------------------------------------------------ held-out (prepared, NOT run)
def heldout_curve(per_item_by_config: dict, ids: list, boot: int = BOOT, seed: int = sp.SEED) -> dict:
    """Pure function used for the single held-out measurement: every frozen point, metrics + paired bootstrap 95% CI
    vs always-Opus. Takes per-item outcomes {config: {rid: (pass, cost, lat, warm)}}; opens no file. Tested on dev."""
    ref = per_item_by_config[OPUS]
    rm = metrics(ref, ids)
    return {n: {**metrics(v, ids), **rel_to(metrics(v, ids), rm), "ci95_vs_opus": boot_point(v, ref, ids, boot, seed)}
            for n, v in per_item_by_config.items()}


def heldout(confirm: str | None) -> None:
    """Entry point for the ONE held-out run. Refuses unless Luca's explicit authorisation is passed AND the frozen curve
    exists. Not authorised as of 2026-10-31: this function deliberately opens no held-out file."""
    if confirm != "LUCA-AUTHORISED-HELDOUT-ONCE":
        raise SystemExit("refused: the held-out run needs Luca's explicit authorisation (not given). Nothing opened.")
    fz = DIR / "frontier.frozen.json"
    if not fz.exists():
        raise SystemExit("refused: no frontier.frozen.json; run `frontier.py dev --freeze` first")
    raise SystemExit("held-out runner not wired: answer collection for cells_needed_on_heldout must be added "
                     "(paid), then heldout_curve() on the frozen picks. Nothing opened.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["dev", "heldout"])
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--repeats", type=int, default=sp.REPEATS)
    ap.add_argument("--confirm")
    ap.add_argument("--verdict", default="final", choices=["final", "sol", "symmetric", "opus", "sol_and_opus", "sol_or_opus"])
    ap.add_argument("--exclude", action="append", default=[], help="model key to drop from the candidates, e.g. nova-micro")
    a = ap.parse_args()
    if a.cmd == "dev":
        dev(a.freeze, repeats=a.repeats, verdict=a.verdict, exclude=tuple(a.exclude))
    else:
        heldout(a.confirm)


if __name__ == "__main__":
    main()
