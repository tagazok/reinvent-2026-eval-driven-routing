"""$0 plan for the live held-out runs: who answers each item under every router version, and what it should cost.

    uv run python -m routing_demo.harness.live_plan            # prints the table, writes data/live/plan.json

No Bedrock call. Per-item cost comes from the measured answer of the same model on the same held-out item
(data/<ds>/heldout_<ds>/<arm>.json), so the estimate is "the recorded run, priced again", not a projection.
The cascade row is an upper bound: every item pays Luna + one check, and the escalation rate is unknown until it runs.
"""
from __future__ import annotations

import json

from routing_demo.routers import live_routers as lr
from routing_demo.routers import router_replay as rr

OUT = rr.DATA / "live" / "plan.json"


def main() -> None:
    plan = {"routers": {}, "note": __doc__.strip().splitlines()[0]}
    for router in lr.ROUTERS:
        if router == "cascade":
            continue
        tot = {"n": 0, "usd": 0.0, "mix": {"luna": 0, "sonnet": 0, "opus": 0}, "pass": 0}
        per = {}
        for ds, _ in rr.DATASETS:
            ids = rr.heldout_ids(ds)
            ans = rr.answers(ds)
            choice = lr.choose(router, ds, ids)
            usd = sum(float(ans[choice[i]][i]["cost_usd"]) for i in ids)
            ok = sum(int(bool(ans[choice[i]][i]["pass"])) for i in ids)
            per[ds] = {"n": len(ids), "usd": usd, "pass_rate": ok / len(ids)}
            tot["n"] += len(ids)
            tot["usd"] += usd
            tot["pass"] += ok
            for i in ids:
                tot["mix"][choice[i]] += 1
        plan["routers"][router] = {"total": tot, "per_dataset": per}
    # cascade upper bound: Luna on every item + one check, escalation priced at Sonnet then Opus for every item
    luna = sonnet = opus = 0.0
    n = 0
    for ds, _ in rr.DATASETS:
        ids = rr.heldout_ids(ds)
        ans = rr.answers(ds)
        n += len(ids)
        luna += sum(float(ans["luna"][i]["cost_usd"]) for i in ids)
        sonnet += sum(float(ans["sonnet"][i]["cost_usd"]) for i in ids)
        opus += sum(float(ans["opus"][i]["cost_usd"]) for i in ids)
    check = 2 * n * lr.CHECK_USD_PER_CALL_ESTIMATE
    plan["routers"]["cascade"] = {"total": {"n": n, "usd_floor": luna + n * lr.CHECK_USD_PER_CALL_ESTIMATE,
                                            "usd_ceiling": luna + sonnet + opus + check}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(plan, indent=1, sort_keys=True) + "\n")
    print(f"{'router':<12}{'n':>6}{'acc (recorded)':>16}{'live $ (est.)':>15}  mix L/S/O")
    grand = 0.0
    for r, v in plan["routers"].items():
        t = v["total"]
        if r == "cascade":
            print(f"{r:<12}{t['n']:>6}{'—':>16}{t['usd_floor']:>9.2f}–{t['usd_ceiling']:.2f}")
            grand += t["usd_ceiling"]
            continue
        m = t["mix"]
        print(f"{r:<12}{t['n']:>6}{100 * t['pass'] / t['n']:>15.1f}%{t['usd']:>15.2f}  {m['luna']}/{m['sonnet']}/{m['opus']}")
        grand += t["usd"]
    print(f"worst case, all routers: ${grand:.2f}")


if __name__ == "__main__":
    main()
