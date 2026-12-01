"""Cost ESTIMATE for running the datasets-v2 DEV items (data/dev_v2.jsonl). No model is called; $0.

    uv run --group data python -m routing_demo.harness.estimates.estimate_datasets_v2          # writes data/estimate.datasets_v2.{json,md}

Prices: ONLY config.json (generic_matrix.models; Opus judge = models.large, as in opus_judge.py). A model without a
price is reported as MISSING, never guessed.

Input tokens  = MEASURED per model: a linear fit of Bedrock's recorded inputTokens on prompt characters over the
                360 v1 dev answers of the same model (data/generic/<cell>.dev.json), applied to each v2 prompt.
Output tokens = ASSUMPTION built from measured numbers (labelled per type below):
                base length for Sonnet 5.5 medium x the model's MEASURED verbosity ratio vs Sonnet medium on the
                closest v1 slice. Typical output is clipped at the type's cap. Worst case = every answer at the cap.
Caps          = config datasets_v2.max_tokens_by_type: ONE cap per type, identical for every model (Tech-e-lla).
Held-out v3   = projected by scaling the DEV per-type mean cost to the held-out counts in the committed manifest
                (the sealed file is not opened).
Second judge  = GPT-5.6 Sol (config judge) on a fixed-seed sample (config datasets_v2.second_judge); input tokens by
                the GPT-6 Luna (OpenAI tokenizer) fit, output = MEASURED v1 Sol mean on the closest slice.
Judge         = Opus 5.5 PASS/FAIL, generic per-type rubric (RUBRICS_V2), only where the metric needs a judge
                (summarization, translation, multi_turn; plus math answers the local exact match fails, assumed
                MATH_JUDGE_SHARE). Judge input = same fit on (overhead + rubric + prompt + reference + answer) chars;
                judge output = MEASURED Opus-judge mean on the closest v1 slice (data/generic/opus_judge/).
"""
from __future__ import annotations

import json
import statistics as st

from routing_demo import paths
from routing_demo.core import evalsets

ROOT = paths.DEMO_ROOT
CFG = json.loads((ROOT / "config.json").read_text())
GEN = ROOT / "data" / "generic"
b2 = paths.load_data_module("build_datasets_v2")

MODELS = {m["key"]: m for m in CFG["generic_matrix"]["models"]}
V2 = CFG["datasets_v2"]
CAP_T = V2["max_tokens_by_type"]          # one cap per type, same for every model
SOL = {"in": CFG["judge"]["in"], "out": CFG["judge"]["out"], "max_tokens": CFG["judge"]["max_output_tokens"]}
MAN = json.loads((ROOT / "data" / "datasets_v2.manifest.json").read_text())
HO_N = MAN["heldout"]["by_slice"]          # counts only; the sealed file is never opened here
JUDGE = {"in": CFG["models"]["large"]["in"], "out": CFG["models"]["large"]["out"], "max_tokens": 1200}
JUDGE_OVERHEAD_CHARS = 330
MATH_JUDGE_SHARE = 0.3   # ASSUMPTION: share of math answers that fail exact match and go to the judge

# cells: name -> list of (type -> (model key, level)); "always" cells use one model for every type.
ALWAYS = {"always Opus 5.5 medium (reference)": ("opus-5.5", "medium"),
          "always Sonnet 5.5 medium (baseline)": ("sonnet-5.5", "medium"),
          "always GPT-6 Luna none (cheap)": ("gpt-6-luna", "none"),
          "always Haiku 4.5 off": ("haiku-4.5", "off")}
PRIORITY = ["always Opus 5.5 medium (reference)", "always Sonnet 5.5 medium (baseline)", "always GPT-6 Luna none (cheap)"]
# Router = decided config a (per-type, OOS -> Luna 6). The new types have no router class: ASSUMED Decider mapping
# (not measured; a $0 local Decider pass on dev_v2 replaces it): math/code -> reasoning, long_doc_qa/summarization/
# translation -> extraction, multi_turn -> faq.
ROUTER_V1 = {"faq": ("sonnet-5.5", "low"), "extraction": ("sonnet-5.5", "high"), "reasoning": ("gpt-6-luna", "none"),
             "out_of_scope": ("gpt-6-luna", "none")}
