"""Router v2 vs router v1, held-out, framed as differences ($0; reads heldout_<ds>.result.v2.json).

    uv run --group plot python -m routing_demo.reports.router_v2_report
Writes data/summary/router_v2.summary.json, data/summary/router_v2.md, docs/benchmark/router_v2_*.png
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from routing_demo import paths

HERE = paths.DEMO_ROOT
OUT_DIR = paths.BENCHMARK_DOCS_DIR
DS = [("arc", "ARC"), ("squad", "SQuAD 2.0"), ("ifeval", "IFEval"), ("bcb", "BigCodeBench"), ("mmlupro", "MMLU-Pro"),
      ("bbh", "BBH"), ("drop", "DROP"), ("clinc", "CLINC150"), ("banking77", "Banking77")]
M = "\u2212"


def f(x, d=1):
    s = f"{x:+.{d}f}"
    if float(s) == 0:
        s = f"{0:.{d}f}"
    return s.replace("-", M)


def load(ds):
    return json.loads((HERE / "data" / ds / f"heldout_{ds}.result.v2.json").read_text())


def given_up(p):  # accuracy points given up (positive = routed lower)
    return -p["dquality_pp"]


def main():
    summ, lines = {}, []
    for ds, lab in DS:
        j = load(ds)
        a, p = j["arms"], j["paired"]
        n = j["n"]
        row = {"label": lab, "n": n, "router_v2_sha256": j["router_v2_sha256"], "criteria_round": j["criteria_round"],
               "acc": {k: a[k]["pass_rate"] for k in a}, "wilson95": {k: a[k]["wilson95"] for k in a},
               "usd": {k: a[k]["answers_usd"] for k in a}, "p50_ms": {k: a[k]["p50_ms"] for k in a},
               "p95_ms": {k: a[k]["p95_ms"] for k in a},
               "to_opus": {"v2": j["routing_split_v2"]["cell"].get("opus-5.5:medium", 0),
                           "v1": j.get("routing_split_v1", {}).get("cell", {}).get("opus-5.5:medium", 0)},
               "paired": p, "decider_p50_ms": j["decider_latency_ms_p50"]}
        summ[ds] = row
    (HERE / "data/summary/router_v2.summary.json").write_text(json.dumps(summ, indent=1) + "\n")

    L = lines.append
    L("| dataset | n | Luna | Sonnet | Opus | routed v1 | routed v2 (95% CI) | v2 − v1, pts (95% CI) | sent to Opus v1 → v2 |")
    L("|---|---|---|---|---|---|---|---|---|")
    for ds, r in summ.items():
        a, w, p = r["acc"], r["wilson95"]["routed_v2"], r["paired"]
        d = p["routed_v2_vs_routed_v1"]
        ci = d["ci95"]["dquality_pp"]
        L(f"| {r['label']} | {r['n']} | {100*a['luna']:.1f}% | {100*a['sonnet']:.1f}% | {100*a['opus']:.1f}% | "
          f"{100*a['routed_v1']:.1f}% | **{100*a['routed_v2']:.1f}%** ({100*w[0]:.1f}–{100*w[1]:.1f}) | "
          f"{f(d['dquality_pp'])} ({f(ci['lo95'])}, {f(ci['hi95'])}) | {r['to_opus']['v1']} → {r['to_opus']['v2']} of {r['n']} |")
    for ref, refl in (("opus", "Opus"), ("sonnet", "Sonnet")):
        L("")
        L(f"**Against {refl}** (accuracy points given up: positive = routed lower; cost / latency saved: positive = "
          f"routed cheaper / faster; 95% paired-bootstrap CI)")
        L("")
        L("| dataset | router | points given up (95% CI) | cost saved (95% CI) | median latency saved | p95 latency saved |")
        L("|---|---|---|---|---|---|")
        for ds, r in summ.items():
            for v in ("v1", "v2"):
                q = r["paired"][f"routed_{v}_vs_{ref}"]
                c = q["ci95"]
                L(f"| {r['label']} | {v} | {f(given_up(q))} ({f(-c['dquality_pp']['hi95'])}, {f(-c['dquality_pp']['lo95'])}) | "
                  f"{f(-q['dcost_pct'], 0)}% ({f(-c['dcost_pct']['hi95'], 0)}, {f(-c['dcost_pct']['lo95'], 0)}) | "
                  f"{f(-q['dp50_pct'], 0)}% | {f(-q['dp95_pct'], 0)}% |")
    # pooled (equal weight per dataset, as in BENCHMARK.md averages)
    L("")
    L("**All nine datasets, equal weight per dataset** (mean accuracy; total answer cost for the 2,697 scored items)")
    L("")
    L("| arm | mean accuracy | total answer cost |")
    L("|---|---|---|")
    pooled = {}
    for k in ("luna", "sonnet", "opus", "routed_v1", "routed_v2"):
        acc = sum(r["acc"][k] for r in summ.values()) / len(summ)
        usd = sum(r["usd"][k] for r in summ.values())
        pooled[k] = {"mean_acc": acc, "usd": usd}
        L(f"| {k.replace('_', ' ')} | {100*acc:.1f}% | ${usd:.2f} |")
    summ["_pooled"] = pooled
    (HERE / "data/summary/router_v2.summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    (HERE / "data/summary/router_v2.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.2))
    for ax, (ref, refl) in zip(axs, (("sonnet", "Sonnet"), ("opus", "Opus"))):
        for ds, r in [(k, v) for k, v in summ.items() if not k.startswith("_")]:
            p1, p2 = r["paired"][f"routed_v1_vs_{ref}"], r["paired"][f"routed_v2_vs_{ref}"]
            x1, y1, x2, y2 = -p1["dcost_pct"], given_up(p1), -p2["dcost_pct"], given_up(p2)
            ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#999999", lw=1))
            ax.scatter([x1], [y1], color="#BBBBBB", s=28, zorder=3)
            ax.scatter([x2], [y2], color="#E69F00", s=40, zorder=4, edgecolor="#1A1A1A", linewidth=0.5)
            ax.annotate(r["label"], (x2, y2), textcoords="offset points", xytext=(5, 4), fontsize=8)
        ax.axhline(0, color="#D9D9D9", lw=1)
        ax.axvline(0, color="#D9D9D9", lw=1)
        ax.set_xlabel(f"cost saved vs {refl} (%)")
        ax.set_ylabel(f"accuracy points given up vs {refl}")
        ax.set_title(f"Routed vs {refl}: grey = router v1, orange = router v2")
        ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(OUT_DIR / "router_v2_tradeoff.png", dpi=150)
    print("wrote", OUT_DIR / "router_v2_tradeoff.png")


if __name__ == "__main__":
    main()
