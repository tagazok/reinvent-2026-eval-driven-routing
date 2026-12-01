"""Feedback loops for the cascade and router v3 (Luca, 30 Nov 2026: "A and B", cascade and v3).

A. Offline loop, closed on the eval set ($0 here):
     uv run python -m routing_demo.harness.live_loop retune --router v3|cascade [--extra items.jsonl]
   Re-derives the v3 per-category λ policy, or the cascade's τ1/τ2, from the eval set (dev150, plus any extra labelled
   items), and writes a new frozen version under data/live/loop/<router>.v<N>.frozen.json with its parent hash and the
   eval-set hash. With the eval set = dev150 the result must equal the frozen router (checked). Held-out never enters.

B. Online loop, during a held-out run (PAID):
     uv run python -m routing_demo.harness.live_loop run --router cascade_online|v3_online --confirm-paid --run-cap 150
   Every final answer is judged by Opus 5.5 and GPT-5.6 Sol (no gold). When they agree, the verdict is a learning
   signal; when they disagree there is no signal (the protocol would escalate to Astra / Fable or a human: logged).
     * cascade_online: per dataset, τ1 (τ2) moves by 0.05 when the agreed pass rate of answers released at Luna (Sonnet)
       over the last WINDOW signals leaves [target - 2 pp, target + 2 pp]; target = dev always-Sonnet (always-Opus).
     * v3_online: starts from the frozen v3 L50 policy; a category moves one tier up (Luna -> Sonnet -> Opus, never down)
       when its agreed pass rate over the last WINDOW signals falls more than DRIFT_PP below the dev pass rate of the
       model it uses.
   Policy changes happen between batches of `--workers` items, in held-out order, and are logged with the reason.
   Gold scores are recorded for the report only; the loop never reads them. Judge cost is part of the run's cost.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from routing_demo.harness import live_run as L
from routing_demo.routers import live_cascade as lc
from routing_demo.routers import live_routers as lr
from routing_demo.routers import router_replay as rr

LOOP = rr.DATA / "live" / "loop"
ONLINE = ("cascade_online", "v3_online")
TIERS = ("luna", "sonnet", "opus")
WINDOW, MIN_SIGNALS, STEP, BAND, DRIFT_PP = 30, 10, 0.05, 0.02, 0.10
TAU_MIN, TAU_MAX = 0.50, 0.95
JUDGE_PROMPT = (
    "You are grading an AI assistant's answer. You did not write it, and you have no reference answer.\n"
    "Decide whether the ANSWER correctly and completely responds to the REQUEST, following every instruction and the "
    "required final-answer format.\n\nREQUEST:\n<<<\n{prompt}\n>>>\n\nANSWER:\n<<<\n{answer}\n>>>\n\n"
    "Reply with exactly one line and nothing else:\nVERDICT: PASS or FAIL")
JUDGE_MAX_TOKENS = 600


def sha_obj(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ----------------------------------------------------------------------------- judges (paid)
def judge_models() -> dict:
    from routing_demo.core import models
    j = models.CONFIG["judge"]
    opus = next(m for m in models.CONFIG["generic_matrix"]["models"] if "opus" in m["id"]) \
        if isinstance(models.CONFIG.get("generic_matrix", {}).get("models"), list) else None
    return {
        "sol": {"id": j["id"], "in": float(j["in"]), "out": float(j["out"])},
        "opus": {"id": opus["id"] if opus else "us.anthropic.claude-opus-5-5",
                 "in": float(opus["in"]) if opus else 4.4, "out": float(opus["out"]) if opus else 22.0},
    }


_V = re.compile(r"VERDICT\s*:\s*(PASS|FAIL)", re.I)


def judge(name: str, prompt: str, answer: str, cl) -> dict:
    from routing_demo.core import models
    m = judge_models()[name]
    models.check_budget(0.05, f"{name} judge call")
    body = JUDGE_PROMPT.format(prompt=prompt[:lc.CLIP_PROMPT], answer=answer[:lc.CLIP_ANSWER])
    t0 = time.perf_counter()
    r = cl.converse(modelId=m["id"], messages=[{"role": "user", "content": [{"text": body}]}],
                    inferenceConfig={"maxTokens": JUDGE_MAX_TOKENS})
    lat = (time.perf_counter() - t0) * 1000
    out = "".join(x.get("text", "") for x in r["output"]["message"]["content"] if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = (tin * m["in"] + tout * m["out"]) / 1e6
    models.record_spend(m["id"], usd, os.environ.get("DEMO_STEP", f"live.judge.{name}"), tin, tout)
    v = _V.search(out)
    return {"model": m["id"], "verdict": v.group(1).upper() if v else None, "raw": out[:200], "cost_usd": usd,
            "latency_ms": round(lat, 1), "in": tin, "out": tout}


def two_judges(prompt: str, answer: str, cl) -> dict:
    o, s = judge("opus", prompt, answer, cl), judge("sol", prompt, answer, cl)
    agree = o["verdict"] is not None and o["verdict"] == s["verdict"]
    return {"opus": o, "sol": s, "agree": agree, "signal": (o["verdict"] == "PASS") if agree else None,
            "escalate_to": None if agree else "Astra / Fable or a human (not automated here)",
            "cost_usd": o["cost_usd"] + s["cost_usd"]}


# ----------------------------------------------------------------------------- dev evidence (the eval set)
def dev_decisions(ds: str) -> dict:
    rnd = rr.criteria_round(ds)
    return rr.load_json(rr.DATA / f"router_decisions.v2.r{rnd}.dev150_{ds}.json")


def category_evidence(ds: str, extra: list[dict] | None = None) -> dict:
    """Per category: n, pass rate and mean cost per tier, from the dev150 answers (+ extra labelled items)."""
    ans = lr._dev_answers(ds)
    dec = dev_decisions(ds)
    ids = sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"]) & set(dec))
    rows = [{"cat": dec[i]["pred"], **{f"p_{a}": int(bool(ans[a][i]["pass"])) for a in TIERS},
             **{f"c_{a}": float(ans[a][i]["cost_usd"]) for a in TIERS}} for i in ids]
    rows += [r for r in (extra or []) if r.get("dataset") == ds]
    ev = defaultdict(lambda: {"n": 0, **{f"p_{a}": 0.0 for a in TIERS}, **{f"c_{a}": 0.0 for a in TIERS}})
    for r in rows:
        e = ev[r["cat"]]
        e["n"] += 1
        for a in TIERS:
            e[f"p_{a}"] += r[f"p_{a}"]
            e[f"c_{a}"] += r[f"c_{a}"]
    out = {}
    for cat, e in ev.items():
        n = e["n"]
        out[cat] = {"n": n, "pass": {a: e[f"p_{a}"] / n for a in TIERS}, "usd": {a: e[f"c_{a}"] / n for a in TIERS}}
    return out


def lambda_policy(ev: dict, lam: float | None) -> dict:
    """The frozen v3 rule: per category, argmax over tiers of Δq − 1000·Δc/λ vs Luna (Δq in points); ties → cheaper."""
    pol = {}
    for cat, e in ev.items():
        best, score = "luna", 0.0
        for a in ("sonnet", "opus"):
            dq = 100 * (e["pass"][a] - e["pass"]["luna"])
            dc = e["usd"][a] - e["usd"]["luna"]
            sc = dq - (1000 * dc / lam if lam else 0.0)
            if sc > score + 1e-12:
                best, score = a, sc
        pol[cat] = best
    return pol


# ----------------------------------------------------------------------------- A: offline retune ($0)
def _versions(router: str) -> list[Path]:
    return sorted(LOOP.glob(f"{router}.v*.frozen.json"), key=lambda p: int(p.stem.split(".v")[1].split(".")[0]))


def cmd_retune(args) -> int:
    extra = L.read_jsonl(Path(args.extra)) if args.extra else []
    LOOP.mkdir(parents=True, exist_ok=True)
    prev = _versions(args.router)
    parent = json.loads(prev[-1].read_text()) if prev else None
    evalset = {"dev150": "data/<ds>/dev150_<ds>/{luna,sonnet,opus}.json", "extra_items": len(extra),
               "extra_sha256": hashlib.sha256(Path(args.extra).read_bytes()).hexdigest() if args.extra else None}
    if args.router == "v3":
        point = args.point
        policies, unchanged = {}, True
        for ds, _ in rr.DATASETS:
            frozen = rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v3.json")["router"]
            lam = frozen["lambda_usd_per_1000_answers_per_point"][point]
            ev = category_evidence(ds, extra)
            pol = lambda_policy(ev, lam)
            small = [c for c, e in ev.items() if e["n"] < 5]
            for c in small:  # the frozen rule: categories with < 5 dev items use the dataset-level choice
                pol[c] = frozen["routers"]["gold"][point]["dataset_level_choice"]
            policies[ds] = pol
            if not extra and pol != frozen["routers"]["gold"][point]["policy"]:
                unchanged = False
        body = {"router": "v3", "point": point, "rule": "argmax Δq − 1000·Δc/λ per category, vs Luna; < 5 items → "
                "dataset-level choice", "policy": policies, "evalset": evalset}
        if not extra and not unchanged:
            print("note: retune on dev150 alone differs from the frozen v3 policy for some categories "
                  "(see diff below); the frozen file stays the reference", flush=True)
    else:
        fz0 = lc.load_frozen()
        sim = lc.simulate(lc.load_dev_checks(lc.dev_checks_path(fz0["check_model"].get("name", lc.DEFAULT_CHECKER))))
        choice = lc.pick(sim)
        body = {"router": "cascade", "tau1": choice["tau1"], "tau2": choice["tau2"], "dev": choice, "evalset": evalset}
    body["parent_sha256"] = parent["router_config_sha256"] if parent else None
    body["trigger"] = args.trigger
    out = {**body, "version": len(prev) + 1, "router_config_sha256": sha_obj(body)}
    if parent and parent["router_config_sha256"] and sha_obj({k: v for k, v in parent.items()
                                                                if k not in ("version", "router_config_sha256", "parent_sha256", "trigger")}) \
            == sha_obj({k: v for k, v in body.items() if k not in ("parent_sha256", "trigger")}):
        print(f"{args.router}: no change from v{parent['version']}; nothing written", flush=True)
        return 0
    p = LOOP / f"{args.router}.v{out['version']}.frozen.json"
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {p.name} · sha {out['router_config_sha256'][:12]} · parent "
          f"{(body['parent_sha256'] or '—')[:12]}", flush=True)
    if args.router == "v3" and parent:
        for ds, pol in out["policy"].items():
            old = parent["policy"].get(ds, {})
            moved = {c: f"{old.get(c)} → {m}" for c, m in pol.items() if old.get(c) != m}
            if moved:
                print(f"  {ds}: {moved}", flush=True)
    return 0


# ----------------------------------------------------------------------------- B: online loop (paid)
class OnlinePolicy:
    """Policy state that the judged signals move between batches. Thread-safe reads; updates happen between batches."""

    def __init__(self, router: str):
        self.router = router
        self.events: list[dict] = []
        self.win = defaultdict(lambda: deque(maxlen=WINDOW))
        self.since = defaultdict(int)
        if router == "cascade_online":
            fz = lc.load_frozen()
            self.base_sha = fz["router_config_sha256"]
            self.check_model = fz["check_model"]
            self.tau = {ds: {"luna": fz["tau1"], "sonnet": fz["tau2"]} for ds, _ in rr.DATASETS}
            self.target = {}
            for ds, _ in rr.DATASETS:
                ans = lr._dev_answers(ds)
                ids = sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"]))
                self.target[ds] = {"luna": sum(ans["sonnet"][i]["pass"] for i in ids) / len(ids),
                                   "sonnet": sum(ans["opus"][i]["pass"] for i in ids) / len(ids)}
        else:
            self.base_sha = {}
            self.policy, self.devpass = {}, {}
            for ds, _ in rr.DATASETS:
                f = rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v3.json")
                self.base_sha[ds] = f["router_config_sha256"]
                self.policy[ds] = dict(f["router"]["routers"]["gold"]["L50"]["policy"])
                self.devpass[ds] = {c: e["pass"] for c, e in category_evidence(ds).items()}
            self.dec = {ds: rr.decisions(ds, rr.criteria_round(ds)) for ds, _ in rr.DATASETS}

    def v3_arm(self, ds: str, item: str) -> tuple[str, str]:
        cat = self.dec[ds][item]["pred"]
        return cat, self.policy[ds].get(cat, "opus")

    def observe(self, rec: dict) -> None:
        sig = rec["judges"]["signal"]
        if sig is None:
            return
        ds = rec["dataset"]
        if self.router == "cascade_online":
            key = (ds, rec["final_arm"])
            if rec["final_arm"] in ("luna", "sonnet"):
                self.win[key].append(int(sig))
                self.since[key] += 1
        else:
            key = (ds, rec["decision"]["category"])
            self.win[key].append(int(sig))
            self.since[key] += 1

    def update(self, t: str) -> None:
        for key, w in list(self.win.items()):
            if self.since[key] < MIN_SIGNALS:
                continue
            ds, k = key
            rate = sum(w) / len(w)
            if self.router == "cascade_online":
                tgt, old = self.target[ds][k], self.tau[ds][k]
                new = old
                if rate < tgt - BAND:
                    new = min(TAU_MAX, round(old + STEP, 2))
                elif rate > tgt + BAND:
                    new = max(TAU_MIN, round(old - STEP, 2))
                if new != old:
                    self.tau[ds][k] = new
                    self.events.append({"t": t, "dataset": ds, "param": "tau1" if k == "luna" else "tau2",
                                        "from": old, "to": new, "window_pass": rate, "target": tgt, "n": len(w)})
                    self.since[key] = 0
            else:
                arm = self.policy[ds].get(k, "opus")
                dev = self.devpass[ds].get(k, {}).get(arm)
                if dev is not None and arm != "opus" and rate < dev - DRIFT_PP:
                    up = TIERS[TIERS.index(arm) + 1]
                    self.policy[ds][k] = up
                    self.events.append({"t": t, "dataset": ds, "category": k, "from": arm, "to": up,
                                        "window_pass": rate, "dev_pass": dev, "n": len(w)})
                    self.win[key].clear()
                    self.since[key] = 0

    def snapshot(self) -> dict:
        return {"tau": self.tau} if self.router == "cascade_online" else {"policy": self.policy}


def run_online_item(pol: OnlinePolicy, ds: str, row: dict, cells: dict, cl) -> dict:
    if pol.router == "cascade_online":
        taus = dict(pol.tau[ds])
        frozen = {"tau1": taus["luna"], "tau2": taus["sonnet"], "router_config_sha256": pol.base_sha,
                  "check_model": pol.check_model}
        rec = L.run_cascade_item(ds, row, cells, frozen, cl)
        rec["router"] = "cascade_online"
        rec["decision"] = {**rec["decision"], "tau_at_decision": taus}
    else:
        cat, arm = pol.v3_arm(ds, row["id"])
        rec = L.run_static_item("v3_L50", ds, row, arm, cells, pol.base_sha[ds], cl)
        rec["router"] = "v3_online"
        rec["decision"] = {**rec["decision"], "category": cat, "policy_at_decision": arm}
    j = two_judges(row["prompt"], rec["text"], cl)
    rec["judges"] = j
    rec["judge_usd"] = j["cost_usd"]
    rec["total_usd"] = rec["total_usd"] + j["cost_usd"]
    return rec


def cmd_run(args) -> int:
    if not args.confirm_paid:
        raise SystemExit("refused: the online loop calls Bedrock (answers + two judges per item); add --confirm-paid")
    if args.router not in ONLINE:
        raise SystemExit(f"router must be one of {ONLINE}")
    datasets = args.datasets.split(",") if args.datasets else [d for d, _ in rr.DATASETS]
    if all(not (set(rr.heldout_ids(ds)) - {r["id"] for r in L.read_jsonl(L.rec_path(args.run, args.router, ds))})
           for ds in datasets):
        print(f"run {args.run} · router {args.router}: complete, nothing to run ($0)", flush=True)
        return 0
    L.preflight(datasets)
    print(f"AWS credentials OK ({L.credentials_ok()})", flush=True)
    from routing_demo.core import models
    L.write_manifest(args.run, args.run_cap)
    os.environ["DEMO_STEP"] = f"live.{args.run}.{args.router}"
    cl = models.client()
    pol = OnlinePolicy(args.router)
    evp = L.run_dir(args.run) / args.router / "policy_events.jsonl"
    for e in L.read_jsonl(evp):  # resume: replay the policy changes already made
        if args.router == "cascade_online":
            pol.tau[e["dataset"]]["luna" if e["param"] == "tau1" else "sonnet"] = e["to"]
        else:
            pol.policy[e["dataset"]][e["category"]] = e["to"]
    for ds in datasets:  # resume: refill the windows from the records in order
        for r in L.read_jsonl(L.rec_path(args.run, args.router, ds)):
            pol.observe(r)
    spent = [L.run_spent(args.run)]
    lock = threading.Lock()
    stopped = None
    print(f"run {args.run} · {args.router} · spent ${spent[0]:.2f} of ${args.run_cap:.2f}", flush=True)
    for ds in datasets:
        rows = L.heldout_rows(ds)
        cells = L.cells_for(ds)
        path = L.rec_path(args.run, args.router, ds)
        done = {r["id"] for r in L.read_jsonl(path)}
        todo = [r for r in rows if r["id"] not in done]
        print(f"  {ds}: {len(done)} recorded, {len(todo)} to run", flush=True)
        for k in range(0, len(todo), args.workers):
            batch = todo[k:k + args.workers]
            worst = sum(L.worst_answer_usd(cells["opus"], r["prompt"]) * (3 if args.router == "cascade_online" else 1)
                        + 0.06 for r in batch)
            if spent[0] + worst > args.run_cap:
                stopped = f"cap: ${spent[0]:.2f} spent + ${worst:.2f} next batch would pass ${args.run_cap:.2f}"
                break

            def job(r):
                try:
                    rec = run_online_item(pol, ds, r, cells, cl)
                except SystemExit as e:
                    return ("stop", str(e))
                except Exception as e:  # noqa: BLE001
                    lc.append_jsonl(L.run_dir(args.run) / "errors.jsonl", {"router": args.router, "dataset": ds,
                                    "id": r["id"], "error": f"{type(e).__name__}: {str(e)[:400]}"})
                    return None
                rec["run_id"] = args.run
                rec["t_recorded"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                rec["policy_snapshot"] = pol.snapshot()[("tau" if args.router == "cascade_online" else "policy")][ds]
                with lock:
                    lc.append_jsonl(path, rec)
                    spent[0] += rec["total_usd"]
                return rec

            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                res = list(pool.map(job, batch))
            for r in res:
                if isinstance(r, tuple):
                    stopped = r[1]
                elif r:
                    pol.observe(r)
            n0 = len(pol.events)
            pol.update(time.strftime("%Y-%m-%dT%H:%M:%S%z"))
            for e in pol.events[n0:]:
                lc.append_jsonl(evp, e)
                print(f"    policy: {e}", flush=True)
            if stopped:
                break
        if stopped:
            break
    print(f"run spend now ${L.run_spent(args.run):.2f} of ${args.run_cap:.2f}", flush=True)
    if stopped:
        print(f"STOPPED: {stopped}. Ask Luca, then rerun to resume.", flush=True)
        return L.EXIT_CAP
    return 0


def cmd_report(args) -> int:
    """$0: gold vs two-judge accuracy for the online routers, and every policy change."""
    for router in ONLINE:
        recs = [r for ds, _ in rr.DATASETS for r in L.read_jsonl(L.rec_path(args.run, router, ds))]
        if not recs:
            continue
        gold = [r["pass"] for r in recs if r["pass"] is not None]
        agreed = [r["judges"]["signal"] for r in recs if r["judges"]["agree"]]
        print(f"{router}: n {len(recs)} · gold pass {100 * sum(gold) / max(1, len(gold)):.1f}% · judges agree "
              f"{100 * len(agreed) / len(recs):.1f}% · agreed pass {100 * sum(agreed) / max(1, len(agreed)):.1f}% · "
              f"answers ${sum(r['total_usd'] - r['judge_usd'] for r in recs):.2f} + judges ${sum(r['judge_usd'] for r in recs):.2f}")
        for e in L.read_jsonl(L.run_dir(args.run) / router / "policy_events.jsonl"):
            print(f"   {e}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("retune")
    r.add_argument("--router", choices=("v3", "cascade"), required=True)
    r.add_argument("--point", default="L50", choices=("L50", "L60", "L70", "L80"))
    r.add_argument("--extra", default="", help="JSONL of extra labelled eval items (dataset, cat, p_*/c_* per tier)")
    r.add_argument("--trigger", default="manual", help="why this retune ran: new eval items, new model or price, drift")
    o = sub.add_parser("run")
    o.add_argument("--router", required=True)
    o.add_argument("--datasets", default="")
    o.add_argument("--run", default=L.DEFAULT_RUN)
    o.add_argument("--run-cap", type=float, required=True)
    o.add_argument("--workers", type=int, default=6)
    o.add_argument("--confirm-paid", action="store_true")
    p = sub.add_parser("report")
    p.add_argument("--run", default=L.DEFAULT_RUN)
    a = ap.parse_args(argv)
    return {"retune": cmd_retune, "run": cmd_run, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
