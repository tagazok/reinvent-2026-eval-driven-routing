"""Cross-dataset held-out summary ($0, no call): RESULTS-more-datasets.md from the analyse outputs.

    uv run python -m routing_demo.reports.summarise_more_datasets

ARC comes from feat/arc-dataset @08c4744 (demo/data/arc/heldout_arc/result.arc_v2.json), copied verbatim to
demo/data/summary/arc.result.arc_v2.08c4744.json.
"""
from __future__ import annotations

import json

from routing_demo import paths
from routing_demo.harness import ds_common as C

HERE = paths.DEMO_ROOT
ROWS = [("ARC (Easy+Challenge)", HERE / "data/summary/arc.result.arc_v2.08c4744.json", "arc")] + [
    (C.DATASETS[n]["label"], HERE / f"data/{n}/heldout_{n}.result.json", n)
    for n in ("squad", "ifeval", "bcb", "mmlupro", "bbh", "drop", "clinc", "banking77")]


def pct(x):
    return f"{100 * x:.1f}"


def main():
    out = ["| dataset | n | Luna | Sonnet | Opus | routed (95% CI) | routed − Opus, pp (95% CI) | cost vs Opus | to Opus |",
           "|---|---|---|---|---|---|---|---|---|"]
    data = {}
    for label, p, key in ROWS:
        j = json.loads(p.read_text())
        a, r = j["arms"], j["paired"]["routed_vs_opus"]
        cells = j["routing_split"]["cell"]
        n_opus = sum(v for k, v in cells.items() if k.startswith("opus"))
        ci = r["ci95"]["dquality_pp"]
        w = a["routed"]["wilson95"]
        out.append(f"| {label} | {j['n']} | {pct(a['luna']['pass_rate'])} | {pct(a['sonnet']['pass_rate'])} | "
                   f"{pct(a['opus']['pass_rate'])} | **{pct(a['routed']['pass_rate'])}** ({pct(w[0])}–{pct(w[1])}) | "
                   f"{r['dquality_pp']:+.1f} ({ci['lo95']:+.1f}, {ci['hi95']:+.1f}) | {r['dcost_pct']:+.0f}% | "
                   f"{n_opus}/{j['n']} |")
        data[key] = {"router_config_sha256": j.get("router_config_sha256"), "n": j["n"],
                     "pass": {k: a[k]["pass_rate"] for k in ("luna", "sonnet", "opus", "routed")},
                     "usd": {k: a[k]["answers_usd"] for k in ("luna", "sonnet", "opus", "routed")},
                     "routed_vs_opus": {"dpp": r["dquality_pp"], "ci95": [ci["lo95"], ci["hi95"]],
                                        "dcost_pct": r["dcost_pct"]}, "to_opus": n_opus}
    (HERE / "data/summary/more_datasets.summary.json").write_text(json.dumps(data, indent=1) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
