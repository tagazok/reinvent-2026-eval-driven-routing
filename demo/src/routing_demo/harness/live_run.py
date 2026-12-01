"""Live held-out runs, one per router version, recorded so they replay offline at $0.

    uv run python -m routing_demo.harness.live_plan                                                  # $0: who answers what, cost estimate
    uv run python -m routing_demo.harness.live_run tune-cascade --confirm-paid --cap-usd 5           # PAID: dev checks, then freeze tau
    uv run python -m routing_demo.harness.live_run run --router static --confirm-paid --run-cap 150  # PAID: full held-out, nine datasets
    uv run python -m routing_demo.harness.live_run status                                            # $0: progress and spend of the run
    uv run python -m routing_demo.harness.live_run summary                                           # $0: summary.json / summary.md

Every answer (and every cascade check) is appended to data/live/<run_id>/<router>/<dataset>.jsonl the moment it
returns, with its text, tokens, cost, latency, score and the routing decision behind it. A run that stops (cap,
network, Ctrl-C) resumes where it stopped; an item that already has a record is never paid for again.

The run cap is the run's own total: every recorded answer and check in data/live/<run_id>/, plus the cascade dev
checks, plus the worst-case cost of the calls in flight. When the next item could cross it, the runner stops
scheduling, saves, and exits with code 3 so Luca can raise --run-cap. The repo ledger guard (models.check_budget,
config.json budget_usd) stays on as well.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from routing_demo import paths
from routing_demo.routers import live_cascade as lc
from routing_demo.routers import live_routers as lr
from routing_demo.routers import router_replay as rr

DEMO = paths.DEMO_ROOT
LIVE = rr.DATA / "live"
DEFAULT_RUN = "heldout-2026-11-30"
CHARS_PER_TOKEN_WORST = 3.0
EXIT_CAP = 3


# ----------------------------------------------------------------------------- paths and records
def run_dir(run_id: str) -> Path:
    return LIVE / run_id


def rec_path(run_id: str, router: str, ds: str) -> Path:
    return run_dir(run_id) / router / f"{ds}.jsonl"


def read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def run_spent(run_id: str) -> float:
    total = 0.0
    for p in run_dir(run_id).glob("*/*.jsonl"):
        total += sum(float(r.get("total_usd", r.get("cost_usd", 0.0))) for r in read_jsonl(p))
    for p in lc.DEV_CHECKS.parent.glob("dev_checks*.jsonl"):
        total += sum(float(e["cost_usd"]) for e in read_jsonl(p))
    return total


def git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=DEMO, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return None


# ----------------------------------------------------------------------------- datasets, cells, scoring
def heldout_rows(ds: str) -> list[dict]:
    from routing_demo.harness import ds_common as C
    from routing_demo.core import evalsets
    rows = evalsets.load("heldout_arc") if ds == "arc" else C.rows(C.sets(ds)[1])
    keep = set(rr.heldout_ids(ds))
    return sorted((r for r in rows if r["id"] in keep), key=lambda r: r["id"])


def cells_for(ds: str) -> dict:
    from routing_demo.harness import ds_common as C
    from routing_demo.harness import heldout_plan as hp
    cells = C.cells(ds if ds in C.DATASETS else None)
    cm = hp._cellmap()
    out = {}
    for arm, cell in (("luna", "gpt-6-luna:none"), ("sonnet", "sonnet-5.5:medium"), ("opus", "opus-5.5:medium")):
        m, lv = cm[cell]
        out[arm] = {"cell": cell, "m": m, "lv": lv, "shape": tuple(cells[cell]["request_shape"])}
    return out


def worst_answer_usd(c: dict, prompt: str) -> float:
    from routing_demo.harness import generic_matrix as gm
    tin = (len(gm.G["system_prompt"]) + len(prompt)) / CHARS_PER_TOKEN_WORST + 50
    return (tin * c["m"]["in"] + c["shape"][0]["maxTokens"] * c["m"]["out"]) / 1e6


def worst_check_usd(prompt: str, answer_tokens: int, m: dict | None = None) -> float:
    m = m or lc.active_model()
    tin = (len(lc.CHECK_PROMPT) + min(len(prompt), lc.CLIP_PROMPT)) / CHARS_PER_TOKEN_WORST + answer_tokens + 50
    return (tin * m["in"] + lc.CHECK_MAX_TOKENS * m["out"]) / 1e6


_BCB_PY = None


def score(row: dict, text: str) -> dict:
    global _BCB_PY
    if row["metric"] == "exact_match_letter":
        from routing_demo.core import scorers_v2
        return {"pass": bool(scorers_v2.score_letter(text, row["expected"]))}
    from routing_demo.core import scorers_ds as sc
    if row["metric"] == "bcb_unit_tests_pass@1" and os.environ.get("DEMO_BCB_DEFER") == "1":
        return {"pass": None}  # deferred: model code is only ever run in bwrap on Linux (live_run.py rescore)
    if row["metric"] == "bcb_unit_tests_pass@1" and _BCB_PY is None:
        _BCB_PY = sc.bcb_python()
    return sc.score_row(row, text, _BCB_PY if row["metric"] == "bcb_unit_tests_pass@1" else None)


def credentials_ok() -> str:
    """Free STS GetCallerIdentity, so a run without usable AWS credentials stops before any work. Returns the last four digits of the account."""
    import boto3

    from routing_demo.core import models
    prof = models.aws_profile()
    try:
        ident = boto3.Session(profile_name=prof).client("sts", region_name=models.aws_region()).get_caller_identity()
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"refused: AWS credentials ({prof or 'default chain'}) did not authenticate ({type(e).__name__}). "
                         "Log in (aws sso login --profile <name>) and set DEMO_AWS_PROFILE=<name>, or use AWS_PROFILE / access keys "
                         "with DEMO_AWS_PROFILE=default-chain.") from e
    want = os.environ.get("DEMO_AWS_ACCOUNT_ID")
    if want and ident["Account"] != want:
        raise SystemExit("refused: the signed-in AWS account is not the one set in DEMO_AWS_ACCOUNT_ID")
    return ident["Account"][-4:]


def preflight(datasets: list[str]) -> None:
    """Refuse to spend on answers this machine cannot score."""
    from routing_demo.core import scorers_ds as sc
    if "bcb" in datasets and os.environ.get("DEMO_BCB_DEFER") != "1":
        sc.bcb_python()
    if "ifeval" in datasets:
        sc._ifeval()
    if "drop" in datasets:
        sc._drop()


# ----------------------------------------------------------------------------- one item
def _call(c: dict, prompt: str, cl) -> dict:
    from routing_demo.harness import generic_matrix as gm
    return gm.answer(c["m"], c["lv"], prompt, c["shape"], cl)


def _answer_view(a: dict) -> dict:
    return {k: a[k] for k in ("text", "in", "out", "cost_usd", "latency_ms", "server_latency_ms", "stop", "retries",
                              "t_start", "has_reasoning_block") if k in a}


def run_static_item(router: str, ds: str, row: dict, arm: str, cells: dict, sha: str, cl) -> dict:
    a = _call(cells[arm], row["prompt"], cl)
    s = score(row, a["text"])
    return {"router": router, "dataset": ds, "id": row["id"], "subset": row.get("subset"), "final_arm": arm,
            "final_cell": cells[arm]["cell"], "decision": lr.decision_label(router, ds, row["id"]),
            "router_config_sha256": sha, **_answer_view(a), "total_usd": a["cost_usd"],
            "total_latency_ms": a["latency_ms"], "pass": bool(s["pass"]),
            "score": {k: v for k, v in s.items() if k != "pass"}}


def run_cascade_item(ds: str, row: dict, cells: dict, frozen: dict, cl) -> dict:
    taus = {"luna": frozen["tau1"], "sonnet": frozen["tau2"]}
    path, usd, lat = [], 0.0, 0.0
    final = None
    for arm in ("luna", "sonnet", "opus"):
        a = _call(cells[arm], row["prompt"], cl)
        usd += a["cost_usd"]
        lat += a["latency_ms"]
        step = {"tier": cells[arm]["cell"], "answer": _answer_view(a)}
        if arm == "opus":
            step["reason"] = "last_tier"
            path.append(step)
            final = (arm, a)
            break
        st = lc.structural(a)
        step["structural"] = st
        if not st["ok"]:
            step["reason"] = "structural_fail"
            path.append(step)
            continue
        chk = lc.check(row["prompt"], a["text"], cl, model=frozen["check_model"])
        usd += chk["cost_usd"]
        lat += chk["latency_ms"]
        step["check"] = chk
        step["threshold"] = taus[arm]
        if chk["confidence"] >= taus[arm]:
            step["reason"] = "released"
            path.append(step)
            final = (arm, a)
            break
        step["reason"] = "below_threshold"
        path.append(step)
    arm, a = final
    s = score(row, a["text"])
    return {"router": "cascade", "dataset": ds, "id": row["id"], "subset": row.get("subset"), "final_arm": arm,
            "final_cell": cells[arm]["cell"], "decision": {"source": "cascade at run time", "escalations": len(path) - 1},
            "router_config_sha256": frozen["router_config_sha256"], **_answer_view(a),
            "answers_usd": sum(p["answer"]["cost_usd"] for p in path),
            "check_usd": sum(p.get("check", {}).get("cost_usd", 0.0) for p in path),
            "total_usd": usd, "total_latency_ms": round(lat, 1), "path": path, "pass": bool(s["pass"]),
            "score": {k: v for k, v in s.items() if k != "pass"}}


# ----------------------------------------------------------------------------- manifest
def write_manifest(run_id: str, cap: float) -> dict:
    d = run_dir(run_id)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "manifest.json"
    man = json.loads(p.read_text()) if p.exists() else {
        "run_id": run_id, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "git_head_at_start": git_head(),
        "what": "Live Bedrock held-out run, one fresh answer per item per router version, nine datasets",
        "authorised_by": "Luca, 2026-11-30 13:38 PT: 'Yes, go. Spend cap can be 150$ for all the run.'; 15:02 PT: 'let's use cap 250'",
        "layout": {"<router>/<dataset>.jsonl": "one record per held-out item: routing decision, final answer, "
                   "tokens, cost, latency, score; cascade records also hold the full path with every check",
                   "summary.json / summary.md": "aggregates written by `live_run.py summary`",
                   "errors.jsonl": "calls that failed and were not recorded (retried on resume)"},
        "decider": "recorded Decider labels from the frozen v1/v2 runs (local, free); the live part is the answer",
        "routers": {}, "cap_history": []}
    if not man["cap_history"] or man["cap_history"][-1]["cap_usd"] != cap:
        man["cap_history"].append({"cap_usd": cap, "t": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    p.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    return man


def note_router(run_id: str, router: str, info: dict) -> None:
    p = run_dir(run_id) / "manifest.json"
    man = json.loads(p.read_text())
    man["routers"].setdefault(router, {}).update(info)
    p.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")


# ----------------------------------------------------------------------------- run
def cmd_run(args) -> int:
    if not args.confirm_paid:
        raise SystemExit("refused: live runs call Bedrock and cost money; add --confirm-paid")
    if args.router not in lr.ROUTERS + ("always_opus",):
        raise SystemExit(f"unknown router {args.router}")
    datasets = args.datasets.split(",") if args.datasets else [d for d, _ in rr.DATASETS]
    preflight(datasets)
    from routing_demo.core import models
    man = write_manifest(args.run, args.run_cap)
    frozen = lc.load_frozen() if args.router == "cascade" else None
    if args.router == "static":
        fz = lr.freeze_static(lr.parse_mapping(args.static_map) if args.static_map else None)
        old = {r.get("router_config_sha256") for ds in datasets for r in read_jsonl(rec_path(args.run, "static", ds))}
        old.discard(fz["router_config_sha256"])
        if old:
            raise SystemExit(f"refused: run {args.run} already has static answers under another mapping; "
                             "start a new run id (--run / RUN=) to try a different mapping")
        print(f"static mapping: {fz['policy']} · sha {fz['router_config_sha256'][:12]}", flush=True)
    if all(r["id"] in {x["id"] for x in read_jsonl(rec_path(args.run, args.router, ds))}
           for ds in datasets for r in heldout_rows(ds)):
        print(f"run {args.run} · router {args.router}: complete, nothing to run ($0, AWS not touched)", flush=True)
        return 0
    print(f"AWS credentials OK (account ending {credentials_ok()})", flush=True)
    os.environ["DEMO_STEP"] = f"live.{args.run}.{args.router}"
    cl = models.client()
    lock = threading.Lock()
    state = {"spent": run_spent(args.run), "reserved": 0.0, "done": 0, "stopped": None}
    print(f"run {args.run} · router {args.router} · spent so far ${state['spent']:.2f} of ${args.run_cap:.2f}", flush=True)
    for ds in datasets:
        rows = heldout_rows(ds)
        cells = cells_for(ds)
        path = rec_path(args.run, args.router, ds)
        done = {r["id"] for r in read_jsonl(path)}
        todo = [r for r in rows if r["id"] not in done]
        if args.router == "cascade":
            sha = frozen["router_config_sha256"]
            choice = None
        else:
            sha = "always-opus" if args.router == "always_opus" else lr.config_sha(args.router, ds)
            choice = ({r["id"]: "opus" for r in rows} if args.router == "always_opus"
                      else lr.choose(args.router, ds, [r["id"] for r in rows]))
        note_router(args.run, args.router, {"started": man.get("routers", {}).get(args.router, {}).get("started")
                                            or time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        print(f"  {ds}: {len(done)} recorded, {len(todo)} to run", flush=True)
        if not todo:
            continue

        def worst(r):
            if args.router == "cascade":
                return (worst_answer_usd(cells["luna"], r["prompt"]) + worst_answer_usd(cells["sonnet"], r["prompt"])
                        + worst_answer_usd(cells["opus"], r["prompt"])
                        + 2 * worst_check_usd(r["prompt"], cells["sonnet"]["shape"][0]["maxTokens"]))
            return worst_answer_usd(cells[choice[r["id"]]], r["prompt"])

        def job(r, w):
            try:
                if args.router == "cascade":
                    rec = run_cascade_item(ds, r, cells, frozen, cl)
                else:
                    rec = run_static_item(args.router, ds, r, choice[r["id"]], cells, sha, cl)
                rec["run_id"] = args.run
                rec["t_recorded"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                with lock:
                    lc.append_jsonl(path, rec)
                    state["spent"] += rec["total_usd"]
                    state["done"] += 1
                return None
            except SystemExit as e:  # repo budget guard
                with lock:
                    state["stopped"] = str(e)
                return str(e)
            except Exception as e:  # noqa: BLE001 - not recorded, retried on resume
                lc.append_jsonl(run_dir(args.run) / "errors.jsonl", {"router": args.router, "dataset": ds, "id": r["id"],
                                                                      "error": f"{type(e).__name__}: {str(e)[:400]}",
                                                                      "t": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
                return None
            finally:
                with lock:
                    state["reserved"] -= w

        pending = set()
        it = iter(todo)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            while True:
                while len(pending) < args.workers and state["stopped"] is None:
                    r = next(it, None)
                    if r is None:
                        break
                    w = worst(r)
                    with lock:
                        if state["spent"] + state["reserved"] + w > args.run_cap:
                            state["stopped"] = (f"cap: ${state['spent']:.2f} spent + ${state['reserved']:.2f} in flight + "
                                                f"${w:.2f} next item would pass the ${args.run_cap:.2f} run cap")
                            break
                        state["reserved"] += w
                    pending.add(pool.submit(job, r, w))
                if not pending:
                    break
                fin, pending = wait(pending, return_when=FIRST_COMPLETED)
                if state["done"] and state["done"] % 50 == 0:
                    print(f"    {state['done']} done · run spend ${state['spent']:.2f}", flush=True)
        if state["stopped"]:
            break
    note_router(args.run, args.router, {"last_update": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    print(f"run spend now ${run_spent(args.run):.2f} of ${args.run_cap:.2f}", flush=True)
    if state["stopped"]:
        print(f"STOPPED: {state['stopped']}. Ask Luca to raise --run-cap, then rerun the same command to resume.", flush=True)
        return EXIT_CAP
    return 0


# ----------------------------------------------------------------------------- cascade tuning (dev, paid checks)
def cmd_tune(args) -> int:
    """Dev checks with every candidate checker, rate them, select one, pick tau, freeze. Resumable; capped in total."""
    if not args.confirm_paid:
        raise SystemExit("refused: dev checks call Bedrock; add --confirm-paid")
    from routing_demo.core import models
    if lc.FROZEN.exists():
        print("cascade already frozen: not re-tuned ($0, AWS not touched)", flush=True)
        return 0
    names = [n.strip() for n in args.checkers.split(",") if n.strip()]
    for n in names:
        lc.checker(n)
    os.environ["DEMO_STEP"] = "live.cascade.dev_checks"
    jobs, spent = [], [0.0]
    for n in names:
        path = lc.dev_checks_path(n)
        have = lc.load_dev_checks(path)
        spent[0] += sum(float(e["cost_usd"]) for e in have.values())
        todo = 0
        for ds, _ in rr.DATASETS:
            rows = lc._dev_rows(ds)
            ans = lr._dev_answers(ds)
            for i in sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"])):
                for tier in ("luna", "sonnet"):
                    if (ds, i, tier) in have:
                        continue
                    if lc.structural(ans[tier][i])["ok"]:
                        jobs.append((n, path, ds, i, tier, rows[i]["prompt"], ans[tier][i]["text"]))
                        todo += 1
                    else:  # structural fail: no check needed, recorded at $0
                        lc.append_jsonl(path, {"dataset": ds, "id": i, "tier": tier, "confidence": -1.0,
                                               "verdict": None, "cost_usd": 0.0, "structural_fail": True})
        print(f"checker {n} ({lc.checker(n)['label']}): {len(have)} recorded, {todo} to run", flush=True)
    print(f"dev checks: {len(jobs)} to run, spent ${spent[0]:.3f} of ${args.cap_usd:.2f}", flush=True)
    if jobs:
        print(f"AWS credentials OK (account ending {credentials_ok()})", flush=True)
        cl = models.client()
    lock = threading.Lock()

    def job(j):
        n, path, ds, i, tier, prompt, text = j
        with lock:
            if spent[0] + 0.01 > args.cap_usd:
                return "cap"
        try:
            c = lc.check(prompt, text, cl, model=lc.checker(n))
        except Exception as e:  # noqa: BLE001
            return f"{n}: {type(e).__name__}: {e}"
        with lock:
            lc.append_jsonl(path, {"dataset": ds, "id": i, "tier": tier, **c})
            spent[0] += c["cost_usd"]
        return None

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        errs = [e for e in pool.map(job, jobs) if e]
    if errs:
        print(f"{len(errs)} checks not done (first: {errs[0]}); rerun to resume", flush=True)
        return EXIT_CAP if "cap" in errs else 1
    rating = lc.rate({n: lc.load_dev_checks(lc.dev_checks_path(n)) for n in names})
    print("checker rating (dev150, pooled; tau picked per checker):", flush=True)
    for n, r in rating["checkers"].items():
        auc = "—" if r["auroc"] is None else f"{r['auroc']:.3f}"
        catch = "—" if r["catch_rate"] is None else f"{100 * r['catch_rate']:.0f}%"
        fer = "—" if r["false_escalation_rate"] is None else f"{100 * r['false_escalation_rate']:.0f}%"
        p50 = "—" if r["p50_check_ms"] is None else f"{r['p50_check_ms'] / 1000:.2f}s"
        print(f"  {'*' if n == rating['selected'] else ' '} {n:<10} AUROC {auc} · catches {catch} of wrong answers · "
              f"escalates {fer} of right ones · ${r['usd_per_check']:.5f}/check · p50 {p50} · tau {r['tau1']}/{r['tau2']} · "
              f"dev acc {100 * r['dev_accuracy']:.1f}% · ${r['usd_per_item']:.5f}/item · meets rule {r['meets_rule']}",
              flush=True)
    best = rating["selected"]
    sim = lc.simulate(lc.load_dev_checks(lc.dev_checks_path(best)))
    choice = lc.pick(sim)
    fz = lc.freeze(sim, choice, lc.checker(best), rating)
    print(f"selected {best} ({rating['why']}) · frozen cascade: tau1 {fz['tau1']} tau2 {fz['tau2']} · dev acc "
          f"{100 * choice['accuracy']:.1f}% vs always-Sonnet {100 * sim['always_sonnet_accuracy']:.1f}% · "
          f"${choice['usd_per_item']:.5f}/item · sha {fz['router_config_sha256'][:12]}", flush=True)
    return 0


# ----------------------------------------------------------------------------- status and summary ($0)
def _p(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return ((c - h) / d, (c + h) / d)


def summarise(run_id: str) -> dict:
    out = {"run_id": run_id, "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "routers": {},
           "spent_usd": run_spent(run_id)}
    for rdir in sorted(p for p in run_dir(run_id).iterdir() if p.is_dir()):
        router = rdir.name
        per, allr = {}, []
        for ds, label in rr.DATASETS:
            recs = read_jsonl(rdir / f"{ds}.jsonl")
            if not recs:
                continue
            ids = [r["id"] for r in recs]
            cached = rr.answers(ds)
            k = sum(r["pass"] for r in recs)
            lat = [r["total_latency_ms"] for r in recs]
            mix = {a: sum(r["final_arm"] == a for r in recs) for a in rr.ARMS}
            ref = {a: {"pass_rate": sum(int(bool(cached[a][i]["pass"])) for i in ids) / len(ids),
                       "usd": sum(float(cached[a][i]["cost_usd"]) for i in ids)} for a in rr.ARMS}
            per[ds] = {"label": label, "n": len(recs), "n_heldout": len(rr.heldout_ids(ds)), "pass": k,
                       "pass_rate": k / len(recs), "wilson95": wilson(k, len(recs)),
                       "usd": sum(r["total_usd"] for r in recs),
                       "check_usd": sum(r.get("check_usd", 0.0) for r in recs),
                       "p50_ms": _p(lat, 0.5), "p95_ms": _p(lat, 0.95), "mix": mix,
                       "escalated": sum(1 for r in recs if r.get("path") and len(r["path"]) > 1),
                       "recorded_baselines_same_items": ref}
            allr += recs
        if not per:
            continue
        n = sum(v["n"] for v in per.values())
        out["routers"][router] = {
            "per_dataset": per, "n": n, "complete": all(v["n"] == v["n_heldout"] for v in per.values()) and len(per) == 9,
            "mean_pass_rate_unweighted": statistics.mean(v["pass_rate"] for v in per.values()),
            "usd": sum(v["usd"] for v in per.values()),
            "opus_recorded_usd_same_items": sum(v["recorded_baselines_same_items"]["opus"]["usd"] for v in per.values()),
            "opus_recorded_mean_pass_rate": statistics.mean(v["recorded_baselines_same_items"]["opus"]["pass_rate"] for v in per.values()),
            "p50_ms_pooled": _p([r["total_latency_ms"] for r in allr], 0.5),
            "mix": {a: sum(v["mix"][a] for v in per.values()) for a in rr.ARMS},
        }
    return out


def cmd_summary(args) -> int:
    s = summarise(args.run)
    d = run_dir(args.run)
    (d / "summary.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n")
    lines = [f"# Live held-out run `{args.run}`", "",
             f"Generated {s['generated']}. Run spend ${s['spent_usd']:.2f}. Answers are fresh Bedrock calls; "
             "baselines are the recorded always-arm answers on the same items.", "",
             "| router | n | complete | mean pass rate | $ | recorded always-Opus mean | recorded always-Opus $ | p50 | mix L/S/O |",
             "|---|---:|---|---:|---:|---:|---:|---:|---|"]
    for r, v in s["routers"].items():
        m = v["mix"]
        lines.append(f"| {r} | {v['n']} | {'yes' if v['complete'] else 'no'} | {100 * v['mean_pass_rate_unweighted']:.1f}% | "
                     f"${v['usd']:.2f} | {100 * v['opus_recorded_mean_pass_rate']:.1f}% | ${v['opus_recorded_usd_same_items']:.2f} | "
                     f"{(v['p50_ms_pooled'] or 0) / 1000:.1f} s | {m['luna']}/{m['sonnet']}/{m['opus']} |")
    for r, v in s["routers"].items():
        lines += ["", f"## {r}", "", "| dataset | n | pass rate (95% CI) | $ | p50 | p95 | L/S/O | escalated |", "|---|---:|---|---:|---:|---:|---|---:|"]
        for ds, x in v["per_dataset"].items():
            lo, hi = x["wilson95"]
            lines.append(f"| {x['label']} | {x['n']}/{x['n_heldout']} | {100 * x['pass_rate']:.1f}% ({100 * lo:.1f}–{100 * hi:.1f}) | "
                         f"${x['usd']:.2f} | {(x['p50_ms'] or 0) / 1000:.1f} s | {(x['p95_ms'] or 0) / 1000:.1f} s | "
                         f"{x['mix']['luna']}/{x['mix']['sonnet']}/{x['mix']['opus']} | {x['escalated']} |")
    (d / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:6 + len(s["routers"])]))
    return 0


def cmd_status(args) -> int:
    d = run_dir(args.run)
    print(f"run {args.run}: spent ${run_spent(args.run):.2f}")
    for router in lr.ROUTERS + ("always_opus",):
        counts = {ds: len(read_jsonl(d / router / f"{ds}.jsonl")) for ds, _ in rr.DATASETS}
        if any(counts.values()):
            print(f"  {router}: {sum(counts.values())}/2697  " + " ".join(f"{k}:{v}" for k, v in counts.items()))
    errs = read_jsonl(d / "errors.jsonl")
    if errs:
        print(f"  errors logged: {len(errs)} (last: {errs[-1]['dataset']} {errs[-1]['id']}: {errs[-1]['error'][:120]})")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--router", required=True)
    r.add_argument("--datasets", default="")
    r.add_argument("--run", default=DEFAULT_RUN)
    r.add_argument("--run-cap", type=float, required=True)
    r.add_argument("--workers", type=int, default=6)
    r.add_argument("--confirm-paid", action="store_true")
    r.add_argument("--static-map", default="", help="static router only: e.g. arc=luna,drop=sonnet or all=sonnet")
    t = sub.add_parser("tune-cascade")
    t.add_argument("--cap-usd", type=float, required=True)
    t.add_argument("--workers", type=int, default=8)
    t.add_argument("--checkers", default=",".join(lc.CHECKERS), help="candidate checkers to rate, comma-separated")
    t.add_argument("--confirm-paid", action="store_true")
    for name in ("status", "summary"):
        s = sub.add_parser(name)
        s.add_argument("--run", default=DEFAULT_RUN)
    a = ap.parse_args(argv)
    return {"run": cmd_run, "tune-cascade": cmd_tune, "status": cmd_status, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