ASSUMED_CLASS = {"math_hard": "reasoning", "code": "reasoning", "long_doc_qa": "extraction",
                 "summarization": "extraction", "translation": "extraction", "multi_turn": "faq"}
ANALOGUE = {"math_hard": "reasoning", "code": "extraction", "long_doc_qa": "reasoning", "multi_turn": "faq",
            "summarization": "extraction", "translation": "extraction"}
JUDGED = {"summarization", "translation", "multi_turn", "math_hard"}


def cell_rows(key, lv):
    p = GEN / f"{key}.{lv}.dev.json"
    return json.loads(p.read_text()) if p.exists() else None


V1 = {r["id"]: r for r in evalsets.load("dev")}


def fit_in(key, lv):
    """inputTokens = a + b * prompt_chars, least squares over the 360 v1 dev answers of this cell."""
    d = cell_rows(key, lv)
    xs = [len(V1[i]["prompt"]) for i in d]
    ys = [v["in"] for v in d.values()]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def mean_out(key, lv, slice_):
    d = cell_rows(key, lv)
    return st.mean(v["out"] for i, v in d.items() if V1[i]["slice"] == slice_)


def opus_judge_out(slice_):
    vals = []
    for f in (GEN / "opus_judge").glob("*.json"):
        for i, v in json.loads(f.read_text()).items():
            if V1[i]["slice"] == slice_ and v.get("judge_output_tokens") is not None:
                vals.append(v["judge_output_tokens"])
    return st.mean(vals)


def sol_judge_out(slice_):
    """MEASURED GPT-5.6 Sol verdict output tokens on v1 dev (cost minus input, at the config judge price)."""
    vals = []
    for f in GEN.glob("*.dev.json"):
        d = json.loads(f.read_text())
        for i, v in d.items():
            if isinstance(v, dict) and i in V1 and V1[i]["slice"] == slice_ and v.get("judge_in") is not None \
                    and v.get("judge_cost_usd") is not None:
                vals.append((v["judge_cost_usd"] * 1e6 - v["judge_in"] * SOL["in"]) / SOL["out"])
    return st.mean(vals)


SOL_OUT = {"multi_turn": None, "summarization": None, "translation": None}


def base_out_sonnet(r, a_b):
    """ASSUMED visible+thinking output tokens of Sonnet 5.5 medium for one v2 item (see module docstring)."""
    a, b = a_b
    ref_tok = len(r["expected"]) * b
    s = r["slice"]
    if s == "math_hard":       # GSM8K measured out x (MATH L5 / GSM8K official-solution length ratio)
        return mean_out("sonnet-5.5", "medium", "reasoning") * MATH_GSM_RATIO
    if s == "code":            # reference code x2 (code + short explanation) + 60
        return 2 * ref_tok + 60
    if s == "long_doc_qa":     # short justification + letter: GSM8K-like length
        return mean_out("sonnet-5.5", "medium", "reasoning")
    if s == "multi_turn":      # chat reply: measured Sonnet faq length
        return mean_out("sonnet-5.5", "medium", "faq")
    if s == "summarization":   # one paragraph ~ 1.2 x reference summary
        return 1.2 * ref_tok
    if s == "translation":     # Italian reference length
        return 1.05 * ref_tok
    raise KeyError(s)


def math_gsm_ratio():
    import pyarrow.parquet as pq
    gsm = pq.read_table(next((ROOT / "data/.cache/openai__gsm8k").glob("*/main/train-*.parquet"))).to_pylist()
    g = st.mean(len(gsm[int(V1[i]["source_id"].split(":")[1])]["answer"]) for i in V1 if V1[i]["source"] == "gsm8k")
    sols = {}
    for t in b2.MATH_TYPES:
        for k, r in enumerate(b2.read_parquet(f"math_{t}_train.parquet")):
            sols[f"{t}:train:{k}"] = r["solution"]
    m = st.mean(len(sols[r["source_id"]]) for r in evalsets.load("dev_v2") if r["slice"] == "math_hard")
    return m / g, round(m), round(g)


MATH_GSM_RATIO, _M_CH, _G_CH = math_gsm_ratio()


