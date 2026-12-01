"""Second judge on the mixed held-out answers (Plan D, heldout_v2, 1,350 items x routed / Opus / Sonnet).

    uv run python -m routing_demo.harness.rejudge run --confirm-paid --run-cap 250   # PAID: Sol on every recorded answer
    uv run python -m routing_demo.harness.rejudge report                             # $0: two-judge protocol figures

The recorded answers were judged by Opus 5.5 only (field opus_pass). This adds GPT-5.6 Sol with the same prompt and
rubric (models.judge, the call opus_judge.py mirrors), so each answer has two verdicts from two providers. No answer is
regenerated. The two-judge protocol (Luca, 30 Nov): agree -> verdict stands; disagree -> Astra and Fable, or a human
(counted here, not automated). Records go to data/live/<run>/judges/heldout_v2.sol.<arm>.jsonl, so their cost counts in
the live run's cap. Resumable: an answer with a Sol record is never judged again.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from routing_demo.harness import live_run as L
from routing_demo.routers import router_replay as rr

ARMS = ("routed", "opus", "sonnet")
SRC = rr.DATA / "generic" / "heldout_v2"


def out_path(run: str, arm: str):
    return L.run_dir(run) / "judges" / f"heldout_v2.sol.{arm}.jsonl"


def recorded(arm: str) -> dict:
    return json.loads((SRC / f"{arm}.json").read_text())


def rows() -> dict:
    from routing_demo.harness import heldout_headline as hh
    return hh.heldout_rows()


def cmd_run(args) -> int:
    if not args.confirm_paid:
        raise SystemExit("refused: Sol judging calls Bedrock; add --confirm-paid")
    todo = []
    for arm in ARMS:
        done = {r["id"] for r in L.read_jsonl(out_path(args.run, arm))}
        rec = recorded(arm)
        todo += [(arm, i) for i in sorted(rec) if i not in done]
    if not todo:
        print("rejudge: every recorded answer already has a Sol verdict ($0)", flush=True)
        return 0
    from routing_demo.core import models
    print(f"AWS credentials OK ({L.credentials_ok()})", flush=True)
    L.write_manifest(args.run, args.run_cap)
    os.environ["DEMO_STEP"] = f"live.{args.run}.rejudge.sol"
    R = rows()
    recs = {arm: recorded(arm) for arm in ARMS}
    spent = [L.run_spent(args.run)]
    lock = threading.Lock()
    stop = [None]
    print(f"rejudge: {len(todo)} answers to judge with Sol · run spend ${spent[0]:.2f} of ${args.run_cap:.2f}", flush=True)

    def job(t):
        arm, i = t
        with lock:
            if stop[0] or spent[0] + 0.05 > args.run_cap:
                stop[0] = stop[0] or f"cap: ${spent[0]:.2f} spent, next call could pass ${args.run_cap:.2f}"
                return
        r = R[i]
        t0 = time.perf_counter()
        try:
            v = models.judge(r["prompt"], recs[arm][i]["text"], r["slice"], r.get("expected"), r.get("rubric"))
        except SystemExit as e:
            with lock:
                stop[0] = str(e)
            return
        except Exception as e:  # noqa: BLE001 - retried on the next start
            L.lc.append_jsonl(L.run_dir(args.run) / "errors.jsonl", {"router": "rejudge", "arm": arm, "id": i,
                                                                      "error": f"{type(e).__name__}: {str(e)[:300]}"})
            return
        cost = float(v.get("cost_usd", 0.0))
        out = {"id": i, "arm": arm, "slice": r["slice"], "sol_pass": bool(v["pass"]), "sol_reason": v.get("reason", "")[:300],
               "opus_pass": bool(recs[arm][i]["opus_pass"]), "cost_usd": cost, "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
               "judge": models.CONFIG["judge"]["id"], "t": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        with lock:
            L.lc.append_jsonl(out_path(args.run, arm), out)
            spent[0] += cost

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(job, todo))
    print(f"run spend now ${L.run_spent(args.run):.2f} of ${args.run_cap:.2f}", flush=True)
    if stop[0]:
        print(f"STOPPED: {stop[0]}. Ask Luca, then rerun to resume.", flush=True)
        return L.EXIT_CAP
    return cmd_report(args)


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else (po - pe) / (1 - pe)


def summarise(run: str) -> dict:
    out = {"arms": {}, "by_type": {}}
    by_type = defaultdict(list)
    for arm in ARMS:
        xs = L.read_jsonl(out_path(run, arm))
        if not xs:
            continue
        n = len(xs)
        both = sum(x["opus_pass"] and x["sol_pass"] for x in xs)
        agree = sum(x["opus_pass"] == x["sol_pass"] for x in xs)
        out["arms"][arm] = {"n": n, "opus_pass": sum(x["opus_pass"] for x in xs) / n, "sol_pass": sum(x["sol_pass"] for x in xs) / n,
                            "both_pass": both / n, "agree": agree / n, "kappa": kappa([(x["opus_pass"], x["sol_pass"]) for x in xs]),
                            "disagree_to_escalate": n - agree, "sol_usd": sum(x["cost_usd"] for x in xs)}
        for x in xs:
            by_type[x["slice"]].append((x["opus_pass"], x["sol_pass"]))
    for t, pairs in sorted(by_type.items()):
        out["by_type"][t] = {"n": len(pairs), "agree": sum(a == b for a, b in pairs) / len(pairs), "kappa": kappa(pairs)}
    return out


def cmd_report(args) -> int:
    s = summarise(args.run)
    if not s["arms"]:
        print("no Sol verdicts recorded yet")
        return 0
    (L.run_dir(args.run) / "judges" / "heldout_v2.two_judges.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n")
    print("arm      n     Opus   Sol    both   agree  kappa  to escalate  Sol $")
    for arm, v in s["arms"].items():
        print(f"{arm:7} {v['n']:5}  {100 * v['opus_pass']:5.1f}% {100 * v['sol_pass']:5.1f}% {100 * v['both_pass']:5.1f}% "
              f"{100 * v['agree']:5.1f}% {v['kappa'] if v['kappa'] is None else round(v['kappa'], 2):>5}  {v['disagree_to_escalate']:5}"
              f"        ${v['sol_usd']:.2f}")
    for t, v in s["by_type"].items():
        print(f"  {t:14} n {v['n']:5} agree {100 * v['agree']:5.1f}% kappa {v['kappa'] if v['kappa'] is None else round(v['kappa'], 2)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--run", default=L.DEFAULT_RUN)
    r.add_argument("--run-cap", type=float, required=True)
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--confirm-paid", action="store_true")
    p = sub.add_parser("report")
    p.add_argument("--run", default=L.DEFAULT_RUN)
    a = ap.parse_args(argv)
    return {"run": cmd_run, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
