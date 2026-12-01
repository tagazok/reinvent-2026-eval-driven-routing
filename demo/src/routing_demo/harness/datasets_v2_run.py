"""Datasets v2 runner: PROPOSED, NOT RUN (Tech-e-lla 2026-11-03 method points; DATASETS-v2.md). Paid steps refuse
without --confirm-paid; the sealed held-out v3 is refused without --heldout-authorised (only after the dev routing
choice is frozen in data/v2/routing_choice.json). $0 steps: plan, sample, report.

  uv run python -m routing_demo.harness.datasets_v2_run plan                                      # caps, cells, sizes ($0)
  uv run python -m routing_demo.harness.datasets_v2_run answer --set dev_v2 [--per-type 30] --confirm-paid
  uv run python -m routing_demo.harness.datasets_v2_run judge  --set dev_v2 --confirm-paid        # Opus PASS/FAIL where the metric needs it
  uv run python -m routing_demo.harness.datasets_v2_run second-judge --set heldout_v3 --confirm-paid --heldout-authorised
  uv run python -m routing_demo.harness.datasets_v2_run report --set dev_v2                       # pass rates + TRUNCATION per model x type

Equal caps: every model and level uses config datasets_v2.max_tokens_by_type[type] (thinking tokens included); the
request shape (effort fields) comes from the v1 smoke, only maxTokens is replaced. Every answer keeps stopReason and
`report` counts stop == "max_tokens" per model x type. Truncated answers are scored as they are (no retry).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time

from routing_demo import paths
from routing_demo.core import evalsets
from routing_demo.harness import generic_matrix as gm
from routing_demo.core import models
from routing_demo.core import scorers_v2
from routing_demo.core.models import CONFIG

b2 = paths.load_data_module("build_datasets_v2")

V2 = CONFIG["datasets_v2"]
CAP = V2["max_tokens_by_type"]
DIR = evalsets.DATA_DIR / "v2"
ROUTING = DIR / "routing_choice.json"
OPUS = {"id": CONFIG["models"]["large"]["id"], "in": CONFIG["models"]["large"]["in"],
        "out": CONFIG["models"]["large"]["out"], "max_tokens": 1200}
SETS = ("dev_v2", "heldout_v3")
JUDGED = {"judge+chrF", "judge+rougeL", "judge"}
PREAMBLE = "You are a strict evaluator of answers."   # generic, identical for every answering model
TRUNC = "max_tokens"

models.RUBRICS.update({k: v for k, v in b2.RUBRICS_V2.items() if k not in models.RUBRICS})


def guard(set_name: str, paid: bool, confirm: bool, heldout_ok: bool) -> None:
    if set_name not in SETS:
        raise SystemExit(f"refused: set must be one of {SETS}")
    if paid and not confirm:
        raise SystemExit("refused: PAID step. Re-run with --confirm-paid.")
    if set_name == "heldout_v3":
        if not heldout_ok:
            raise SystemExit("refused: heldout_v3 is SEALED. Needs --heldout-authorised (and Luca's go).")
        if not ROUTING.exists():
            raise SystemExit(f"refused: freeze the dev routing choice in {ROUTING} before touching held-out v3")


def cap_for(slice_: str) -> int:
    return CAP[slice_]


def sample(rows: list[dict], per_type: int | None, salt: str) -> list[dict]:
    """Fixed-seed subsample per type, by id hash (no content is read to choose)."""
    if not per_type:
        return rows
    out = []
    for s in sorted({r["slice"] for r in rows}):
        rs = sorted((r for r in rows if r["slice"] == s),
                    key=lambda r: hashlib.sha256(f"{salt}:{s}:{r['id']}".encode()).hexdigest())
        out += rs[:per_type]
    return out


def sample_estimate(rows: list[dict], per_type: int) -> list[dict]:
    """The SAME items `estimate_datasets_v2.py --per-type N` priced (estimate.datasets_v2.n<N>.subset.*): per type,
    sorted by id, shuffled with random.Random(f"{SEED}:minimal:{type}"), first N. Copied so the runner does not import
    the estimator; test_datasets_v2 checks both give the same ids."""
    import random
    out = []
    for s in b2.SIZES:
        rs = sorted((r for r in rows if r["slice"] == s), key=lambda r: r["id"])
        random.Random(f"{b2.SEED}:minimal:{s}").shuffle(rs)
        out += rs[:per_type]
    return out


def cell(name: str) -> tuple[dict, str]:
    k, lv = name.split(":")
    return gm.mods()[k], lv


def path(set_name: str, name: str) -> os.PathLike:
    return DIR / set_name / f"{name.replace(':', '.')}.json"


def load(set_name: str, name: str) -> dict:
    p = path(set_name, name)
    return json.loads(p.read_text()) if p.exists() else {}


def save(set_name: str, name: str, d: dict) -> None:
    p = path(set_name, name)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)   # atomic: a crash never leaves a half-written cache


def request(m: dict, lv: str, r: dict) -> dict:
    """Converse kwargs with the equal per-type cap. Multi-turn rows go as real turns (config multi_turn_mode)."""
    inf, extra = (dict(x) for x in gm.smoke_ok()[gm.cell_name(m, lv)]["shape"])
    inf["maxTokens"] = cap_for(r["slice"])
    if r["slice"] == "multi_turn" and V2.get("multi_turn_mode") == "messages" and r.get("messages"):
        msgs = [{"role": t["role"], "content": [{"text": t["content"]}]} for t in r["messages"]]
    else:
        msgs = [{"role": "user", "content": [{"text": r["prompt"]}]}]
    kw = {"modelId": m["id"], "system": [{"text": CONFIG["generic_matrix"]["system_prompt"]}], "messages": msgs,
          "inferenceConfig": inf}
    if extra:
        kw["additionalModelRequestFields"] = extra
    return kw


def answer(set_name: str, rows: list[dict], cells: list[str], workers: int = 1) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    for name in cells:
        m, lv = cell(name)
        have = load(set_name, name)

        def one(r):
            models.check_budget(gm.HARD_MARGIN, f"v2 answer {name}")
            t0 = time.perf_counter()
            resp = models.client().converse(**request(m, lv, r))
            u = resp.get("usage", {})
            tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
            usd = (tin * m["in"] + tout * m["out"]) / 1e6
            models.record_spend(m["id"], usd, f"v2.{set_name}.{name}", tin, tout)
            text = "".join(x.get("text", "") for x in resp["output"]["message"]["content"] if "text" in x).strip()
            rec = {"text": text, "in": tin, "out": tout, "cost_usd": usd, "stop": resp.get("stopReason"),
                   "cap": cap_for(r["slice"]), "latency_ms": round((time.perf_counter() - t0) * 1000, 1)}
            rec.update(scorers_v2.score_row(r, text))
            with lock:
                have[r["id"]] = rec
                save(set_name, name, have)

        todo = [r for r in rows if r["id"] not in have]
        if workers <= 1:
            for r in todo:
                one(r)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for f in [pool.submit(one, r) for r in todo]:
                    f.result()


def needs_judge(r: dict, rec: dict) -> bool:
    return r["metric"] in JUDGED or (r["metric"] == "math_equiv" and rec.get("pass") is False)


def judge(set_name: str, rows: list[dict], cells: list[str], jm: dict | None, key: str, workers: int = 1) -> None:
    """jm None = config judge (GPT-5.6 Sol); else an explicit model dict (Opus)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    for name in cells:
        d = load(set_name, name)
        os.environ["DEMO_STEP"] = f"v2.{set_name}.{key}.{name}"
        todo = [(r, d[r["id"]]) for r in rows
                if d.get(r["id"]) is not None and key not in d[r["id"]] and needs_judge(r, d[r["id"]])]

        def one(x):
            r, rec = x
            v = models.judge(r["prompt"], rec["text"], r["slice"], r.get("expected"), r.get("rubric") or r["slice"],
                             model=jm, preamble=PREAMBLE)
            with lock:
                rec[key] = v
                save(set_name, name, d)
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for f in [pool.submit(one, x) for x in todo]:
                f.result()