def subsample(rows, per_type):
    """Seeded minimal variant: the first `per_type` items of each type in a fixed shuffled order (same items for
    every cell, so paired comparisons stay paired)."""
    import random
    out = []
    for s in b2.SIZES:
        rs = sorted((r for r in rows if r["slice"] == s), key=lambda r: r["id"])
        random.Random(f"{b2.SEED}:minimal:{s}").shuffle(rs)
        out += rs[:per_type]
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=0, help="minimal variant: N seeded items per type (0 = all dev)")
    ap.add_argument("--cells", nargs="*", default=None, help="substring filter on cell names")
    args = ap.parse_args()
    rows = evalsets.load("dev_v2")
    if args.per_type:
        rows = subsample(rows, args.per_type)
    missing = [k for k in {*[v[0] for v in ALWAYS.values()], *[v[0] for v in ROUTER_V1.values()]}
               if not isinstance(MODELS.get(k, {}).get("in"), (int, float))]
    fits = {}
    needed = {*ALWAYS.values(), *ROUTER_V1.values()}
    for k, lv in needed:
        fits[(k, lv)] = fit_in(k, lv)
    sonnet_fit = fits[("sonnet-5.5", "medium")]
    opus_fit = fits[("opus-5.5", "medium")]
    verb = {(k, lv, s): mean_out(k, lv, s) / mean_out("sonnet-5.5", "medium", s)
            for k, lv in needed for s in set(ANALOGUE.values())}
    jout = {s: opus_judge_out(ANALOGUE[s] if s != "multi_turn" else "faq") for s in b2.SIZES}
    jout["math_hard"] = opus_judge_out("reasoning")
    for t in SOL_OUT:
        SOL_OUT[t] = sol_judge_out(ANALOGUE[t] if t != "multi_turn" else "faq")

    cells = {name: {s: kl for s in b2.SIZES} for name, kl in ALWAYS.items()}
    cells["router (config a, ASSUMED class mapping)"] = {s: ROUTER_V1[ASSUMED_CLASS[s]] for s in b2.SIZES}
    if args.cells:
        cells = {k: v for k, v in cells.items() if any(c.lower() in k.lower() for c in args.cells)}
    nt = {s: sum(r["slice"] == s for r in rows) for s in b2.SIZES}

    out = {"prices_per_1M": {k: [MODELS[k]["in"], MODELS[k]["out"]] for k, _ in needed},
           "opus_judge_price_per_1M": [JUDGE["in"], JUDGE["out"]], "missing_prices": missing,
           "math_vs_gsm8k_solution_chars": [_M_CH, _G_CH, round(MATH_GSM_RATIO, 2)], "cells": {}}
    for name, plan in cells.items():
        per = {}
        for s in b2.SIZES:
            k, lv = plan[s]
            m = MODELS[k]
            a, b = fits[(k, lv)]
            rs = [r for r in rows if r["slice"] == s]
            ans_typ = ans_worst = j_typ = j_worst = sol_typ = sol_worst = 0.0
            la, lb = fits[("gpt-6-luna", "none")]   # OpenAI tokenizer for the Sol judge input
            tin = tout = 0
            for r in rs:
                ti = a + b * len(r["prompt"])
                to = min(CAP_T[s], base_out_sonnet(r, sonnet_fit) * verb[(k, lv, ANALOGUE[s])])
                tin += ti
                tout += to
                ans_typ += (ti * m["in"] + to * m["out"]) / 1e6
                ans_worst += (ti * m["in"] + CAP_T[s] * m["out"]) / 1e6
                if s in JUDGED:
                    share = MATH_JUDGE_SHARE if s == "math_hard" else 1.0
                    ja, jb = opus_fit
                    ans_chars = to / sonnet_fit[1]
                    rub = len(b2.RUBRICS_V2[r["rubric"] or "math_equiv"])
                    jin_typ = ja + jb * (JUDGE_OVERHEAD_CHARS + rub + len(r["prompt"]) + len(r["expected"]) + 60 + ans_chars)
                    jin_w = ja + jb * (JUDGE_OVERHEAD_CHARS + rub + len(r["prompt"]) + len(r["expected"]) + 60 + CAP_T[s] / jb)
                    j_typ += share * (jin_typ * JUDGE["in"] + jout[s] * JUDGE["out"]) / 1e6
                    j_worst += (jin_w * JUDGE["in"] + JUDGE["max_tokens"] * JUDGE["out"]) / 1e6
                    if s in V2["second_judge"]["types"]:
                        jchars = (JUDGE_OVERHEAD_CHARS + rub + len(r["prompt"]) + len(r["expected"]) + 60)
                        sol_typ += ((la + lb * (jchars + ans_chars)) * SOL["in"] + SOL_OUT[s] * SOL["out"]) / 1e6
                        sol_worst += ((la + lb * (jchars + CAP_T[s] / jb)) * SOL["in"] + SOL["max_tokens"] * SOL["out"]) / 1e6
            per[s] = {"model": f"{k}:{lv}", "n": len(rs), "in_tok_mean": round(tin / len(rs)),
                      "out_tok_mean": round(tout / len(rs)), "answers_usd": round(ans_typ, 3),
                      "answers_worst_usd": round(ans_worst, 3), "opus_judge_usd": round(j_typ, 3),
                      "opus_judge_worst_usd": round(j_worst, 3),
                      "sol_per_item_usd": round(sol_typ / len(rs), 5), "sol_per_item_worst_usd": round(sol_worst / len(rs), 5),
                      "cap": CAP_T[s]}
        tot = {k2: round(sum(v[k2] for v in per.values()), 3) for k2 in
               ("answers_usd", "answers_worst_usd", "opus_judge_usd", "opus_judge_worst_usd")}
        out["cells"][name] = {"per_type": per, "total": tot}
    if not args.per_type and not args.cells:
        out["plans"] = plans(out)
    tag = f".n{args.per_type}" if args.per_type else ""
    tag += ".subset" if args.cells else ""
    (ROOT / "data" / f"estimate.datasets_v2{tag}.json").write_text(json.dumps(out, indent=1) + "\n")

    L = [f"# Datasets v2: dev cost estimate (no calls; `uv run --group data python estimate_datasets_v2.py"
         f"{' --per-type ' + str(args.per_type) if args.per_type else ''}{' --cells ' + ' '.join(repr(c) for c in args.cells) if args.cells else ''}`)", "",
         f"Prices from config.json only. Missing prices: {missing or 'none'}. Opus judge at models.large "
         f"${JUDGE['in']}/${JUDGE['out']} per 1M. MATH L5 official solutions are {MATH_GSM_RATIO:.2f}x GSM8K's "
         f"({_M_CH} vs {_G_CH} chars), used to scale math output. Typical = assumptions in the module docstring; "
         "worst = every answer at its max_tokens cap and every verdict at 1,200 tokens.", ""]
    types = list(b2.SIZES)
    L.append("| cell | " + " | ".join(f"{t} (n={nt[t]})" for t in types) + " | answers $ | Opus judge $ | total $ | worst $ |")
    L.append("|---" * (len(types) + 5) + "|")
    for name, c in out["cells"].items():
        p = c["per_type"]
        cellv = [f"{p[t]['answers_usd'] + p[t]['opus_judge_usd']:.2f}" for t in types]
        t = c["total"]
        L.append(f"| {name} | " + " | ".join(cellv) + f" | {t['answers_usd']:.2f} | {t['opus_judge_usd']:.2f} | "
                 f"{t['answers_usd'] + t['opus_judge_usd']:.2f} | {t['answers_worst_usd'] + t['opus_judge_worst_usd']:.2f} |")
    L += ["", "Per-type cells = answers + Opus judge for that cell. Judge only on summarization, translation, "
          f"multi_turn and {int(MATH_JUDGE_SHARE * 100)}% of math (local metrics elsewhere).", "",
          "Mean tokens per item (input fit / assumed output):", ""]
    L.append("| cell | " + " | ".join(types) + " |")
    L.append("|---" * (len(types) + 1) + "|")
    for name, c in out["cells"].items():
        L.append(f"| {name} | " + " | ".join(f"{c['per_type'][t]['in_tok_mean']} / {c['per_type'][t]['out_tok_mean']}"
                                             for t in types) + " |")
    if "plans" in out:
        L += plan_md(out)
    (ROOT / "data" / f"estimate.datasets_v2{tag}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


SPENT_USD = 156.05          # ledger $156.05 of the $200 cap (RESULTS.md, 2026-11-03)
LEFT_USD = 200.0 - SPENT_USD
GUARD_USD = 3.0             # heldout_plan.collect(): ledger + high + $3 must stay under the cap
HEADLINE = GEN / "heldout_v2.headline.estimate.json"
MINIMAL_PER_TYPE = 40
HO_SUB = 70    # plan C: fixed-seed held-out subsample per type (seed f"{SEED}:heldout-sub:{type}", ids drawn by id hash)


def _cell_cost(c, types_n, worst=False):
    """Cost of one cell for `types_n` = {type: n items}, scaling the dev per-type mean (answers + Opus judge)."""
    a, j = ("answers_worst_usd", "opus_judge_worst_usd") if worst else ("answers_usd", "opus_judge_usd")
    return sum((c["per_type"][t][a] + c["per_type"][t][j]) / c["per_type"][t]["n"] * n for t, n in types_n.items())


def _sol(c, n_per_type, worst=False):
    k = "sol_per_item_worst_usd" if worst else "sol_per_item_usd"
    return sum(c["per_type"][t][k] * n_per_type for t in V2["second_judge"]["types"])


def plans(out):
    C = out["cells"]
    dev_n = {t: C[PRIORITY[0]]["per_type"][t]["n"] for t in b2.SIZES}
    mini = {t: min(MINIMAL_PER_TYPE, n) for t, n in dev_n.items()}
    sj = V2["second_judge"]
    sol_cells = [n for n in C if any(n.startswith(f"always {lab}") for lab in ("Opus", "Sonnet"))]

    def block(cells, types_n, sol_n=0):
        typ = sum(_cell_cost(C[c], types_n) for c in cells) + sum(_sol(C[c], sol_n) for c in sol_cells if sol_n)
        wst = sum(_cell_cost(C[c], types_n, True) for c in cells) + sum(_sol(C[c], sol_n, True) for c in sol_cells if sol_n)
        return round(typ, 2), round(wst, 2)

    steps = {
        "dev, priority 3 cells, all 428": block(PRIORITY, dev_n),
        "dev, priority 3 cells, 40/type (240)": block(PRIORITY, mini),
        "dev, Opus + Sonnet only, 40/type (240)": block(PRIORITY[:2], mini),
        "held-out v3, priority 3 cells, all 871": block(PRIORITY, HO_N),
        "held-out v3, Opus + Sonnet only, all 871": block(PRIORITY[:2], HO_N),
        "dev, priority 3 cells, 30/type (180)": block(PRIORITY, {t: min(30, n) for t, n in dev_n.items()}),
        f"held-out v3, priority 3 cells, {HO_SUB}/type fixed-seed subsample ({6 * HO_SUB})":
            block(PRIORITY, {t: min(HO_SUB, n) for t, n in HO_N.items()}),
        "router on held-out (replay of the 3 cells)": (0.0, 0.0),
        f"Sol second judge, held-out, {sj['sample_per_type']}/type x 3 types x Opus+Sonnet": block([], {}, sj["sample_per_type"]),
        "Sol second judge, held-out, 20/type x 3 types x Opus+Sonnet": block([], {}, 20),
        "config-a router as its own cell (Sonnet low/high + Luna), held-out": block(["router (config a, ASSUMED class mapping)"], HO_N),
    }
    H = json.loads(HEADLINE.read_text())   # heldout_plan.py estimate-headline ($0); original 4 types, heldout_v2
    hr = H["always_sonnet_if_reusing_routed_sonnet_answers"]
    orig = (round(H["total"]["typical"], 2), round(H["total"]["worst"], 2))
    arms = H["arms"]
    orig_reuse = (round(arms["routed Sonnet 5.5 medium@0.98"]["typical"] + arms["always-Opus 5.5 medium"]["typical"]
                        + hr["typical"], 2),
                  round(arms["routed Sonnet 5.5 medium@0.98"]["worst"] + arms["always-Opus 5.5 medium"]["worst"]
                        + hr["typical"] * 1200 / 80, 2))
    O = "ORIGINAL held-out (heldout_v2, 1,350): routed Sonnet medium@0.98 + always-Opus + always-Sonnet medium, Opus judge"
    OR = "ORIGINAL held-out, always-Sonnet reusing the routed run's Sonnet first-tier answers (needs Luca's OK)"
    steps[O] = orig
    steps[OR] = orig_reuse
    sol40 = f"Sol second judge, held-out, {sj['sample_per_type']}/type x 3 types x Opus+Sonnet"
    P = {
        "A  original + v2 full (dev 428 + held-out v3 871 + Sol 40/type)": [
            O, "dev, priority 3 cells, all 428", "held-out v3, priority 3 cells, all 871",
            "router on held-out (replay of the 3 cells)", sol40],
        "B  original + v2 lean dev (dev 40/type + held-out v3 871 + Sol 40/type)": [
            O, "dev, priority 3 cells, 40/type (240)", "held-out v3, priority 3 cells, all 871",
            "router on held-out (replay of the 3 cells)", sol40],
        f"C  original + v2 small (dev 30/type + held-out v3 {HO_SUB}/type + Sol 20/type)": [
            O, "dev, priority 3 cells, 30/type (180)",
            f"held-out v3, priority 3 cells, {HO_SUB}/type fixed-seed subsample ({6 * HO_SUB})",
            "router on held-out (replay of the 3 cells)",
            "Sol second judge, held-out, 20/type x 3 types x Opus+Sonnet"],
        "D  original + v2 dev 40/type now; held-out v3 stays sealed for a later full run": [
            O, "dev, priority 3 cells, 40/type (240)"],
        "D30  original + v2 dev 30/type now; held-out v3 sealed": [O, "dev, priority 3 cells, 30/type (180)"],
        "D30-reuse  original (Sonnet reuse) + v2 dev 30/type; held-out v3 sealed": [OR, "dev, priority 3 cells, 30/type (180)"],
    }
    res = {"left_usd": round(LEFT_USD, 2), "spent_usd": SPENT_USD,
           "steps": {k: {"typical": v[0], "worst": v[1]} for k, v in steps.items()}, "plans": {}}
    for name, parts in P.items():
        t = round(sum(steps[p][0] for p in parts), 2)
        w = round(sum(steps[p][1] for p in parts), 2)
        res["plans"][name] = {"parts": parts, "typical": t, "high": round(t * 1.3, 2), "worst": w,
                              "typical_fits": t <= LEFT_USD, "worst_fits": w <= LEFT_USD,
                              "cap_needed_typical": round(SPENT_USD + t, 2),
                              "cap_needed_high_guard": round(SPENT_USD + t * 1.3 + GUARD_USD, 2),
                              "cap_raise_needed_for_worst": round(max(0.0, w - LEFT_USD), 2)}
    return res


def plan_md(out):
    P = out["plans"]
    L = ["", f"## Plans vs ${P['left_usd']:.2f} left on the $200 cap (typical / worst, USD)", "",
         "| step | typical | worst |", "|---|---|---|"]
    L += [f"| {k} | {v['typical']:.2f} | {v['worst']:.2f} |" for k, v in P["steps"].items()]
    L += ["", "| plan | typical | high (x1.3) | worst | fits $43.95 (typical) | cap needed (typical) | "
          "cap needed (high + $3 guard) |", "|---|---|---|---|---|---|---|"]
    L += [f"| {k} | {v['typical']:.2f} | {v['high']:.2f} | {v['worst']:.2f} | {'yes' if v['typical_fits'] else 'NO'} | "
          f"{v['cap_needed_typical']:.2f} | {v['cap_needed_high_guard']:.2f} |" for k, v in P["plans"].items()]
    L += ["", "Held-out = dev per-type mean x held-out count (manifest). Router on held-out = replay of the three "
          "cells' answers ($0) once its per-type choice is frozen on dev. Worst = every answer at the type cap and every "
          "verdict at its max tokens; models.check_budget() stops any run at the ledger cap."]
    return L


if __name__ == "__main__":
    main()
