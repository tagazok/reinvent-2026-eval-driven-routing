"""SQuAD 2.0 / IFEval / BigCodeBench runner: arms always-Luna / always-Opus / (optional) always-Sonnet / routed,
on dev_<ds> + heldout_<ds>. The ARC v2 methodology (DATASETS-arc.md section 6 + amendment 2026-11-16b) applied
per dataset: GPT-6 Luna none = cheap, Opus 5.5 medium = strong, Decider criteria derived from dev only, tier map
from dev evidence, no confidence fallback. Generic system prompt UNCHANGED. No judge: every metric is local.

    uv run python -m routing_demo.routers.v1.ds_run plan     --dataset squad|ifeval|bcb       # $0
    uv run python -m routing_demo.routers.v1.ds_run estimate --dataset <ds>                   # $0, low/expected/high/worst USD per arm
    uv run python -m routing_demo.routers.v1.ds_run estimate --all                            # $0, the three datasets + summary table
    uv run python -m routing_demo.routers.v1.ds_run dry-run  --dataset <ds>                   # $0, ZERO Bedrock calls: requests + gold scoring
    uv run python -m routing_demo.routers.v1.ds_run collect  --set dev_<ds> --arm luna|opus|sonnet|routed --confirm-paid --cap-usd N
    uv run python -m routing_demo.routers.v1.ds_run collect  --set heldout_<ds> --arm ... --confirm-paid --heldout-authorised \\
         --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd N
    uv run python -m routing_demo.routers.v1.ds_run rescore  --set <set> --arm <arm>          # $0, re-run the local scorer on saved answers
    uv run python -m routing_demo.routers.v1.ds_run analyse  --set heldout_<ds>               # $0, accuracy + Wilson CI, paired bootstrap

collect is PAID (Bedrock, profile hero-main, us-east-1). IFEval scoring needs `--group ifeval`; BigCodeBench
scoring needs BCB_PYTHON (sandboxed eval env, DATASETS-bigcodebench.md section 2a) and collect refuses without it.
The routed arm needs data/frozen_router.<ds>.json (ds_criteria.py phase B) and the Mac decisions.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from routing_demo.harness import ds_common as C
from routing_demo.routers.v1 import ds_criteria as dcr
from routing_demo.core import evalsets
from routing_demo.harness import generic_matrix as gm
from routing_demo.harness import heldout_headline as hh
from routing_demo.harness import heldout_plan as hp
from routing_demo.core import models
from routing_demo.core import scorers_ds as sc

CAP_FLAG_USD = 10.0     # TalksBot / Luca 16 Nov: stop and report if a projection goes over $10
HIGH_MULT = 1.3
ROUTED_EXPECTED_STRONG_SHARE = 0.5   # ASSUMPTION until the dev tier map exists (low = 0, high = 1)
PHASE_A_OUT_EXPECTED = 300           # ARC phase A measured 229 output tokens; rounded up
EST_JSON = evalsets.DATA_DIR / "estimate.more_datasets.json"
EST_MD = evalsets.DATA_DIR / "estimate.more_datasets.md"


# ------------------------------------------------------------------ helpers
def _save(p: Path, rec: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def request_kwargs(cell_name: str, prompt: str, cells: dict) -> dict:
    """The exact Converse kwargs the paid path sends (cell request shape + generic system prompt)."""
    c = cells[cell_name]
    inf, extra = (dict(x) for x in c["request_shape"])
    kw = {"modelId": c["model_id"], "system": [{"text": gm.G["system_prompt"]}],
          "messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": inf}
    if extra:
        kw["additionalModelRequestFields"] = extra
    return kw


def plan(name: str) -> dict:
    d = C.ds(name)
    man = json.loads((evalsets.DATA_DIR / d["manifest"]).read_text())
    cells = C.cells(name)
    out = {"dataset": name, "label": d["label"], "metric": d["metric"], "judge": False, "arms": list(C.ARMS),
           "cells": {k: {"model_id": v["model_id"], "level": v["level"], "max_tokens": v["max_tokens"],
                         "price_in_out_per_1M": v["price_in_out_per_1M"]} for k, v in cells.items()},
           "plan_d_router_config_sha256": C.plan_d()["router_config_sha256"],
           "system_prompt_sha256": hh._sha(gm.G["system_prompt"].encode()),
           "revision": man["revision"], "seed": man["seed"], "dev": man["dev"]["n"], "heldout": man["heldout"]["n"],
           "criteria": C.criteria_file(name).exists(), "frozen_router": C.frozen_file(name).exists(),
           "aws_profile": models.CONFIG["aws_profile"], "region": models.CONFIG["region"],
           "budget_usd": models.budget_usd(), "ledger_spent_usd": models.spent_usd()}
    print(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ $0: cost estimate
def _fit_in(key: str, lv: str) -> tuple[float, float]:
    """inputTokens = a + b * prompt_chars, least squares on the 360 v1 dev answers of this cell."""
    v1 = {r["id"]: r for r in evalsets.load("dev")}
    d = json.loads((gm.DIR / f"{key}.{lv}.dev.json").read_text())
    xs = [len(v1[i]["prompt"]) for i in d]
    ys = [v["in"] for v in d.values()]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def _pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    i = p * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


V2_FILES = {C.LUNA: "gpt-6-luna.none", C.STRONG: "opus-5.5.medium", C.SONNET: "sonnet-5.5.medium"}


def _analogue(name: str) -> dict:
    """MEASURED output tokens of the same three cells on the dev_v2 analogue slices (data/v2/dev_v2)."""
    d = C.ds(name)
    v2 = {r["id"]: r for r in evalsets.load("dev_v2")}
    scale, scale_note = 1.0, None
    if d["analogue_out_scale"] == "reference_code_chars":
        mbpp = st.mean(len(r["expected"]) for r in v2.values() if r["slice"] == "code")
        rows_ = C.rows(d["dev"]) + C.rows(d["heldout"])
        bcb = st.mean(len(r["code_prompt"]) + len(r["canonical_solution"]) for r in rows_)
        scale = bcb / mbpp
        scale_note = (f"output tokens x {scale:.2f} = mean BigCodeBench reference code chars ({bcb:.0f}, code_prompt + "
                      f"canonical_solution) / mean MBPP reference chars ({mbpp:.0f}); ASSUMPTION, conservative")
    out = {"slices": list(d["analogue_slices"]), "out_scale": scale, "out_scale_note": scale_note, "cells": {}}
    for cell, f in V2_FILES.items():
        recs = json.loads((evalsets.DATA_DIR / "v2" / "dev_v2" / f"{f}.json").read_text())
        outs = [v["out"] * scale for i, v in recs.items() if v2[i]["slice"] in d["analogue_slices"]]
        out["cells"][cell] = {"n": len(outs), "mean": st.mean(outs), "p25": _pct(outs, .25),
                              "p95": _pct(outs, .95), "max": max(outs)}
    return out


def estimate(name: str, write: bool = True) -> dict:
    """Low / expected / high / worst USD per arm for dev + held-out, plus warmups and the phase A call.

    Input tokens: linear fit of Bedrock inputTokens on prompt chars from the v1 dev matrix of the same cell, applied
    to every actual prompt (+ generic system prompt implicitly, as in the fit). Output tokens: MEASURED dev_v2
    distributions of the same cells on the closest analogue slices (ds_common.DATASETS[..]['analogue_slices']):
    low = p25, expected = mean, high = max(p95, mean x 1.3); worst = every output at the cell's max_tokens cap.
    Routed: low = all Luna, expected = ROUTED_EXPECTED_STRONG_SHARE Opus (ASSUMPTION, no tier map yet), high = all Opus.
    """
    d = C.ds(name)
    cells = C.cells(name)
    fits = {C.LUNA: _fit_in("gpt-6-luna", "none"), C.STRONG: _fit_in("opus-5.5", "medium"),
            C.SONNET: _fit_in("sonnet-5.5", "medium")}
    an = _analogue(name)
    dev, held = C.rows(d["dev"]), C.rows(d["heldout"])
    n_items = len(dev) + len(held)
    warm = 2 * gm.WARMUP_N          # one warmup batch per collect call (dev, held-out), discarded, as for ARC
    chars = [len(r["prompt"]) for r in dev + held]
    warm_chars = sorted(len(r["prompt"]) for r in dev)[:gm.WARMUP_N] * 2

    def cell_usd(cell: str, out_tok: float, n_extra_warm: int = warm) -> dict:
        a, b = fits[cell]
        pin, pout = cells[cell]["price_in_out_per_1M"]
        tin = sum(a + b * c for c in chars) + sum(a + b * c for c in warm_chars[:n_extra_warm])
        calls = n_items + n_extra_warm
        return {"calls": calls, "mean_in": tin / calls, "out_tokens": out_tok,
                "usd": (tin * pin + calls * out_tok * pout) / 1e6}

    scen = {}
    for sname, q in (("low", "p25"), ("expected", "mean"), ("high", "high"), ("worst", "cap")):
        row = {}
        for arm in ("luna", "opus", "sonnet"):
            cell = C.ARM_CELL[arm]
            a = an["cells"][cell]
            tok = {"p25": a["p25"], "mean": a["mean"], "high": max(a["p95"], a["mean"] * HIGH_MULT),
                   "cap": cells[cell]["max_tokens"]}[q]
            row[arm] = cell_usd(cell, tok)
        share = {"low": 0.0, "expected": ROUTED_EXPECTED_STRONG_SHARE, "high": 1.0, "worst": 1.0}[sname]
        row["routed"] = {"strong_share": share,
                         "usd": share * row["opus"]["usd"] + (1 - share) * row["luna"]["usd"]}
        scen[sname] = row
    # phase A: one Sonnet call with the 40 dev prompts
    p = dcr.derive_prompt(name, dcr.dev_rows(name))
    a, b = fits[C.SONNET]
    pin, pout = cells[C.SONNET]["price_in_out_per_1M"]
    tin = a + b * (len(dcr.dc.DERIVE_SYSTEM) + len(p))
    phase_a = {"input_tokens_est": tin, "expected_usd": (tin * pin + PHASE_A_OUT_EXPECTED * pout) / 1e6,
               "worst_usd": dcr.derive_worst_usd(p, dcr.phase_a_cell()), "cap_usd": dcr.DERIVE_CAP_USD}

    def total(s: str, with_sonnet: bool) -> float:
        r = scen[s]
        return (r["luna"]["usd"] + r["opus"]["usd"] + r["routed"]["usd"] + (r["sonnet"]["usd"] if with_sonnet else 0)
                + (phase_a["worst_usd"] if s == "worst" else phase_a["expected_usd"]))

    tot = {s: {"luna_opus_routed": total(s, False), "with_sonnet": total(s, True)} for s in scen}
    spent, cap = models.spent_usd(), models.budget_usd()
    est = {
        "_label": f"{d['label']}: $0 projection (no Bedrock call). Output tokens are an ANALOGUE, not measured on "
                  "this dataset; routed share is an ASSUMPTION until the dev tier map exists.",
        "dataset": name, "n_dev": len(dev), "n_heldout": len(held), "warmup_calls_per_arm": warm,
        "input_fit_a_b": {k: list(v) for k, v in fits.items()}, "analogue": an,
        "scenarios": scen, "phase_a": phase_a, "total": tot,
        "ledger_spent_usd": spent, "cap_usd": cap, "remaining_usd": cap - spent,
        "flag_expected_exceeds_10": tot["expected"]["with_sonnet"] > CAP_FLAG_USD,
        "flag_high_exceeds_10": tot["high"]["with_sonnet"] > CAP_FLAG_USD,
    }
    if write:
        p_ = C.run_dir(name) / "estimate.json"
        p_.parent.mkdir(parents=True, exist_ok=True)
        p_.write_text(json.dumps(est, indent=1) + "\n")
    return est


def estimate_all(write: bool = True) -> dict:
    res = {n: estimate(n, write) for n in C.DATASETS}
    if write:
        EST_JSON.write_text(json.dumps(res, indent=1) + "\n")
        EST_MD.write_text(estimate_md(res))
    print(estimate_md(res))
    return res


def estimate_md(res: dict) -> str:
    any_ = next(iter(res.values()))
    lines = ["# SQuAD 2.0 / IFEval / BigCodeBench: $0 cost projection (no Bedrock call)", "",
             f"Ledger on this branch: ${any_['ledger_spent_usd']:.2f} of ${any_['cap_usd']:.2f} "
             f"(remaining ${any_['remaining_usd']:.2f}). Dev + held-out, {any_['warmup_calls_per_arm']} discarded warmup "
             "calls per arm. Output tokens are MEASURED on dev_v2 analogue slices with the same three cells, not on "
             "these datasets; routed expected assumes 50% Opus (no tier map yet). Worst = every output at the cell cap.",
             ""]
    for n, e in res.items():
        lines += [f"## {C.ds(n)['label']} ({e['n_dev']} dev + {e['n_heldout']} held-out)", "",
                  f"Analogue: {', '.join(e['analogue']['slices'])}"
                  + (f"; {e['analogue']['out_scale_note']}" if e['analogue']['out_scale_note'] else ""), "",
                  "| arm | low | expected | high | worst (cap) |", "|---|---|---|---|---|"]
        for arm in ("luna", "opus", "sonnet", "routed"):
            lines.append(f"| always-{arm} " .replace("always-routed", "routed") +
                         "| " + " | ".join(f"{e['scenarios'][s][arm]['usd']:.2f}" for s in
                                            ("low", "expected", "high", "worst")) + " |")
        pa = e["phase_a"]
        lines += [f"| phase A (one Sonnet call) | | {pa['expected_usd']:.3f} | | {pa['worst_usd']:.3f} |",
                  "| **total Luna + Opus + routed + phase A** | " + " | ".join(
                      f"**{e['total'][s]['luna_opus_routed']:.2f}**" for s in ("low", "expected", "high", "worst")) + " |",
                  "| total incl. always-Sonnet | " + " | ".join(
                      f"{e['total'][s]['with_sonnet']:.2f}" for s in ("low", "expected", "high", "worst")) + " |",
                  "", f"Flag expected > $10: {e['flag_expected_exceeds_10']}; high > $10: {e['flag_high_exceeds_10']}.",
                  ""]
    g = {s: sum(e["total"][s]["luna_opus_routed"] for e in res.values()) for s in ("low", "expected", "high", "worst")}
    gs = {s: sum(e["total"][s]["with_sonnet"] for e in res.values()) for s in ("low", "expected", "high", "worst")}
    lines += ["## All three datasets", "", "| | low | expected | high | worst |", "|---|---|---|---|---|",
              "| Luna + Opus + routed + phase A | " + " | ".join(f"{g[s]:.2f}" for s in g) + " |",
              "| incl. always-Sonnet | " + " | ".join(f"{gs[s]:.2f}" for s in gs) + " |", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ $0: dry-run (no Bedrock client)
class _Offline:
    def __enter__(self):
        self._client, self._answer = models.client, gm.answer
        self._off = os.environ.get("DEMO_OFFLINE")

        def blocked(*_a, **_k):
            raise RuntimeError("dry-run/offline: Bedrock client must not be constructed")

        models.client = blocked  # type: ignore[method-assign]
        gm.answer = blocked  # type: ignore[assignment]
        os.environ["DEMO_OFFLINE"] = "1"
        return self

    def __exit__(self, *exc):
        models.client, gm.answer = self._client, self._answer
        if self._off is None:
            os.environ.pop("DEMO_OFFLINE", None)
        else:
            os.environ["DEMO_OFFLINE"] = self._off


def gold_answer(r: dict) -> str | None:
    m = r["metric"]
    if m == "squad_v2_f1>=0.8":
        return f"Final answer: {r['gold_answers'][0] if r['gold_answers'] else 'unanswerable'}"
    if m == "drop_f1>=0.8":
        from routing_demo.core import scorers_ds as _s  # noqa: PLC0415
        g = _s._drop().answer_json_to_strings(r["expected"][0])[0]
        return "Final answer: " + " | ".join(g)
    if m in ("exact_match_letter_aj", "bbh_exact_match", "hotpot_f1>=0.8", "intent_exact_match"):
        return f"Final answer: {r['expected']}"
    if m == "bcb_unit_tests_pass@1":
        return f"```python\n{r['code_prompt']}\n{r['canonical_solution']}\n```"
    return None   # IFEval has no reference response


def dry_run(name: str, bcb_python: str | None = None) -> dict:
    with _Offline():
        d = C.ds(name)
        cells = C.cells(name)
        est = estimate(name, write=True)
        dev, held = C.rows(d["dev"]), C.rows(d["heldout"])
        gold = {"checked": 0, "failed": []}
        for r in dev + held:
            ans = gold_answer(r)
            if ans is None or (r["metric"] == "bcb_unit_tests_pass@1" and not (bcb_python or os.environ.get(sc.BCB_PYTHON_ENV))):
                continue
            gold["checked"] += 1
            if not sc.score_row(r, ans, bcb_python)["pass"]:
                gold["failed"].append(r["id"])
        if name == "ifeval":   # the checker must load and reject an empty reply on every dev prompt
            gold["ifeval_empty_reply_passes"] = [r["id"] for r in dev if sc.score_ifeval(r, "")["pass"]]
        reqs = {arm: request_kwargs(C.ARM_CELL[arm], dev[0]["prompt"], cells) for arm in ("luna", "opus", "sonnet")}
        for arm, kw in reqs.items():
            c = cells[C.ARM_CELL[arm]]
            assert kw["modelId"] == c["model_id"] and kw["system"][0]["text"] == gm.G["system_prompt"]
            assert kw["inferenceConfig"]["maxTokens"] == c["max_tokens"]
            assert list(kw["messages"][0]["content"][0].keys()) == ["text"]
        out = {"offline": True, "bedrock_calls": 0, "dataset": name, "n_dev": len(dev), "n_heldout": len(held),
               "gold": gold, "sample_request_model_ids": {a: k["modelId"] for a, k in reqs.items()},
               "sample_request_shapes": {a: [k["inferenceConfig"], k.get("additionalModelRequestFields", {})]
                                         for a, k in reqs.items()},
               "system_prompt_sha256": hh._sha(gm.G["system_prompt"].encode()),
               "estimate_total": est["total"], "ledger_spent_usd": est["ledger_spent_usd"]}
        p = C.run_dir(name) / "dry_run.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps(out, indent=1))
        if name != "bcb" and gold["failed"]:
            raise SystemExit(f"dry-run: gold answers failed on {gold['failed'][:5]}")
        return out


# ------------------------------------------------------------------ paid collect (refuses without flags)
def guard_collect(set_name: str, arm: str, confirm_paid: bool, heldout_ok: bool, confirm: str | None,
                  cap_usd: float) -> str:
    if os.environ.get("DEMO_OFFLINE"):
        raise SystemExit("refused: DEMO_OFFLINE is set; collect would call Bedrock")
    name = C.dataset_of(set_name)
    if arm not in C.ARMS:
        raise SystemExit(f"refused: arm must be one of {C.ARMS}")
    if not confirm_paid:
        raise SystemExit("refused: PAID step. Re-run with --confirm-paid after AWS hero-main is logged in.")
    if C.is_heldout(set_name):
        if not heldout_ok:
            raise SystemExit(f"refused: {set_name} is the conclusions set. Needs --heldout-authorised (and Luca's go).")
        if confirm != C.CONFIRM:
            raise SystemExit(f"refused: held-out collection needs Luca's explicit authorisation (--confirm {C.CONFIRM})")
    if cap_usd <= 0:
        raise SystemExit("refused: --cap-usd must be a positive step cap")
    if name == "bcb":
        sc.bcb_python()   # refuse to spend on answers that cannot be scored
    if name == "ifeval":
        sc._ifeval()
    if name == "drop":
        sc._drop()        # uv run --group drop
    return name


def decisions(set_name: str, name: str, rows: list[dict]) -> dict:
    path = C.decisions_file(set_name)
    if not path.exists():
        raise SystemExit(f"{path.name} missing: run the {name} Decider bundle on the Mac, then "
                         f"`ds_criteria.py split --dataset {name} --decisions <decisions.json>` ($0)")
    d = json.loads(path.read_text())
    miss = [r["id"] for r in rows if r["id"] not in d]
    if miss:
        raise SystemExit(f"{path.name} missing {len(miss)} decisions")
    sha = dcr.load_criteria(name)["criteria_sha256"]
    if any(d[r["id"]].get("criteria_sha256") != sha for r in rows):
        raise SystemExit(f"{path.name}: decisions not made with the frozen {name} criteria")
    return d


def assignment(name: str, set_name: str, rows: list[dict], arm: str) -> tuple[dict, dict | None, dict | None]:
    if arm != "routed":
        return {r["id"]: C.ARM_CELL[arm] for r in rows}, None, None
    fz = dcr.load_frozen(name, strict=True)
    dec = decisions(set_name, name, rows)
    return {r["id"]: dcr.route(fz, dec[r["id"]]["pred"]) for r in rows}, dec, fz


def collect(set_name: str, arm: str, confirm_paid: bool, heldout_ok: bool, confirm: str | None, cap_usd: float,
            workers: int = 6) -> None:
    name = guard_collect(set_name, arm, confirm_paid, heldout_ok, confirm, cap_usd)
    hh.load_frozen()   # plan D strict check: the Opus / Sonnet cells are still the frozen ones
    rows = C.rows(set_name)
    plan_, dec, fz = assignment(name, set_name, rows, arm)
    est = estimate(name, write=False)
    high = est["scenarios"]["high"][arm]["usd"]
    if models.spent_usd() + high + gm.HARD_MARGIN > models.budget_usd():
        raise SystemExit(f"refused: ledger ${models.spent_usd():.2f} + arm high ${high:.2f} + ${gm.HARD_MARGIN} "
                         f"> cap ${models.budget_usd():.2f}")
    cells = C.cells(name)
    cm = hp._cellmap()
    shapes = {c: tuple(cells[c]["request_shape"]) for c in cells}
    p = C.arm_path(set_name, arm)
    rec = json.loads(p.read_text()) if p.exists() else {}
    if C.is_heldout(set_name) and rec and len(rec) >= len(rows):
        raise SystemExit(f"refused: {p.name} already complete; held-out runs once")
    step = f"{name}.{set_name}.{arm}"
    os.environ["DEMO_STEP"] = step

    def arm_spend() -> float:  # this step's own ledger lines only (other runs may share the ledger concurrently)
        return models.spend_by("what").get(step, 0.0) - start

    start = 0.0
    start = arm_spend()
    cl = models.client()
    todo = sorted(i for i in plan_ if i not in rec)
    by = {r["id"]: r for r in rows}
    if not todo:
        print(f"{set_name}.{arm}: complete ({len(rec)})")
        return
    warm_src = sorted(C.rows(C.sets(name)[0]), key=lambda r: len(r["prompt"]))[:gm.WARMUP_N]  # shortest dev prompts
    warm_cell = C.ARM_CELL.get(arm, C.LUNA)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        m, lv = cm[warm_cell]
        list(pool.map(lambda r: gm.answer(m, lv, r["prompt"], shapes[warm_cell], cl), warm_src))
        futs = {pool.submit(gm.answer, *cm[plan_[i]], by[i]["prompt"], shapes[plan_[i]], cl): i for i in todo}
        done = 0
        for f in as_completed(futs):
            i = futs[f]
            try:
                a = f.result()
            except SystemExit:
                _save(p, rec)
                raise
            except Exception as e:  # noqa: BLE001
                print(f"answer error {i}: {type(e).__name__}: {e}", flush=True)
                continue
            s = sc.score_row(by[i], a["text"])
            rec[i] = {**a, "slice": by[i]["slice"], "subset": by[i]["subset"], "cell": plan_[i], "pass": s["pass"],
                      "score": {k: v for k, v in s.items() if k != "pass"},
                      **({"pred": dec[i]["pred"], "conf": dec[i]["conf"],
                          "router_config_sha256": fz["router_config_sha256"]} if dec else {})}
            done += 1
            if done % 25 == 0:
                _save(p, rec)
                print(f"{set_name}.{arm}: {len(rec)}/{len(plan_)}, arm spend ${arm_spend():.2f}", flush=True)
            if arm_spend() > cap_usd:
                for x in futs:
                    x.cancel()
                _save(p, rec)
                raise SystemExit(f"stopped: arm spend passed ${cap_usd:.2f}")
    _save(p, rec)
    print(f"{set_name}.{arm}: {len(rec)} answers, arm spend ${arm_spend():.2f}, "
          f"ledger ${models.spent_usd():.2f}", flush=True)


def rescore(set_name: str, arm: str) -> dict:
    p = C.arm_path(set_name, arm)
    rec = json.loads(p.read_text())
    by = {r["id"]: r for r in C.rows(set_name)}
    for i, v in rec.items():
        s = sc.score_row(by[i], v["text"])
        v["pass"], v["score"] = s["pass"], {k: x for k, x in s.items() if k != "pass"}
    _save(p, rec)
    print(f"{set_name}.{arm}: rescored {len(rec)}, pass {sum(bool(v['pass']) for v in rec.values())}")
    return rec


# ------------------------------------------------------------------ $0: re-projection from MEASURED dev cost
def project(name: str, limit: float = CAP_FLAG_USD) -> dict:
    """Whole-dataset cost from what is measured: ledger spend so far for this dataset + remaining arms priced at the
    measured dev cost per item (held-out arm = dev mean x n_heldout + WARMUP_N warmups at the same mean). The routed
    arm (dev + held-out) is priced at its worst case, all Opus, unless already run. No call."""
    dev_s, ho_s = C.sets(name)
    n_dev, n_ho = len(C.rows(dev_s)), len(C.rows(ho_s))
    spent = sum(v for k, v in models.spend_by("what").items() if k.split(".")[0] == name)
    mean = {}
    for a in ("luna", "opus", "sonnet"):
        p = C.arm_path(dev_s, a)
        if p.exists():
            d = json.loads(p.read_text())
            mean[a] = st.mean(v["cost_usd"] for v in d.values())
    if "opus" not in mean:
        raise SystemExit(f"{name}: dev always-Opus not collected yet")

    def done(set_name, arm):
        p = C.arm_path(set_name, arm)
        return p.exists() and len(json.loads(p.read_text())) >= len(C.rows(set_name))

    rem = {}
    for a in ("luna", "opus", "sonnet"):
        if a in mean and not done(ho_s, a):
            rem[f"heldout.{a}"] = mean[a] * (n_ho + gm.WARMUP_N)
    if not done(dev_s, "routed"):
        rem["dev.routed (worst: all Opus)"] = mean["opus"] * (n_dev + gm.WARMUP_N)
    if not done(ho_s, "routed"):
        if done(ho_s, "opus"):   # measured held-out always-Opus is the better worst case for routed
            ho = json.loads(C.arm_path(ho_s, "opus").read_text())
            rem["heldout.routed (worst: all Opus, measured held-out)"] = (
                sum(v["cost_usd"] for v in ho.values()) * (n_ho + gm.WARMUP_N) / n_ho)
        else:
            rem["heldout.routed (worst: all Opus)"] = mean["opus"] * (n_ho + gm.WARMUP_N)
    tot = spent + sum(rem.values())
    no_sonnet = tot - rem.get("heldout.sonnet", 0)
    out = {"dataset": name, "spent_usd": spent, "remaining_usd": rem, "projected_total_usd": tot,
           "projected_total_without_heldout_sonnet_usd": no_sonnet, "limit_usd": limit,
           "fits": tot <= limit, "dev_mean_usd_per_item": mean,
           "ledger_branch_usd": models.spent_usd()}
    print(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ $0: analyse
def wilson(q: float, n: int, z: float = 1.96) -> list[float]:
    c = (q + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [c - h, c + h]


def bcb_scorable(set_name: str) -> set[str] | None:
    """Ids whose canonical solution passes in the local sandbox (data/bcb/gold_check.<set>.json), or None."""
    p = C.run_dir("bcb") / f"gold_check.{set_name}.json"
    if not p.exists():
        return None
    g = json.loads(p.read_text())
    return {i for i, v in g["per_item"].items() if v}


def analyse(set_name: str, boot: int = 2000) -> dict:
    from routing_demo.routers.per_type import frontier as fr
    name = C.dataset_of(set_name)
    rows = {r["id"]: r for r in C.rows(set_name)}
    arms = [a for a in C.ARMS if C.arm_path(set_name, a).exists()]
    for need in ("luna", "opus", "routed"):
        if need not in arms:
            raise SystemExit(f"{set_name}: arm {need} not collected yet")
    recs = {a: json.loads(C.arm_path(set_name, a).read_text()) for a in arms}
    ids = sorted(rows)
    mask = bcb_scorable(set_name) if name == "bcb" else None
    if mask is not None:
        ids = [i for i in ids if i in mask]
    for a, d in recs.items():
        miss = [i for i in ids if i not in d or d[i].get("pass") is None]
        if miss:
            raise SystemExit(f"{a}: {len(miss)} items without a scored answer")
    per = {a: {i: (int(bool(d[i]["pass"])), d[i]["cost_usd"], d[i]["latency_ms"], False) for i in ids}
           for a, d in recs.items()}
    fz = dcr.load_frozen(name, strict=False)
    dec = decisions(set_name, name, list(rows.values()))
    res = {"_label": f"{set_name}: arms {arms}, metric {C.ds(name)['metric']}, no judge",
           "n": len(ids), "n_items_total": len(rows), "scorable_mask": mask is not None,
           "router_config_sha256": fz["router_config_sha256"], "arms": {}, "paired": {}, "by_subset": {},
           "routing_split": {"pred": dict(Counter(dec[i]["pred"] for i in ids)),
                             "cell": dict(Counter(recs["routed"][i]["cell"] for i in ids))},
           "ledger_spent_usd": models.spent_usd()}
    strata = C.ds(name)["strata"]
    for a, d in recs.items():
        mt = fr.metrics(per[a], ids)
        q = mt["quality"]
        e = {"pass_rate": q, "pass": sum(x[0] for x in per[a].values()), "wilson95": wilson(q, len(ids)),
             "answers_usd": sum(d[i]["cost_usd"] for i in ids), "p50_ms": mt["p50_ms"], "p95_ms": mt["p95_ms"],
             "truncated": sum(d[i].get("stop") == "max_tokens" for i in ids),
             "cells": dict(Counter(d[i]["cell"] for i in ids))}
        if name == "squad":
            e["official_mean_em"] = st.mean(d[i]["score"]["em"] for i in ids)
            e["official_mean_f1"] = st.mean(d[i]["score"]["f1"] for i in ids)
        if name == "ifeval":
            e["prompt_loose"] = st.mean(bool(d[i]["score"]["loose_prompt"]) for i in ids)
            si = [x for i in ids for x in d[i]["score"]["strict_instr"]]
            li = [x for i in ids for x in d[i]["score"]["loose_instr"]]
            e["instruction_strict"], e["instruction_loose"] = sum(si) / len(si), sum(li) / len(li)
        if name == "bcb":
            e["status"] = dict(Counter(d[i]["score"].get("status") for i in ids))
        res["arms"][a] = e
        for sl in strata:
            s = [i for i in ids if rows[i]["subset"] == sl]
            if s:
                res["by_subset"].setdefault(sl, {})[a] = {
                    "n": len(s), "pass_rate": sum(per[a][i][0] for i in s) / len(s),
                    "answers_usd": sum(d[i]["cost_usd"] for i in s)}
    refs = [x for x in ("luna", "opus", "sonnet") if x in recs]
    for ref in refs:
        b = fr.boot_point(per["routed"], per[ref], ids, boot)
        res["paired"][f"routed_vs_{ref}"] = {**fr.rel_to(fr.metrics(per["routed"], ids), fr.metrics(per[ref], ids)),
                                             "ci95": b}
    b = fr.boot_point(per["luna"], per["opus"], ids, boot)
    res["paired"]["luna_vs_opus"] = {**fr.rel_to(fr.metrics(per["luna"], ids), fr.metrics(per["opus"], ids)), "ci95": b}
    out = C.run_dir(name) / f"{set_name}.result.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "estimate", "dry-run", "collect", "rescore", "analyse", "project"])
    ap.add_argument("--limit", type=float, default=CAP_FLAG_USD)
    ap.add_argument("--dataset", choices=tuple(C.DATASETS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--set")
    ap.add_argument("--arm", choices=C.ARMS)
    ap.add_argument("--confirm")
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--heldout-authorised", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=0.0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--bcb-python")
    a = ap.parse_args()
    if a.cmd == "estimate":
        if a.all or not a.dataset:
            estimate_all()
        else:
            e = estimate(a.dataset)
            print(json.dumps({k: e[k] for k in ("dataset", "total", "phase_a", "flag_expected_exceeds_10")}, indent=1))
        return
    if a.cmd == "project":
        project(a.dataset, a.limit)
        return
    if a.cmd in ("plan", "dry-run"):
        if not a.dataset:
            raise SystemExit("--dataset required")
        plan(a.dataset) if a.cmd == "plan" else dry_run(a.dataset, a.bcb_python)
        return
    if not a.set:
        raise SystemExit("--set required")
    if a.cmd == "collect":
        collect(a.set, a.arm, a.confirm_paid, a.heldout_authorised, a.confirm, a.cap_usd, a.workers)
    elif a.cmd == "rescore":
        rescore(a.set, a.arm)
    else:
        analyse(a.set)


if __name__ == "__main__":
    main()
