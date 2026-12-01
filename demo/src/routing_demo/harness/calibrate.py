"""Choose the router's confidence threshold T from labelled data (the talk's method, applied to the router).

For each candidate T: requests with confidence >= T are routed by the predicted slice, the rest fall back to
Large. We want the LOWEST T (most traffic routed cheaper) such that accepted decisions are right >= TARGET
of the time AND (almost) no request that should fall back (ambiguous / out-of-scope) is accepted.

  uv run python -m routing_demo.harness.calibrate --set dev            # DEFAULT. Dev set (TRAIN splits) -> data/threshold.dev_calib_v1.json
  uv run python -m routing_demo.harness.calibrate --set dev --dry-run  # print the table only
  uv run python -m routing_demo.harness.calibrate --evaluate heldout   # apply the FROZEN dev threshold to held-out; never chooses T
  uv run python -m routing_demo.harness.calibrate --set live50         # legacy: the stage T (0.45) from the 50 demo requests -> config.json

All modes need the Decider server (local, no Bedrock calls). The held-out set can never be used to choose T:
--set heldout is refused, and --evaluate only reads the threshold file written from dev.
"""
from __future__ import annotations

import argparse
import json

import httpx

from routing_demo import paths
from routing_demo.core import evalsets
from routing_demo.core.router import classify

ROOT = paths.DEMO_ROOT
CFG = paths.CONFIG_PATH
TARGET = 0.95
MARGIN = 0.10  # live50 only: T must sit this far above the most confident ambiguous request (2 examples is not evidence)


def run_router(rows: list[dict]) -> list[dict]:
    with httpx.Client(timeout=60) as http:
        classify("warm-up request", http)  # first call is slower than the warm median
        decs = []
        for i, r in enumerate(rows, 1):
            d = classify(r["prompt"], http)
            decs.append({"id": r["id"], "true": r["slice"], "pred": d.slice, "conf": d.confidence,
                         "probs": d.probs, "latency_ms": round(d.latency_ms, 1)})
            print(f"[{i}/{len(rows)}] {r['id']!s:>12} true={r['slice']:<12} pred={d.slice:<10} conf={d.confidence:.3f} {d.latency_ms:.0f}ms", flush=True)
    return decs


def summarize(decs: list[dict]) -> None:
    lat = sorted(d["latency_ms"] for d in decs)
    print(f"\nrouter latency: median {lat[len(lat)//2]:.0f} ms, p95 {lat[int(0.95*(len(lat)-1))]:.0f} ms")
    labelled = [d for d in decs if d["true"] not in evalsets.FALLBACK_SLICES]
    print(f"raw router accuracy (no threshold): {sum(d['pred']==d['true'] for d in labelled)}/{len(labelled)}")


def table(decs: list[dict], legacy: bool, max_leak: float) -> float | None:
    """Print the T table and return the chosen T.

    legacy (live50): accuracy over accepted labelled requests, zero fallback-class requests accepted, MARGIN rule.
    dev: accepted fallback-class requests count as WRONG in the accuracy, and their accepted share must be <= max_leak.
    """
    fb_all = [d for d in decs if d["true"] in evalsets.FALLBACK_SLICES]
    amb_max = max((d["conf"] for d in fb_all), default=0.0)
    print("\n   T   routed  acc_routed  fallback_leaked")
    best = None
    for t in [round(x * 0.05, 2) for x in range(0, 20)]:
        acc = [d for d in decs if d["conf"] >= t]
        ok = [d for d in acc if d["true"] not in evalsets.FALLBACK_SLICES]
        leaked = len(acc) - len(ok)
        if legacy:
            a = sum(d["pred"] == d["true"] for d in ok) / len(ok) if ok else 0.0
            good = ok and a >= TARGET and leaked == 0 and t >= amb_max + MARGIN
        else:
            a = sum(d["pred"] == d["true"] for d in ok) / len(acc) if acc else 0.0
            good = ok and a >= TARGET and (leaked / len(fb_all) if fb_all else 0.0) <= max_leak
        print(f"{t:4.2f}  {len(acc):>4}/{len(decs)}   {a:6.1%}      {leaked}")
        if best is None and good:
            best = t
    return best


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["dev", "live50", "heldout"], default="dev")
    ap.add_argument("--evaluate", choices=["heldout"], help="apply the frozen dev threshold to this set")
    ap.add_argument("--max-leak", type=float, default=0.05, help="dev: max share of out-of-scope/ambiguous accepted")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.evaluate:
        thr = json.loads(evalsets.THRESHOLD_FILE.read_text())  # fails loudly if dev calibration has not run
        rows = evalsets.load(a.evaluate)
        decs = run_router(rows)
        evalsets.ROUTER_OUT[a.evaluate].write_text(json.dumps(decs, indent=1))
        summarize(decs)
        t = thr["threshold"]
        acc = [d for d in decs if d["conf"] >= t]
        ok = [d for d in acc if d["true"] not in evalsets.FALLBACK_SLICES]
        fb = [d for d in decs if d["true"] in evalsets.FALLBACK_SLICES]
        print(f"\nFROZEN T = {t} (from {thr['set']}, {thr['n']} items, {thr['chosen_at']}); held-out: routed {len(acc)}/{len(decs)}, "
              f"accepted correct {sum(d['pred']==d['true'] for d in ok)}/{len(acc)}, fallback-class leaked "
              f"{len(acc)-len(ok)}/{len(fb)}. Nothing was written to config or the threshold file.")
        return

    rows = evalsets.load(a.set)
    if a.set == "heldout" or evalsets.is_test_split(rows):
        raise SystemExit("refused: the threshold may only be chosen on dev (TRAIN splits) or the live50 demo set, "
                         "never on held-out/test data. Use --evaluate heldout to apply a frozen T.")
    decs = run_router(rows)
    evalsets.ROUTER_OUT[a.set].write_text(json.dumps(decs, indent=1))
    summarize(decs)
    best = table(decs, legacy=(a.set == "live50"), max_leak=a.max_leak)
    print(f"\nchosen T = {best}")
    if best is None or a.dry_run:
        return
    if a.set == "live50":
        cfg = json.loads(CFG.read_text())
        cfg["policy"]["confidence_threshold"] = best
        cfg["policy"]["_threshold_note"] = f"Set by calibrate.py on {len(decs)} labelled requests (target {TARGET:.0%})."
        CFG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
        print("written to config.json (stage demo threshold)")
    else:
        import time
        evalsets.THRESHOLD_FILE.write_text(json.dumps({
            "threshold": best, "set": a.set, "n": len(decs), "target": TARGET, "max_leak": a.max_leak,
            "chosen_at": time.strftime("%Y-%m-%d %H:%M"),
        }, indent=2) + "\n")
        print(f"written to {evalsets.THRESHOLD_FILE.name} (held-out pipeline; config.json untouched)")


if __name__ == "__main__":
    main()
