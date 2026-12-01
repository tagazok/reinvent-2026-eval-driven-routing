"""Plan D, part 1 (Luca 2026-11-03, re:Invent room: "500$", plan "D"): the ORIGINAL-4-types held-out run on the fresh
heldout_v2 (1,350 items, PR #5) that confirms the talk headline. Three arms, each with its OWN fresh answers (no reuse):

  routed    routed:sonnet-5.5:medium@0.98 (FROZEN in data/generic/heldout_v2.headline.frozen.json before any call)
  opus      always Opus 5.5 medium
  sonnet    always Sonnet 5.5 medium

All judged by Opus 5.5 only (opus_judge.OPUS_JUDGE, models.judge prompt), as `heldout_plan.py estimate-headline`
priced it. Router: the local Decider (4-type question, router.CRITERIA_DYNAMIC) gives (pred, conf) per item, $0.
Per Decider-PREDICTED type the frozen policy picks the cell exactly as event_router.EventRouter.route does:
always_small -> cheap cell; static:T -> cheap cell if conf >= T else strong cell; a type with no policy -> strong.

    uv run python -m routing_demo.harness.heldout_headline freeze                 # $0, writes the frozen config (commit it BEFORE any run)
    uv run python -m routing_demo.harness.heldout_headline verify                 # $0, recomputes the config from code and checks the hash
    uv run python -m routing_demo.harness.heldout_headline plan                   # $0, per-arm call counts from the Decider decisions
    uv run python -m routing_demo.harness.heldout_headline smoke --confirm-paid   # a few PAID calls on DEV items (credentials + pricing)
    uv run python -m routing_demo.harness.heldout_headline collect --arm routed|opus|sonnet --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd X
    uv run python -m routing_demo.harness.heldout_headline analyse                # $0, pass rates, paired bootstrap CIs, cost, latency

collect: one arm at a time, 6 workers, 10 warm-up answers on DEV items first (discarded), answers first, then the
Opus verdicts. Resumable: cached answers / verdicts in data/generic/heldout_v2/<arm>.json are never re-paid. Stops
when the arm's spend passes --cap-usd; models.check_budget() stops every call at the ledger cap.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.core import evalsets
from routing_demo.harness import generic_matrix as gm
from routing_demo.harness import heldout_plan as hp
from routing_demo.core import models
from routing_demo.harness import opus_judge

FROZEN = gm.DIR / "heldout_v2.headline.frozen.json"
DECISIONS = evalsets.DATA_DIR / "router_decisions.dynamic.heldout_v2.json"
OUTDIR = gm.DIR / "heldout_v2"
RESULT = gm.DIR / "heldout_v2.headline.result.json"
ARMS = ("routed", "opus", "sonnet")
CHEAP, STRONG = "sonnet-5.5:medium", "opus-5.5:medium"
DECIDER_MODEL = "StrandsAgents/strands-decider-2B-qwen3.5-v1-2610"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def router_config() -> dict:
    """The routed config exactly as the code has it (source frontier file, smoke request shapes, prompts)."""
    from routing_demo.core import router
    src = json.loads(hp.FRESH_SOURCE.read_text())
    rec = src["recommended"]
    if rec["config"] != hp.FRESH_CONFIG:
        raise SystemExit(f"{hp.FRESH_SOURCE.name} recommends {rec['config']}, not {hp.FRESH_CONFIG}")
    pick = {t: list(v) for t, v in rec["pick"].items()}
    cm = hp._cellmap()
    sm = gm.smoke_ok()
    cells = {}
    for c in (CHEAP, STRONG):
        m, lv = cm[c]
        cells[c] = {"model_id": m["id"], "level": lv, "price_in_out_per_1M": [m["in"], m["out"]],
                    "request_shape": sm[c]["shape"], "max_tokens": gm.G["max_tokens_by_level"][lv]}
    policy = {}
    for t, (arm, pol) in pick.items():
        cheap = arm.split("+")[0]
        if cheap != CHEAP:
            raise SystemExit(f"unexpected cheap cell {cheap} for {t}")
        e = {"policy": pol, "cheap": cheap, "strong": STRONG}
        if pol.startswith("static"):
            e["threshold"] = float(pol.split(":")[1])
            e["rule"] = f"Decider pred == {t}: cheap if Decider conf >= {e['threshold']} else strong (no cheap call first)"
        elif pol == "always_small":
            e["rule"] = f"Decider pred == {t}: cheap"
        else:
            raise SystemExit(f"policy {pol} not supported by this runner")
        policy[t] = e
    oj = opus_judge.OPUS_JUDGE
    return {
        "config": hp.FRESH_CONFIG,
        "source": {"file": str(hp.FRESH_SOURCE.relative_to(evalsets.ROOT.parent)),
                   "sha256": _sha(hp.FRESH_SOURCE.read_bytes()), "recommended_pick": pick},
        "policy_by_predicted_type": policy,
        "type_not_in_policy": "strong (event_router.EventRouter.effective -> always_large)",
        "learning_judge_on_path": False,
        "cells": cells,
        "answer_system_prompt_sha256": _sha(gm.G["system_prompt"].encode()),
        "decider": {"model": DECIDER_MODEL, "url": router.DECIDER_URL, "question": router.QUESTION,
                    "criteria": router.CRITERIA_DYNAMIC, "field_used": "conf (calibrated confidence), pred"},
        "judge": {"model_id": oj["id"], "max_tokens": oj["max_tokens"], "price_in_out_per_1M": [oj["in"], oj["out"]],
                  "prompt": "models.judge default preamble, row rubric + dataset reference",
                  "rubrics_sha256": _sha(canon(models.RUBRICS).encode())},
        "warmup": {"n": gm.WARMUP_N, "items": "generic_matrix.latency_sample()[0][:10] (DEV), discarded"},
        "workers": 6,
    }


def config_hash(cfg: dict) -> str:
    return _sha(canon(cfg).encode())


def freeze() -> None:
    cfg = router_config()
    out = {"_label": "FROZEN before any heldout_v2 headline call (plan D, Luca 2026-11-03). Do not edit.",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "router_config_sha256": config_hash(cfg), "router": cfg}
    FROZEN.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {FROZEN.name}; router_config_sha256 {out['router_config_sha256']}")


def load_frozen() -> dict:
    """The run loads the FROZEN config and refuses if the code / inputs no longer reproduce it."""
    if not FROZEN.exists():
        raise SystemExit("refused: no frozen config; run `heldout_headline.py freeze` and commit it first")
    fz = json.loads(FROZEN.read_text())
    if config_hash(fz["router"]) != fz["router_config_sha256"]:
        raise SystemExit("refused: frozen file edited (hash mismatch)")
    now = router_config()
    if config_hash(now) != fz["router_config_sha256"]:
        raise SystemExit("refused: code/inputs no longer reproduce the frozen router config")
    return fz


def route(fz: dict, pred: str, conf: float) -> str:
    p = fz["router"]["policy_by_predicted_type"].get(pred)
    if p is None:
        return STRONG
    if p["policy"] == "always_small":
        return p["cheap"]
    return p["cheap"] if conf >= p["threshold"] else p["strong"]


def heldout_rows() -> dict:
    return {r["id"]: r for r in evalsets.load("heldout_v2")}


def decisions(rows: dict) -> dict:
    if not DECISIONS.exists():
        raise SystemExit(f"{DECISIONS.name} missing: run the local Decider on heldout_v2 first ($0)")
    d = json.loads(DECISIONS.read_text())
    miss = [r for r in rows if r not in d]
    if miss:
        raise SystemExit(f"{len(miss)} heldout_v2 items without a Decider decision")
    return d


def assignment(fz: dict, rows: dict, dec: dict) -> dict:
    """{arm: {rid: cell}}"""
    return {"routed": {r: route(fz, dec[r]["pred"], dec[r]["conf"]) for r in rows},
            "opus": {r: STRONG for r in rows}, "sonnet": {r: CHEAP for r in rows}}


def plan() -> None:
    fz = load_frozen()
    rows = heldout_rows()
    a = assignment(fz, rows, decisions(rows))
    from collections import Counter
    for arm, m in a.items():
        print(arm, dict(Counter(m.values())))
    by = Counter((rows[r]["slice"], a["routed"][r]) for r in rows)
    print("routed by slice:", dict(sorted(by.items())))


def arm_path(arm: str):
    return OUTDIR / f"{arm}.json"


def _save(p, rec):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True))
    os.replace(tmp, p)


def smoke(confirm: bool) -> None:
    """A few PAID calls on DEV items only: one Sonnet + one Opus answer and one Opus verdict each."""
    if not confirm:
        raise SystemExit("refused: PAID smoke; needs --confirm-paid")
    fz = load_frozen()
    cm = hp._cellmap()
    dev = sorted(gm.dev_rows(), key=lambda r: r["id"])
    os.environ["DEMO_STEP"] = "plan_d.smoke.dev"
    s0 = models.spent_usd()
    for c, r in ((CHEAP, dev[0]), (STRONG, dev[1])):
        m, lv = cm[c]
        a = gm.answer(m, lv, r["prompt"], tuple(fz["router"]["cells"][c]["request_shape"]))
        v = models.judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"), model=opus_judge.OPUS_JUDGE)
        print(f"{c}: {r['id']} in {a['in']} out {a['out']} ${a['cost_usd']:.5f} stop {a['stop']} {a['latency_ms']:.0f} ms;"
              f" Opus verdict {v['pass']} ${v.get('judge_cost_usd', 0):.5f}")
    print(f"smoke spend ${models.spent_usd() - s0:.4f}; ledger ${models.spent_usd():.2f} / cap ${models.budget_usd():.2f}")


def collect(arm: str, confirm: str | None, cap_usd: float, workers: int = 6) -> None:
    if confirm != hp.CONFIRM:
        raise SystemExit("refused: held-out collection needs Luca's explicit authorisation")
    fz = load_frozen()
    est = json.loads(hp.HEADLINE_OUT.read_text())["arms"]
    key = {"routed": "routed Sonnet 5.5 medium@0.98", "opus": "always-Opus 5.5 medium",
           "sonnet": "always-Sonnet 5.5 medium"}[arm]
    hi = est[key]["high"]
    if hi > cap_usd:
        raise SystemExit(f"refused: arm high estimate ${hi:.2f} > step cap ${cap_usd:.2f}")
    if models.spent_usd() + hi + gm.HARD_MARGIN > models.budget_usd():
        raise SystemExit(f"refused: ledger ${models.spent_usd():.2f} + high ${hi:.2f} + ${gm.HARD_MARGIN} > cap")
    rows = heldout_rows()
    dec = decisions(rows)
    plan_ = assignment(fz, rows, dec)[arm]
    cm = hp._cellmap()
    shapes = {c: tuple(fz["router"]["cells"][c]["request_shape"]) for c in (CHEAP, STRONG)}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    p = arm_path(arm)
    rec = json.loads(p.read_text()) if p.exists() else {}
    start = models.spent_usd()
    t_arm = time.time()
    os.environ["DEMO_STEP"] = f"plan_d.heldout_v2.{arm}"
    cl = models.client()
    todo = sorted(i for i in plan_ if i not in rec)
    dev = {r["id"]: r for r in gm.dev_rows()}
    timing = {}
    if todo:
        warm_ids = gm.latency_sample()[0][:gm.WARMUP_N]
        warm_cell = CHEAP if arm != "opus" else STRONG
        with ThreadPoolExecutor(max_workers=workers) as pool:
            m, lv = cm[warm_cell]
            list(pool.map(lambda i: gm.answer(m, lv, dev[i]["prompt"], shapes[warm_cell], cl), warm_ids))
            t0 = time.time()
            futs = {pool.submit(gm.answer, *cm[plan_[i]], rows[i]["prompt"], shapes[plan_[i]], cl): i for i in todo}
            done = 0
            for f in as_completed(futs):
                i = futs[f]
                try:
                    a = f.result()
                except SystemExit:
                    _save(p, rec)
                    raise
                except Exception as e:   # noqa: BLE001  keep going; the item is retried on resume
                    print(f"answer error {i}: {type(e).__name__}: {e}", flush=True)
                    continue
                rec[i] = {**a, "slice": rows[i]["slice"], "cell": plan_[i], "pred": dec[i]["pred"],
                          "conf": dec[i]["conf"]}
                done += 1
                if done % 50 == 0:
                    _save(p, rec)
                    print(f"{arm}: {len(rec)}/{len(plan_)} answers, arm spend ${models.spent_usd() - start:.2f}", flush=True)
                if models.spent_usd() - start > cap_usd:
                    for x in futs:
                        x.cancel()
                    _save(p, rec)
                    raise SystemExit(f"stopped: arm spend passed ${cap_usd:.2f}")
            timing["answers_s"] = round(time.time() - t0, 1)
        _save(p, rec)
    t1 = time.time()

    def judge(i):
        r, e = rows[i], rec[i]
        v = models.judge(r["prompt"], e["text"], r["slice"], r.get("expected"), r.get("rubric"), model=opus_judge.OPUS_JUDGE)
        return i, v

    jt = [i for i in sorted(rec) if "opus_pass" not in rec[i]]
    if jt:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(judge, i) for i in jt]
            n = 0
            for f in as_completed(futs):
                try:
                    i, v = f.result()
                except SystemExit:
                    _save(p, rec)
                    raise
                except Exception as e:   # noqa: BLE001
                    print(f"judge error: {type(e).__name__}: {e}", flush=True)
                    continue
                rec[i].update({"opus_pass": v["pass"], "opus_reason": v.get("reason"),
                               **{k: v.get(k) for k in ("judge_cost_usd", "judge_input_tokens", "judge_output_tokens",
                                                        "judge_stop")}})
                n += 1
                if n % 100 == 0:
                    _save(p, rec)
                    print(f"{arm}: {n}/{len(jt)} verdicts, arm spend ${models.spent_usd() - start:.2f}", flush=True)
                if models.spent_usd() - start > cap_usd:
                    for x in futs:
                        x.cancel()
                    _save(p, rec)
                    raise SystemExit(f"stopped: arm spend passed ${cap_usd:.2f}")
        timing["judge_s"] = round(time.time() - t1, 1)
    _save(p, rec)
    log = OUTDIR / "runs.jsonl"
    with log.open("a") as f:
        f.write(json.dumps({"arm": arm, "t_start": t_arm, "t_end": time.time(), **timing,
                            "spend_usd": models.spent_usd() - start, "n": len(rec),
                            "judged": sum("opus_pass" in e for e in rec.values())}) + "\n")
    print(f"{arm}: {len(rec)} answers, {sum('opus_pass' in e for e in rec.values())} verdicts, "
          f"arm spend ${models.spent_usd() - start:.2f}, ledger ${models.spent_usd():.2f}", flush=True)


def analyse(boot: int = 2000) -> dict:
    from routing_demo.routers.per_type import frontier as fr
    fz = load_frozen()
    rows = heldout_rows()
    recs = {a: json.loads(arm_path(a).read_text()) for a in ARMS}
    ids = sorted(rows)
    for a, d in recs.items():
        miss = [i for i in ids if i not in d or "opus_pass" not in d[i]]
        if miss:
            raise SystemExit(f"{a}: {len(miss)} items without answer + verdict")
    # warm-up flag for latency: first WARMUP_N answers by start time are already excluded (warm-ups were separate
    # discarded calls), so every recorded item counts for latency.
    per = {a: {i: (int(bool(d[i]["opus_pass"])), d[i]["cost_usd"], d[i]["latency_ms"], False) for i in ids}
           for a, d in recs.items()}
    res = {"_label": "heldout_v2 headline run (plan D), Opus 5.5 judge only", "n": len(ids),
           "router_config_sha256": fz["router_config_sha256"], "arms": {}, "paired": {}, "by_slice": {}}
    for a, d in recs.items():
        mt = fr.metrics(per[a], ids)
        ans = sum(d[i]["cost_usd"] for i in ids)
        jud = sum(d[i].get("judge_cost_usd") or 0 for i in ids)
        q = mt["quality"]
        # Wilson 95% interval for the single-arm pass rate
        import math
        z, n = 1.96, len(ids)
        c = (q + z * z / (2 * n)) / (1 + z * z / n)
        h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        res["arms"][a] = {"pass_rate": q, "pass": sum(x[0] for x in per[a].values()), "wilson95": [c - h, c + h],
                          "answers_usd": ans, "opus_judge_usd": jud, "answers_cost_per_360": mt["cost"],
                          "p50_ms": mt["p50_ms"], "p95_ms": mt["p95_ms"],
                          "truncated": sum(d[i].get("stop") == "max_tokens" for i in ids),
                          "judge_truncated": sum(d[i].get("judge_stop") == "max_tokens" for i in ids),
                          "cells": {c_: sum(d[i]["cell"] == c_ for i in ids) for c_ in (CHEAP, STRONG)}}
        for sl in sorted({rows[i]["slice"] for i in ids}):
            s = [i for i in ids if rows[i]["slice"] == sl]
            res["by_slice"].setdefault(sl, {})[a] = {"n": len(s), "pass_rate": sum(per[a][i][0] for i in s) / len(s),
                                                     "answers_usd": sum(d[i]["cost_usd"] for i in s)}
    for ref in ("sonnet", "opus"):
        b = fr.boot_point(per["routed"], per[ref], ids, boot)
        m_r, m_b = fr.metrics(per["routed"], ids), fr.metrics(per[ref], ids)
        res["paired"][f"routed_vs_{ref}"] = {**fr.rel_to(m_r, m_b), "ci95": b}
        for sl in res["by_slice"]:
            s = [i for i in ids if rows[i]["slice"] == sl]
            bs = fr.boot_point(per["routed"], per[ref], s, boot)
            res["by_slice"][sl][f"routed_vs_{ref}_dquality_pp"] = {
                "point": 100 * (sum(per["routed"][i][0] for i in s) - sum(per[ref][i][0] for i in s)) / len(s),
                "ci95": bs["dquality_pp"]}
    b = fr.boot_point(per["sonnet"], per["opus"], ids, boot)
    res["paired"]["sonnet_vs_opus"] = {**fr.rel_to(fr.metrics(per["sonnet"], ids), fr.metrics(per["opus"], ids)), "ci95": b}
    RESULT.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["freeze", "verify", "plan", "smoke", "collect", "analyse"])
    ap.add_argument("--arm", choices=ARMS)
    ap.add_argument("--confirm")
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=0.0)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "freeze":
        if FROZEN.exists():
            raise SystemExit(f"refused: {FROZEN.name} exists (frozen); not overwritten")
        freeze()
    elif a.cmd == "verify":
        fz = load_frozen()
        print(f"OK: frozen router config reproduced, sha256 {fz['router_config_sha256']}")
    elif a.cmd == "plan":
        plan()
    elif a.cmd == "smoke":
        smoke(a.confirm_paid)
    elif a.cmd == "collect":
        collect(a.arm, a.confirm, a.cap_usd, a.workers)
    else:
        analyse()


if __name__ == "__main__":
    main()