def second_judge_rows(rows: list[dict]) -> list[dict]:
    sj = V2["second_judge"]
    return sample([r for r in rows if r["slice"] in sj["types"]], sj["sample_per_type"], sj["seed"])


def final_pass(r: dict, rec: dict) -> bool | None:
    if r["metric"] in JUDGED:
        return rec.get("opus_judge", {}).get("pass")
    if r["metric"] == "math_equiv" and rec.get("pass") is False and "opus_judge" in rec:
        return rec["opus_judge"]["pass"]
    return rec.get("pass")


def truncation_table(set_name: str, rows: list[dict], cells: list[str]) -> dict:
    """{cell: {type: {"n": answered, "truncated": stop == max_tokens, "pass": n pass}}} ($0, cached files only)."""
    by = {r["id"]: r for r in rows}
    out = {}
    for name in cells:
        t = {}
        for rid, rec in load(set_name, name).items():
            if rid not in by:
                continue
            s = by[rid]["slice"]
            c = t.setdefault(s, {"n": 0, "truncated": 0, "pass": 0})
            c["n"] += 1
            c["truncated"] += rec.get("stop") == TRUNC
            c["pass"] += bool(final_pass(by[rid], rec))
        out[name] = t
    return out


METRIC_KEY = {"multi_turn": "rouge_l", "summarization": "rouge_l", "translation": "chrf"}
GATES = {"auc_min": 0.65, "kappa_min": 0.6, "self_pref_max_pp": 5.0}   # pre-registered, DATASETS-v2.md section 6


