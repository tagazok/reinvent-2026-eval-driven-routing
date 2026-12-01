"""Router v2 (ROUTER-V2.md): 150-item dev sets, criteria v3 derived from dev outcomes, scaled margin, routed held-out
assembled from the cached always-Luna / always-Opus held-out answers ($0).

    uv run python -m routing_demo.routers.v2.ds_v2 seed      --ds <ds>                          # $0: reuse the 40 v1 dev answers
    uv run python -m routing_demo.routers.v2.ds_v2 project   [--ds <ds>]                        # $0: projected cost of the remaining dev arms
    uv run python -m routing_demo.routers.v2.ds_v2 collect   --ds <ds> --arm luna|opus|sonnet --confirm-paid --cap-usd N   # PAID, dev only
    uv run python -m routing_demo.routers.v2.ds_v2 derive    --ds <ds> --round 1|2 --confirm-paid  # PAID (one Sonnet call, cents)
    uv run python -m routing_demo.routers.v2.ds_v2 bundle    --ds <ds> --round R --stage dev|heldout --dest DIR   # $0, Decider bundle
    uv run python -m routing_demo.routers.v2.ds_v2 ingest    --ds <ds> --round R --stage dev|heldout --decisions decisions.json   # $0
    uv run python -m routing_demo.routers.v2.ds_v2 check     --ds <ds> --round R                # $0: dev checks (a)(b)(c) + tier map
    uv run python -m routing_demo.routers.v2.ds_v2 freeze    --ds <ds>                          # $0: frozen_router.<ds>.v2.json
    uv run python -m routing_demo.routers.v2.ds_v2 route     --ds <ds>                          # $0: routed_v2 from cached held-out answers
    uv run python -m routing_demo.routers.v2.ds_v2 analyse   --ds <ds>                          # $0: Wilson + paired bootstrap 2000
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import statistics as st
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from routing_demo import paths
from routing_demo.routers.v1 import derive_criteria as dc
from routing_demo.harness import ds_common as C
from routing_demo.core import evalsets
from routing_demo.harness import generic_matrix as gm
from routing_demo.harness import heldout_headline as hh
from routing_demo.harness import heldout_plan as hp
from routing_demo.core import models
from routing_demo.core import scorers_ds as sc

DATA = evalsets.DATA_DIR
DS = ("arc", "squad", "ifeval", "bcb", "mmlupro", "bbh", "drop", "clinc", "banking77")
LABEL = {"arc": "ARC (Easy+Challenge)", **{k: v["label"] for k, v in C.DATASETS.items()}}
LEDGER_START = 285.13354001000073   # ledger total when Luca approved the v2 job (16 Nov 2026)
JOB_CAP = 250.0
LEDGER_MAX = 535.13                  # LEDGER_START + JOB_CAP, rounded down to the cent
STEP_CAP = 20.0
CHEAP_ARMS = ("luna", "opus", "sonnet")
TAGS = {(0, 1): "CHEAP_FAIL_STRONG_PASS", (1, 1): "BOTH_PASS", (0, 0): "BOTH_FAIL", (1, 0): "CHEAP_PASS_STRONG_FAIL"}
for _d in DS:
    evalsets.SETS[f"dev150_{_d}"] = DATA / f"dev150_{_d}.jsonl"

V3_SYSTEM = (
    "You design the label set for a small request classifier (a 2-billion-parameter model that sees only the request "
    "text) placed in front of two AI models: a cheap one and a strong, expensive one. Each category will be sent to "
    "one of the two models. Reply with JSON only."
)
V3_INSTRUCTIONS = (
    "Below are {n} requests from the DEVELOPMENT split of one evaluation set. Each request is tagged with how the "
    "cheap model and the strong model did on it: CHEAP_FAIL_STRONG_PASS, BOTH_PASS, BOTH_FAIL or "
    "CHEAP_PASS_STRONG_FAIL.{extra}\n\n"
    "Propose between {lo} and {hi} request categories such that:\n"
    "1. the small classifier can assign a category from the request text alone, using features visible in the "
    "request (task format, what is asked, structure, length, constraints, kind of reasoning needed), never the "
    "answer and never the tags;\n"
    "2. CHEAP_FAIL_STRONG_PASS requests are concentrated in as few categories as possible, separated from the "
    "requests the cheap model already handles (BOTH_PASS);\n"
    "3. together the categories cover every request, each request in exactly one category.\n"
    "For each category give:\n"
    "- name: lower_snake_case, at most 3 words\n"
    "- description: under 400 characters: a tight definition with what is included and what is excluded, and one "
    "or two short paraphrased examples ('e.g. ...'). Do not mention the tags, the models or specific answers.\n\n"
    "Return only this JSON object, with no prose and no code fence:\n"
    '{{"categories": {{"<name>": "<description>", ...}}}}\n\n'
    "Requests:\n\n{items}"
)
CLINC_EXTRA = (
    " Each request also carries GOLD_OOS or GOLD_IN_SCOPE: whether the customer message, by the dataset's gold label, "
    "fits none of the listed intents. About 18% of requests are GOLD_OOS. If you define an out-of-scope category, it "
    "must cover only messages that fit none of the listed intents; messages that are short, vague, indirect or oddly "
    "worded but still map to one listed intent are NOT out of scope."
)
INTENT_LIST_NOTE = "Every request contains the same intent list, omitted here as [intent list omitted]."


# ------------------------------------------------------------------ paths / rows
def dev_set(ds):
    return f"dev150_{ds}"


def ho_set(ds):
    return f"heldout_{ds}"


def rows(set_name):
    return evalsets.load(set_name)


def arm_path(ds, set_name, arm):
    return DATA / ds / set_name / f"{arm}.json"


def v1_dev_path(ds, arm):
    return DATA / ds / f"dev_{ds}" / f"{arm}.json"


def crit_path(ds, rnd):
    return DATA / f"criteria.{ds}.v3.r{rnd}.json"


def dec_path(ds, rnd, stage):
    return DATA / f"router_decisions.v2.r{rnd}.{dev_set(ds) if stage == 'dev' else ho_set(ds)}.json"


def frozen_path(ds):
    return DATA / f"frozen_router.{ds}.router_v2.json"


def load(p):
    return json.loads(Path(p).read_text())


def save(p, rec):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def cells(ds):
    return C.cells(ds if ds in C.DATASETS else None)


def score(row, text, bcb_py=None):
    if row["metric"] == "exact_match_letter":   # ARC (same letter extraction as A-J multiple choice)
        return sc.score_mc(text, row["expected"])
    return sc.score_row(row, text, bcb_py)


def bcb_mask(set_name):
    p = DATA / "bcb" / f"gold_check.{set_name}.json"
    if not p.exists():
        raise SystemExit(f"{p.name} missing (scorers_ds.py bcb-gold)")
    return {i for i, v in load(p)["per_item"].items() if v["pass"]} if isinstance(
        next(iter(load(p)["per_item"].values())), dict) else {i for i, v in load(p)["per_item"].items() if v}


def scorable(ds, set_name, ids):
    if ds != "bcb":
        return sorted(ids)
    m = bcb_mask(set_name)
    return sorted(i for i in ids if i in m)


# ------------------------------------------------------------------ $0: seed + project
def seed(ds):
    want = {r["id"] for r in rows(dev_set(ds))}
    for a in CHEAP_ARMS:
        v1 = load(v1_dev_path(ds, a))
        p = arm_path(ds, dev_set(ds), a)
        rec = load(p) if p.exists() else {}
        n0 = len(rec)
        for i, v in v1.items():
            if i in want and i not in rec:
                rec[i] = {**v, "reused_from": f"dev_{ds}"}
        save(p, rec)
        print(f"{ds}.{a}: {n0} -> {len(rec)} (reused v1 dev answers)")


def mean_cost(ds, arm):
    xs = []
    for s in (f"dev_{ds}", ho_set(ds)):
        p = DATA / ds / s / f"{arm}.json"
        if p.exists():
            xs += [v["cost_usd"] for v in load(p).values()]
    return st.mean(xs), len(xs)


def project(ds_list):
    tot, out = 0.0, {}
    for ds in ds_list:
        want = {r["id"] for r in rows(dev_set(ds))}
        for a in CHEAP_ARMS:
            p = arm_path(ds, dev_set(ds), a)
            have = set(load(p)) if p.exists() else set()
            todo = len(want - have)
            m, n = mean_cost(ds, a)
            usd = m * todo
            out[f"{ds}.{a}"] = {"todo": todo, "mean_usd_measured": m, "n_measured": n, "expected_usd": usd,
                                "high_usd": usd * 1.3}
            tot += usd
    spent = models.spent_usd()
    res = {"items": out, "expected_total_usd": tot, "high_total_usd": tot * 1.3, "ledger_now": spent,
           "job_spent": spent - LEDGER_START, "ledger_max": LEDGER_MAX,
           "fits": spent + tot * 1.3 <= LEDGER_MAX}
    print(json.dumps({k: v for k, v in res.items() if k != "items"}, indent=1))
    for k, v in out.items():
        print(f"{k:22s} todo {v['todo']:4d}  mean ${v['mean_usd_measured']:.5f}  exp ${v['expected_usd']:.3f}")
    return res


# ------------------------------------------------------------------ PAID: dev arms only
def collect(ds, arm, confirm_paid, cap_usd, workers=8):
    if not confirm_paid:
        raise SystemExit("refused: PAID step; --confirm-paid")
    if not 0 < cap_usd <= STEP_CAP:
        raise SystemExit(f"refused: --cap-usd must be in (0, {STEP_CAP}]")
    if os.environ.get("DEMO_BUDGET_USD") != f"{LEDGER_MAX}":
        raise SystemExit(f"refused: export DEMO_BUDGET_USD={LEDGER_MAX} (Luca's v2 cap)")
    if os.environ.get("AWS_PROFILE") != "hero-main" or os.environ.get("AWS_ACCESS_KEY_ID"):
        raise SystemExit("refused: unset AWS_* keys and export AWS_PROFILE=hero-main")
    if ds == "bcb":
        bcb_py = sc.bcb_python()
    else:
        bcb_py = None
    if ds == "ifeval":
        sc._ifeval()
    if ds == "drop":
        sc._drop()
    hh.load_frozen()
    s = dev_set(ds)
    rws = {r["id"]: r for r in rows(s)}
    p = arm_path(ds, s, arm)
    rec = load(p) if p.exists() else {}
    todo = sorted(i for i in rws if i not in rec)
    if not todo:
        print(f"{ds}.{arm}: complete ({len(rec)})")
        return
    m, _ = mean_cost(ds, arm)
    high = m * len(todo) * 1.3
    if high > cap_usd:
        raise SystemExit(f"refused: projected high ${high:.2f} > step cap ${cap_usd:.2f}")
    if models.spent_usd() + high > LEDGER_MAX:
        raise SystemExit(f"refused: ledger ${models.spent_usd():.2f} + ${high:.2f} > ${LEDGER_MAX}")
    cl_cells = cells(ds)
    cell = C.ARM_CELL[arm]
    shape = tuple(cl_cells[cell]["request_shape"])
    mm, lv = hp._cellmap()[cell]
    step = f"v2.{ds}.dev150.{arm}"
    os.environ["DEMO_STEP"] = step
    start = models.spend_by("what").get(step, 0.0)

    def spend():
        return models.spend_by("what").get(step, 0.0) - start

    cl = models.client()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(gm.answer, mm, lv, rws[i]["prompt"], shape, cl): i for i in todo}
        done = 0
        for f in as_completed(futs):
            i = futs[f]
            try:
                a = f.result()
            except SystemExit:
                save(p, rec)
                raise
            except Exception as e:  # noqa: BLE001
                print(f"answer error {i}: {type(e).__name__}: {e}", flush=True)
                continue
            sres = score(rws[i], a["text"], bcb_py)
            rec[i] = {**a, "slice": rws[i]["slice"], "subset": rws[i]["subset"], "cell": cell, "pass": sres["pass"],
                      "score": {k: v for k, v in sres.items() if k != "pass"}}
            done += 1
            if done % 25 == 0:
                save(p, rec)
                print(f"{ds}.{arm}: {len(rec)}/{len(rws)} step ${spend():.3f}", flush=True)
            if spend() > cap_usd:
                for x in futs:
                    x.cancel()
                save(p, rec)
                raise SystemExit(f"stopped: step spend passed ${cap_usd}")
    save(p, rec)
    print(f"{ds}.{arm}: {len(rec)}/{len(rws)} answers, step ${spend():.4f}, ledger ${models.spent_usd():.2f}")


# ------------------------------------------------------------------ criteria v3
def outcome(ds):
    s = dev_set(ds)
    lu, op = load(arm_path(ds, s, "luna")), load(arm_path(ds, s, "opus"))
    ids = [r["id"] for r in rows(s)]
    for i in ids:
        if i not in lu or i not in op:
            raise SystemExit(f"{ds}: dev item {i} lacks a Luna or Opus answer")
    return {i: TAGS[(int(bool(lu[i]["pass"])), int(bool(op[i]["pass"])))] for i in ids}


def short(ds, prompt):
    if ds in ("clinc", "banking77"):
        head, rest = prompt.split("\n\n", 1)
        prompt = head.split(":")[0] + ": [intent list omitted]\n\n" + rest
    if len(prompt) > 1500:
        prompt = prompt[:500] + "\n[...]\n" + prompt[-1000:]
    return prompt


def derive_input(ds, rnd):
    s = dev_set(ds)
    rws = sorted(rows(s), key=lambda r: r["id"])
    held = {r["id"] for r in rows(ho_set(ds))}
    held_txt = {r["prompt"] for r in rows(ho_set(ds))}
    if any(r["id"] in held or r["prompt"] in held_txt for r in rws):
        raise SystemExit("refused: held-out item in derivation input")
    tag = outcome(ds)
    mask = set(scorable(ds, s, tag))
    items = []
    for k, r in enumerate(rws, 1):
        t = tag[r["id"]] if r["id"] in mask else "UNSCORABLE"
        if ds == "clinc":
            t += " GOLD_OOS" if r["subset"] == "oos" else " GOLD_IN_SCOPE"
        items.append(f"[{k}] ({t})\n{short(ds, r['prompt'])}")
    extra = (CLINC_EXTRA if ds == "clinc" else "") + (" " + INTENT_LIST_NOTE if ds in ("clinc", "banking77") else "")
    prompt = V3_INSTRUCTIONS.format(n=len(rws), extra=extra, lo=dc.MIN_CATS, hi=dc.MAX_CATS, items="\n\n".join(items))
    if rnd == 2:
        fb = load(crit_path(ds, 1)).get("round1_feedback")
        if not fb:
            raise SystemExit("round 2 needs round-1 feedback (run check --round 1)")
        prompt += ("\n\nFeedback on a previous label set (it failed a quality check; propose a better one, you may "
                   "reuse good categories):\n" + json.dumps(fb, indent=1))
    return rws, prompt


def derive(ds, rnd, confirm_paid):
    if not confirm_paid:
        raise SystemExit("refused: PAID (one Sonnet call); --confirm-paid")
    if os.environ.get("DEMO_BUDGET_USD") != f"{LEDGER_MAX}":
        raise SystemExit(f"refused: export DEMO_BUDGET_USD={LEDGER_MAX}")
    path = crit_path(ds, rnd)
    if path.exists() and "criteria" in load(path):
        raise SystemExit(f"refused: {path.name} exists; derivation runs once per round")
    rws, prompt = derive_input(ds, rnd)
    cell = C.plan_d()["router"]["cells"][C.SONNET]
    pin, pout = cell["price_in_out_per_1M"]
    worst = ((len(V3_SYSTEM) + len(prompt)) / 2 * pin + dc.DERIVE_MAX_TOKENS * pout) / 1e6
    if worst > 1.0:
        raise SystemExit(f"refused: worst ${worst:.3f} > $1")
    models.check_budget(worst, f"{ds} derive v3 r{rnd}")
    inf = {"maxTokens": dc.DERIVE_MAX_TOKENS}
    kw = {"modelId": cell["model_id"], "system": [{"text": V3_SYSTEM}],
          "messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": inf}
    t0 = time.perf_counter()
    r = models.client().converse(**kw)
    lat = (time.perf_counter() - t0) * 1000
    raw = "".join(x.get("text", "") for x in r["output"]["message"]["content"] if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = (tin * pin + tout * pout) / 1e6
    models.record_spend(cell["model_id"], usd, f"v2.{ds}.derive_criteria_v3.r{rnd}", tin, tout)
    out = {"_label": f"{LABEL[ds]} Decider criteria v3 round {rnd}, derived from the 150 DEV items only (prompts + dev "
                     "outcome tags; no held-out prompt, label or answer read). Do not edit.",
           "derived_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "authorised_by": "Luca 2026-11-16: 'All datasets, cap to 250$ total more over the $500 budget'",
           "model_id": cell["model_id"], "inference_config": inf, "system_prompt": V3_SYSTEM,
           "user_prompt": prompt, "user_prompt_sha256": C.sha(prompt.encode()),
           "dev_file_sha256": C.sha(evalsets.SETS[dev_set(ds)].read_bytes()), "dev_ids": [x["id"] for x in rws],
           "raw_response": raw, "raw_response_sha256": C.sha(raw.encode()), "stop_reason": r.get("stopReason"),
           "usage": {"input_tokens": tin, "output_tokens": tout, "latency_ms": round(lat, 1)}, "cost_usd": usd,
           "question": C.QUESTION, "round": rnd}
    try:
        crit = dc.parse_criteria(raw)
    except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
        out["parse_error"] = str(e)
        save(path, out)
        raise SystemExit(f"derive: did not parse ({e}); raw saved") from e
    out["criteria"] = crit
    out["criteria_sha256"] = C.sha(dc.canon(crit).encode())
    save(path, out)
    print(json.dumps({"criteria": crit, "cost_usd": usd, "ledger": models.spent_usd()}, indent=1))


def load_crit(ds, rnd):
    c = load(crit_path(ds, rnd))
    if C.sha(dc.canon(c["criteria"]).encode()) != c["criteria_sha256"]:
        raise SystemExit("criteria edited")
    if dc.parse_criteria(c["raw_response"]) != c["criteria"]:
        raise SystemExit("criteria do not re-parse from the raw response")
    return c


# ------------------------------------------------------------------ Decider bundle / ingest ($0)
def bundle(ds, rnd, stage, dest):
    c = load_crit(ds, rnd)
    if stage == "heldout":
        fz = load_frozen(ds)
        if fz["router"]["criteria_round"] != rnd:
            raise SystemExit("refused: held-out bundle must use the frozen round")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    s = dev_set(ds) if stage == "dev" else ho_set(ds)
    with (dest / "items.jsonl").open("w") as f:
        for r in rows(s):
            f.write(json.dumps({"id": r["id"], "prompt": r["prompt"], "set": s}) + "\n")
    (dest / "criteria.json").write_text(json.dumps(
        {"question": c["question"], "criteria": c["criteria"], "criteria_sha256": c["criteria_sha256"],
         "dataset": ds}, indent=1) + "\n")
    shutil.copy(paths.PACKAGE_DIR / "core" / "router.py", dest / "router_box.py")
    shutil.copy(paths.DECIDER_BUNDLE_DIR / "run_decider_datasets.py", dest / "run_decider.py")
    print(f"wrote {dest}")


def ingest(ds, rnd, stage, src):
    c = load_crit(ds, rnd)
    d = load(src)
    s = dev_set(ds) if stage == "dev" else ho_set(ds)
    if stage == "heldout":
        load_frozen(ds)
    out = {}
    for r in rows(s):
        rec = d.get(r["id"])
        if rec is None:
            raise SystemExit(f"missing decision {r['id']}")
        if rec.get("criteria_sha256") != c["criteria_sha256"] or rec["pred"] not in c["criteria"]:
            raise SystemExit(f"decision {r['id']} not made with criteria r{rnd}")
        out[r["id"]] = {k: rec[k] for k in ("pred", "conf", "probs", "latency_ms", "criteria_sha256")}
    p = dec_path(ds, rnd, stage)
    if stage == "heldout" and p.exists():
        raise SystemExit("refused: held-out decisions exist; held-out runs once")
    save(p, out)
    print(f"{p.name}: {len(out)} {dict(Counter(v['pred'] for v in out.values()))}")


# ------------------------------------------------------------------ tier map + checks ($0)
def margin(n):
    return max(1, math.floor(0.05 * n))


def tier_map(ds, rnd):
    c = load_crit(ds, rnd)
    s = dev_set(ds)
    dec = load(dec_path(ds, rnd, "dev"))
    lu, op = load(arm_path(ds, s, "luna")), load(arm_path(ds, s, "opus"))
    ids = scorable(ds, s, dec)
    pol = {}
    for cat in c["criteria"]:
        sub = [i for i in ids if dec[i]["pred"] == cat]
        lp = sum(bool(lu[i]["pass"]) for i in sub)
        opp = sum(bool(op[i]["pass"]) for i in sub)
        m = margin(len(sub))
        big = opp - lp > m
        pol[cat] = {"policy": "always_large" if big else "always_small", "cheap": C.LUNA, "strong": C.STRONG,
                    "margin": m, "dev_evidence": {"dev_n": len(sub), "dev_luna_pass": lp, "dev_opus_pass": opp},
                    "reason": f"Opus {opp} vs Luna {lp} of {len(sub)}; margin {m} -> "
                              + ("strong" if big else "cheap")}
    return pol, ids, dec


def check(ds, rnd):
    pol, ids, dec = tier_map(ds, rnd)
    s = dev_set(ds)
    tag = outcome(ds)
    lu, op = load(arm_path(ds, s, "luna")), load(arm_path(ds, s, "opus"))
    n = len(ids)
    cnt = Counter(dec[i]["pred"] for i in ids)
    by_cat = {cat: dict(Counter(tag[i] for i in ids if dec[i]["pred"] == cat)) for cat in pol}
    gap = (sum(bool(op[i]["pass"]) for i in ids) - sum(bool(lu[i]["pass"]) for i in ids)) / n * 100
    cfsp = [i for i in ids if tag[i] == "CHEAP_FAIL_STRONG_PASS"]
    to_opus = {cat for cat, v in pol.items() if v["policy"] == "always_large"}
    caught = sum(dec[i]["pred"] in to_opus for i in cfsp)
    routed = [op[i] if dec[i]["pred"] in to_opus else lu[i] for i in ids]
    res = {"dataset": ds, "round": rnd, "n_dev_scored": n, "label_counts": dict(cnt), "by_category_outcomes": by_cat,
           "policy": {k: v["reason"] for k, v in pol.items()},
           "dev_luna": sum(bool(lu[i]["pass"]) for i in ids) / n, "dev_opus": sum(bool(op[i]["pass"]) for i in ids) / n,
           "dev_opus_minus_luna_pp": gap,
           "dev_routed_fit": sum(bool(x["pass"]) for x in routed) / n,
           "dev_share_to_opus": sum(dec[i]["pred"] in to_opus for i in ids) / n,
           "cheap_fail_strong_pass": len(cfsp), "cheap_fail_strong_pass_to_opus": caught}
    fails = []
    top = max(cnt.values()) / n
    if top > 0.70:
        fails.append(f"(a) one category holds {top:.0%} of dev items")
    if ds == "clinc":
        oos_cats = [k for k in pol if "scope" in k or "oos" in k or "unsupported" in k]
        n_oos_pred = sum(cnt.get(k, 0) for k in oos_cats)
        gold = sum(1 for r in rows(s) if r["subset"] == "oos")
        res["clinc_out_of_scope"] = {"categories": oos_cats, "predicted": n_oos_pred, "gold": gold}
        if not 0.5 * gold <= n_oos_pred <= 2 * gold:
            fails.append(f"(b) predicted out-of-scope {n_oos_pred} vs gold {gold}")
    if gap >= 5 and cfsp and caught < len(cfsp) / 2:
        fails.append(f"(c) only {caught}/{len(cfsp)} CHEAP_FAIL_STRONG_PASS items routed to Opus (gap {gap:.1f} pp)")
    res["checks_failed"] = fails
    res["passes_checks"] = not fails
    p = DATA / ds / f"v2_check.r{rnd}.json"
    save(p, res)
    if rnd == 1:
        cp = crit_path(ds, 1)
        c = load(cp)
        c["round1_feedback"] = {"checks_failed": fails, "label_counts": dict(cnt), "outcomes_per_category": by_cat,
                                **({"out_of_scope": res["clinc_out_of_scope"]} if ds == "clinc" else {})}
        save(cp, c)
    print(json.dumps(res, indent=1))
    return res


# ------------------------------------------------------------------ freeze
def router_config(ds, rnd):
    c = load_crit(ds, rnd)
    pol, ids, dec = tier_map(ds, rnd)
    pd = C.plan_d()
    cfg = json.loads(json.dumps(pd["router"]))
    cl = cells(ds)
    cfg["cells"] = {C.LUNA: cl[C.LUNA], C.STRONG: cl[C.STRONG]}
    cfg["config"] = f"{ds}_v2:criteria_v3_r{rnd}+dev150_tier_map(margin max(1,floor(0.05n))):luna6none/opus55medium"
    cfg["decider"]["question"] = C.QUESTION
    cfg["decider"]["criteria"] = c["criteria"]
    cfg["policy_by_predicted_type"] = pol
    cfg["type_not_in_policy"] = "strong"
    cfg["criteria_round"] = rnd
    cfg["derived_from"] = {
        "dataset": ds, "dev_set": dev_set(ds), "dev_file_sha256": C.sha(evalsets.SETS[dev_set(ds)].read_bytes()),
        "criteria_file": crit_path(ds, rnd).name, "criteria_sha256": c["criteria_sha256"],
        "dev_decisions_sha256": C.sha(dec_path(ds, rnd, "dev").read_bytes()),
        "dev_records_sha256": {a: C.sha(arm_path(ds, dev_set(ds), a).read_bytes()) for a in ("luna", "opus")},
        "plan_d_router_config_sha256": pd["router_config_sha256"], "heldout_used": False,
        "pre_registration": "ROUTER-V2.md"}
    return cfg


def freeze(ds):
    p = frozen_path(ds)
    if p.exists():
        raise SystemExit(f"refused: {p.name} exists")
    r1 = load(DATA / ds / "v2_check.r1.json")
    rnd = 1 if r1["passes_checks"] else 2
    if rnd == 2 and not (DATA / ds / "v2_check.r2.json").exists():
        raise SystemExit("round 1 failed checks: run round 2 first (ROUTER-V2.md section 4)")
    if dec_path(ds, rnd, "heldout").exists():
        raise SystemExit("refused: held-out decisions already exist")
    cfg = router_config(ds, rnd)
    out = {"_label": f"FROZEN {LABEL[ds]} router v2 (criteria v3 round {rnd}, 150-item dev tier map) before any "
                     "held-out decision or routed answer. Do not edit.",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "router_config_sha256": hh.config_hash(cfg),
           "router": cfg}
    save(p, out)
    print(json.dumps({"ds": ds, "round": rnd, "sha": out["router_config_sha256"],
                      "policy": {k: v["policy"] for k, v in cfg["policy_by_predicted_type"].items()}}))


def load_frozen(ds):
    fz = load(frozen_path(ds))
    if hh.config_hash(fz["router"]) != fz["router_config_sha256"]:
        raise SystemExit("frozen v2 edited (hash mismatch)")
    return fz


def route_cell(fz, pred):
    p = fz["router"]["policy_by_predicted_type"].get(pred)
    return C.STRONG if p is None or p["policy"] == "always_large" else C.LUNA


# ------------------------------------------------------------------ routed held-out from cache ($0)
def route(ds):
    fz = load_frozen(ds)
    rnd = fz["router"]["criteria_round"]
    s = ho_set(ds)
    dec = load(dec_path(ds, rnd, "heldout"))
    lu, op = load(arm_path(ds, s, "luna")), load(arm_path(ds, s, "opus"))
    p = arm_path(ds, s, "routed_v2")
    if p.exists():
        raise SystemExit("refused: routed_v2 exists; held-out runs once")
    out = {}
    for r in rows(s):
        i = r["id"]
        cell = route_cell(fz, dec[i]["pred"])
        src = op[i] if cell == C.STRONG else lu[i]
        if src.get("cell") != cell:
            raise SystemExit(f"{i}: cached answer cell {src.get('cell')} != {cell}")
        out[i] = {**src, "cell": cell, "pred": dec[i]["pred"], "conf": dec[i]["conf"],
                  "decider_latency_ms": dec[i]["latency_ms"], "reused_from": "opus" if cell == C.STRONG else "luna",
                  "router_config_sha256": fz["router_config_sha256"]}
    save(p, out)
    print(f"{ds}: routed_v2 {dict(Counter(v['cell'] for v in out.values()))}")


def wilson(q, n, z=1.96):
    c = (q + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [c - h, c + h]


def analyse(ds, boot=2000):
    from routing_demo.routers.per_type import frontier as fr
    s = ho_set(ds)
    rws = {r["id"]: r for r in rows(s)}
    arms = {"luna": "luna", "opus": "opus", "sonnet": "sonnet", "routed_v2": "routed_v2"}
    recs = {a: load(arm_path(ds, s, f)) for a, f in arms.items()}
    v1p = arm_path(ds, s, "routed" if ds != "arc" else "routed.arc_v2")
    if v1p.exists():
        recs["routed_v1"] = load(v1p)
    ids = sorted(rws)
    if ds == "bcb":
        ids = scorable(ds, s, ids)
    per = {a: {i: (int(bool(d[i]["pass"])), d[i]["cost_usd"], d[i]["latency_ms"], False) for i in ids}
           for a, d in recs.items()}
    fz = load_frozen(ds)
    res = {"_label": f"{s}: router v2 (frozen {fz['router_config_sha256'][:12]}), routed v2 assembled from cached "
                     "held-out Luna/Opus answers", "dataset": ds, "n": len(ids),
           "router_v2_sha256": fz["router_config_sha256"], "criteria_round": fz["router"]["criteria_round"],
           "arms": {}, "paired": {},
           "routing_split_v2": {"pred": dict(Counter(recs["routed_v2"][i]["pred"] for i in ids)),
                                "cell": dict(Counter(recs["routed_v2"][i]["cell"] for i in ids))},
           "decider_latency_ms_p50": st.median(recs["routed_v2"][i]["decider_latency_ms"] for i in ids)}
    if "routed_v1" in recs:
        res["routing_split_v1"] = {"cell": dict(Counter(recs["routed_v1"][i]["cell"] for i in ids))}
    for a, d in recs.items():
        mt = fr.metrics(per[a], ids)
        q = mt["quality"]
        res["arms"][a] = {"pass_rate": q, "pass": sum(x[0] for x in per[a].values()), "wilson95": wilson(q, len(ids)),
                          "answers_usd": sum(d[i]["cost_usd"] for i in ids), "p50_ms": mt["p50_ms"],
                          "p95_ms": mt["p95_ms"]}
    for rt in [x for x in ("routed_v2", "routed_v1") if x in recs]:
        for ref in ("luna", "sonnet", "opus"):
            b = fr.boot_point(per[rt], per[ref], ids, boot)
            res["paired"][f"{rt}_vs_{ref}"] = {**fr.rel_to(fr.metrics(per[rt], ids), fr.metrics(per[ref], ids)),
                                               "ci95": b}
    if "routed_v1" in recs:
        b = fr.boot_point(per["routed_v2"], per["routed_v1"], ids, boot)
        res["paired"]["routed_v2_vs_routed_v1"] = {**fr.rel_to(fr.metrics(per["routed_v2"], ids),
                                                               fr.metrics(per["routed_v1"], ids)), "ci95": b}
    out = DATA / ds / f"{s}.result.v2.json"
    save(out, res)
    a = res["arms"]
    print(f"{ds}: luna {a['luna']['pass_rate']:.3f} sonnet {a['sonnet']['pass_rate']:.3f} opus {a['opus']['pass_rate']:.3f} "
          f"v1 {a.get('routed_v1', {}).get('pass_rate', float('nan')):.3f} v2 {a['routed_v2']['pass_rate']:.3f} "
          f"to_opus {res['routing_split_v2']['cell']}")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["seed", "project", "collect", "derive", "bundle", "ingest", "check", "freeze",
                                    "route", "analyse"])
    ap.add_argument("--ds", choices=DS)
    ap.add_argument("--arm", choices=CHEAP_ARMS)
    ap.add_argument("--round", type=int, default=1, choices=(1, 2))
    ap.add_argument("--stage", choices=("dev", "heldout"))
    ap.add_argument("--dest")
    ap.add_argument("--decisions")
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=0.0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.cmd == "project":
        project([a.ds] if a.ds else DS)
    elif a.cmd == "seed":
        seed(a.ds)
    elif a.cmd == "collect":
        collect(a.ds, a.arm, a.confirm_paid, a.cap_usd, a.workers)
    elif a.cmd == "derive":
        derive(a.ds, a.round, a.confirm_paid)
    elif a.cmd == "bundle":
        bundle(a.ds, a.round, a.stage, a.dest)
    elif a.cmd == "ingest":
        ingest(a.ds, a.round, a.stage, a.decisions)
    elif a.cmd == "check":
        check(a.ds, a.round)
    elif a.cmd == "freeze":
        freeze(a.ds)
    elif a.cmd == "route":
        route(a.ds)
    else:
        analyse(a.ds)


if __name__ == "__main__":
    main()
