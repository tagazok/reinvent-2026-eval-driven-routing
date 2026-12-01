"""Opus 5.5 as SECOND judge on the cached generic-matrix DEV answers, next to the cached Sol verdicts
(Luca 2026-11-01 00:53 + 01:02 Rome: "Fai la prova da 10 chiamate, poi giudica tutte le 9.360 risposte con Opus con
stop automatico al tetto"). Same judge prompt as Sol (models.judge). DEV ONLY; no new answers.

    uv run python -m routing_demo.harness.opus_judge smoke --confirm-paid      # 10 calls, stratified over cells and slices
    uv run python -m routing_demo.harness.opus_judge run --confirm-paid        # all 9,360; resumable; hard stop below the ledger cap
    uv run python -m routing_demo.harness.opus_judge analyse                   # $0
    uv run python -m routing_demo.harness.opus_judge run --addendum --confirm-paid   # addendum cells only (e.g. Haiku 5.5, Luca
                                                                 # 2026-11-29); hard stop below the addendum cap
"""
from __future__ import annotations

import argparse
import json
import os
import random
import signal
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from routing_demo.harness import generic_matrix as gm
from routing_demo.core import models

OPUS_JUDGE = {"id": gm.CONFIG["models"]["large"]["id"], "in": gm.CONFIG["models"]["large"]["in"],
              "out": gm.CONFIG["models"]["large"]["out"], "max_tokens": 1200, "family": "Anthropic"}
DIR = gm.DIR / "opus_judge"
LOCK = threading.Lock()
WORST_CALL = (3000 * OPUS_JUDGE["in"] + OPUS_JUDGE["max_tokens"] * OPUS_JUDGE["out"]) / 1e6   # generous input bound
BUFFER = 1.0


def path(m, lv):
    return DIR / f"{m['key']}.{lv}.json"


def load(m, lv) -> dict:
    p = path(m, lv)
    return json.loads(p.read_text()) if p.exists() else {}


def todo_all(cell_list: list | None = None) -> list:
    rows = {r["id"]: r for r in gm.dev_rows()}
    out = []
    for m, lv in (cell_list or gm.cells()):
        d = gm.load_cell(m, lv) or {}   # an addendum cell may not be run yet
        have = load(m, lv)
        out += [(m, lv, rid, rows[rid], d[rid]["text"]) for rid in sorted(d) if rid not in have]
    return out


