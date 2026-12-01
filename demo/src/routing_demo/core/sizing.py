"""Sizing calculator: how many labelled requests a slice needs, and how wide its confidence interval will be.

  uv run python -m routing_demo.core.sizing                         # per slice of the held-out set, expected pass rate 0.93
  uv run python -m routing_demo.core.sizing --set dev --p 0.93 --floor 0.90 --icc 0.05
  uv run python -m routing_demo.core.sizing --p-slice faq=0.95 --p-slice reasoning=0.7
  uv run python -m routing_demo.core.sizing --n 30 --p 0.93         # one-off: the "28/30 -> lower bound 82%" slide math

For every slice: n, clusters, design effect from clustering (Kish: 1 + (m - 1) * ICC, m = mean cluster size),
effective n, the expected two-sided 95% CI half-width (Wilson, at the expected pass rate, on the effective n),
the one-sided 95% Wilson lower bound you would see if the observed rate equals the expected one, and the n
needed for that lower bound to clear the floor. No model calls; reads only the dataset file.
"""
from __future__ import annotations

import argparse
import math
from collections import defaultdict

Z95_TWO = 1.959964  # two-sided 95%
Z95_ONE = 1.644854  # one-sided 95% (the talk's "lower bound")


def wilson_interval(k: float, n: float, z: float = Z95_TWO) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials (k, n may be fractional, e.g. effective n)."""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def wilson_lower(k: float, n: float, z: float = Z95_ONE) -> float:
    """One-sided lower bound (benchmark.py uses the same formula and z)."""
    return wilson_interval(k, n, z)[0] if n > 0 else 0.0


def halfwidth(p: float, n: float, z: float = Z95_TWO) -> float:
    """Expected half-width of the Wilson interval if the observed rate is p on n items."""
    lo, hi = wilson_interval(p * n, n, z)
    return (hi - lo) / 2


def design_effect(mean_cluster_size: float, icc: float) -> float:
    return 1 + max(0.0, mean_cluster_size - 1) * icc


def n_for_floor(p: float, floor: float, deff: float = 1.0, n_max: int = 100_000) -> int | None:
    """Smallest n whose one-sided 95% Wilson lower bound clears `floor` when the observed rate is p."""
    if p <= floor:
        return None
    n = 1
    while n <= n_max:
        if wilson_lower(p * n / deff, n / deff) >= floor:
            return n
        n = n + 1 if n < 200 else int(n * 1.02) + 1
    return None


def n_for_halfwidth(p: float, target: float, deff: float = 1.0, n_max: int = 1_000_000) -> int:
    lo, hi = 1, n_max
    while lo < hi:
        mid = (lo + hi) // 2
        if halfwidth(p, mid / deff) <= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


def slice_table(rows: list[dict], p_by_slice: dict[str, float], floor: float, icc: float) -> list[dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["slice"]].append(r)
    out = []
    for s, rs in sorted(by.items()):
        n = len(rs)
        clusters = len({r.get("cluster", r["id"]) for r in rs})
        m = n / clusters
        deff = design_effect(m, icc)
        n_eff = n / deff
        p = p_by_slice.get(s, p_by_slice["*"])
        out.append({
            "slice": s, "n": n, "clusters": clusters, "mean_cluster": m, "deff": deff, "n_eff": n_eff, "p": p,
            "hw95": halfwidth(p, n_eff), "hw95_iid": halfwidth(p, n), "lcb95": wilson_lower(p * n_eff, n_eff),
            "n_for_floor": n_for_floor(p, floor, deff),
        })
    return out


def main() -> None:
    from routing_demo.core import evalsets
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=list(evalsets.SETS), default="heldout")
    ap.add_argument("--p", type=float, default=0.93, help="expected pass rate (all slices); 0.93 = the FAQ 28/30 story")
    ap.add_argument("--p-slice", action="append", default=[], help="per-slice override, e.g. faq=0.95")
    ap.add_argument("--floor", type=float, default=0.90, help="quality floor the lower bound must clear")
    ap.add_argument("--icc", type=float, default=0.05, help="intra-cluster correlation assumed for the design effect")
    ap.add_argument("--n", type=int, help="one-off: just this n at --p (no dataset)")
    a = ap.parse_args()

    if a.n:
        lo, hi = wilson_interval(a.p * a.n, a.n)
        print(f"n={a.n} p={a.p:.0%}: 95% CI [{lo:.1%}, {hi:.1%}] (half-width ±{(hi-lo)/2:.1%}), "
              f"one-sided 95% lower bound {wilson_lower(a.p * a.n, a.n):.1%}, "
              f"n needed to clear {a.floor:.0%}: {n_for_floor(a.p, a.floor)}")
        return
    p_by = {"*": a.p} | {k: float(v) for k, v in (x.split("=") for x in a.p_slice)}
    rows = evalsets.load(a.set)
    print(f"set={a.set} ({len(rows)} items) · floor {a.floor:.0%} · ICC {a.icc} · 95% CI half-width = Wilson at p on effective n\n")
    print(f"{'slice':<13}{'n':>5}{'clus':>6}{'m':>6}{'deff':>6}{'n_eff':>7}{'p':>6}{'±hw95':>8}{'±iid':>7}{'LCB95':>7}{'n→floor':>9}")
    for t in slice_table(rows, p_by, a.floor, a.icc):
        nf = t["n_for_floor"] if t["n_for_floor"] is not None else "never"
        print(f"{t['slice']:<13}{t['n']:>5}{t['clusters']:>6}{t['mean_cluster']:>6.1f}{t['deff']:>6.2f}{t['n_eff']:>7.0f}"
              f"{t['p']:>6.0%}{t['hw95']:>8.1%}{t['hw95_iid']:>7.1%}{t['lcb95']:>7.1%}{nf!s:>9}")
    print("\nn→floor = items needed (with this clustering) for the one-sided 95% lower bound to clear the floor if the "
          "observed rate equals p; 'never' when p <= floor.")


if __name__ == "__main__":
    main()
