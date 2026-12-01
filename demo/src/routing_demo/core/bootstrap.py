"""Clustered bootstrap confidence intervals for pass rates (C-5).

Requests from the same cluster are not independent: Banking77 questions with the same intent, or CUAD
excerpts from the same contract, tend to pass or fail together. Resampling individual items would make the
interval too narrow, so we resample whole clusters (with replacement), separately inside each slice, keeping
the slice sizes of the set. Cluster = the row's "cluster" field (built by data/build_heldout.py):
banking77:<intent>, cuad:<contract>, one cluster per item for CLINC150-oos and GSM8K (no shared structure).

  uv run python -m routing_demo.core.bootstrap --set heldout --tier large             # pass rate of one tier, per slice + overall
  uv run python -m routing_demo.core.bootstrap --set heldout --routed                 # the routed policy (needs router decisions)
  uv run python -m routing_demo.core.bootstrap --set heldout --routed --vs large      # paired difference routed - all-large

Reads data/benchmark.<set>.json (and router_decisions.<set>.json + the dev threshold for --routed). No model calls.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict


def _percentile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    pos = q * (len(xs) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def clustered_bootstrap(items: list[tuple[str, str, float]], b: int = 5000, conf: float = 0.95, seed: int = 0
                        ) -> dict[str, dict]:
    """items = [(stratum, cluster, value)], value in [0,1] (pass) or [-1,1] (paired difference).

    Returns {stratum: {"n", "clusters", "mean", "lo", "hi"}} plus "_overall" (the item-weighted mean across
    strata, each stratum resampled independently: a stratified clustered bootstrap)."""
    rng = random.Random(seed)
    # pre-aggregate: per stratum, a list of (sum, count) per cluster
    agg: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    for s, c, v in items:
        a = agg[s][c]
        a[0] += v
        a[1] += 1
    strata = {s: list(cl.values()) for s, cl in sorted(agg.items())}
    point = {s: sum(x[0] for x in cl) / sum(x[1] for x in cl) for s, cl in strata.items()}
    tot_n = sum(sum(x[1] for x in cl) for cl in strata.values())
    point_all = sum(sum(x[0] for x in cl) for cl in strata.values()) / tot_n
    draws: dict[str, list[float]] = {s: [] for s in strata}
    draws_all: list[float] = []
    for _ in range(b):
        s_sum = s_cnt = 0.0
        for s, cl in strata.items():
            k = len(cl)
            tot = cnt = 0.0
            for _j in range(k):
                x = cl[int(rng.random() * k)]
                tot += x[0]
                cnt += x[1]
            draws[s].append(tot / cnt)
            # keep each stratum's weight fixed at its real size (the set's mix), not the resampled size
            n_s = sum(x[1] for x in cl)
            s_sum += (tot / cnt) * n_s
            s_cnt += n_s
        draws_all.append(s_sum / s_cnt)
    alpha = (1 - conf) / 2
    out = {s: {"n": sum(x[1] for x in cl), "clusters": len(cl), "mean": point[s],
               "lo": _percentile(draws[s], alpha), "hi": _percentile(draws[s], 1 - alpha)} for s, cl in strata.items()}
    out["_overall"] = {"n": tot_n, "clusters": sum(len(cl) for cl in strata.values()), "mean": point_all,
                       "lo": _percentile(draws_all, alpha), "hi": _percentile(draws_all, 1 - alpha)}
    return out


def iid_bootstrap(items: list[tuple[str, str, float]], **kw) -> dict[str, dict]:
    """Same, but every item is its own cluster (what you get if you ignore clustering)."""
    return clustered_bootstrap([(s, f"{i}", v) for i, (s, _c, v) in enumerate(items)], **kw)


# ------------------------------------------------------------------ wiring to the demo's files
def tier_items(rows: list[dict], bench: dict, tier: str) -> list[tuple[str, str, float]]:
    out = []
    for r in rows:
        v = bench.get(f"{r['id']}:{tier}")
        if v is not None:
            out.append((r["slice"], r["cluster"], float(v["pass"])))
    return out


def routed_tiers(rows: list[dict], decisions: dict, threshold: float, policy: dict) -> dict[str, str]:
    """id -> tier the routed policy would have used (same rule as demo.route: below T fall back UP)."""
    out = {}
    for r in rows:
        d = decisions.get(r["id"])
        if d is None:
            continue
        out[r["id"]] = policy["fallback"] if d["conf"] < threshold else policy.get(d["pred"], policy["fallback"])
    return out


def print_table(title: str, res: dict[str, dict]) -> None:
    print(f"\n{title}")
    print(f"{'slice':<14}{'n':>6}{'clusters':>10}{'rate':>8}{'95% CI (clustered)':>24}")
    for s, v in res.items():
        print(f"{s:<14}{v['n']:>6}{v['clusters']:>10}{v['mean']:>8.1%}     [{v['lo']:.1%}, {v['hi']:.1%}]")


def main() -> None:
    from routing_demo.core import evalsets
    from routing_demo.core.models import CONFIG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=list(evalsets.SETS), default="heldout")
    ap.add_argument("--tier", choices=list(CONFIG["models"]), help="pass rate of a single tier")
    ap.add_argument("--routed", action="store_true", help="pass rate of the routed policy")
    ap.add_argument("--vs", choices=list(CONFIG["models"]), help="with --routed: paired difference routed - this tier")
    ap.add_argument("-b", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261202)
    a = ap.parse_args()

    rows = evalsets.load(a.set)
    bench = json.loads(evalsets.BENCHMARK_OUT[a.set].read_text())
    if a.tier:
        print_table(f"{a.set}: all -> {a.tier}", clustered_bootstrap(tier_items(rows, bench, a.tier), b=a.b, seed=a.seed))
    if a.routed:
        decs = {d["id"]: d for d in json.loads(evalsets.ROUTER_OUT[a.set].read_text())}
        if a.set == "live50":
            t = CONFIG["policy"]["confidence_threshold"]
        else:
            t = json.loads(evalsets.THRESHOLD_FILE.read_text())["threshold"]
        # dev/heldout: Luca's 2026-10-31 two-tier setup (cheap_tier per type, strong tier on fallback), the same
        # map simulate.py's static/dynamic routers use; live50 keeps the stage-demo policy.
        dr = CONFIG["dynamic_router"]
        policy = CONFIG["policy"] if a.set == "live50" else {**dr["cheap_tier"], "fallback": dr["strong_tier"]}
        tiers = routed_tiers(rows, decs, t, policy)
        by_id = {r["id"]: r for r in rows}
        items, diffs = [], []
        for i, tier in tiers.items():
            r = by_id[i]
            v = bench.get(f"{i}:{tier}")
            if v is None:
                continue
            items.append((r["slice"], r["cluster"], float(v["pass"])))
            if a.vs and f"{i}:{a.vs}" in bench:
                diffs.append((r["slice"], r["cluster"], float(v["pass"]) - float(bench[f"{i}:{a.vs}"]["pass"])))
        print_table(f"{a.set}: routed (T = {t})", clustered_bootstrap(items, b=a.b, seed=a.seed))
        if a.vs:
            print_table(f"{a.set}: routed - all {a.vs} (paired, clustered)", clustered_bootstrap(diffs, b=a.b, seed=a.seed))


if __name__ == "__main__":
    main()