def one(m, lv, rid, r, text):
    os.environ["DEMO_STEP"] = os.environ.get("DEMO_STEP_OPUS", "generic.opus_judge.dev")
    t0 = time.perf_counter()
    v = models.judge(r["prompt"], text, r["slice"], r.get("expected"), r.get("rubric"), model=OPUS_JUDGE)
    v["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return m, lv, rid, v


def _sigterm(*_):
    raise SystemExit("SIGTERM")


def run(items: list, workers: int = 6, addendum: bool = False) -> dict:
    """Bounded submission: a new call starts only if ledger + (in-flight + 1) x worst-case call + buffer <= cap.
    Verdicts are written to disk every 20 results and on any exit. addendum: the cap is the addendum's own hard cap
    on new spend (generic_matrix ADD_STATE), expressed as a ledger ceiling, with a $0.05 buffer."""
    signal.signal(signal.SIGTERM, _sigterm)
    DIR.mkdir(exist_ok=True)
    store: dict = {}
    for m, lv in gm.cells() + (gm.addendum_cells() if addendum else []):
        store[(m["key"], lv)] = load(m, lv)
    buffer = BUFFER
    cap = models.budget_usd()
    if addendum:
        st = gm.add_state()
        cap, buffer = min(cap, st["ledger_start_usd"] + st["cap_usd"]), 0.05
    start = models.spent_usd()
    done = errors = 0
    stopped = None
    it = iter(items)
    inflight = set()

    def flush():
        with LOCK:
            for (k, lv), d in store.items():
                if d:
                    (DIR / f"{k}.{lv}.json").write_text(json.dumps(d, indent=1))

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while True:
                while len(inflight) < workers and stopped is None:
                    if models.spent_usd() + (len(inflight) + 1) * WORST_CALL + buffer > cap:
                        stopped = f"cap stop: ledger ${models.spent_usd():.2f} + in-flight worst case would pass ${cap:.2f}"
                        break
                    nxt = next(it, None)
                    if nxt is None:
                        break
                    inflight.add(pool.submit(one, *nxt))
                if not inflight:
                    break
                fin, _ = wait(inflight, timeout=300, return_when=FIRST_COMPLETED)
                if not fin:   # 2026-11-01 01:58: a run hung >20 min with no completion; stop cleanly, resume later
                    stopped = "stall: no call completed in 300 s"
                    flush()
                    os._exit(3)
                for f in fin:
                    inflight.discard(f)
                    try:
                        m, lv, rid, v = f.result()
                        with LOCK:
                            store[(m["key"], lv)][rid] = v
                        done += 1
                    except SystemExit:
                        raise
                    except Exception as ex:   # noqa: BLE001 -- item stays missing; re-run resumes it
                        errors += 1
                        print(f"error: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
                        if errors > 25:
                            stopped = "stopped: >25 errors"
                    if done % 20 == 0:
                        flush()
                    if done % 500 == 0:
                        print(f"  {done} judged, run spend ${models.spent_usd() - start:.2f}, ledger ${models.spent_usd():.2f}",
                              flush=True)
    finally:
        flush()
    res = {"judged": done, "errors": errors, "run_spend": models.spent_usd() - start, "ledger": models.spent_usd(),
           "stopped": stopped}
    print(json.dumps(res), flush=True)
    return res


def smoke() -> None:
    items = todo_all()
    rnd = random.Random("20261101:opus-judge-smoke")
    by = {}
    for x in items:
        by.setdefault((x[0]["family"], x[3]["slice"]), []).append(x)
    keys = sorted(by)
    rnd.shuffle(keys)
    pick = [rnd.choice(by[k]) for k in keys[:10]]
    while len(pick) < 10:
        pick.append(rnd.choice(items))
    before = models.spent_usd()
    run(pick, workers=5)
    rows = []
    for m, lv, rid, r, _ in pick:
        v = load(m, lv).get(rid)
        if v:
            vis = v["judge_visible_chars"] / 4
            rows.append({"cell": gm.cell_name(m, lv), "slice": r["slice"], "in": v["judge_input_tokens"],
                         "out": v["judge_output_tokens"], "visible_tok_est": round(vis),
                         "thinking_tok_est": round(max(0, v["judge_output_tokens"] - vis)),
                         "reasoning_block": v["judge_reasoning_block"], "stop": v["judge_stop"],
                         "usd": v["judge_cost_usd"], "latency_ms": v["latency_ms"],
                         "parse_ok": not v["reason"].startswith("UNPARSEABLE"),
                         "sol_pass": bool(gm.load_cell(m, lv)[rid]["pass"]), "opus_pass": v["pass"]})
    spent = models.spent_usd() - before
    n = len(gm.dev_rows()) * len(gm.cells())
    per = spent / max(1, len(rows))
    res = {"rows": rows, "spent": spent, "per_call": per, "projected_full": per * n, "ledger": models.spent_usd()}
    (gm.DIR / "opus_judge.smoke.json").write_text(json.dumps(res, indent=1) + "\n")
    for x in rows:
        print(x)
    print(f"smoke ${spent:.4f} ({per:.5f}/call) -> projected {n} calls ${per * n:.2f}; ledger ${models.spent_usd():.2f}")


# ------------------------------------------------------------------ analysis ($0)
def kappa(pairs: list) -> dict:
    n = len(pairs)
    if not n:
        return {"n": 0}
    a = sum(x == y for x, y in pairs) / n
    p1 = sum(x for x, _ in pairs) / n
    p2 = sum(y for _, y in pairs) / n
    pe = p1 * p2 + (1 - p1) * (1 - p2)
    k = (a - pe) / (1 - pe) if pe < 1 else 1.0
    return {"n": n, "agree": a, "kappa": k, "sol_pass": p1, "opus_pass": p2,
            "sol_only_pass": sum(x and not y for x, y in pairs), "opus_only_pass": sum(y and not x for x, y in pairs)}


def pairs_all() -> list:
    out = []
    for m, lv in gm.cells():
        d = gm.load_cell(m, lv)
        o = load(m, lv)
        for rid, v in o.items():
            if v["reason"].startswith("UNPARSEABLE"):
                continue
            e = d[rid]
            out.append({"cell": gm.cell_name(m, lv), "model": m["key"], "family": m["family"], "rid": rid,
                        "type": e["slice"], "pred": e["pred"], "sol": bool(e["pass"]), "opus": bool(v["pass"]),
                        "deepseek": e.get("cross_pass"), "sol_reason": e.get("reason"), "opus_reason": v["reason"],
                        "answer": e["text"]})
    return out


def analyse() -> dict:
    P = pairs_all()
    unparse = sum(1 for m, lv in gm.cells() for v in load(m, lv).values() if v["reason"].startswith("UNPARSEABLE"))
    grp = lambda key: {k: kappa([(p["sol"], p["opus"]) for p in P if p[key] == k]) for k in sorted({p[key] for p in P})}
    fam = {}
    for p in P:
        f = "Anthropic (Opus judges own family)" if p["family"] == "Anthropic" else (
            "OpenAI (Sol judges own family)" if p["family"] == gm.OPENAI else "Amazon (neither)")
        fam.setdefault(f, []).append((p["sol"], p["opus"]))
    quality = {}
    for c in sorted({p["cell"] for p in P}):
        xs = [p for p in P if p["cell"] == c]
        n = len(xs)
        quality[c] = {"n": n, "sol": sum(p["sol"] for p in xs) / n, "opus": sum(p["opus"] for p in xs) / n,
                      "both": sum(p["sol"] and p["opus"] for p in xs) / n,
                      "either": sum(p["sol"] or p["opus"] for p in xs) / n,
                      "final": sum(gm.final_verdict({"pass": p["sol"], **({"cross_pass": p["deepseek"]} if p["deepseek"] is not None else {})},
                                                    p["family"]) for p in xs) / n}
    # the frozen recommended config (fixed picks, routed by the Decider's predicted type) vs always-Opus, per verdict
    fz = json.loads((gm.DIR / "frontier.frozen.json").read_text())
    pick = {t: v[0].split("+")[0] for t, v in fz["recommended"]["pick"].items()}
    by = {(p["cell"], p["rid"]): p for p in P}
    ids = sorted({p["rid"] for p in P})
    fixed = {}
    for vname, fn in (("sol", lambda p: p["sol"]), ("opus", lambda p: p["opus"]),
                      ("sol_and_opus", lambda p: p["sol"] and p["opus"]), ("sol_or_opus", lambda p: p["sol"] or p["opus"])):
        rt = [by.get((pick[by[("opus-5.5:medium", r)]["pred"]], r)) for r in ids if ("opus-5.5:medium", r) in by]
        op = [by[("opus-5.5:medium", r)] for r in ids if ("opus-5.5:medium", r) in by]
        if all(rt) and rt:
            fixed[vname] = {"n": len(rt), "per_type_0.92": sum(map(fn, rt)) / len(rt), "always_opus": sum(map(fn, op)) / len(op)}
            fixed[vname]["dq_pp"] = 100 * (fixed[vname]["per_type_0.92"] - fixed[vname]["always_opus"])
    rnd = random.Random("20261101:disagree")
    dis = [p for p in P if p["sol"] != p["opus"]]
    sample = []
    for f in ("Anthropic", gm.OPENAI, "Amazon"):
        for t in ("faq", "extraction", "reasoning", "out_of_scope"):
            g = [p for p in dis if p["family"] == f and p["type"] == t]
            if g:
                sample.append(rnd.choice(g))
    rnd.shuffle(sample)
    res = {"n_pairs": len(P), "unparseable_opus": unparse, "overall": kappa([(p["sol"], p["opus"]) for p in P]),
           "by_type": grp("type"), "by_cell": grp("cell"), "by_model": grp("model"),
           "by_family": {k: kappa(v) for k, v in fam.items()}, "quality_by_cell": quality, "frozen_pick_by_verdict": fixed,
           "disagreements": [{k: (p[k][:400] if isinstance(p[k], str) else p[k]) for k in
                              ("cell", "rid", "type", "sol", "opus", "sol_reason", "opus_reason", "answer")}
                             for p in sample[:12]]}
    (gm.DIR / "opus_judge.analysis.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["smoke", "run", "analyse"])
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--addendum", action="store_true", help="judge the addendum cells only (run)")
    a = ap.parse_args()
    if a.cmd in ("smoke", "run") and not a.confirm_paid:
        raise SystemExit("refused: PAID; needs --confirm-paid (Luca OK 2026-11-01 01:02)")
    if a.cmd == "smoke":
        smoke()
    elif a.cmd == "run" and a.addendum:
        os.environ["DEMO_STEP_OPUS"] = "generic.opus_judge.addendum.dev"
        run(todo_all(gm.addendum_cells()), a.workers, addendum=True)
    elif a.cmd == "run":
        run(todo_all(), a.workers)
    else:
        r = analyse()
        print(json.dumps({k: r[k] for k in ("n_pairs", "unparseable_opus", "overall", "by_type", "by_family")}, indent=1))


if __name__ == "__main__":
    main()
