"""Generic-prompt matrix on DEV (Luca 2026-10-31 23:02: cap $200, agreements for Luna 5.6 / Luna 6 / Haiku 4.5 /
Sonnet 5.5 / Terra 5.6, generic prompt as drafted, full matrix on dev). Refuses any set but dev.

One system prompt (config generic_matrix.system_prompt), identical for every model and request type. Per cell
(model x reasoning level) every dev item gets: the answer (latency measured on the answer call only, fixed worker
count), GPT-5.6 Sol's reference-based verdict, Ministral 3 14B's label-free verdict (the small-judge candidate) and,
for OpenAI-family answerers (Sol, Lunas, Terra: Sol's own family), DeepSeek V3.2's verdict with Sol's prompt.

  uv run python -m routing_demo.harness.generic_matrix smoke --confirm-paid      # 1 call per cell (cents): request shape + tokens
  uv run python -m routing_demo.harness.generic_matrix estimate                  # re-estimate from the smoke tokens ($0)
  uv run python -m routing_demo.harness.generic_matrix run --cells all --confirm-paid [--workers 6]
  uv run python -m routing_demo.harness.generic_matrix report                    # per-cell table, gates, router replay, CV ($0)

Addendum cells (config generic_matrix.addendum_models, e.g. Haiku 5.5 added 2026-11-29) are kept OUT of the 26-cell
analyses (cells(), report, frontier, router replay). They run through the same answer / Sol / Ministral pipeline:

  uv run python -m routing_demo.harness.generic_matrix smoke --cells haiku-5.5 --confirm-paid       # -> smoke.addendum.json
  uv run python -m routing_demo.harness.generic_matrix addendum-estimate --cap-usd 5                 # ($0) -> estimate.addendum.json
  uv run python -m routing_demo.harness.generic_matrix run --cells haiku-5.5:off --cap-usd 5 --confirm-paid
  uv run python -m routing_demo.harness.generic_matrix latency --cells haiku-5.5:off --cap-usd 0.5 --confirm-paid
  uv run python -m routing_demo.harness.generic_matrix addendum-report                               # ($0) -> addendum.report.{json,md}
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.core import evalsets
from routing_demo.core import models
from routing_demo.core.models import CONFIG

G = CONFIG["generic_matrix"]
DIR = evalsets.DATA_DIR / "generic"
SMOKE = DIR / "smoke.json"
EST = DIR / "estimate.calibrated.json"
SMOKE_ADD = DIR / "smoke.addendum.json"
EST_ADD = DIR / "estimate.addendum.json"
ADD_STATE = DIR / "addendum.spend.json"     # ledger total at the start of the addendum work + its hard cap
DEV_N = {"faq": 120, "extraction": 80, "reasoning": 80, "out_of_scope": 80}
HARD_MARGIN = 3.0        # stop new items when ledger + this would pass the cap (parallel in-flight calls)
OPENAI = "OpenAI"


def mods() -> dict:
    return {m["key"]: m for m in G["models"] + G.get("addendum_models", [])}


def cells() -> list[tuple[dict, str]]:
    """The 26 original cells. Addendum cells are NOT included (see addendum_cells)."""
    return [(m, lv) for m in G["models"] for lv in m["reasoning"]["levels"]]


def addendum_cells() -> list[tuple[dict, str]]:
    return [(m, lv) for m in G.get("addendum_models", []) for lv in m["reasoning"]["levels"]]


def select(spec: str, pool: list | None = None) -> list[tuple[dict, str]]:
    """Cells matching a --cells spec ('all' = the 26 original cells; otherwise comma-separated cell names or model
    keys, addendum cells included)."""
    if spec == "all":
        return cells()
    want = spec.split(",")
    return [c for c in (pool or cells() + addendum_cells()) if cell_name(*c) in want or c[0]["key"] in want]


def is_addendum(m: dict) -> bool:
    return any(m["key"] == a["key"] for a in G.get("addendum_models", []))


def cell_name(m: dict, lv: str) -> str:
    return f"{m['key']}:{lv}"


def shapes(m: dict, lv: str) -> list[tuple[dict, dict]]:
    """Candidate (inferenceConfig, additionalModelRequestFields) for this cell, first = preferred. Smoke tries them in
    order and keeps the first accepted one (a rejected request is not billed)."""
    cap = G["max_tokens_by_level"][lv]
    c = m["reasoning"]["control"]
    if c == "none":
        return [({"maxTokens": cap, "temperature": 0}, {})]
    if c == "openai_effort":
        return [({"maxTokens": cap}, {"reasoning": {"effort": lv}}),
                ({"maxTokens": cap}, {"reasoning_effort": lv})]
    if c == "anthropic_budget":
        if lv == "off":
            return [({"maxTokens": cap, "temperature": 0}, {})]
        b = int(lv.split("_")[1])
        return [({"maxTokens": cap}, {"thinking": {"type": "enabled", "budget_tokens": b}})]
    if c == "anthropic_effort":
        if lv == "off":     # adaptive-thinking models that can turn thinking off (e.g. Haiku 5.5)
            return [({"maxTokens": cap, "temperature": 0}, {"thinking": {"type": "disabled"}}),
                    ({"maxTokens": cap}, {"thinking": {"type": "disabled"}})]
        return [({"maxTokens": cap}, {"output_config": {"effort": lv}}),
                ({"maxTokens": cap}, {"thinking": {"type": "adaptive"}, "output_config": {"effort": lv}})]
    raise ValueError(c)


def answer(m: dict, lv: str, text: str, shape: tuple[dict, dict] | None = None, cl=None) -> dict:
    models.check_budget(HARD_MARGIN, f"call to {m['id']}")
    inf, extra = shape or tuple(smoke_ok()[cell_name(m, lv)]["shape"])
    kw = {"modelId": m["id"], "system": [{"text": G["system_prompt"]}],
          "messages": [{"role": "user", "content": [{"text": text}]}], "inferenceConfig": inf}
    if extra:
        kw["additionalModelRequestFields"] = extra
    t_start = time.time()
    t0 = time.perf_counter()
    r = (cl or models.client()).converse(**kw)
    lat = (time.perf_counter() - t0) * 1000
    content = r["output"]["message"]["content"]
    out = "".join(x.get("text", "") for x in content if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = (tin * m["in"] + tout * m["out"]) / 1e6
    models.record_spend(m["id"], usd, os.environ.get("DEMO_STEP", f"generic.{m['key']}.{lv}.dev"), tin, tout)
    return {"text": out, "in": tin, "out": tout, "cost_usd": usd, "latency_ms": round(lat, 1), "t_start": t_start,
            "server_latency_ms": r.get("metrics", {}).get("latencyMs"),
            "retries": r.get("ResponseMetadata", {}).get("RetryAttempts", 0), "stop": r.get("stopReason"),
            "has_reasoning_block": any("reasoningContent" in x for x in content)}


_SMOKE: dict | None = None


def smoke_ok() -> dict:
    global _SMOKE
    if _SMOKE is None:
        if not SMOKE.exists():
            raise SystemExit("refused: run `generic_matrix.py smoke --confirm-paid` first")
        sm = json.loads(SMOKE.read_text())["cells"]
        if SMOKE_ADD.exists():
            sm = {**sm, **json.loads(SMOKE_ADD.read_text())["cells"]}
        _SMOKE = sm     # assign once, merged (worker threads may call this concurrently)
    return _SMOKE


def dev_rows() -> list[dict]:
    return evalsets.load("dev")


def smoke_item() -> dict:
    """One fixed dev reasoning item (reasoning answers are the longest, so tokens calibrate conservatively)."""
    return sorted((r for r in dev_rows() if r["slice"] == "reasoning"), key=lambda r: r["id"])[0]


def smoke(confirm: bool, spec: str = "all") -> None:
    if not confirm:
        raise SystemExit("refused: PAID (cents). Re-run with --confirm-paid.")
    DIR.mkdir(parents=True, exist_ok=True)
    add = spec != "all"
    if add and not all(is_addendum(m) for m, _ in select(spec)):
        raise SystemExit("refused: a partial smoke is only for addendum cells (smoke.json holds the 26 original cells)")
    os.environ["DEMO_STEP"] = "generic.smoke.addendum.dev" if add else "generic.smoke.dev"
    r = smoke_item()
    res = {"item": r["id"], "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cells": {}}
    if add and SMOKE_ADD.exists():
        res["cells"] = json.loads(SMOKE_ADD.read_text())["cells"]
    for m, lv in (select(spec) if add else cells()):
        rec = {"tried": []}
        for sh in shapes(m, lv):
            try:
                a = answer(m, lv, r["prompt"], sh)
                v = models.judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"))
                rec.update(ok=True, shape=list(sh), **{k: a[k] for k in ("in", "out", "cost_usd", "latency_ms", "stop",
                                                                         "has_reasoning_block", "retries")},
                           sol_pass=v["pass"], text=a["text"][:300])
                break
            except SystemExit:
                raise
            except Exception as e:     # noqa: BLE001 -- record and try the next documented shape
                rec["tried"].append({"shape": list(sh), "error": f"{type(e).__name__}: {str(e)[:300]}"})
        rec.setdefault("ok", False)
        res["cells"][cell_name(m, lv)] = rec
        print(f"{cell_name(m, lv):26s} {'OK ' if rec['ok'] else 'FAIL'} "
              + (f"in {rec['in']} out {rec['out']} {rec['latency_ms']:.0f} ms stop={rec['stop']} sol={rec['sol_pass']}"
                 if rec["ok"] else rec["tried"][-1]["error"][:160]), flush=True)
    (SMOKE_ADD if add else SMOKE).write_text(json.dumps(res, indent=1) + "\n")
    print(f"ledger now ${models.spent_usd():.2f}")


# ------------------------------------------------------------------ calibrated estimate ($0)
def estimate(cell_list: list | None = None, path=None, cap_usd: float | None = None) -> dict:
    """cell_list/path/cap_usd: the addendum estimate (addendum-estimate). cap_usd = the addendum's own hard cap on
    NEW spend since ADD_STATE's ledger start; `fits` then means total x 1.25 <= cap - spend so far."""
    from routing_demo.harness import candidates as cd
    tok = cd.measured()
    sm = smoke_ok()
    jc, ljc, xc = CONFIG["judge"], CONFIG["learning_judge"], CONFIG["cross_family_check"]
    rows, tot = [], 0.0
    for m, lv in (cell_list or cells()):
        s = sm[cell_name(m, lv)]
        if not s["ok"]:
            rows.append({"cell": cell_name(m, lv), "ok": False})
            continue
        proxy = "small" if m["class"] == "small" else "large"
        c = 0.0
        for sl, n in DEV_N.items():
            t = tok[sl][proxy]
            # input: generic system prompt + this item's text; use the smoke input minus the smoke item text as the
            # fixed part, plus the slice's measured request length (from the recorded run, minus its system prompt)
            out = max(s["out"], t["out"])
            tin = s["in"] if sl == "reasoning" else max(s["in"], t["in"])
            c += n * (tin * m["in"] + out * m["out"]) / 1e6
            jin = t["j_in"] + max(0, out - t["out"])        # judge sees the (longer) answer; reasoning is not shown
            c += n * (jin * jc["in"] + t["j_out"] * jc["out"]) / 1e6
            c += n * (t["lj_in"] * ljc["in"] + t["lj_out"] * ljc["out"]) / 1e6
            if m["family"] == OPENAI:
                c += n * (jin * xc["in"] + xc.get("est_output_tokens", 66) * xc["out"]) / 1e6
        rows.append({"cell": cell_name(m, lv), "ok": True, "smoke_out": s["out"], "est_usd": c})
        tot += c
    spent, cap = models.spent_usd(), models.budget_usd()
    res = {"_label": "ESTIMATE from 1 smoke call per cell: output tokens per answer = max(smoke output on a reasoning "
                     "item, recorded visible output for the slice); judges from recorded dev means.",
           "rows": rows, "total": tot, "total_with_margin_25pct": tot * 1.25, "spent": spent, "cap": cap,
           "remaining": cap - spent, "fits": spent + tot * 1.25 + HARD_MARGIN <= cap}
    if cap_usd is not None:
        new = add_spent()
        res.update(addendum_cap=cap_usd, addendum_spent=new, addendum_remaining=cap_usd - new,
                   fits=new + tot * 1.25 <= cap_usd)
    (path or EST).write_text(json.dumps(res, indent=1) + "\n")
    for r in rows:
        print(f"{r['cell']:26s} " + (f"smoke out {r['smoke_out']:5d}  est ${r['est_usd']:.2f}" if r["ok"] else "SMOKE FAILED"))
    print(f"total ${tot:.2f} (x1.25 = ${tot * 1.25:.2f}); spent ${spent:.2f}; cap ${cap:.2f}; fits={res['fits']}")
    return res