def auc(pos: list[float], neg: list[float]) -> float | None:
    """P(metric of a judge-PASS answer > metric of a judge-FAIL answer), ties 0.5."""
    if not pos or not neg:
        return None
    w = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return round(w / (len(pos) * len(neg)), 3)


def kappa(a: list[bool], b: list[bool]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 3)


def crosscheck(set_name: str, rows: list[dict], cells: list[str]) -> dict:
    """Opus-judging-Opus checks ($0, cached files): per cell x judged type, AUC of the local metric vs the Opus
    verdict, Opus-vs-Sol kappa on the second-judge sample, and Opus-minus-Sol pass rate (self-preference signal)."""
    by = {r["id"]: r for r in rows}
    out = {}
    for name in cells:
        d = load(set_name, name)
        for s, mk in METRIC_KEY.items():
            recs = [(by[i], v) for i, v in d.items() if i in by and by[i]["slice"] == s and "opus_judge" in v]
            if not recs:
                continue
            pos = [v[mk] for _, v in recs if v["opus_judge"]["pass"] and mk in v]
            neg = [v[mk] for _, v in recs if not v["opus_judge"]["pass"] and mk in v]
            both = [(v["opus_judge"]["pass"], v["sol_judge"]["pass"]) for _, v in recs if "sol_judge" in v]
            o = {"n": len(recs), "metric": mk, "auc_metric_vs_opus": auc(pos, neg),
                 "n_second": len(both), "kappa_opus_sol": kappa([x for x, _ in both], [y for _, y in both])}
            if both:
                o["opus_minus_sol_pp"] = round(100 * (sum(x for x, _ in both) - sum(y for _, y in both)) / len(both), 1)
            out[f"{name}|{s}"] = o
    return out


def report(set_name: str, rows: list[dict], cells: list[str]) -> None:
    tab = truncation_table(set_name, rows, cells)
    types = list(CAP)
    print(f"# {set_name}: pass / truncated (stop == max_tokens) / n, per model x type; caps {CAP}")
    print("| cell | " + " | ".join(types) + " |")
    print("|---|" + "---|" * len(types))
    for name, t in tab.items():
        print(f"| {name} | " + " | ".join(
            f"{t[s]['pass']}/{t[s]['truncated']}/{t[s]['n']}" if s in t else "-" for s in types) + " |")
    (DIR / set_name).mkdir(parents=True, exist_ok=True)
    (DIR / set_name / "truncation.json").write_text(json.dumps(tab, indent=1, sort_keys=True) + "\n")
    cc = crosscheck(set_name, rows, cells)
    if cc:
        print(f"\n# judge cross-check (gates {GATES})")
        for k, v in cc.items():
            print(k, v)
        (DIR / set_name / "judge_crosscheck.json").write_text(json.dumps(cc, indent=1, sort_keys=True) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["plan", "answer", "judge", "second-judge", "report"])
    ap.add_argument("--set", default="dev_v2")
    ap.add_argument("--cells", nargs="*", default=V2["cells"])
    ap.add_argument("--per-type", type=int)
    ap.add_argument("--subset", default="hash", choices=["hash", "estimate"],
                    help="estimate = the items estimate_datasets_v2.py --per-type N priced")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--heldout-authorised", action="store_true")
    a = ap.parse_args()
    if a.step == "plan":
        print(json.dumps({"caps_by_type_all_models": CAP, "cells": V2["cells"], "second_judge": V2["second_judge"],
                          "sizes_dev_heldout": b2.SIZES}, indent=1))
        return
    guard(a.set, a.step not in ("report",), a.confirm_paid, a.heldout_authorised)
    if a.subset == "estimate" and a.per_type:
        if a.set != "dev_v2":
            raise SystemExit("refused: --subset estimate is for dev_v2 only")
        rows = sample_estimate(evalsets.load(a.set), a.per_type)
    else:
        rows = sample(evalsets.load(a.set), a.per_type, f"{b2.SEED}:{a.set}-sub")
    if a.step == "answer":
        answer(a.set, rows, a.cells, a.workers)
    elif a.step == "judge":
        judge(a.set, rows, a.cells, OPUS, "opus_judge", a.workers)
    elif a.step == "second-judge":
        judge(a.set, second_judge_rows(rows), V2["second_judge"]["cells"], None, "sol_judge")
    else:
        report(a.set, rows, a.cells)


if __name__ == "__main__":
    main()
