"""Generic-prompt matrix (Luca 2026-10-31 22:52): cost estimate only, NO model calls.

One generic system prompt, identical for every model and request type (config generic_matrix.system_prompt, DRAFT).
Models x reasoning levels on the 360 dev items. Each answer: GPT-5.6 Sol reference judge + Ministral 3 14B small
judge; DeepSeek V3.2 also judges every answer from an OpenAI-family answerer (Sol, Lunas, Terra; min rule).
Latency p50/p95 is read from the answer calls (no extra cost). Dynamic routing on the reasoning type only is a $0
replay of these answers.

  uv run python -m routing_demo.harness.estimates.estimate_generic     -> data/estimate.generic_matrix.json + .md

Token lengths are dev measurements used as PROXIES (labelled): input = recorded input tokens per slice minus the
recorded system prompt plus the generic prompt (chars / 4); visible output = Nova Micro's recorded output for the
small class, Opus 5.5's for medium / large (Opus's recorded output already includes its adaptive thinking at the
default effort, medium). Reasoning tokens = ASSUMPTION (generic_matrix.reasoning_tokens_assumption).
"""
from __future__ import annotations

import json

from routing_demo.harness import candidates as cd
from routing_demo.core import evalsets
from routing_demo.core import models
from routing_demo.core.models import CONFIG

OUT_JSON = evalsets.DATA_DIR / "estimate.generic_matrix.json"
OUT_MD = evalsets.DATA_DIR / "estimate.generic_matrix.md"
DEV_N = cd.DEV_N


def _sys_tokens_recorded(tier: str, slice_: str) -> float:
    dom = {"faq": "banking", "out_of_scope": "retail", "reasoning": "general", "extraction": "legal"}[slice_]
    return len(models.system_prompt(tier, dom)) / 4


def cell(m: dict, level: str, tok: dict, g: dict) -> dict:
    proxy = "small" if m["class"] == "small" else "large"
    rtok = g["reasoning_tokens_assumption"][m["reasoning"]["assumption"]][level]
    cap = g["max_tokens_by_level"][level]
    if m["class"] != "small":
        cap = max(cap, g.get("min_cap_medium_large", 2000))   # Opus-length answers would be cut at 400
    gen = len(g["system_prompt"]) / 4
    jc, ljc, xc = CONFIG["judge"], CONFIG["learning_judge"], CONFIG["cross_family_check"]
    same = m["family"] == CONFIG["judge"]["family"]
    out = {"answers": 0.0, "sol_judge": 0.0, "small_judge": 0.0, "deepseek": 0.0, "worst_answers": 0.0, "calls": 0}
    before = None
    for s, n in DEV_N.items():
        if s == "reasoning":
            before = sum(out[k] for k in ("answers", "sol_judge", "small_judge", "deepseek"))
        t = tok[s][proxy]
        tin = t["in"] - _sys_tokens_recorded(proxy, s) + gen
        out["answers"] += n * (tin * m["in"] + (t["out"] + rtok) * m["out"]) / 1e6
        out["worst_answers"] += n * (tin * m["in"] + cap * m["out"]) / 1e6
        out["sol_judge"] += n * (t["j_in"] * jc["in"] + t["j_out"] * jc["out"]) / 1e6
        out["small_judge"] += n * (t["lj_in"] * ljc["in"] + t["lj_out"] * ljc["out"]) / 1e6
        if same:
            out["deepseek"] += n * (t["j_in"] * xc["in"] + xc["est_output_tokens"] * xc["out"]) / 1e6
        out["calls"] += n
        if s == "reasoning":
            out["reasoning_slice_only"] = sum(out[k] for k in ("answers", "sol_judge", "small_judge", "deepseek")) - before
    out["eval"] = out["sol_judge"] + out["small_judge"] + out["deepseek"]
    out["typical"] = out["answers"] + out["eval"]
    out["worst"] = out["worst_answers"] + out["eval"]
    out["per_1k_reasoning"] = out["calls"] * 1000 * m["out"] / 1e6
    out["reasoning_tokens_assumed"] = rtok
    out["max_tokens"] = cap
    return out


def matrix() -> dict:
    g = CONFIG["generic_matrix"]
    tok = cd.measured()
    rows = []
    for m in g["models"]:
        for lv in m["reasoning"]["levels"]:
            rows.append({"key": m["key"], "id": m["id"], "class": m["class"], "family": m["family"], "level": lv,
                         "availability": m["availability"]["status"], "deepseek_min_rule": m["family"] == "OpenAI",
                         **cell(m, lv, tok, g)})
    spent, cap = models.spent_usd(), models.budget_usd()
    tot = {k: sum(r[k] for r in rows) for k in ("answers", "sol_judge", "small_judge", "deepseek", "typical", "worst")}
    now = [r for r in rows if r["availability"] == "invocable"]
    return {"_label": "ESTIMATE, no model called. Dev only (360 items). Token proxies and reasoning-token assumptions "
                      "as in the module docstring.",
            "spent": spent, "budget": cap, "remaining": cap - spent, "rows": rows, "total": tot,
            "invocable_today": {"cells": len(now), "typical": sum(r["typical"] for r in now),
                                "worst": sum(r["worst"] for r in now)},
            "fits_typical": spent + tot["typical"] <= cap, "fits_worst": spent + tot["worst"] <= cap}