# ------------------------------------------------------------------ the paid pass
def out_path(m: dict, lv: str):
    return DIR / f"{m['key']}.{lv}.dev.json"


def add_state() -> dict:
    if not ADD_STATE.exists():
        raise SystemExit(f"refused: no {ADD_STATE.name} (ledger start + cap of the addendum work)")
    return json.loads(ADD_STATE.read_text())


def add_spent() -> float:
    """New ledger spend since the addendum work started."""
    return models.spent_usd() - add_state()["ledger_start_usd"]


def run_cell(m: dict, lv: str, workers: int, cap_usd: float | None = None) -> None:
    """cap_usd (addendum cells): hard cap on NEW spend since ADD_STATE's ledger start; no new item starts once the
    spend is within ADD_MARGIN of it (in-flight items finish)."""
    from routing_demo.routers.per_type import learning_judge
    from routing_demo.routers.per_type import simulate
    os.environ["DEMO_STEP"] = f"generic.{m['key']}.{lv}.dev"
    dec = json.loads(simulate.DYN_DECISIONS["dev"].read_text())
    rows = dev_rows()
    p = out_path(m, lv)
    done = json.loads(p.read_text()) if p.exists() else {}
    xc = CONFIG["cross_family_check"]

    def one(r):
        if cap_usd is not None and add_spent() > cap_usd - ADD_MARGIN:
            raise SystemExit(f"stopped {cell_name(m, lv)}: addendum spend ${add_spent():.2f} within ${ADD_MARGIN} of "
                             f"the ${cap_usd:.2f} cap")
        ty = dec[r["id"]]["pred"]
        a = answer(m, lv, r["prompt"])
        v = models.judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"))
        lj = learning_judge.judge(r["prompt"], a["text"], ty)
        e = {**a, "slice": r["slice"], "pred": ty, "pass": v["pass"], "reason": v.get("reason"),
             "judge_cost_usd": v.get("judge_cost_usd"), "judge_in": v.get("judge_input_tokens"),
             "lj_pass": lj["pass"], "lj_cost_usd": lj["cost_usd"]}
        if m["family"] == OPENAI:
            x = models.judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
            e["cross_pass"], e["cross_cost_usd"], e["cross_reason"] = x["pass"], x.get("judge_cost_usd"), x.get("reason")
        return r["id"], e

    work = [r for r in rows if r["id"] not in done]
    errors = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(one, r) for r in work]
        try:
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    k, e = f.result()
                    done[k] = e
                except SystemExit:
                    raise
                except Exception as ex:   # noqa: BLE001 -- keep going; the item stays missing and is re-run later
                    errors += 1
                    print(f"  {cell_name(m, lv)} error: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
                    if errors > 25:
                        raise SystemExit(f"stopped {cell_name(m, lv)}: {errors} errors") from ex
                if i % 40 == 0:
                    p.write_text(json.dumps(done, indent=1))
                    print(f"  {cell_name(m, lv)} {len(done)}/360 ledger ${models.spent_usd():.2f}", flush=True)
        except SystemExit:
            for g in futs:
                g.cancel()
            raise
        finally:
            p.write_text(json.dumps(done, indent=1))
    q = sum(bool(e["pass"]) for e in done.values()) / max(1, len(done))
    print(f"{cell_name(m, lv)} done {len(done)}/360 Sol pass {q:.1%} answers ${sum(e['cost_usd'] for e in done.values()):.2f} "
          f"{time.time() - t0:.0f}s errors {errors} ledger ${models.spent_usd():.2f}", flush=True)


ADD_MARGIN = 0.05   # addendum: stop starting new items this close to the cap (6 in-flight items cost < $0.03)


def run(spec: str, confirm: bool, workers: int, set_name: str = "dev", cap_usd: float | None = None) -> None:
    if not confirm:
        raise SystemExit("refused: PAID pass. Re-run with --confirm-paid only after Luca's explicit OK.")
    if set_name != "dev":
        raise SystemExit("refused: the generic matrix runs on DEV only")
    sm = smoke_ok()
    want = select(spec)
    if want and all(is_addendum(m) for m, _ in want):
        if cap_usd is None or cap_usd > add_state()["cap_usd"]:
            raise SystemExit("refused: addendum cells need --cap-usd <= the cap in " + ADD_STATE.name)
        if not EST_ADD.exists():
            raise SystemExit("refused: no addendum estimate (generic_matrix.py addendum-estimate)")
        est = {r["cell"]: r for r in json.loads(EST_ADD.read_text())["rows"]}
        for m, lv in want:
            c = cell_name(m, lv)
            if not sm.get(c, {}).get("ok"):
                print(f"skip {c}: smoke failed")
                continue
            need = est[c]["est_usd"] * 1.25
            if out_path(m, lv).exists() and len(json.loads(out_path(m, lv).read_text())) >= sum(DEV_N.values()):
                print(f"skip {c}: complete")
                continue
            if add_spent() + need > cap_usd:
                raise SystemExit(f"stopped before {c}: addendum spend ${add_spent():.2f} + estimate x1.25 ${need:.2f} "
                                 f"> cap ${cap_usd:.2f}")
            run_cell(m, lv, workers, cap_usd)
        return
    if any(is_addendum(m) for m, _ in want):
        raise SystemExit("refused: do not mix addendum cells with the original cells in one run")
    if not EST.exists() or not json.loads(EST.read_text())["fits"]:
        raise SystemExit("refused: no calibrated estimate, or it does not fit the cap (generic_matrix.py estimate)")
    for m, lv in want:
        if not sm[cell_name(m, lv)]["ok"]:
            print(f"skip {cell_name(m, lv)}: smoke failed")
            continue
        run_cell(m, lv, workers)


# ------------------------------------------------------------------ clean latency pass (answers only, PAID, capped)
LAT_DIR = DIR / "latency"
LAT_PER_SLICE = 20
LAT_WARMUP = 10


def latency_sample(per_slice: int = LAT_PER_SLICE, warmup: int = LAT_WARMUP) -> tuple[list[str], list[str]]:
    """Fixed seeded dev sample: per_slice items per slice (measured) + `warmup` other dev items (sent first, discarded).
    Same items, same order, for every cell."""
    import random
    rnd = random.Random("20261101:latency")
    rows = sorted(dev_rows(), key=lambda r: r["id"])
    sample = []
    for sl in DEV_N:
        g = [r["id"] for r in rows if r["slice"] == sl]
        sample += sorted(rnd.sample(g, per_slice))
    rest = [r["id"] for r in rows if r["id"] not in set(sample)]
    return sample, sorted(rnd.sample(rest, warmup))


def latency_estimate(sample: list, warm: list) -> dict:
    """Expected answer cost of the pass from the recorded dev answers of the same items (no call)."""
    out = {}
    for m, lv in cells() + addendum_cells():
        d = load_cell(m, lv) or {}
        out[cell_name(m, lv)] = sum(d[i]["cost_usd"] for i in sample + warm if i in d)
    return out


def latency_pass(confirm: bool, workers: int, cap_usd: float, spec: str = "all") -> None:
    """Tech-e-lla latency rules on a clean pass: ONE cell at a time (nothing else running), the same `workers` client
    concurrency for every cell, us-east-1 runtime endpoint, `LAT_WARMUP` warm-up calls per cell sent first and
    discarded, answers only (no judge calls), p50 / p95 only. Resumable per cell."""
    if not confirm:
        raise SystemExit("refused: PAID latency pass; needs --confirm-paid")
    sample, warm = latency_sample()
    est = latency_estimate(sample, warm)
    want = select(spec)
    tot = sum(est[cell_name(*c)] for c in want)
    print(f"latency pass: {len(want)} cells x ({len(warm)} warm-up + {len(sample)} measured), expected ${tot:.2f} "
          f"(cap ${cap_usd:.2f})", flush=True)
    if tot * 1.3 > cap_usd:
        raise SystemExit(f"refused: expected ${tot:.2f} x 1.3 exceeds the pass cap ${cap_usd:.2f}")
    if any(is_addendum(m) for m, _ in want):
        st = add_state()
        if add_spent() + cap_usd > st["cap_usd"]:
            raise SystemExit(f"refused: addendum spend ${add_spent():.2f} + latency cap ${cap_usd:.2f} > "
                             f"addendum cap ${st['cap_usd']:.2f}")
    LAT_DIR.mkdir(exist_ok=True)
    rows = {r["id"]: r for r in dev_rows()}
    start = models.spent_usd()
    for m, lv in want:
        p = LAT_DIR / f"{m['key']}.{lv}.json"
        if p.exists() and json.loads(p.read_text()).get("complete"):
            continue
        os.environ["DEMO_STEP"] = f"generic.latency.{m['key']}.{lv}.dev"
        cl = models.client()
        rec: dict = {}
        for ids, kind in ((warm, "warmup"), (sample, "measured")):
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {pool.submit(answer, m, lv, rows[i]["prompt"], None, cl): i for i in ids}
                for f in as_completed(futs):
                    if models.spent_usd() - start > cap_usd:
                        raise SystemExit(f"stopped: latency pass spent more than ${cap_usd:.2f}")
                    a = f.result()
                    rec[futs[f]] = {"kind": kind, "latency_ms": a["latency_ms"], "t_start": a["t_start"],
                                    "out": a["out"], "cost_usd": a["cost_usd"], "retries": a["retries"], "stop": a["stop"]}
        ms_ = [v["latency_ms"] for v in rec.values() if v["kind"] == "measured"]
        p.write_text(json.dumps({"complete": True, "workers": workers, "region": models.client().meta.region_name,
                                 "items": rec}, indent=1))
        print(f"  {cell_name(m, lv)} p50 {pct(ms_, .5) / 1000:.2f}s p95 {pct(ms_, .95) / 1000:.2f}s "
              f"retried {sum(1 for v in rec.values() if v['retries'])} pass spend ${models.spent_usd() - start:.2f}",
              flush=True)


def clean_latency(key: str, lv: str) -> dict | None:
    """{rid: latency ms} of the measured items of the clean pass for this cell, or None."""
    p = LAT_DIR / f"{key}.{lv}.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    if not d.get("complete"):
        return None
    return {k: v["latency_ms"] for k, v in d["items"].items() if v["kind"] == "measured"}


def latency_source() -> str:
    """'clean' if every cell has a complete clean latency pass, else 'matrix' (the concurrent matrix run, flagged)."""
    return "clean" if all(clean_latency(m["key"], lv) for m, lv in cells()) else "matrix"


def apply_latency(key: str, lv: str, d: dict) -> tuple[dict, set]:
    """-> ({rid: latency ms}, excluded ids). clean: measured-sample latencies, every other id excluded from latency.
    matrix: the matrix run's latencies, first WARMUP_N per cell excluded."""
    c = clean_latency(key, lv)
    if latency_source() == "clean" and c is not None:   # addendum cells without a clean pass fall back below
        return {r: c.get(r, 0.0) for r in d}, {r for r in d if r not in c}
    return {r: e["latency_ms"] for r, e in d.items()}, warmup_ids(d)


# ------------------------------------------------------------------ symmetric DeepSeek check (PAID, capped; Luca 2026-11-01 00:51)
SYM_DIR = DIR / "cross_sym"


def sym_path(m: dict, lv: str):
    return SYM_DIR / f"{m['key']}.{lv}.dev.json"


def sym_cells() -> list:
    """Non-OpenAI cells: their dev answers had only a Sol verdict."""
    return [(m, lv) for m, lv in cells() if m["family"] != OPENAI]


def sym_calibration() -> float:
    """Measured DeepSeek cost / (Sol judge input tokens x DeepSeek input price + est output) on the OpenAI cells."""
    xc = CONFIG["cross_family_check"]
    num = den = 0.0
    for m, lv in cells():
        if m["family"] != OPENAI:
            continue
        for e in (load_cell(m, lv) or {}).values():
            if e.get("cross_cost_usd") is not None and e.get("judge_in"):
                num += e["cross_cost_usd"]
                den += (e["judge_in"] * xc["in"] + xc.get("est_output_tokens", 66) * xc["out"]) / 1e6
    return num / den if den else 1.0


def sym_estimate() -> dict:
    """$0. Per cell: sum over answers still lacking a DeepSeek verdict of (Sol judge input tokens x DeepSeek price +
    est output), x the calibration ratio measured on the OpenAI cells. Worst case = 1200 output tokens per call."""
    xc = CONFIG["cross_family_check"]
    k = sym_calibration()
    rows, typ, worst = {}, 0.0, 0.0
    for m, lv in sym_cells():
        d = load_cell(m, lv) or {}
        have = json.loads(sym_path(m, lv).read_text()) if sym_path(m, lv).exists() else {}
        todo = [e for r, e in d.items() if r not in have]
        t = sum((e["judge_in"] * xc["in"] + xc.get("est_output_tokens", 66) * xc["out"]) / 1e6 for e in todo) * k
        w = sum((e["judge_in"] * xc["in"] + xc["max_tokens"] * xc["out"]) / 1e6 for e in todo)
        rows[cell_name(m, lv)] = {"todo": len(todo), "typical": t, "worst": w}
        typ += t
        worst += w
    return {"calibration": k, "rows": rows, "typical": typ, "worst": worst}


def sym_pass(confirm: bool, workers: int, cap_usd: float) -> None:
    if not confirm:
        raise SystemExit("refused: PAID DeepSeek pass; needs --confirm-paid")
    est = sym_estimate()
    print(f"symmetric DeepSeek pass: {sum(r['todo'] for r in est['rows'].values())} answers, expected "
          f"${est['typical']:.2f} (calibration x{est['calibration']:.2f}; worst ${est['worst']:.2f}); cap ${cap_usd:.2f}",
          flush=True)
    if est["typical"] * 1.3 > cap_usd:
        raise SystemExit("refused: expected x 1.3 exceeds the step cap")
    if models.spent_usd() + est["typical"] * 1.3 + HARD_MARGIN > models.budget_usd():
        raise SystemExit("refused: would not fit the ledger cap")
    xc = CONFIG["cross_family_check"]
    rows = {r["id"]: r for r in dev_rows()}
    SYM_DIR.mkdir(exist_ok=True)
    start = models.spent_usd()
    for m, lv in sym_cells():
        p = sym_path(m, lv)
        have = json.loads(p.read_text()) if p.exists() else {}
        d = load_cell(m, lv) or {}
        todo = [r for r in d if r not in have]
        os.environ["DEMO_STEP"] = f"generic.crosssym.{m['key']}.{lv}.dev"

        def one(rid):
            r = rows[rid]
            x = models.judge(r["prompt"], d[rid]["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
            return rid, {"cross_pass": x["pass"], "cross_cost_usd": x.get("judge_cost_usd"), "cross_reason": x.get("reason")}

        errors = 0
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(one, r) for r in todo]
                for f in as_completed(futs):
                    if models.spent_usd() - start > cap_usd:
                        for g in futs:
                            g.cancel()
                        raise SystemExit(f"stopped: symmetric pass spent more than ${cap_usd:.2f}")
                    try:
                        k, v = f.result()
                        have[k] = v
                    except SystemExit:
                        raise
                    except Exception as ex:   # noqa: BLE001
                        errors += 1
                        print(f"  {cell_name(m, lv)} error: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
                        if errors > 25:
                            raise SystemExit("stopped: too many errors") from ex
        finally:
            p.write_text(json.dumps(have, indent=1))
        print(f"  {cell_name(m, lv)} {len(have)}/{len(d)} DeepSeek pass {sum(v['cross_pass'] for v in have.values()) / max(1, len(have)):.1%} "
              f"pass spend ${models.spent_usd() - start:.2f} ledger ${models.spent_usd():.2f}", flush=True)


def sym_merge(m: dict, lv: str, d: dict) -> dict:
    p = sym_path(m, lv)
    if not p.exists():
        return d
    x = json.loads(p.read_text())
    return {r: ({**e, **x[r]} if r in x else e) for r, e in d.items()}


# ------------------------------------------------------------------ Opus 5.5 as second judge: ESTIMATE only ($0)
def opus_judge_estimate(thinking=(0, 150, 300), per_cell: int | None = None) -> dict:
    """Re-judging the cached dev answers with Opus 5.5 (us. profile, config models.large price). Input tokens = the
    Sol judge's recorded input tokens (tokenizer difference not measured); output = Sol's recorded verdict output
    tokens + an ASSUMED thinking overhead; worst = input x 1.3 and 1,200 output tokens per verdict."""
    op = CONFIG["models"]["large"]
    j = CONFIG["judge"]
    ins, outs = [], []
    for m, lv in cells():
        es = list((load_cell(m, lv) or {}).values())
        for e in es:
            ins.append(e["judge_in"])
            outs.append(max(0.0, (e["judge_cost_usd"] - e["judge_in"] * j["in"] / 1e6) / (j["out"] / 1e6)))
    n = len(ins)
    f = (per_cell * len(cells()) / n) if per_cell else 1.0
    I, O = sum(ins), sum(outs)
    res = {"_label": "ESTIMATE ($0), not run", "answers": n, "scale": f, "price": [op["in"], op["out"]],
           "sol_judge_in_mean": I / n, "sol_judge_out_mean": O / n,
           "typical_by_thinking": {t: f * (I * op["in"] + (O + t * n) * op["out"]) / 1e6 for t in thinking},
           "worst": f * (I * 1.3 * op["in"] + 1200 * n * op["out"]) / 1e6}
    return res


# ------------------------------------------------------------------ analysis ($0)
def load_cell(m: dict, lv: str) -> dict | None:
    p = out_path(m, lv)
    d = json.loads(p.read_text()) if p.exists() else None
    if d is not None and VERDICT == "symmetric" and m["family"] != OPENAI:
        d = sym_merge(m, lv, d)   # symmetric SENSITIVITY view only; the frozen (final) view never sees these
    if d is not None and VERDICT in ("opus", "sol_and_opus", "sol_or_opus"):
        op = DIR / "opus_judge" / f"{m['key']}.{lv}.json"
        o = json.loads(op.read_text()) if op.exists() else {}
        d = {r: {**e, "opus_pass": bool(o[r]["pass"])} for r, e in d.items() if r in o}   # missing -> cell incomplete
    return d


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


WARMUP_N = int(G.get("latency", {}).get("warmup_discard_per_cell", 10))


def warmup_ids(d: dict, n: int = WARMUP_N) -> set:
    """Tech-e-lla latency rule: the first n answer calls of a cell (by start time) are warm-up / cold calls and are
    excluded from latency percentiles (never from quality or cost). Empty if the cell has no start times."""
    xs = [(e["t_start"], rid) for rid, e in d.items() if isinstance(e, dict) and "t_start" in e]
    return {rid for _, rid in sorted(xs)[:n]}


def lat_stats(xs: list) -> dict:
    """Latency is reported as p50 and p95 only (never the mean)."""
    return {"p50_ms": pct(xs, .5), "p95_ms": pct(xs, .95), "n_latency": len(xs)}


VERDICT = "final"   # "symmetric" = every answer Sol AND DeepSeek (sensitivity, Luca 2026-11-01); "sol" = sensitivity view only (Sol verdict for every answer, no DeepSeek AND-rule); never frozen


def final_verdict(e: dict, family: str) -> bool:
    """Lower-value rule for Sol's own family: an OpenAI-family answer passes only if Sol AND DeepSeek pass it."""
    if VERDICT == "sol":
        return bool(e["pass"])
    if VERDICT in ("opus", "sol_and_opus", "sol_or_opus"):   # Opus 5.5 second-judge views (sensitivity, never frozen)
        o = e["opus_pass"]
        return o if VERDICT == "opus" else (bool(e["pass"]) and o if VERDICT == "sol_and_opus" else bool(e["pass"]) or o)
    if VERDICT == "symmetric":   # every answer must pass Sol AND DeepSeek; missing DeepSeek verdict -> error
        return bool(e["pass"]) and bool(e["cross_pass"])
    if family == OPENAI and "cross_pass" in e:
        return bool(e["pass"]) and bool(e["cross_pass"])
    return bool(e["pass"])


def cell_table(cell_list: list | None = None) -> list[dict]:
    ids = [r["id"] for r in dev_rows()]
    out = []
    for m, lv in (cell_list or cells()):
        d = load_cell(m, lv)
        if not d:
            continue
        es = [d[i] for i in ids if i in d]
        latv, warm = apply_latency(m["key"], lv, d)
        ls = [latv[i] for i in ids if i in d and i not in warm]
        row = {"cell": cell_name(m, lv), "model": m["key"], "class": m["class"], "level": lv, "n": len(es),
               "quality_final": sum(final_verdict(e, m["family"]) for e in es) / len(es),
               "quality_sol": sum(bool(e["pass"]) for e in es) / len(es),
               "cost_answers_per_360": sum(e["cost_usd"] for e in es) * 360 / len(es),
               "out_tokens_median": statistics.median(e["out"] for e in es),
               **lat_stats(ls), "warmup_excluded": len(warm),
               "retried": sum(1 for e in es if e.get("retries")), "max_tokens_stops": sum(e.get("stop") == "max_tokens" for e in es),
               "by_slice": {}}
        if m["family"] == OPENAI:
            xs = [e for e in es if "cross_pass" in e]
            row["quality_deepseek"] = sum(bool(e["cross_pass"]) for e in xs) / len(xs) if xs else None
            row["sol_vs_deepseek_agreement"] = sum(bool(e["pass"]) == bool(e["cross_pass"]) for e in xs) / len(xs) if xs else None
        for sl in DEV_N:
            ss = [e for e in es if e["slice"] == sl]
            if ss:
                row["by_slice"][sl] = {"quality_final": sum(final_verdict(e, m["family"]) for e in ss) / len(ss),
                                       **lat_stats([latv[i] for i in ids if i in d and i not in warm
                                                    and d[i]["slice"] == sl])}
        out.append(row)
    return out


def ministral_gate(complete: dict) -> dict:
    """Per Decider type, pooled over every cell's answers: Ministral agreement vs the final verdict source. vs Sol on
    all answers; vs DeepSeek on the OpenAI-family answers. Gate = min(the two) >= 0.85 and n >= min_n."""
    gcfg = CONFIG["dynamic_router"]["agreement_gate"]
    acc: dict = {}
    for (m, lv), d in complete.items():
        for e in d.values():
            a = acc.setdefault(e["pred"], {"n": 0, "agree_sol": 0, "n_cross": 0, "agree_cross": 0})
            if e["lj_pass"] is None:
                lj = False
            else:
                lj = bool(e["lj_pass"])
            a["n"] += 1
            a["agree_sol"] += lj == bool(e["pass"])
            if "cross_pass" in e:
                a["n_cross"] += 1
                a["agree_cross"] += lj == bool(e["cross_pass"])
    for a in acc.values():
        a["agreement_vs_sol"] = a["agree_sol"] / a["n"]
        a["agreement_vs_cross"] = a["agree_cross"] / a["n_cross"] if a["n_cross"] else None
        vals = [v for v in (a["agreement_vs_sol"], a["agreement_vs_cross"]) if v is not None]
        a["gate_value"] = min(vals)
        a["gate"] = a["gate_value"] >= gcfg["min_agreement"] and a["n"] >= gcfg["min_n"]
    return dict(sorted(acc.items()))


def arms_generic(complete: dict, large: tuple[str, str] = ("opus-5.5", "medium")) -> tuple[list, dict, dict]:
    """Arms for select_policy.cv_joint: cheap tier = one cell, strong tier = Opus 5.5 at its default effort (medium),
    both on the generic prompt; small judge = Ministral (its verdicts come with each cell). Arm 0 = Nova Micro.
    Judge-dependent policies (dynamic, cascade) only on the reasoning type (Luca: dynamic routing on reasoning only)
    and only if that arm's Ministral gate (min vs Sol / vs DeepSeek, per type) is open."""
    from routing_demo.routers.per_type import event_router as er
    from routing_demo.routers.per_type import select_policy as sp
    stream, dec, _, p0, st, agr = er.dev_context("dev")
    ms_ = mods()
    big = complete[(large[0], large[1])]
    arms, typ = [], None
    order = sorted(complete, key=lambda c: (c != ("nova-micro", "none"), c))
    for key, lv in order:
        if (key, lv) == large:
            continue
        m = ms_[key]
        d = complete[(key, lv)]
        bench, lj = {}, {}
        lat_s, ex_s = apply_latency(key, lv, d)
        lat_l, ex_l = apply_latency(large[0], large[1], big)
        warm = {"small": ex_s, "large": ex_l}
        latm = {"small": lat_s, "large": lat_l}
        for rid in big:
            for tier, src, fam in (("small", d, m["family"]), ("large", big, ms_[large[0]]["family"])):
                e = src[rid]
                bench[f"{rid}:{tier}"] = {"text": e["text"], "cost_usd": e["cost_usd"], "pass": final_verdict(e, fam),
                                          "warmup": rid in warm[tier],
                                          "latency_ms": latm[tier][rid], "output_tokens": e["out"], "input_tokens": e["in"],
                                          "slice": e["slice"]}
                lj[f"{rid}:{tier}"] = {"pass": bool(e["lj_pass"]), "cost_usd": e["lj_cost_usd"], "type": e["pred"]}
        rec = er.Recorded("dev", bench=bench, lj=lj)
        rec.model_id = {"small": m["id"], "large": ms_[large[0]]["id"]}
        items, typ, lat = sp.per_item((stream, dec, rec, p0, st, agr), latency=True)
        g = ministral_gate({(key, lv): d, large: big})
        gate = {t: bool(g.get(t, {}).get("gate")) and t == "reasoning" for t in sp.TYPES}
        arms.append(sp.arm(f"{key}:{lv}+ministral-3-14b:none", f"{key}:{lv}", "ministral-3-14b:none", items, gate,
                           f"generic/{key}.{lv}.dev.json"))
        arms[-1]["lat"] = lat
    return arms, typ, {"stream": stream}


def reasoning_replay(arms: list, typ: dict) -> dict:
    """Dynamic router replay restricted to requests the Decider routes as reasoning ($0)."""
    rs = [r for r, t in typ.items() if t == "reasoning"]
    out = {}
    for a in arms:
        row = {}
        for name, v in a["items"].items():
            row[name] = {"quality": sum(v[r][0] for r in rs) / len(rs), "cost": sum(v[r][1] for r in rs)}
        out[a["name"]] = {"n": len(rs), "gate_open": a["gate"].get("reasoning"), "policies": row}
    return out


def complete_cells() -> tuple[dict, list]:
    complete, missing = {}, []
    ids = {r["id"] for r in dev_rows()}
    for m, lv in cells():
        d = load_cell(m, lv)
        if d and ids <= set(d):
            complete[(m["key"], lv)] = d
        else:
            missing.append(f"{cell_name(m, lv)}: {len(d or {})}/360")
    return complete, missing


def report(freeze: bool = False, scope: str = "global") -> dict:
    from routing_demo.routers.per_type import select_policy as sp
    complete, missing = complete_cells()
    table = cell_table()
    gate = ministral_gate(complete)
    res = {"cells": table, "missing": missing, "ministral_gate_pooled": gate}
    if ("opus-5.5", "medium") in complete and ("nova-micro", "none") in complete:
        arms, typ, ctx = arms_generic(complete)
        res["reasoning_replay"] = reasoning_replay(arms, typ)
        cvr = sp.cv_joint(arms, typ, [r["id"] for r in ctx["stream"]], scope=scope)
        cvr["caveats"].append("Generic prompt for every model. Strong tier = Opus 5.5 medium (default effort); always "
                              "Opus = that cell. Judge-dependent policies only on the reasoning type. OpenAI-family "
                              "answers pass only if Sol AND DeepSeek pass them (lower-value rule).")
        res["cv"] = cvr
        (DIR / f"select_policy.generic.{scope}.json").write_text(json.dumps(cvr, indent=1) + "\n")
        (DIR / f"select_policy.generic.{scope}.md").write_text(sp.md(cvr, f"generic ({scope})"))
    if ("opus-5.5", "medium") in complete:
        # Luca 2026-10-31 23:10: no margin pick. The frontier (frontier.py) is the selection output; --freeze freezes
        # the dev-selected curve + one recommended config (the margin-based cv_joint above is kept for reference only).
        from routing_demo.routers.per_type import frontier
        fr = frontier.dev(freeze)
        res["frontier"] = {"front_4d": fr["front_4d"], "frozen_curve": fr["frozen_curve"],
                           "recommended": fr["recommended"], "frozen": fr.get("frozen")}
    (DIR / "report.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    (DIR / "report.md").write_text(report_md(res))
    print((DIR / "report.md").read_text())
    return res


def report_md(res: dict) -> str:
    L = ["## Generic-prompt matrix on dev (360 items per cell)", "",
         "Quality = final verdict (Sol; for OpenAI-family answers Sol AND DeepSeek). Cost = answer tokens only, per 360 "
         "requests. Latency = wall clock of the answer call (client side, us-east-1 runtime endpoint, 6 workers per cell; "
         "includes SDK retries); source: " + ("clean latency-only pass (one cell at a time, 10 warm-up calls discarded, "
         "80 measured dev items per cell)" if latency_source() == "clean" else "matrix run, first " + str(WARMUP_N) +
         " calls per cell excluded as warm-up (runs were concurrent)") + "; p50 / p95 only, never the mean.", "",
         "| cell | quality | Sol only | DeepSeek | answers $/360 | median out tok | p50 s | p95 s | faq | extr | reas | oos | max_tokens stops |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(res["cells"], key=lambda r: -r["quality_final"]):
        b = r["by_slice"]
        f = lambda s: f"{b[s]['quality_final']:.0%}" if s in b else "-"
        L.append(f"| {r['cell']} | **{r['quality_final']:.1%}** | {r['quality_sol']:.1%} | "
                 f"{'%.1f%%' % (100 * r['quality_deepseek']) if r.get('quality_deepseek') is not None else '-'} | "
                 f"${r['cost_answers_per_360']:.3f} | {r['out_tokens_median']:.0f} | {r['p50_ms'] / 1000:.1f} | "
                 f"{r['p95_ms'] / 1000:.1f} | {f('faq')} | {f('extraction')} | {f('reasoning')} | {f('out_of_scope')} | "
                 f"{r['max_tokens_stops']} |")
    if res["missing"]:
        L += ["", "Incomplete cells: " + "; ".join(res["missing"])]
    L += ["", "Ministral 3 14B gate, pooled over all cells (min of agreement vs Sol and vs DeepSeek):", ""]
    for t, a in res["ministral_gate_pooled"].items():
        x = "-" if a["agreement_vs_cross"] is None else f"{a['agreement_vs_cross']:.1%}"
        L.append(f"- {t}: vs Sol {a['agreement_vs_sol']:.1%} (n={a['n']}), vs DeepSeek {x} (n={a['n_cross']}) -> "
                 f"{'OPEN' if a['gate'] else 'closed'}")
    if "cv" in res:
        L += ["", "Frontier vs always-Opus: frontier.dev.md (the selection output). select_policy.generic.*.md = the "
              "older margin-based joint CV, kept for reference only (no margin is used to pick)."]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ addendum cells ($0 analysis)
def two_judges(m: dict, lv: str) -> dict:
    """Sol vs Opus 5.5 verdicts on one cell's dev answers (Opus verdicts from opus_judge.py; UNPARSEABLE excluded,
    as in opus_judge.analyse)."""
    from routing_demo.harness import opus_judge as oj
    d = load_cell(m, lv) or {}
    o = oj.load(m, lv)
    pairs = [(bool(d[r]["pass"]), bool(v["pass"])) for r, v in o.items()
             if r in d and not v["reason"].startswith("UNPARSEABLE")]
    k = oj.kappa(pairs)
    n = len(pairs)
    return {"n_two_judges": n, "opus_unparseable": sum(v["reason"].startswith("UNPARSEABLE") for v in o.values()),
            "sol_score": k.get("sol_pass"), "opus_score": k.get("opus_pass"),
            "both_score": sum(a and b for a, b in pairs) / n if n else None,
            "agreement": k.get("agree"), "kappa": k.get("kappa"),
            "sol_judge_usd_cell": sum(e.get("judge_cost_usd") or 0 for e in d.values()),
            "opus_judge_usd_cell": sum(v.get("judge_cost_usd") or 0 for v in o.values())}


def addendum_report() -> dict:
    """Section-2-style rows for the addendum cells, same definitions as cell_table(). Latency: the clean pass when the
    cell has one, else the matrix run with the first WARMUP_N calls excluded (flagged per row)."""
    st = add_state()
    rows = cell_table(addendum_cells())
    for r in rows:
        m, lv = mods()[r["model"]], r["level"]
        r["latency_source"] = "clean" if clean_latency(m["key"], lv) else "matrix"
        d = load_cell(m, lv) or {}
        r["sol_judge_usd"] = sum(e.get("judge_cost_usd") or 0 for e in d.values())
        r["ministral_usd"] = sum(e.get("lj_cost_usd") or 0 for e in d.values())
        r["thinking_answers"] = sum(bool(e.get("has_reasoning_block")) for e in d.values())
        r.update(two_judges(m, lv))
    comp = [two_judges(m, lv) | {"cell": cell_name(m, lv)} for m, lv in cells()
            if m["key"] in ("gpt-5.6-luna", "gpt-6-luna", "haiku-4.5")]
    res = {"_label": "Addendum cells (dev, generic prompt), NOT part of the 26-cell analyses. Quality = Sol verdict.",
           "ledger_start_usd": st["ledger_start_usd"], "cap_usd": st["cap_usd"], "new_spend_usd": add_spent(),
           "cells": rows, "comparison_two_judges": comp}
    (DIR / "addendum.report.json").write_text(json.dumps(res, indent=1) + "\n")
    L = [f"# Addendum cells ({st.get('added', '')})", "",
         "Same generic prompt, same 360 dev items, same Sol judging as the 26-cell matrix; Quality = Sol only for "
         "Anthropic cells. Cost = answer tokens per 360 requests. Latency p50 from the clean latency-only pass when "
         "available (else the matrix run, first 10 calls excluded).", "",
         "| Cell | Quality | Sol only | $ / 360 | p50 s | p95 s | latency source | faq | extr. | reas. | oos | max_tokens stops |"
         " answers with thinking |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        b = r["by_slice"]
        f = lambda sl: f"{b[sl]['quality_final']:.0%}" if sl in b else "-" 
        L.append(f"| {r['cell']} | {r['quality_final']:.1%} | {r['quality_sol']:.1%} | ${r['cost_answers_per_360']:.3f} | "
                 f"{r['p50_ms'] / 1000:.1f} | {r['p95_ms'] / 1000:.1f} | {r['latency_source']} | {f('faq')} | "
                 f"{f('extraction')} | {f('reasoning')} | {f('out_of_scope')} | {r['max_tokens_stops']} | "
                 f"{r['thinking_answers']} |")
    L += ["", "## Sol and Opus 5.5 as judges", "",
          "Same judge prompt (models.judge) for both; Opus 5.5 setup of opus_judge.py (us. profile, maxTokens 1200). "
          "Scores over answers with a parseable Opus verdict. Agreement = share of answers where Sol and Opus give "
          "the same verdict; kappa = Cohen's kappa. Judge cost = ledger cost of that judge's verdicts for the cell.", "",
          "| Cell | n | Sol | Opus | Sol AND Opus | agreement | kappa | Sol judge $ | Opus judge $ |",
          "|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda v, f: "-" if v is None else format(v, f)
    for r in rows + [{**c, "comparison": True} for c in comp]:
        L.append(f"| {r['cell']}{' (existing)' if r.get('comparison') else ''} | {r['n_two_judges']} | "
                 f"{fmt(r['sol_score'], '.1%')} | {fmt(r['opus_score'], '.1%')} | {fmt(r['both_score'], '.1%')} | "
                 f"{fmt(r['agreement'], '.1%')} | {fmt(r['kappa'], '.2f')} | ${r['sol_judge_usd_cell']:.3f} | "
                 f"${r['opus_judge_usd_cell']:.3f} |")
    L += ["", f"New ledger spend for the addendum: ${add_spent():.2f} of a ${st['cap_usd']:.2f} cap "
              f"(ledger start ${st['ledger_start_usd']:.2f})."]
    (DIR / "addendum.report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["smoke", "estimate", "run", "report", "latency", "sym-estimate", "sym",
                                    "opus-judge-estimate", "addendum-estimate", "addendum-report"])
    ap.add_argument("--cap-usd", type=float, default=None, help="step cap (default $10; addendum run: required)")
    ap.add_argument("--cells", default="all")
    ap.add_argument("--set", default="dev")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--scope", default="global", choices=["global", "per_type"])
    a = ap.parse_args()
    if a.set != "dev":
        raise SystemExit("refused: DEV only")
    cap = 10.0 if a.cap_usd is None else a.cap_usd
    if a.cmd == "smoke":
        smoke(a.confirm_paid, a.cells)
    elif a.cmd == "estimate":
        estimate()
    elif a.cmd == "addendum-estimate":
        estimate(addendum_cells(), EST_ADD, a.cap_usd if a.cap_usd is not None else add_state()["cap_usd"])
    elif a.cmd == "addendum-report":
        addendum_report()
    elif a.cmd == "run":
        run(a.cells, a.confirm_paid, a.workers, a.set, a.cap_usd)
    elif a.cmd == "opus-judge-estimate":
        r = {"all": opus_judge_estimate(), "80_per_cell": opus_judge_estimate(per_cell=80)}
        (DIR / "opus_judge.estimate.json").write_text(json.dumps(r, indent=1) + "\n")
        print(json.dumps(r, indent=1))
    elif a.cmd == "sym-estimate":
        print(json.dumps(sym_estimate(), indent=1))
    elif a.cmd == "sym":
        sym_pass(a.confirm_paid, a.workers, cap)
    elif a.cmd == "latency":
        latency_pass(a.confirm_paid, a.workers, cap, a.cells)
    else:
        report(a.freeze, a.scope)


if __name__ == "__main__":
    main()