def md(res: dict) -> str:
    L = ["## Generic-prompt matrix: dev cost estimate (ESTIMATE, $0)", "", res["_label"], "",
         f"Ledger ${res['spent']:.2f} of ${res['budget']:.2f}; remaining ${res['remaining']:.2f}.", "",
         "| model | class | level | access | answers | Sol judge | Ministral | DeepSeek | typical (360) | reasoning slice only (80) | +1k reasoning | worst |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        L.append(f"| {r['key']} | {r['class']} | {r['level']} | {r['availability']} | ${r['answers']:.2f} | "
                 f"${r['sol_judge']:.2f} | ${r['small_judge']:.3f} | {'$%.2f' % r['deepseek'] if r['deepseek'] else '-'} | "
                 f"**${r['typical']:.2f}** | ${r['reasoning_slice_only']:.2f} | ${r['per_1k_reasoning']:.2f} | ${r['worst']:.2f} |")
    t = res["total"]
    L += ["", f"Total ({len(res['rows'])} cells): typical **${t['typical']:.2f}** (answers ${t['answers']:.2f}, Sol "
          f"${t['sol_judge']:.2f}, Ministral ${t['small_judge']:.2f}, DeepSeek ${t['deepseek']:.2f}); worst "
          f"${t['worst']:.2f}. Invocable today (no new agreement): {res['invocable_today']['cells']} cells, typical "
          f"${res['invocable_today']['typical']:.2f}.", ""]
    return "\n".join(L)


def options(res: dict) -> dict:
    """Two ways to fit the remaining budget (PROPOSALS, Luca decides)."""
    rows = res["rows"]
    by = {(r["key"], r["level"]): r for r in rows}
    base = {"nova-micro": "none", "gpt-5.6-luna": "none", "gpt-6-luna": "none", "haiku-4.5": "off",
            "sonnet-5.5": "low", "gpt-5.6-terra": "none", "opus-5.5": "low", "gpt-5.6-sol": "none"}
    # B: every model at its cheapest level on all 360 dev items; every other level on the 80 reasoning items only
    b_full = sum(by[(k, v)]["typical"] for k, v in base.items())
    b_reason = sum(r["reasoning_slice_only"] for r in rows if base[r["key"]] != r["level"])
    b_worst = sum(by[(k, v)]["worst"] for k, v in base.items()) + sum(
        r["worst"] * r["reasoning_slice_only"] / r["typical"] for r in rows if base[r["key"]] != r["level"])
    a = sum(r["reasoning_slice_only"] for r in rows)
    inv = lambda pred: sum(r["reasoning_slice_only"] if base[r["key"]] != r["level"] else r["typical"]
                           for r in rows if pred(r))
    drop = {("opus-5.5", "high"), ("gpt-5.6-sol", "high")}
    c = b_full + sum(r["reasoning_slice_only"] for r in rows
                     if base[r["key"]] != r["level"] and (r["key"], r["level"]) not in drop)
    return {"C_B_without_opus_high_and_sol_high": {"typical": c, "dropped": sorted(map(list, drop))},
            "A_all_cells_reasoning_slice_only": {"typical": a, "cells": len(rows)},
            "B_base_level_full_dev_plus_other_levels_reasoning_only": {
                "base_levels": base, "typical": b_full + b_reason, "full_part": b_full, "reasoning_part": b_reason,
                "worst_scaled": b_worst,
                "invocable_today_part": inv(lambda r: r["availability"] == "invocable")}}


if __name__ == "__main__":
    r = matrix()
    r["options"] = options(r)
    OUT_JSON.write_text(json.dumps(r, indent=1) + "\n")
    o = r["options"]
    OUT_MD.write_text(md(r) + "\n".join([
        f"### Options vs the remaining ${r['remaining']:.2f} (PROPOSALS; typical only, worst cases exceed it)", "",
        f"- A. All {o['A_all_cells_reasoning_slice_only']['cells']} cells on the 80 dev reasoning items only: typical "
        f"${o['A_all_cells_reasoning_slice_only']['typical']:.2f}.",
        f"- B. Each model at its base level on all 360 dev items (${o['B_base_level_full_dev_plus_other_levels_reasoning_only']['full_part']:.2f}) "
        f"+ every other level on the 80 reasoning items (${o['B_base_level_full_dev_plus_other_levels_reasoning_only']['reasoning_part']:.2f}) = "
        f"typical ${o['B_base_level_full_dev_plus_other_levels_reasoning_only']['typical']:.2f}; worst (scaled) "
        f"${o['B_base_level_full_dev_plus_other_levels_reasoning_only']['worst_scaled']:.2f}. Part runnable without new agreements "
        f"(Nova, Opus, Sol): ${o['B_base_level_full_dev_plus_other_levels_reasoning_only']['invocable_today_part']:.2f}.",
        f"- C. B without Opus high and Sol high: typical ${o['C_B_without_opus_high_and_sol_high']['typical']:.2f}.",
        "", "Every pass would stop at the $65 ledger cap (models.check_budget) whatever the estimate says.", ""]))
    print(json.dumps(o, indent=1))
